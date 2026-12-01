"""Independent replay of a selected funding with plain-Python loops (no NumPy in the replay).

Written separately from sbakernels / the modelx Cells: it rebuilds the short-rate path from
the path specification, the expected receipts bond by bond, the unit values by a BACKWARD
recursion (the model uses a reverse cumulative sum), the bucket par coupons, the liabilities
and the strategy month by month.  Shared with the model: the contract data (sbadata.book, as
plain lists) and the parameter dict.

    python oracle.py --solve-json results/solve_live_cert_kink_5000.json

For each path in the JSON it replays b* (the answer) and b* (1 - rtol), and reports the
minimum cash after trades, the months with negative cash, and min_liq against the model.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sbadata  # noqa: E402  (contract data and parameter defaults only)


def shape(kind, tau, G):
    x = min(tau / G, 1.0)
    if kind == 'level':
        return x
    if kind == 'hump':
        return 2.0 * x if x <= 0.5 else 2.0 * (1.0 - x)
    if kind == 'twist':
        return 2.0 * x - 1.0
    if kind == 'swing':
        return 2.0 * x if x <= 0.5 else 1.0 - 4.0 * (x - 0.5)
    raise ValueError(kind)


def rates(p, k, horizon):
    _, amp, kind = sbadata.SHIFTS[k]
    out = []
    for u in range(horizon + 1):
        tau = max(u - 0.5, 0.5) / 12.0
        f0 = p['f_short'] + (p['f_long'] - p['f_short']) * (1.0 - math.exp(-tau / p['f_lambda']))
        out.append(max(f0 + amp * shape(kind, tau, p['grade_years']), p['rate_floor']))
    return out


class PathData:
    def __init__(self, p, k, bk):
        T, TB = p['T'], p['reinv_term']
        H = T + TB
        n = p['n_bonds']
        r = rates(p, k, T)
        r = r + [r[T]] * TB
        self.r = r
        # flows[i] = {month: expected receipt per unit}
        flows = []
        spreads = []
        for i in range(n):
            M, c, s = int(bk['maturity'][i]), float(bk['coupon'][i]), float(bk['spread'][i])
            dc = p['default_cost_ratio'] * s
            f = {}
            mm = M
            while mm > 0:
                f[mm] = f.get(mm, 0.0) + c / 2.0
                mm -= 6
            f[M] += 1.0
            flows.append({m: a * math.exp(-dc * m / 12.0) for m, a in f.items()})
            spreads.append(s)
        sb = p['reinv_spread']
        dcb = p['default_cost_ratio'] * sb
        for m in range(1, T + 1):
            # par coupon: price = sum (c/2) h_j df_j + h_n df_n = 1
            ann = 0.0
            months = list(range(m + 6, m + TB + 1, 6))
            # discount factors from m, month by month
            df, cum = {}, 0.0
            for mm in range(m + 1, m + TB + 1):
                cum += (r[mm] + sb) / 12.0
                df[mm] = math.exp(-cum)
            for mm in months:
                ann += math.exp(-dcb * (mm - m) / 12.0) * df[mm]
            last = math.exp(-dcb * TB / 12.0) * df[m + TB]
            c2 = (1.0 - last) / ann
            f = {mm: c2 * math.exp(-dcb * (mm - m) / 12.0) for mm in months}
            f[m + TB] += math.exp(-dcb * TB / 12.0)
            flows.append(f)
            spreads.append(sb)
        self.flows = flows
        N = len(flows)
        # receipts by month: list of (i, amount)
        self.rec = [[] for _ in range(T + 1)]
        for i, f in enumerate(flows):
            for mm, a in f.items():
                if mm <= T:
                    self.rec[mm].append((i, a))
        # values by backward recursion V[u] = exp(-(r[u+1] + s)/12) (V[u+1] + R[u+1])
        self.V = [None] * (T + 1)
        Vn = [0.0] * N
        for u in range(H - 1, -1, -1):
            Vu = [0.0] * N
            for i in range(N):
                a = flows[i].get(u + 1, 0.0)
                Vu[i] = math.exp(-(r[u + 1] + spreads[i]) / 12.0) * (Vn[i] + a)
            if u <= T:
                self.V[u] = Vu
            Vn = Vu
        # liabilities
        r0 = rates(p, 0, T)
        scale = sbadata.liab_scale(p)
        shp = sbadata.liab_shape(T)
        self.liab = [0.0] + [scale * float(shp[u]) * (1.0 + p['liab_beta'] * (r[u] - r0[u]))
                             for u in range(1, T + 1)]
        # sale priority: maturity month, stable
        mats = [int(x) for x in bk['maturity']] + [m + TB for m in range(1, T + 1)]
        self.order = sorted(range(N), key=lambda i: (mats[i], i))


def values0_base(p, bk):
    return PathData(p, 0, bk).V[0][:p['n_bonds']]


def replay(p, strat, b, pdata, bk, v0):
    """Run the strategy; returns dict(min_cash, neg_months, min_liq)."""
    T, n, c = p['T'], p['n_bonds'], p['cost']
    N = len(pdata.flows)
    q = [0.0] * N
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
            q = [math.floor(x / lot) * lot for x in q]
        cash = b - sum(q[i] * v0[i] for i in range(n))
    min_cash, neg, min_liq = math.inf, 0, math.inf
    for u in range(1, T + 1):
        g = math.exp((pdata.r[u] + (0.0 if cash >= 0 else p['borrow_spread'])) / 12.0)
        rec = 0.0
        for i, a in pdata.rec[u]:
            rec += q[i] * a
        pre = cash * g + rec - pdata.liab[u]
        Vu = pdata.V[u]
        mv = 0.0
        for i in range(N):
            if q[i]:
                mv += q[i] * Vu[i]
        min_liq = min(min_liq, pre + (1.0 - c) * mv)
        if strat == 1:
            if pre < 0:
                if -pre >= (1.0 - c) * mv:
                    cash = pre + (1.0 - c) * mv
                    q = [0.0] * N
                else:
                    keep = 1.0 + pre / ((1.0 - c) * mv)
                    q = [x * keep for x in q]
                    cash = 0.0
            elif pre > 0:
                col = n + u - 1
                q[col] += pre / ((1.0 + c) * Vu[col])
                cash = 0.0
            else:
                cash = pre
        else:
            target = p['buffer']
            if pre < target:
                need = target - pre
                got = 0.0
                for i in pdata.order:
                    if q[i] <= 0.0 or Vu[i] <= 0.0:
                        continue
                    h = q[i] * Vu[i] * (1.0 - c)
                    if got + h < need:
                        got += h
                        q[i] = 0.0
                    else:
                        units = (need - got) / ((1.0 - c) * Vu[i])
                        if lot > 0:
                            units = min(q[i], math.ceil(units / lot) * lot)
                        q[i] = max(0.0, q[i] - units)
                        got += units * (1.0 - c) * Vu[i]
                        break
                cash = pre + got if (lot > 0 or got < need) else target
            elif pre > target + p['band']:
                col = n + u - 1
                units = (pre - target) / ((1.0 + c) * Vu[col])
                if lot > 0:
                    units = math.floor(units / lot) * lot
                    cash = pre - units * (1.0 + c) * Vu[col]
                else:
                    cash = target
                q[col] += units
            else:
                cash = pre
        min_cash = min(min_cash, cash)
        if cash < 0.0:
            neg += 1
    return {'min_cash': min_cash, 'neg_months': neg, 'min_liq': min_liq}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--solve-json', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    d = json.load(open(a.solve_json))
    meta = d['meta']
    p = dict(sbadata.PARAMS, **meta['params'])
    strat = meta['strategy']
    rtol = 1e-6
    raw = sbadata.book(p)
    bk = {key: list(v) for key, v in raw.items()}
    v0 = values0_base(p, bk)
    rows = []
    for rec in d['result']['paths']:
        k, x = rec['k'], rec['x']
        pdata = PathData(p, k, bk)
        at = replay(p, strat, x, pdata, bk, v0)
        below = replay(p, strat, x * (1.0 - rtol), pdata, bk, v0)
        ml = rec.get('x_min_liq')
        rows.append({'k': k, 'b': x, 'at_b': at, 'at_b_minus_tol': below,
                     'feasible_at_b': at['neg_months'] == 0,
                     'infeasible_below': below['neg_months'] > 0,
                     'model_min_liq_at_b': ml,
                     'min_liq_abs_diff': None if ml is None else abs(ml - at['min_liq']),
                     'min_liq_diff_rel_to_b': None if ml is None else abs(ml - at['min_liq']) / x})
        print(k, x, at, below, flush=True)
    out = {'source': a.solve_json, 'strategy': strat, 'rows': rows,
           'all_ok': all(r['feasible_at_b'] and r['infeasible_below'] for r in rows)}
    s = json.dumps(out, indent=1, default=float)
    if a.out:
        open(a.out, 'w').write(s)
    print('all_ok', out['all_ok'])


if __name__ == '__main__':
    main()
