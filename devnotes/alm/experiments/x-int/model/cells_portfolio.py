"""Cells of ``Portfolio[scen_id]``: the run (ARCHITECTURE 4.5, 4.6).  Generic core.

References (from the Space formula and the builder): ``ue`` = Assets[scen_id], ``liab`` =
Liabilities[scen_id], ``Market``, ``Scenarios``, ``Strategy`` (parameters), ``assetlib``,
``pf`` (portfoliolib), ``np``, ``horizon`` (months), ``C`` (currencies), ``REP``, ``NS``
(netting sets), ``CSAS`` (CSA table), ``COL`` (risk-column map).

Month t, in this order (fixed and visible):
  1. cash accrues at each currency's cash rate observed at node t; collateral at its CSA rate;
  2. leg receipts arrive in their currencies; 3. the liability payment is made (USD);
  4. trades at values as of the close (node t + 1): decision months run ``rebalance``
     (strategy rules, below), other months ``fund`` (sales only if liquidity after the margin
     call is short); foreign cash is swept to USD (policy);
  5. variation margin resets each netting set's collateral to its post-trade derivative MTM.
State: ``qty(t)`` cohort -> package units; ``enc(t)`` encumbered units (v1: none posted);
``cash(t)`` [C]; ``coll(t)`` [NS] collateral held (CSA currency; v1 all USD).

The Cells under "Strategy rules" are policy: a user replaces them (or their parameters in
``Strategy``) without touching the accounting above.
"""


def is_decision(t):
    return 0 <= t < horizon - 1 and (t + 1) % 12 == 0


def ctx(t):
    """Base market at the close of month t (node t + 1)."""
    return Market[t + 1, scen_id, -1].context()


def acc(t):
    """Cash accumulation over month t per currency (cash rate observed at node t)."""
    return np.exp(np.asarray(Market[t, scen_id, -1].context().cash) / 12.0)


def fxv(t):
    """Value today, in USD, of one unit of each currency at the close of month t."""
    c = ctx(t)
    return np.array([c.fx_today(k) for k in range(C)])


# ------------------------------------------------------------------------------ cohorts

def cohort(d):
    """Instruments created at decision d (d = 0: the opening book); an immutable LegBook."""
    if d == 0:
        return ue.opening()
    return rebalance(12 * d - 1)['book']


def cohort_R(d):
    if d == 0:
        return ue.opening_R()
    return assetlib.receipts(cohort(d), Scenarios.fixings(scen_id), 0, horizon)


def books(t):
    """Cohorts that exist after month t."""
    out = {0: cohort(0)}
    for d in range(1, (t + 1) // 12 + 1):
        if 12 * d - 1 < horizon - 1 and rebalance(12 * d - 1)['book'] is not None:
            out[d] = cohort(d)
    return out


def val(d, t):
    """Unit values of cohort d at the close of month t (any month)."""
    if d == 0:
        return ue.opening_val(t)
    return assetlib.values(cohort(d), ctx(t))


def rval(d, t):
    """Unit values and risk of cohort d at the close of month t (decision months)."""
    if d == 0:
        return ue.opening_risk(t)
    return assetlib.value_risk(cohort(d), ctx(t), ue.plan(),
                               shocked=lambda j: Market[t + 1, scen_id, j].context())


def vals(t):
    return {d: val(d, t) for d in qty(t - 1)}


# ------------------------------------------------------------------------------ state

def opening_qty():
    w = ue.opening_weights
    v = val(0, -1).pv
    return {0: w * (Strategy.opening_ratio * liab.value(-1, -1) / float(w @ v))}


def qty(t):
    if t < 0:
        return opening_qty()
    return pf.apply(qty(t - 1), trades(t)['dq'], books(t), ctx(t).date)


def enc(t):
    """Encumbered units per cohort (posted or pledged; not sellable).  v1: none."""
    return {d: np.zeros(len(u)) for d, u in qty(t).items()}


def receipts(t):
    q = qty(t - 1)
    tot = np.zeros(C)
    for d in q:
        tot = tot + pf.receipts_ccy(cohort(d), cohort_R(d), q[d], t, C)
    return tot


def liab_payment(t):
    out = np.zeros(C)
    out[REP] = liab.payment(t)
    return out


def cash_pre(t):
    return cash(t - 1) * acc(t) + receipts(t) - liab_payment(t)


def coll_acc(t):
    return acc(t)[CSAS.rate_ccy()]


def coll_pre(t):
    return coll(t - 1) * coll_acc(t)


def mtm_pre(t):
    q = qty(t - 1)
    out = np.zeros(NS)
    for d in q:
        out = out + pf.mtm_by_netting(cohort(d), q[d], val(d, t), NS)
    return out


def mtm_post(t):
    q = qty(t)
    out = np.zeros(NS)
    for d in q:
        out = out + pf.mtm_by_netting(cohort(d), q[d], val(d, t), NS)
    return out


def coll(t):
    """Collateral held per netting set (> 0: held from the counterparty) = derivative MTM:
    cash variation margin at the model step, fully collateralised."""
    if t < 0:
        return mtm_post(-1)
    return mtm_post(t)


def vm(t):
    """Variation margin received in month t per netting set (< 0: paid)."""
    return coll(t) - coll_pre(t)


def vm_ccy(t):
    return pf.coll_matrix(vm(t), CSAS, C).sum(axis=0)


def call_pre(t):
    """Margin call on unchanged positions (received > 0), per netting set."""
    return mtm_pre(t) - coll_pre(t)


def liquidity_pre(t):
    """USD available before trades: USD cash, foreign cash at the sweep rate, net margin."""
    c = cash_pre(t)
    f = fxv(t)
    tot = c[REP]
    for k in range(C):
        if k != REP:
            x = c[k] * f[k]
            tot += x * (1.0 - Strategy.fx_cost) if x > 0 else x * (1.0 + Strategy.fx_cost)
    return float(tot + call_pre(t).sum())


def fund(t, floor):
    """Fixed-priority sales of free units so that liquidity reaches ``floor``."""
    need = floor - liquidity_pre(t)
    if need <= 0:
        return {'dq': {}, 'raised': 0.0, 'cost': 0.0, 'need': need}
    dq, raised, cost = pf.priority_sale(qty(t - 1), enc(t - 1), books(t - 1), vals(t), need,
                                        Strategy.bond_cost)
    return {'dq': dq, 'raised': raised, 'cost': cost, 'need': need}


def trades(t):
    """TradePlan of month t: dq by cohort, trade cash by currency (legs at value), FX
    conversion, cost (reporting currency)."""
    if is_decision(t):
        r = rebalance(t)
        dq = dict(r['sale']['dq'])
        if r['book'] is not None:
            dq[(t + 1) // 12] = r['units']
        cost = r['cost']
    else:
        f = fund(t, Strategy.min_cash)
        dq = f['dq']
        cost = f['cost']
    tc = np.zeros(C)
    for d in dq:
        tc = tc + pf.trade_cash(cohort(d), dq[d], val(d, t), C)
    tc[REP] -= cost
    conv = np.zeros(C)
    fxc = 0.0
    if Strategy.sweep:
        pre = cash_pre(t) + tc
        f = fxv(t)
        for k in range(C):
            if k != REP and pre[k] != 0.0:
                ck, c1 = pf.fx_convert(pre[k], k, REP, f[k], Strategy.fx_cost, C)
                conv = conv + ck
                fxc += c1
    return {'dq': dq, 'trade_cash': tc, 'conv': conv, 'cost': cost + fxc, 'cost_trades': cost,
            'cash': tc + conv}


def cash(t):
    if t < 0:
        out = np.zeros(C)
        out[REP] = Strategy.cash0
        return out
    return cash_pre(t) + trades(t)['cash'] + vm_ccy(t)


def shortfall(t):
    """Borrowing needed at the end of month t (never hidden)."""
    return float(np.maximum(0.0, -cash(t)).sum())


# ------------------------------------------------------------------------------ Strategy rules (policy)

def stressed_dmtm(t, sign):
    """Change of derivative MTM per netting set under the mandate's stress (parallel
    sign x stress_bp in USD and sign x stress_bp_eur in EUR), linear from the per-bp risk
    columns, on the positions held before the decision."""
    q = qty(t - 1)
    out = np.zeros(NS)
    for d in q:
        k = rval(d, t).pkd
        out = out + pf.risk_by_netting(cohort(d), q[d], k[:, COL['par_usd']], NS) * (sign * Strategy.stress_bp)
        out = out + pf.risk_by_netting(cohort(d), q[d], k[:, COL['par_eur']], NS) * (sign * Strategy.stress_bp_eur)
    if Strategy.buffer_include_overlay:
        out = out + overlay_dmtm(t) * sign
    return out


def gap_before(t):
    """Key-rate gap on the positions held before the decision (no sales)."""
    q = qty(t - 1)
    g = np.zeros(10)
    for d in q:
        g = g + q[d] @ rval(d, t).pk[:, 0:10]
    g[0:5] = g[0:5] - liab.sensitivities(t)
    return g


def overlay_dmtm(t):
    """Stressed MTM change (up move) of the swap overlay this decision is expected to add,
    sized on the gap before the decision (the buffer must cover the hedge it pays for).
    Evaluates the candidate pool a second time: an uncached Cell cannot share its result."""
    cb, cu = ue.candidate_eval(t)
    K = cu.pk
    g = gap_before(t)
    us, eu = CAND['usd_swaps'], CAND['eur_swaps']
    x_us = np.linalg.solve(K[us, 0:5].T, -Strategy.hedge_ratio * g[0:5])
    x_eu = np.linalg.solve(K[eu, 5:10].T, -Strategy.hedge_ratio * g[5:10])
    out = np.zeros(NS)
    for rows, x in ((us, x_us), (eu, x_eu)):
        k = cu.pkd[rows]
        dm = x @ (k[:, COL['par_usd']] * Strategy.stress_bp + k[:, COL['par_eur']] * Strategy.stress_bp_eur)
        out = out + np.bincount(cb.pk_netting[rows], weights=np.full(len(x), dm / len(x)), minlength=NS)
    return out


def buffer(t):
    """Liquidity buffer for margin calls: the worse of the up and down stress, netted across
    netting sets (owner's decision) or gross (setting)."""
    return Strategy.buffer_mult * max(pf.buffer(stressed_dmtm(t, 1), Strategy.buffer_mode),
                                      pf.buffer(stressed_dmtm(t, -1), Strategy.buffer_mode))


def floor(t):
    return buffer(t) + Strategy.cash_floor_ratio * liab.value(t, -1)


def decision_sale(t):
    return fund(t, floor(t))


def gap(t):
    """Key-rate gap (assets - liabilities) after the decision's sales: USD keys 0..4, EUR
    keys 5..9 (the liabilities have no EUR exposure)."""
    q = qty(t - 1)
    dq = decision_sale(t)['dq']
    g = np.zeros(10)
    for d in q:
        u = q[d] + dq[d] if d in dq else q[d]
        g = g + u @ rval(d, t).pk[:, 0:10]
    g[0:5] = g[0:5] - liab.sensitivities(t)
    return g


def fx_delta(t):
    """Value change of the positions held after the decision's sales for +1% EUR."""
    q = qty(t - 1)
    dq = decision_sale(t)['dq']
    tot = 0.0
    for d in q:
        u = q[d] + dq[d] if d in dq else q[d]
        tot += float(u @ rval(d, t).pk[:, COL['fx_eur']])
    return tot


def rebalance(t):
    """Decision at the close of month t: (1) sell to the liquidity floor (buffer + cash floor);
    (2) invest the excess in bonds from the candidate pool, chosen by NNLS on the USD key-rate
    gap with a budget row (an ``eur_alloc`` share in the hedged EUR bond package); (3) hedge
    the remaining EUR FX delta with the FX forward package; (4) close the per-currency
    key-rate gaps with par receiver/payer swaps (USD on USD keys, EUR on EUR keys); the
    selected candidates become cohort d."""
    cb, cu = ue.candidate_eval(t)
    K = cu.pk
    f = decision_sale(t)
    fl = floor(t)
    budget = max(liquidity_pre(t) + f['raised'] - fl, 0.0) * Strategy.reinvest
    g0 = gap(t)
    x = np.zeros(cb.npkg)
    bc = Strategy.bond_cost
    x[CAND['eurpkg']] = budget * Strategy.eur_alloc / (cu.pv[CAND['eurpkg']] * (1.0 + bc))
    b_usd = budget - x[CAND['eurpkg']] * cu.pv[CAND['eurpkg']] * (1.0 + bc)
    bonds = CAND['bonds']
    A = K[bonds, 0:5].T
    p = cu.pv[bonds] * (1.0 + bc)
    rhs = -(g0[0:5] + x[CAND['eurpkg']] * K[CAND['eurpkg'], 0:5])
    w = Strategy.budget_weight * np.linalg.norm(A) / np.linalg.norm(p)
    xb, _ = nnls(np.vstack([A, w * p]), np.concatenate([rhs, [w * b_usd]]))
    if xb @ p > 0:
        xb = xb * (b_usd / (xb @ p))
    else:
        xb[CAND['fallback_bond']] = b_usd / p[CAND['fallback_bond']]
    x[bonds] = xb
    g1 = g0 + x @ K[:, 0:10]
    delta = fx_delta(t) + float(x @ K[:, COL['fx_eur']])
    x[CAND['fxfwd']] = -Strategy.fx_hedge_ratio * delta / K[CAND['fxfwd'], COL['fx_eur']]
    g2 = g1 + x[CAND['fxfwd']] * K[CAND['fxfwd'], 0:10]
    us, eu = CAND['usd_swaps'], CAND['eur_swaps']
    x[us] = np.linalg.solve(K[us, 0:5].T, -Strategy.hedge_ratio * g2[0:5])
    g3 = g2 + x[us] @ K[us, 0:10]
    x[eu] = np.linalg.solve(K[eu, 5:10].T, -Strategy.hedge_ratio * g3[5:10])
    g4 = g3 + x[eu] @ K[eu, 0:10]
    keep = [i for i in range(cb.npkg) if abs(x[i]) > 1e-12]
    book = assetlib.take(cb, keep) if keep else None
    swap_years = np.zeros(cb.npkg)
    swap_years[us] = SWAP_TENORS
    swap_years[eu] = SWAP_TENORS
    cost = (f['cost'] + float(np.maximum(x, 0.0)[bonds] @ cu.pv[bonds]) * bc
            + x[CAND['eurpkg']] * cu.pv[CAND['eurpkg']] * bc
            + float(np.abs(x) @ swap_years) * Strategy.swap_cost_bp_yr * 1e-4
            + abs(x[CAND['fxfwd']]) * Strategy.fx_cost)
    return {'book': book, 'units': x[keep], 'rows': keep, 'floor': fl, 'sale': f,
            'budget': budget, 'units_all': x, 'cost': cost, 'gap_pre': g0, 'gap_post': g4,
            'buffer': buffer(t), 'fx_delta_pre': delta, 'n_offered': cb.npkg}


# ------------------------------------------------------------------------------ reporting

def mv(t):
    """Market value of positions after month t (USD): total, cash-instrument, derivative."""
    q = qty(t)
    tot = np.zeros(3)
    for d in q:
        v = val(d, t)
        tot = tot + np.array([q[d] @ v.pv, q[d] @ v.pvc, q[d] @ v.pvd])
    return tot


def value(t):
    """Total value: cash (at value-today FX) + positions - collateral held."""
    return float(cash(t) @ fxv(t) + mv(t)[0] - coll(t).sum())


def value_pre(t):
    q = qty(t - 1)
    tot = float(cash_pre(t) @ fxv(t) - coll_pre(t).sum())
    for d in q:
        tot += float(q[d] @ val(d, t).pv)
    return tot


def live_packages(t):
    return int(sum(int((u != 0).sum()) for u in qty(t).values()))


def live_flows(t):
    date = ctx(t).date
    return int(sum(cohort(d).live_flows(date) for d in qty(t)))


# ------------------------------------------------------------------------------ identities

def id_cash(t):
    """Cash conservation by currency with collateral, recomposed from leg values, receipts,
    payments, conversions and the change of collateral: residual per currency."""
    pl = trades(t)
    tc = np.zeros(C)
    for d in pl['dq']:
        b = cohort(d)
        tc = tc - pf.by_ccy(b, b.leg_units(pl['dq'][d]) * val(d, t).lv, C)
    dcoll = mtm_post(t) - coll(t - 1) * coll_acc(t)
    expect = (cash(t - 1) * acc(t) + receipts(t) - liab_payment(t) + tc + pl['conv']
              + pf.coll_matrix(dcoll, CSAS, C).sum(axis=0))
    expect[REP] -= pl['cost_trades']
    return cash(t) - expect


def id_units(t):
    """Units conservation: qty(t) = qty(t-1) + dq, except packages matured by the close."""
    q0, q1, dq = qty(t - 1), qty(t), trades(t)['dq']
    date = ctx(t).date
    err = 0.0
    for d in set(q0) | set(q1) | set(dq):
        b = cohort(d)
        u = np.zeros(b.npkg)
        if d in q0:
            u = u + q0[d]
        if d in dq:
            u = u + dq[d]
        u[b.pk_last_pay <= date] = 0.0
        got = q1[d] if d in q1 else np.zeros(b.npkg)
        err = max(err, float(np.abs(got - u).max()) if b.npkg else 0.0)
    return err


def id_value(t):
    """Trades, conversions and margin move value only by their costs."""
    return value(t) - value_pre(t) + trades(t)['cost']


def id_parts(t):
    """Value = sum of parts: flat leg-level sum (no package kernel; foreign legs at spot
    parity computed here), cash, minus collateral."""
    c = ctx(t)
    q = qty(t)
    tot = float(cash(t) @ fxv(t)) - float(coll(t).sum())
    sd = c.spot_day
    prep = c.df_day(c.rep_curve, sd)
    for d in q:
        b = cohort(d)
        lu = b.leg_units(q[d])
        lv = val(d, t).lv
        ccy = b.a['lg_ccy']
        for l in np.nonzero(lu)[0]:
            if ccy[l] == REP:
                tot += lu[l] * lv[l]
            else:
                tot += lu[l] * lv[l] * c.fxq[ccy[l]] * prep / c.df_day(int(b.a['lg_disc'][l]), sd)
    return value(t) - tot


def id_collateral(t):
    """Fully collateralised at the step: collateral held = derivative MTM."""
    return float(coll(t).sum() - mv(t)[2])
