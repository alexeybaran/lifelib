"""Independent replay of a selected funding with plain-Python loops (no NumPy in the replay).

Written separately from sbakernels and the modelx Cells.  It rebuilds, from the path
specification (sbadata.SHIFTS, its anchors and time profiles) and the parameter dict:
the forward-implied spot curves plus shifts as a discount table DF[u][m], each instrument's
contractual flows, D&D survival, the reinvestment par coupons, liabilities, and replays the
strategy month by month.  Sale values are computed per held instrument by summing its own
remaining flows (the model uses one matrix product over all instruments).  Shared with the
model: the contract data (sbadata.book, as lists) and the parameter dict.

    python oracle.py --solve-json results/solve_..json [--out results/oracle_...json]

For each path it replays b* and b*(1 - rtol): no negative cash at test months at b*, some at
b*(1 - rtol), and min_liq against the model's value at b*.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sbadata  # noqa: E402  (contract data, shift table and parameter defaults only)


def interp_anchor(anchors, tau):
    a1, a10, a30 = anchors
    if tau <= 1.0:
        return a1
    if tau <= 10.0:
        return a1 + (a10 - a1) * (tau - 1.0) / 9.0
    if tau <= 30.0:
        return a10 + (a30 - a10) * (tau - 10.0) / 20.0
    return a30


def profile(kind, years, G):
    x = min(years / G, 1.0)
    if kind == 'ramp':
        return x
    return 2.0 * x if x <= 0.5 else 2.0 * (1.0 - x)   # hump


def neg_log_p0(p, m):
    t = m / 12.0
    a, b, lam = p['f_short'], p['f_long'], p['f_lambda']
    # integral of a + (b - a)(1 - exp(-s/lam)) ds from 0 to t
    return b * t - (b - a) * lam * (1.0 - math.exp(-t / lam))


class PathData:
    def __init__(self, p, k, bk):
        T = p['T']
        terms = list(p['reinv_terms'])
        H = T + max(terms)
        n = p['n_bonds']
        _, kind, anchors = sbadata.SHIFTS[k]
        L0 = [neg_log_p0(p, m) for m in range(H + 1)]
        G = p['grade_years']
        self.DF = []
        for u in range(T + 1):
            prof = profile(kind, u / 12.0, G)
            row = [0.0] * (H + 1)
            for m in range(u + 1, H + 1):
                ty = (m - u) / 12.0
                row[m] = math.exp(-(L0[m] - L0[u]) - prof * interp_anchor(anchors, ty) * ty)
            self.DF.append(row)
        self.r = [0.0] * (T + 1)
        for u in range(1, T + 1):
            self.r[u] = -12.0 * math.log(self.DF[u - 1][u])
        self.r[0] = self.r[1]
        self.flows, self.spr, self.dc, self.start, self.mat = [], [], [], [], []
        for i in range(n):
            M, c, s = int(bk['maturity'][i]), float(bk['coupon'][i]), float(bk['spread'][i])
            f = {}
            mm = M
            while mm > 0:
                f[mm] = c / 2.0
                mm -= 6
            f[M] += 1.0
            self.flows.append(sorted(f.items()))
            self.spr.append(s)
            self.dc.append(p['default_cost_ratio'] * s)
            self.start.append(0)
            self.mat.append(M)
        sb = p['reinv_spread']
        for TB in terms:
            for m in range(1, T + 1):
                den, last = 0.0, 0.0
                for mm in range(m + 6, m + TB + 1, 6):
                    last = self.DF[m][mm] * math.exp(-sb * (mm - m) / 12.0)
                    den += last
                c2 = (1.0 - last) / den
                f = [(mm, c2) for mm in range(m + 6, m + TB + 1, 6)]
                f[-1] = (m + TB, c2 + 1.0)
                self.flows.append(f)
                self.spr.append(sb)
                self.dc.append(p['default_cost_ratio'] * sb)
                self.start.append(m)
                self.mat.append(m + TB)
        self.N = len(self.flows)
        r0 = base_rates(p)
        scale = sbadata.liab_scale(p)
        shp = sbadata.liab_shape(T)
        self.liab = [0.0] + [scale * float(shp[u]) * (1.0 + p['liab_beta'] * (self.r[u] - r0[u]))
                             for u in range(1, T + 1)]
        self.order = sorted(range(self.N), key=lambda i: (self.mat[i], i))

    def surv(self, i, m):
        return math.exp(-self.dc[i] * max(m - self.start[i], 0) / 12.0)

    def receipt(self, i, u):
        for m, a in self.flows[i]:
            if m == u:
                return a * self.surv(i, u)
        return 0.0

    def value(self, i, u, weight_tau=False):
        if u < self.start[i]:
            return 0.0
        tot = 0.0
        s = self.spr[i]
        row = self.DF[u]
        for m, a in self.flows[i]:
            if m > u:
                x = a * row[m] * math.exp(-s * (m - u) / 12.0)
                tot += x * (m - u) / 12.0 if weight_tau else x
        return tot * self.surv(i, u)


def base_rates(p):
    T = p['T']
    L0 = [neg_log_p0(p, m) for m in range(T + 1)]
    r = [0.0] + [12.0 * (L0[u] - L0[u - 1]) for u in range(1, T + 1)]
    r[0] = r[1]
    return r


def replay(p, strat, b, P, bk, v0):
    T, n, c = p['T'], p['n_bonds'], p['cost']
    step, terms = p['step'], list(p['reinv_terms'])

    def col_of(j, m):
        return n + j * T + (m - 1)

    q = {}
    qa = [float(x) for x in bk['q_avail']]
    lot = p['lot'] if strat == 2 else 0.0
    if strat == 1:
        mvb = sum(qa[i] * v0[i] for i in range(n))
        for i in range(n):
            q[i] = b * qa[i] / mvb
        cash = 0.0
    else:
        rem = b
        for i in [int(x) for x in bk['alloc_order']]:
            mv = qa[i] * v0[i]
            if mv <= rem:
                q[i] = qa[i]
                rem -= mv
            else:
                q[i] = rem / v0[i]
                break
        if lot > 0:
            q = {i: math.floor(x / lot) * lot for i, x in q.items()}
        cash = b - sum(x * v0[i] for i, x in q.items())
    min_cash, neg, min_liq = math.inf, 0, math.inf
    for u in range(1, T + 1):
        g = math.exp((P.r[u] + (0.0 if cash >= 0 else p['borrow_spread'])) / 12.0)
        rec = sum(x * P.receipt(i, u) for i, x in q.items() if x)
        pre = cash * g + rec - P.liab[u]
        if not ((u % step == 0) or u == T):
            cash = pre                                # carried to the next test month
            continue
        V = {i: P.value(i, u) for i, x in q.items() if x}
        mv = sum(x * V[i] for i, x in q.items() if x)
        min_liq = min(min_liq, pre + (1.0 - c) * mv)
        if strat == 1:
            if pre < 0:
                if -pre >= (1.0 - c) * mv:
                    cash = pre + (1.0 - c) * mv
                    q = {}
                else:
                    keep = 1.0 + pre / ((1.0 - c) * mv)
                    q = {i: x * keep for i, x in q.items()}
                    cash = 0.0
            elif pre > 0:
                col = col_of(p['reinv_default'], u)
                q[col] = q.get(col, 0.0) + pre / ((1.0 + c) * P.value(col, u))
                cash = 0.0
            else:
                cash = pre
        else:
            target = p['buffer']
            if pre < target:
                need = target - pre
                got = 0.0
                for i in P.order:
                    x = q.get(i, 0.0)
                    if x <= 0.0 or V.get(i, 0.0) <= 0.0:
                        continue
                    h = x * V[i] * (1.0 - c)
                    if got + h < need:
                        got += h
                        q[i] = 0.0
                    else:
                        units = (need - got) / ((1.0 - c) * V[i])
                        if lot > 0:
                            units = min(x, math.ceil(units / lot) * lot)
                        q[i] = max(0.0, x - units)
                        got += units * (1.0 - c) * V[i]
                        break
                cash = pre + got if (lot > 0 or got < need) else target
            elif pre > target + p['band']:
                col = col_of(p['reinv_default'], u)
                units = (pre - target) / ((1.0 + c) * P.value(col, u))
                if lot > 0:
                    units = math.floor(units / lot) * lot
                    cash = pre - units * (1.0 + c) * P.value(col, u)
                else:
                    cash = target
                q[col] = q.get(col, 0.0) + units
            else:
                cash = pre
        if p['rebal_band'] > 0 and u % p['rebal_every'] == 0:
            mv = sum(x * P.value(i, u) for i, x in q.items() if x)
            if mv > 0:
                dp = sum(x * P.value(i, u, True) for i, x in q.items() if x) / mv
                tgt = p['dur_target']
                if abs(dp - tgt) > p['rebal_band']:
                    kap = (1.0 - c) / (1.0 + c)
                    col = col_of(len(terms) - 1 if dp < tgt else 0, u)
                    db = P.value(col, u, True) / P.value(col, u)
                    sold = (tgt - dp) * mv / (kap * (db - tgt) + (tgt - dp))
                    sold = min(max(sold, 0.0), mv)
                    q = {i: x * (1.0 - sold / mv) for i, x in q.items()}
                    q[col] = q.get(col, 0.0) + kap * sold / P.value(col, u)
        min_cash = min(min_cash, cash)
        if cash < 0.0:
            neg += 1
    return {'min_cash': min_cash, 'neg_months': neg, 'min_liq': min_liq}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--solve-json', required=True)
    ap.add_argument('--rtol', type=float, default=1e-6)
    ap.add_argument('--out')
    a = ap.parse_args()
    d = json.load(open(a.solve_json))
    meta = d['meta']
    p = dict(sbadata.PARAMS, **meta['params'])
    strat = meta['strategy']
    raw = sbadata.book(p)
    bk = {key: list(v) for key, v in raw.items()}
    rows = []
    for rec in d['result']['paths']:
        k, x = rec['k'], rec['x']
        P = PathData(p, k, bk)
        # t0 values: every shift is zero at year 0, so path k's t0 curve is the base curve
        v0 = [P.value(i, 0) for i in range(p['n_bonds'])]
        at = replay(p, strat, x, P, bk, v0)
        below = replay(p, strat, x * (1.0 - a.rtol), P, bk, v0)
        ml = rec.get('x_min_liq')
        rows.append({'k': k, 'b': x, 'at_b': at, 'at_b_minus_tol': below,
                     'feasible_at_b': at['neg_months'] == 0,
                     'infeasible_below': below['neg_months'] > 0,
                     'model_min_liq_at_b': ml,
                     'min_liq_diff_rel_to_b': None if ml is None else abs(ml - at['min_liq']) / x})
        print(k, x, at, below, flush=True)
    out = {'source': a.solve_json, 'case': meta['case'], 'n_bonds': meta['n_bonds'],
           'strategy': strat, 'rows': rows,
           'all_ok': all(r['feasible_at_b'] and r['infeasible_below'] for r in rows)}
    s = json.dumps(out, indent=1, default=float)
    if a.out:
        open(a.out, 'w').write(s)
    print('all_ok', out['all_ok'])


if __name__ == '__main__':
    main()
