"""The inner (rule-based) strategy: predetermined, deterministic, and it sells.

What an inner regulatory projection may use: no optimisation, fixed priorities, the same named
rows as the outer LP to check against.  In this order (all amounts from the decision data of
the mandate, ``xmandate.decision_data``, per held unit):

1. **Cash targets** per currency: the constrained ladder buckets' shortfall with the buffer;
   the reporting cash floor and a stressed variation-margin reserve in the reporting currency.
2. **Rebalancing sales** (R1 ¶28(34)(b): sell where required to keep the allocation within its
   limits): group limits (issuer, rating, sector, currency upper limits) -- the excess of each
   group is sold pro rata across its sellable positions; key-rate bands -- where the assets'
   key-rate risk at (currency, key) exceeds the liabilities' by more than the band, the
   holdings whose remaining maturity is nearest that key are sold pro rata until the gap is
   back at half the band (keys from the longest).
3. **Shortfall sales** (¶28(34)(a)): a currency below its cash target after FX from other
   currencies' surplus sells cash instruments of that currency, either by a **fixed priority**
   (``sale_mode='priority'``: government first, then by rating, then shortest remaining
   maturity; LLSBA code "1") or **pro rata** (``'pro_rata'``: every sellable position in
   proportion; code "P").  Unsellable holdings (``held['sellable']`` False) are never sold.
4. **Purchases by ladder**: the budget per currency (cash above target, split by liability
   currency shares with explicit FX) buys, for each key from the longest whose asset risk falls
   short of the liabilities' by more than the band, the eligible bond nearest the key tenor by
   a fixed preference (highest spread, then issuer, then terms hash), sized to close the gap
   within issuer/rating headroom, budget and turnover; any remainder buys 3-7y bonds by the
   same preference.
5. **FX hedge** with the 1y forward when the FX exposure exceeds its limit; **swap overlay**
   (par swaps at the key tenors) for key-rate gaps the budget could not close, within the
   notional limit.

Every step is a closed-form sizing; ordering ties are broken by the terms hash, so the plan
does not depend on the order of the pool or the book.
"""
from dataclasses import replace

import numpy as np

from .state import KR_SCALE
from ..portfoliolib.tradeplan import TradePlan
from .xmandate import decision_data, digest

KEY_MONTHS = np.array([24, 60, 120, 240, 360])


class _Book:
    """Running post-trade aggregates of one rule decision."""

    def __init__(self, D, p):
        h, c = D.held, D.cand
        self.D, self.p = D, p
        self.fx = D.fx
        q = h['q']
        self.kr = q @ h['kr']                                   # [CJ], scaled
        self.lad = q @ h['lad']                                  # [C nb], local
        self.vccy = q @ h['vccy']
        self.cash = D.ccys['cash0'].astype(float).copy()
        self.sold = np.zeros(h.n)                                # units sold per held unit
        self.buys = {}
        self.fxconv = []
        self.cost = np.zeros(D.C)
        self.turnover_left = p.turnover_max * D.base
        self.inv = {lim.attr: {} for lim in p.limits}
        hinv = q * h['inv']
        for lim in p.limits:
            k = h[lim.attr]
            ok = k >= 0
            s = np.bincount(k[ok], hinv[ok])
            self.inv[lim.attr] = {int(i): float(s[i]) for i in np.nonzero(s)[0]}

    # ------------------------------------------------------------------ trades
    def sell(self, idx, units):
        """Sell ``units`` (>= 0, reduce |q|) of held units ``idx`` (vectorised)."""
        D, h = self.D, self.D.held
        units = np.minimum(units, h['free'][idx] - self.sold[idx])
        ok = units > 1e-12
        idx, units = idx[ok], units[ok]
        if not len(idx):
            return 0.0
        sg = h['sgn'][idx]
        self.sold[idx] += units
        dq = -sg * units
        self.kr += dq @ h['kr'][idx]
        self.lad += dq @ h['lad'][idx]
        self.vccy += dq @ h['vccy'][idx]
        c = h['ccy'][idx]
        self.cash += np.bincount(c, units * h['proceeds'][idx], minlength=D.C)
        self.cost += np.bincount(c, units * h['cost'][idx] / self.fx[c], minlength=D.C)
        self.turnover_left -= float(units @ h['absinv'][idx])
        for lim in self.p.limits:
            k = h[lim.attr][idx]
            m = k >= 0
            if m.any():
                s = np.bincount(k[m], dq[m] * h['inv'][idx][m])
                for i in np.nonzero(s)[0]:
                    self.inv[lim.attr][int(i)] = self.inv[lim.attr].get(int(i), 0.0) + s[i]
        return float(units @ h['proceeds'][idx])

    def buy(self, i, u):
        D, c_ = self.D, self.D.cand
        c = int(c_['ccy'][i])
        self.buys[i] = self.buys.get(i, 0.0) + u
        self.cash[c] -= u * c_['price'][i]
        self.cost[c] += u * c_['cost'][i] / self.fx[c]
        self.kr += u * c_['kr'][i]
        self.lad += u * c_['lad'][i]
        self.vccy += u * c_['vccy'][i]
        self.turnover_left -= abs(u * c_['inv'][i])
        for lim in self.p.limits:
            k = int(c_[lim.attr][i])
            if k >= 0:
                self.inv[lim.attr][k] = self.inv[lim.attr].get(k, 0.0) + u * c_['inv'][i]

    def convert(self, o, c, amt):
        if amt <= 0:
            return
        self.cash[o] -= amt
        self.cash[c] += amt * self.fx[o] / self.fx[c] * (1 - self.p.fx_cost)
        self.fxconv.append((o, c, amt))


def _limits(p):
    """{attr: (default max share, {key: (lo, hi)}, exempt)}."""
    out = {}
    for lim in p.limits:
        out[lim.attr] = (lim.max_share, {k: (lo, hi) for k, lo, hi in lim.per_key},
                         set(lim.exempt))
    return out


def _cap(limits, attr, key, base):
    mx, per, ex = limits[attr]
    if key in ex or key < 0:
        return np.inf
    return per.get(key, (0.0, mx))[1] * base


def decide(mandate, state, cands, liab, mkt, *, sale_mode='priority', rebalance=True, D=None):
    """The rule decision -> TradePlan (method 'rule').  ``D`` may be passed (decision data of a
    per-unit mandate) to share it with a checker."""
    p = mandate.params
    if D is None:
        D = decision_data(replace(p, sell_granularity='unit'), state, cands, liab, mkt)
    h, c = D.held, D.cand
    B = _Book(D, p)
    C, J, nb, fx, base = D.C, D.J, D.nb, D.fx, D.base
    lims = _limits(p)
    band = p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs
    cashinst = ~h['deriv'] & (h['kind'] == 0) & (h['q'] > 0) & h['sellable']
    hash_h = _held_hash(h)
    # ------------------------------------------------------------------ 1. cash targets
    need = D.liab_lad.reshape(C, nb)

    S_n = D.S
    dcols = [f'dvd{k}' for k in range(S_n)] if S_n else ['dvd']

    def stressed_vm():                     # signed, net across netting sets, per stress
        post = h['q'] - h['sgn'] * B.sold
        return np.array([float(post @ h[k]) + sum(u * c[k][i] for i, u in B.buys.items())
                         for k in dcols])

    def vm_need():
        s_ = stressed_vm()
        need_ = float(np.maximum(0.0, -s_).max()) if S_n else float(np.abs(s_).max())
        return max(need_, D.policy_buffer)

    def targets(vm=True):
        t = np.maximum(need - B.lad.reshape(C, nb), 0.0).max(1) * 1.001
        t[0] += (p.min_cash_share * base + (vm_need() if vm else 0.0)) / fx[0]
        return t
    # ------------------------------------------------------------------ 2. rebalancing sales
    if rebalance:
        for attr in lims:
            k_all = h[attr]
            for key, v in sorted(B.inv[attr].items()):
                excess = v - _cap(lims, attr, key, base)
                if excess <= 1e-9:
                    continue
                idx = np.nonzero(cashinst & (k_all == key))[0]
                val = (h['free'][idx] - B.sold[idx]) * h['inv'][idx]
                tot = val.sum()
                if tot > 0:
                    f = min(1.0, excess * 1.0001 / tot)
                    B.sell(idx, f * (h['free'][idx] - B.sold[idx]))
        rem = np.maximum(h['last'] - D.as_of, 0)
        nearest = np.argmin(np.abs(rem[:, None] - KEY_MONTHS[None, :]), axis=1)
        for cc in range(C):
            for j in range(J - 1, -1, -1):
                col = cc * J + j
                over = (D.L_kr[col] - B.kr[col]) - band[col]      # > 0: assets too sensitive
                if over <= 0:
                    continue
                idx = np.nonzero(cashinst & (h['ccy'] == cc) & (nearest == j))[0]
                left = h['free'][idx] - B.sold[idx]
                per = -(left * h['kr'][idx, col]).sum()            # risk removed by selling all
                if per > 0:
                    f = min(1.0, (over + 0.5 * band[col]) / per)
                    B.sell(idx, f * left)
    # ------------------------------------------------------------------ 3. shortfall sales
    target = targets()                     # after rebalancing (sales change the ladder)
    trace = [('after rebalancing', B.cash.copy(), target.copy())]
    if p.fx_conversion and C > 1:
        _fx_fill(B, target, C)
    for cc in range(C):
        short = target[cc] - B.cash[cc]
        if short <= 0:
            continue
        idx = np.nonzero(cashinst & (h['ccy'] == cc))[0]
        left = h['free'][idx] - B.sold[idx]
        pr = h['proceeds'][idx]
        if sale_mode == 'pro_rata':
            tot = float(left @ pr)
            if tot > 0:
                B.sell(idx, min(1.0, short * 1.0001 / tot) * left)
        else:
            gov = (h['sector'][idx] != 0).astype(int)
            order = np.lexsort((hash_h[idx], h['last'][idx], h['rating'][idx], gov))
            idx, left, pr = idx[order], left[order], pr[order]
            cum = np.cumsum(left * pr)
            kcut = int(np.searchsorted(cum, short * 1.0001))
            units = left.copy()
            units[kcut + 1:] = 0.0
            if kcut < len(idx):
                prev = cum[kcut - 1] if kcut > 0 else 0.0
                units[kcut] = max(short * 1.0001 - prev, 0.0) / max(pr[kcut], 1e-12)
            B.sell(idx, units)
    # ------------------------------------------------------------------ 4. purchases by ladder
    trace.append(('after shortfall sales', B.cash.copy(), target.copy()))
    target = targets()
    if p.allow_derivatives:                      # reserve the stressed VM of a swap overlay
        target[0] += p.vm_stress_bp * float(np.abs(D.L_kr - B.kr).sum()) / KR_SCALE / fx[0]
    budget = np.maximum(B.cash - target, 0.0)
    if p.fx_conversion and C > 1:
        lv = D.ccys['liab_v']
        want = (lv / lv.sum() * float(budget @ fx) / fx) if lv.sum() > 0 else budget.copy()
        for a_ in range(C):
            for o in range(C):
                if o != a_ and budget[a_] < want[a_] and budget[o] > want[o]:
                    amt = min(budget[o] - want[o], (want[a_] - budget[a_]) * fx[a_] / fx[o])
                    B.convert(o, a_, amt)
                    budget[o] -= amt
                    budget[a_] += amt * fx[o] / fx[a_] * (1 - p.fx_cost)
    bonds = np.nonzero((c['kind'] == 0) & np.asarray(cands.ev.live, bool)[c['row']])[0]
    spread = np.where(np.abs(c['v']) > 0, c['carry'] / np.maximum(np.abs(c['v']), 1e-12), 0.0)
    tenor = D.cands.book.u_tenor[c['row']]
    pref = lambda ix: ix[np.lexsort((c['hash'][ix], c['issuer'][ix], -spread[ix]))]

    def headroom(i):
        out = np.inf
        for attr in lims:
            k = int(c[attr][i])
            out = min(out, _cap(lims, attr, k, base) - B.inv[attr].get(k, 0.0))
        return max(out, 0.0)

    def ladder_cap(i):
        """Most units of i that keep cash + receipts >= the ladder need in every bucket."""
        room = (np.repeat(B.cash, nb) + B.lad - need.ravel())
        li = c['lad'][i]
        neg = li < -1e-15
        return float(np.min(np.maximum(room[neg], 0.0) / -li[neg])) if neg.any() else np.inf

    def size(i, u):
        price = c['price'][i]
        cc = int(c['ccy'][i])
        inv = max(c['inv'][i], 1e-12)
        return min(u, (B.cash[cc] - target[cc]) / price, headroom(i) / inv, B.turnover_left / inv)

    k_names = max(1, int(getattr(p, 'buy_names', 1)))
    for cc in range(C):
        cb = bonds[c['ccy'][bonds] == cc]
        for j in range(J - 1, -1, -1):
            col = cc * J + j
            near = pref(cb[np.abs(tenor[cb] - KEY_MONTHS[j]) <= 12])
            near = near[c['kr'][near, col] < 0]
            n_left = min(k_names, len(near))
            for i in near:
                gap = D.L_kr[col] - B.kr[col]                   # < 0: need more asset risk
                if gap > -band[col] or B.cash[cc] - target[cc] <= 1e-9 or B.turnover_left <= 0:
                    break
                per = c['kr'][i, col]
                # spread the purchase over ``buy_names`` names (diversification setting)
                u = size(i, gap / per / max(n_left, 1))
                if u > 1e-9:
                    B.buy(i, u)
                    n_left = max(n_left - 1, 1)
        lo_t, hi_t = getattr(p, 'rest_tenor', (36, 84))
        rest = pref(cb[(tenor[cb] >= lo_t) & (tenor[cb] <= hi_t)])
        n_left = min(k_names, len(rest))
        for i in rest:
            if B.cash[cc] - target[cc] <= 1e-6 or B.turnover_left <= 0:
                break
            u = size(i, (B.cash[cc] - target[cc]) / c['price'][i] / max(n_left, 1)
                     if k_names > 1 else np.inf)
            if u > 1e-9:
                B.buy(i, u)
                n_left = max(n_left - 1, 1)
    trace.append(('after purchases', B.cash.copy(), target.copy()))
    # ------------------------------------------------------------------ 5. FX hedge, swaps
    if C > 1:
        fwd = np.nonzero((c['kind'] == 3) & np.asarray(cands.ev.live, bool)[c['row']])[0]
        e = B.vccy[1] + B.cash[1] * fx[1] - D.ccys['liab_v'][1]
        lim = p.fx_exposure_max * base
        if abs(e) > lim and len(fwd):
            i = int(fwd[0] if e < 0 else fwd[1])
            u = min((abs(e) - 0.5 * lim) / max(abs(c['vccy'][i, 1]), 1e-12), ladder_cap(i))
            if u > 1e-9:
                B.buy(i, u)
    if p.allow_derivatives:
        notional_left = p.deriv_notional_max * base - float(h['absq'] @ h['notional']) \
            - sum(abs(u) * c['notional'][i] for i, u in B.buys.items()) \
            + float(B.sold @ h['notional'])
        room = max(B.cash[0] - targets(vm=False)[0], 0.0) * fx[0]  # cash for the margin buffer
        S = stressed_vm()
        sw = np.nonzero((c['kind'] == 1) & np.asarray(cands.ev.live, bool)[c['row']])[0]
        for cc in range(C):
            for j in range(J - 1, -1, -1):
                col = cc * J + j
                gap = D.L_kr[col] - B.kr[col]
                if abs(gap) <= band[col] or notional_left <= 0:
                    continue
                cand = sw[(c['ccy'][sw] == cc) & (tenor[sw] == KEY_MONTHS[j])]
                cand = cand[np.sign(c['kr'][cand, col]) == np.sign(gap)]
                if not len(cand):
                    continue
                i = int(cand[np.lexsort((c['hash'][cand], c['netting'][cand]))[0]])
                dv = np.array([c[k][i] for k in dcols])             # keep the call <= room
                if S_n:
                    neg = dv < 0
                    vm_cap = float(np.min((room + S[neg]) / -dv[neg])) if neg.any() else np.inf
                else:
                    d0, s0 = dv[0], S[0]
                    vm_cap = ((room - s0) / d0 if d0 > 0 else (-room - s0) / d0) if d0 != 0 else np.inf
                u = min(gap / c['kr'][i, col], notional_left / max(c['notional'][i], 1e-12),
                        max(vm_cap, 0.0), ladder_cap(i))
                if u > 1e-9:
                    fee = u * c['cost'][i] / fx[cc]
                    if B.cash[cc] < fee and cc != 0:                # pay the fee in its currency
                        B.convert(0, cc, (fee - B.cash[cc]) * fx[cc] / fx[0] / (1 - p.fx_cost))
                    B.buy(i, u)
                    notional_left -= u * c['notional'][i]
                    S = S + u * dv
    trace.append(('after overlay', B.cash.copy(), target.copy()))
    B.trace = trace
    return _plan(B, D, p, state, mkt, sale_mode)


def _fx_fill(B, target, C):
    for cc in range(C):
        short = target[cc] - B.cash[cc]
        for o in range(C):
            if short <= 0 or o == cc:
                continue
            surplus = B.cash[o] - target[o]
            if surplus > 0:
                B.convert(o, cc, min(surplus, short * B.fx[cc] / B.fx[o] / (1 - B.p.fx_cost)))
                short = target[cc] - B.cash[cc]


def _held_hash(h):
    """Tie-break of held units by their stable origin id (cohort and row where created), so
    that merging cohorts does not change the plan."""
    oc = h['origin_cohort'] if 'origin_cohort' in h.attrs else h['cohort']
    orow = h['origin_row'] if 'origin_row' in h.attrs else h['row']
    hv = (oc.astype(np.uint64) * np.uint64(1000003)) ^ orow.astype(np.uint64)
    hv = (hv * np.uint64(1099511628211)) ^ (hv >> np.uint64(17))
    return hv


def _plan(B, D, p, state, mkt, sale_mode):
    h, c = D.held, D.cand
    keys = np.array(sorted(B.buys), np.int64)
    rows = c['row'][keys] if len(keys) else np.zeros(0, np.int64)
    o = np.argsort(rows, kind='stable')
    keys, rows = keys[o], rows[o]
    bu = np.array([B.buys[i] for i in keys])
    hs = np.nonzero(B.sold > 1e-12)[0]
    ff = np.array([f[0] for f in B.fxconv], np.int64)
    ft = np.array([f[1] for f in B.fxconv], np.int64)
    fa = np.array([f[2] for f in B.fxconv])
    fr = D.fx[ff] / D.fx[ft] if len(ff) else np.zeros(0)
    plan = TradePlan(as_of=D.as_of, status='rule', method='rule', ncur=D.C, buy_rows=rows,
                     buy_units=bu, buy_price=c['v'][keys], buy_cash=c['vcash'][keys],
                     buy_ccy=c['ccy'][keys], sell_cohort=h['cohort'][hs], sell_row=h['row'][hs],
                     sell_units=B.sold[hs], sell_dq=-h['sgn'][hs] * B.sold[hs],
                     sell_price=h['v'][hs], sell_cash=h['vcash'][hs], sell_ccy=h['ccy'][hs],
                     fx_from=ff, fx_to=ft, fx_amount=fa, fx_rate=fr, fx_cost_rate=p.fx_cost,
                     cost=B.cost, cash_delta=B.cash - D.ccys['cash0'],
                     diagnostics=dict(n_buy=len(rows), n_sell=len(hs), sale_mode=sale_mode,
                                      buy_keys=keys, sold=B.sold, trace=B.trace),
                     inputs_digest=digest(state.q, state.cash, D.cands.ev.v, np.asarray(mkt.fx)))
    return plan


def plan_values(plan, D):
    """Any TradePlan as values of the per-unit mandate's blocks (buy over candidates, sell over
    sellable held units, fx over pairs) and units sold per held unit."""
    pos = np.searchsorted(D.cand['row'], plan.buy_rows)
    if len(pos) and not np.array_equal(D.cand['row'][np.minimum(pos, D.cand.n - 1)], plan.buy_rows):
        raise ValueError('plan buys a candidate that is not offered')
    xb = np.zeros(D.cand.n)
    np.add.at(xb, pos, plan.buy_units)
    h = D.held
    key = {(int(c), int(r)): i for i, (c, r) in enumerate(zip(h['cohort'], h['row']))}
    sold = np.zeros(h.n)
    for c, r, u in zip(plan.sell_cohort, plan.sell_row, plan.sell_units):
        sold[key[(int(c), int(r))]] += u
    sidx = h['sidx']
    ok = sidx >= 0
    if np.any(sold[~ok] > 1e-12):
        raise ValueError('the plan sells an unsellable unit')
    xs = np.zeros(D.sells.n)
    xs[sidx[ok]] = sold[ok]
    fxv = np.zeros(D.fxp.n)
    for f, t, a in zip(plan.fx_from, plan.fx_to, plan.fx_amount):
        k = int(np.nonzero((D.fxp['from'] == f) & (D.fxp['to'] == t))[0][0])
        fxv[k] += a
    return dict(buy=xb, sell=xs, fx=fxv), sold


def check(mandate, plan, D):
    """A plan against the mandate's named rows (per-unit sells; ``D`` = decision data of the
    per-unit mandate): Check object plus the key-rate gap left (sum over keys of |assets -
    liabilities|, scaled units) and the traded value."""
    md = mandate.with_params(sell_granularity='unit')
    m, V = md.build(D)
    vals, sold = plan_values(plan, D)
    chk = m.check(vals)
    h = D.held
    kr = h['q'] @ h['kr'] - (h['sgn'] * sold) @ h['kr'] + vals['buy'] @ D.cand['kr']
    chk.kr_gap = float(np.abs(D.L_kr - kr).sum())
    chk.traded = float(vals['buy'] @ D.cand['absinv'] + sold @ h['absinv'])
    return chk
