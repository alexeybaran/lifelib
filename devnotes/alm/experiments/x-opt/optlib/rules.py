"""Rule-based decision for the same mandate (what an inner regulatory projection may use: no
free optimisation, fixed priorities, deterministic, cheap).

1. Cash target per currency: the first-year ladder shortfall (with buffer), plus the reporting
   cash floor and the stressed VM estimate allocated to the reporting currency.
2. Sales: if a currency's cash is below target, sell cash instruments of that currency,
   shortest remaining maturity first; issuer excesses are sold first, shortest first.
3. FX: surplus cash converts to currencies short of target (explicit conversion with cost).
4. Key-rate matching per currency, keys from longest to shortest: buy the highest-spread
   eligible bond whose tenor is nearest the key (issuer / rating / sector headroom respected),
   sized to close that key's gap, capped by the remaining budget.  What the budget cannot close
   is overlaid with receiver (or payer) par swaps at the key tenor, within the notional limit.
5. Remaining budget: highest-spread eligible bonds of 3-7 years, spread over issuers.
6. FX exposure beyond the limit is hedged with the 1y FX forward.
"""
import numpy as np

from .tradeplan import TradePlan
from .solve import digest

KEY_MONTHS = np.array([24, 60, 120, 240, 360])


def decide(mandate, state, cands, liab, mkt, *, kr_scale=1e4):
    md = mandate
    fx = np.asarray(mkt.fx, float)
    C = len(fx)
    J = 5
    hev, cev = state.ev, cands.ev
    book = cands.book
    sgn = np.sign(state.q)
    h_inv_u = hev.vcash * fx[state.attrs['ccy']]
    base = float(state.q @ h_inv_u + state.cash @ fx)
    cash = state.cash.astype(float).copy()
    sold = np.zeros(len(state.q))
    buys = {}
    fxconv = []
    cost = np.zeros(C)

    # running aggregates (post-trade)
    kr = state.q @ hev.kr
    lad = np.einsum('n,ncb->cb', state.q, hev.lad)
    inv_issuer = {}
    for k, v in zip(state.attrs['issuer'], state.q * h_inv_u):
        if k >= 0:
            inv_issuer[int(k)] = inv_issuer.get(int(k), 0.0) + v
    lims = {l.name: l for l in md.limits}
    iss_max = lims['issuer'].max_share * base if 'issuer' in lims else np.inf
    iss_exempt = set(lims['issuer'].exempt) if 'issuer' in lims else set()

    # 1. cash targets
    nb1 = min(md.ladder_buckets, liab.lad.shape[1])        # every constrained bucket
    target = np.maximum((1 + md.ladder_buffer) * liab.lad[:, :nb1] - lad[:, :nb1], 0).max(1)
    target *= 1.001
    dP = md.vm_stress_bp * float(np.abs((state.q[:, None] * hev.krd).sum()))
    target[0] += (md.min_cash_share * base + dP) / fx[0]

    # 2. sales: issuer excess first, then liquidity, shortest first, cash instruments only
    cashinst = ~state.attrs['deriv'] & (state.attrs['kind'] == 0) & (state.q > 0)
    last = state.attrs['last']
    for k, v in sorted(inv_issuer.items()):
        if k in iss_exempt or v <= iss_max:
            continue
        idx = np.nonzero(cashinst & (state.attrs['issuer'] == k))[0]
        for i in idx[np.argsort(last[idx], kind='stable')]:
            excess = inv_issuer[k] - iss_max
            if excess <= 0:
                break
            u = min(state.free[i] - sold[i], excess / h_inv_u[i])
            _sell(i, u, state, hev, sold, cash, cost, fx, kr, lad, inv_issuer)
    for c in range(C):
        if cash[c] >= target[c]:
            continue
        idx = np.nonzero(cashinst & (state.attrs['ccy'] == c))[0]
        for i in idx[np.argsort(last[idx], kind='stable')]:
            need = target[c] - cash[c]
            if need <= 0:
                break
            per = hev.vcash[i] * (1 - state.ev.cost[i] / max(h_inv_u[i], 1e-12))
            u = min(state.free[i] - sold[i], need / max(per, 1e-12))
            _sell(i, u, state, hev, sold, cash, cost, fx, kr, lad, inv_issuer)

    # 3. FX: currencies short of target are filled from the others' surplus
    if md.fx_conversion and C > 1:
        for c in range(C):
            short = target[c] - cash[c]
            for o in range(C):
                if short <= 0 or o == c:
                    continue
                surplus = cash[o] - target[o]
                if surplus <= 0:
                    continue
                amt = min(surplus, short * fx[c] / fx[o] / (1 - md.fx_cost))
                _convert(o, c, amt, cash, fx, md, fxconv)
                short = target[c] - cash[c]

    # reserve the stressed VM of a worst-case swap overlay (every key gap closed by swaps)
    if md.allow_derivatives:
        target[0] += md.vm_stress_bp * float(np.abs(liab.kr - kr).sum()) / fx[0]
    # investable budget by currency, then split by liability value share
    budget = np.maximum(cash - target, 0.0)
    if md.fx_conversion and C > 1:
        want = liab.value_ccy / liab.value_ccy.sum() * float(budget @ fx) / fx
        for c in range(C):
            for o in range(C):
                if o == c:
                    continue
                if budget[c] < want[c] and budget[o] > want[o]:
                    amt = min(budget[o] - want[o], (want[c] - budget[c]) * fx[c] / fx[o])
                    _convert(o, c, amt, cash, fx, md, fxconv)
                    budget[o] -= amt
                    budget[c] += amt * fx[o] / fx[c] * (1 - md.fx_cost)

    # 4. key-rate matching, keys longest first
    turnover_left = md.turnover_max * base - float(np.abs(sold * h_inv_u).sum())
    bonds = np.nonzero((book.u_kind == 0) & cev.live)[0]
    b_inv = cev.vcash * fx[book.u_ccy]
    spread = np.where(np.abs(b_inv) > 0, cev.carry / np.maximum(np.abs(cev.v), 1e-12), 0)
    rating_cap = {k: hi * base for (k, lo, hi) in lims['rating'].per_key} if 'rating' in lims else {}
    inv_rating = {}
    for k, v in zip(state.attrs['rating'], state.q * h_inv_u):
        inv_rating[int(k)] = inv_rating.get(int(k), 0.0) + v

    def headroom(i):
        k = int(book.u_issuer[i])
        h = np.inf if k in iss_exempt else iss_max - inv_issuer.get(k, 0.0)
        r = int(book.u_rating[i])
        if r in rating_cap:
            h = min(h, rating_cap[r] - inv_rating.get(r, 0.0))
        return max(h, 0.0)

    def buy(i, u):
        nonlocal turnover_left
        c = int(book.u_ccy[i])
        buys[i] = buys.get(i, 0.0) + u
        cash[c] -= u * (cev.vcash[i] + cev.cost[i] / fx[c])
        cost[c] += u * cev.cost[i] / fx[c]
        kr[:] += u * cev.kr[i]
        lad[:] += u * cev.lad[i]
        k = int(book.u_issuer[i])
        if k >= 0:
            inv_issuer[k] = inv_issuer.get(k, 0.0) + u * b_inv[i]
            r = int(book.u_rating[i])
            inv_rating[r] = inv_rating.get(r, 0.0) + u * b_inv[i]
        turnover_left -= abs(u * b_inv[i])

    for c in range(C):
        cb = bonds[book.u_ccy[bonds] == c]
        for j in range(J - 1, -1, -1):
            col = c * J + j
            gap = (liab.kr[col] - kr[col]) * kr_scale           # < 0: need more asset DV01
            tol = md.kr_tol_rel * abs(liab.kr[col]) * kr_scale
            if gap > -tol:
                continue
            near = cb[np.abs(book.u_tenor[cb] - KEY_MONTHS[j]) <= 12]
            if not len(near):
                continue
            for i in near[np.lexsort((book.u_issuer[near], -spread[near]))]:
                gap = (liab.kr[col] - kr[col]) * kr_scale
                if gap > -tol or cash[c] - target[c] <= 1e-9 or turnover_left <= 0:
                    break
                per = cev.kr[i, col] * kr_scale
                if per >= 0:
                    continue
                u = gap / per
                price = cev.vcash[i] + cev.cost[i] / fx[c]
                u = min(u, (cash[c] - target[c]) / price, headroom(i) / max(b_inv[i], 1e-12),
                        turnover_left / max(b_inv[i], 1e-12))
                if u > 1e-9:
                    buy(i, u)
    # 5. remaining budget: highest-spread 3-7y bonds, spread over issuers
    for c in range(C):
        cb = bonds[(book.u_ccy[bonds] == c) & (book.u_tenor[bonds] >= 36) & (book.u_tenor[bonds] <= 84)]
        for i in cb[np.lexsort((book.u_issuer[cb], -spread[cb]))]:
            room = cash[c] - target[c]
            if room <= 1e-6 or turnover_left <= 0:
                break
            price = cev.vcash[i] + cev.cost[i] / fx[c]
            u = min(room / price, headroom(i) / max(b_inv[i], 1e-12),
                    turnover_left / max(b_inv[i], 1e-12))
            if u > 1e-9:
                buy(i, u)

    # 6. FX hedge (before the swap overlay: the forward carries rate risk)
    if C > 1:
        fwd = np.nonzero((book.u_kind == 3) & cev.live)[0]
        e = (state.q - sgn * sold) @ hev.vccy[:, 1] + cash[1] * fx[1] - liab.value_ccy[1]
        e += sum(u * cev.vccy[i, 1] for i, u in buys.items())
        lim = md.fx_exposure_max * base
        if abs(e) > lim and len(fwd):
            i = int(fwd[0] if e < 0 else fwd[1])
            per = abs(cev.vccy[i, 1])
            u = (abs(e) - 0.5 * lim) / max(per, 1e-12)
            # a forward that delivers EUR may not break the EUR ladder
            nb = min(md.ladder_buckets, liab.lad.shape[1])
            room = np.min(cash[1] + lad[1, :nb] - (1 + md.ladder_buffer) * liab.lad[1, :nb])
            out = -cev.lad[i, 1, nb - 1]
            if out > 0:
                u = min(u, max(room, 0.0) / out)
            if u > 1e-9:
                buy(i, u)

    # 7. swap overlay for the key-rate gaps the budget could not close, within the notional limit
    notional_left = md.deriv_notional_max * base - float(np.abs(state.q) @ hev.notional) \
        - sum(abs(u) * cev.notional[i] for i, u in buys.items())
    for c in range(C):
        if md.allow_derivatives:
            sw = np.nonzero((book.u_kind == 1) & (book.u_ccy == c) & cev.live)[0]
            for j in range(J - 1, -1, -1):
                col = c * J + j
                gap = (liab.kr[col] - kr[col]) * kr_scale
                tol = md.kr_tol_rel * abs(liab.kr[col]) * kr_scale
                if abs(gap) <= tol:
                    continue
                cand = sw[book.u_tenor[sw] == KEY_MONTHS[j]]
                cand = cand[np.sign(cev.kr[cand, col]) == np.sign(gap)]
                if not len(cand):
                    continue
                i = int(cand[np.argmin(book.u_netting[cand])])
                u = min(gap / (cev.kr[i, col] * kr_scale), notional_left / max(cev.notional[i], 1e-12))
                if u > 1e-9:
                    buy(i, u)
                    notional_left -= u * cev.notional[i]


    rows = np.array(sorted(buys), np.int64)
    bu = np.array([buys[i] for i in rows])
    hs = np.nonzero(sold > 1e-12)[0]
    ff = np.array([f[0] for f in fxconv], np.int64)
    ft = np.array([f[1] for f in fxconv], np.int64)
    fa = np.array([f[2] for f in fxconv])
    fr = fx[ff] / fx[ft] if len(fxconv) else np.zeros(0)
    delta = cash - state.cash
    return TradePlan(as_of=int(mkt.as_of), status='rule', method='rule', ncur=C,
                     buy_rows=rows, buy_units=bu, buy_price=cev.v[rows], buy_cash=cev.vcash[rows],
                     buy_ccy=book.u_ccy[rows], sell_cohort=state.cohort[hs], sell_row=state.row[hs],
                     sell_units=sold[hs], sell_dq=-sgn[hs] * sold[hs], sell_price=hev.v[hs],
                     sell_cash=hev.vcash[hs], sell_ccy=state.attrs['ccy'][hs], fx_from=ff, fx_to=ft,
                     fx_amount=fa, fx_rate=fr, fx_cost_rate=md.fx_cost, cost=cost,
                     cash_delta=delta, diagnostics=dict(n_buy=len(rows), n_sell=len(hs)),
                     inputs_digest=digest(state.q, state.cash, cands.ev.v, cands.ev.kr,
                                          np.asarray(mkt.fx)))


def _sell(i, u, state, hev, sold, cash, cost, fx, kr, lad, inv_issuer):
    if u <= 0:
        return
    c = int(state.attrs['ccy'][i])
    sold[i] += u
    cash[c] += u * hev.vcash[i] - u * hev.cost[i] / fx[c]
    cost[c] += u * hev.cost[i] / fx[c]
    kr -= u * hev.kr[i]
    lad -= u * hev.lad[i]
    k = int(state.attrs['issuer'][i])
    if k >= 0:
        inv_issuer[k] -= u * hev.vcash[i] * fx[c]


def _convert(o, c, amt, cash, fx, md, fxconv):
    if amt <= 0:
        return
    cash[o] -= amt
    cash[c] += amt * fx[o] / fx[c] * (1 - md.fx_cost)
    fxconv.append((o, c, amt))


def plan_to_x(plan, lp, lay, state):
    """Column vector of a plan in the LP's variables (to evaluate any plan against the named
    rows and the objective).  KR deviations are set to the residual gap, so a violated band
    shows as a column-bound violation of devp/devn."""
    g = lay['groups']
    x = np.zeros(lp.ncol)
    pos = {int(j): k for k, j in enumerate(lay['buy_idx'])}
    for r, u in zip(plan.buy_rows, plan.buy_units):
        if int(r) in pos:
            x[g['buy'].start + pos[int(r)]] = u
        else:
            raise ValueError(f'candidate {r} not offered in the LP')
    hpos = {(int(c), int(r)): k for k, (c, r) in
            enumerate(zip(state.cohort[lay['sellable']], state.row[lay['sellable']]))}
    for c, r, u in zip(plan.sell_cohort, plan.sell_row, plan.sell_units):
        k = hpos[(int(c), int(r))]
        x[g['sell'].start + lay['sc'][k]] = u / lay['sw'][k]     # exact for unit columns
    x[g['cash'].start:g['cash'].stop] = state.cash + plan.cash_delta
    for f, t, a in zip(plan.fx_from, plan.fx_to, plan.fx_amount):
        k = lay['pairs'].index((int(f), int(t)))
        x[g['fx'].start + k] = a
    if 'devp' in g:
        A = lp.matrix()
        arr = lp.arrays()
        kr = lp.row_group['kr']
        act = (A[kr.start:kr.stop] @ x)
        resid = act - arr['row_lo'][kr.start:kr.stop]          # = devp - devn needed
        x[g['devp'].start:g['devp'].stop] = np.maximum(resid, 0)
        x[g['devn'].start:g['devn'].stop] = np.maximum(-resid, 0)
    # VM buffer at its least feasible value
    gb = g['buf']
    if gb.n == 1:
        A = lp.matrix(); arr = lp.arrays()
        vm = lp.row_group['vm']
        act = A[vm.start:vm.stop] @ x
        x[gb.start] = max(0.0, float(np.max(arr['row_lo'][vm.start:vm.stop] - act)))
    return x


def fund_sales(q, books, valuef, cash_pre, fx, fx_cost, as_of, cost_scale=1.0):
    """Funding rule between decisions (a predefined rule, never an optimisation): for each
    currency short of cash, first convert other currencies' surplus, then sell long bond
    holdings (kind 0) of that currency, shortest remaining maturity first, at value as of
    ``as_of`` with the unit's proportional cost.  Returns a TradePlan (method 'fund')."""
    C = len(cash_pre)
    cash = np.asarray(cash_pre, float).copy()
    conv = []
    for c in range(C):
        for o in range(C):
            if cash[c] >= 0 or o == c or cash[o] <= 0:
                continue
            amt = min(cash[o], -cash[c] * fx[c] / fx[o] / (1 - fx_cost))
            _convert(o, c, amt, cash, fx, type('M', (), {'fx_cost': fx_cost}), conv)
    lines = []
    cost = np.zeros(C)
    for c in range(C):
        if cash[c] >= 0:
            continue
        cand = []
        for d in sorted(q):
            b = books[d]
            v, vc, vd = valuef(d)
            ok = (b.u_kind == 0) & (b.u_ccy == c) & (q[d] > 0) & (b.u_last >= as_of)
            for i in np.nonzero(ok)[0]:
                cand.append((int(b.u_last[i]), d, int(i), float(vc[i]), float(v[i]),
                             float(b.u_cost_v[i])))
        cand.sort()
        for last, d, i, vc, v, cv in cand:
            if cash[c] >= 0:
                break
            per = vc * (1 - cv)
            u = min(q[d][i], -cash[c] / max(per, 1e-12))
            cash[c] += u * per
            cost[c] += u * vc * cv
            lines.append((d, i, u, v, vc, c))
    ff = np.array([x[0] for x in conv], np.int64)
    ft = np.array([x[1] for x in conv], np.int64)
    fa = np.array([x[2] for x in conv])
    z = np.zeros(0); zi = np.zeros(0, np.int64)
    L = np.array(lines, dtype=float).reshape(-1, 6)
    return TradePlan(as_of=int(as_of), status='fund', method='fund', ncur=C,
                     buy_rows=zi, buy_units=z, buy_price=z, buy_cash=z, buy_ccy=zi,
                     sell_cohort=L[:, 0].astype(np.int64), sell_row=L[:, 1].astype(np.int64),
                     sell_units=L[:, 2], sell_dq=-L[:, 2], sell_price=L[:, 3], sell_cash=L[:, 4],
                     sell_ccy=L[:, 5].astype(np.int64), fx_from=ff, fx_to=ft, fx_amount=fa,
                     fx_rate=(fx[ff] / fx[ft]) if len(conv) else z, fx_cost_rate=fx_cost,
                     cost=cost, cash_delta=cash - np.asarray(cash_pre, float))
