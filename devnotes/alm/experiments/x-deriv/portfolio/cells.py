"""Cells of Space ``Portfolio`` (one path).  References: ``path`` (path.Path), ``pf`` (helpers),
``np``, ``P`` (strategy parameters), ``legbook``.

Month t, in this order (fixed and visible): cash accrues at the currency's OIS rate and the
collateral balance at the CSA rate; leg receipts arrive in their currencies; the liability
payment is made (USD); trades at market value as of as_of(t) (decision months: sales to the
buffer floor, reinvestment, portfolio hedge; other months: sales only if USD liquidity after
the margin call is negative); EUR is swept to USD (explicit conversion with cost); variation
margin settles each netting set's collateral to its post-trade MTM (cash VM, USD CSA).
"""


def is_decision(t):
    return t >= 0 and (t + 1) % 12 == 0


def cohort(d):
    """Instruments created at decision d (d = 0: opening book); immutable LegBook."""
    if d == 0:
        return path.opening_book
    return rebalance(12 * d - 1)["book"]


def cohort_R(d):
    return pf.receipts(cohort(d), path)


def val(d, t):
    return pf.valuation(cohort(d), path.market(t), path.shocks)


def books(t):
    """Cohort books that exist after month t (d = 0 .. decisions up to t)."""
    out = {0: cohort(0)}
    for d in range(1, (t + 1) // 12 + 1):
        if rebalance(12 * d - 1)["book"] is not None:
            out[d] = cohort(d)
    return out


def liab_value(t):
    return path.liab_value_risk(t)[0]


def liab_risk(t):
    return path.liab_value_risk(t)[1]


def opening_qty():
    w = path.opening_weights()
    v = val(0, -1)["pv"]
    return {0: w * (P["opening_ratio"] * liab_value(-1) / float(w @ v))}


def qty(t):
    if t < 0:
        return opening_qty()
    return pf.apply(qty(t - 1), trades(t)["dq"], books(t), path.as_of(t))


def receipts(t):
    q = qty(t - 1)
    tot = np.zeros(2)
    for d in q:
        tot = tot + pf.receipts_ccy(cohort(d), cohort_R(d), q[d], t)
    return tot


def liab_payment(t):
    return np.array([path.liab_payment(t), 0.0])


def cash_pre(t):
    return cash(t - 1) * path.acc(t) + receipts(t) - liab_payment(t)


def coll_pre(t):
    return coll(t - 1) * path.acc(t)[0]


def mtm_pre(t):
    q = qty(t - 1)
    out = np.zeros(2)
    for d in q:
        out = out + pf.mtm_ns(cohort(d), q[d], val(d, t))
    return out


def mtm_post(t):
    q = qty(t)
    out = np.zeros(2)
    for d in q:
        out = out + pf.mtm_ns(cohort(d), q[d], val(d, t))
    return out


def coll(t):
    """Collateral balance per netting set (USD; > 0 held from the counterparty) = MTM."""
    if t < 0:
        return mtm_post(-1)
    return mtm_post(t)


def vm(t):
    """Variation margin received in month t (USD), per netting set."""
    return coll(t) - coll_pre(t)


def usd_liquidity_pre(t):
    """USD available before trades: USD cash, EUR swept, and the margin call on unchanged
    positions."""
    c = cash_pre(t)
    fxv = path.fxv(t)[1]
    eur = c[1] * fxv * (1.0 - P["fx_cost"]) if c[1] > 0 else c[1] * fxv * (1.0 + P["fx_cost"])
    return c[0] + eur + float((mtm_pre(t) - coll_pre(t)).sum())


def vals(t):
    q = qty(t - 1)
    out = {}
    for d in q:
        out[d] = val(d, t)
    return out


def fund(t, floor):
    """Fixed-priority sales so that USD liquidity after the margin call reaches ``floor``."""
    need = floor - usd_liquidity_pre(t)
    if need <= 0:
        return {"dq": {}, "raised": 0.0, "cost": 0.0, "need": need}
    dq, raised, cost = pf.priority_sale(qty(t - 1), books(t - 1), vals(t), need, P["bond_cost"])
    return {"dq": dq, "raised": raised, "cost": cost, "need": need}


def candidates(d):
    return pf.candidates(path, 12 * d - 1)


def gap_risk(t, stage):
    """Assets - liabilities key-rate risk (USD, 5 keys) at decision t: stage 0 before any trade,
    stage 1 after the decision's sales and the reinvestment bond (before the hedge)."""
    q = qty(t - 1)
    dq = decision_sale(t)["dq"] if stage == 1 else {}
    g = -liab_risk(t)[pf.KR_USD]
    for d in q:
        u = q[d] + dq[d] if d in dq else q[d]
        g = g + u @ val(d, t)["pk"][:, pf.KR_USD]
    if stage == 1:
        cb, cv = candidates((t + 1) // 12)
        g = g + bond_units(t) * cv["pk"][0, pf.KR_USD]
    return g


def hedge_units(t, stage):
    """Signed units of the receiver par swaps closing P['hedge_ratio'] of the key-rate gap."""
    cb, cv = candidates((t + 1) // 12)
    K = cv["pk"][1:6, pf.KR_USD].T
    return np.linalg.solve(K, -P["hedge_ratio"] * gap_risk(t, stage))


def stressed_vm(t):
    """Linear estimate of the margin call under a parallel +P['stress_bp'] move (USD), from the
    netting sets' key-rate risk: existing derivatives plus the hedge the gap calls for."""
    q = qty(t - 1)
    k = np.zeros((2, 5))
    for d in q:
        b = cohort(d)
        kd = val(d, t)["pkd"][:, pf.KR_USD]
        for p in range(b.npkg):
            if b.pk_netting[p] >= 0:
                k[b.pk_netting[p]] += q[d][p] * kd[p]
    cb, cv = candidates((t + 1) // 12)
    x0 = hedge_units(t, 0)
    for i in range(len(x0)):
        k[cb.pk_netting[i + 1]] += x0[i] * cv["pkd"][i + 1, pf.KR_USD]
    dv = k.sum(axis=1) * P["stress_bp"]
    return float(np.maximum(0.0, -dv).sum())


def floor(t):
    """Liquidity floor of the decision month: the mandate's buffer for a stressed margin call."""
    return P["buffer_mult"] * stressed_vm(t)


def decision_sale(t):
    return fund(t, floor(t))


def bond_units(t):
    cb, cv = candidates((t + 1) // 12)
    excess = usd_liquidity_pre(t) + decision_sale(t)["raised"] - floor(t)
    return max(excess, 0.0) * P["reinvest"] / (cv["pv"][0] * (1.0 + P["bond_cost"]))


def rebalance(t):
    """Decision month: sales to the buffer floor, reinvestment of the excess in the par bond,
    receiver/payer par swaps on the remaining key-rate gap; the selected candidates become
    cohort d (take(candidates, selection))."""
    d = (t + 1) // 12
    cb, cv = candidates(d)
    f = decision_sale(t)
    x = hedge_units(t, 1)
    units = np.concatenate([[bond_units(t)], x])
    keep = [i for i in range(len(units)) if abs(units[i]) > 1e-12]
    book = legbook.take(cb, keep) if keep else None
    tenor = np.array([10, 2, 5, 10, 20, 30])
    cost = (f["cost"] + bond_units(t) * cv["pv"][0] * P["bond_cost"]
            + float(np.abs(x) @ tenor[1:]) * P["swap_cost_bp_yr"] * 1e-4)
    return {"book": book, "units": units[keep], "rows": keep, "floor": floor(t), "sale": f,
            "bond_units": bond_units(t), "swap_units": x, "cost": cost,
            "par": [float(c.get("coupon", c.get("fixed_rate"))) for c in cb.contracts]}


def trades(t):
    """TradePlan of month t: dq by cohort, trade cash by currency (legs at value, costs in
    USD), FX conversion, cost."""
    if is_decision(t):
        r = rebalance(t)
        dq = dict(r["sale"]["dq"])
        d = (t + 1) // 12
        if r["book"] is not None:
            dq[d] = r["units"]
        cost = r["cost"]
    else:
        f = fund(t, 0.0)
        dq = f["dq"]
        cost = f["cost"]
    tc = np.zeros(2)
    for d in dq:
        b = cohort(d)
        tc = tc + pf.trade_cash(b, dq[d], val(d, t))
    tc[0] -= cost
    conv, fxc = pf.fx_sweep(cash_pre(t)[1] + tc[1], path.fxv(t)[1], P["fx_cost"])
    return {"dq": dq, "trade_cash": tc, "conv": conv, "cost": cost + fxc,
            "cash": tc + conv}


def cash(t):
    if t < 0:
        return np.array([P["cash0"], 0.0])
    return cash_pre(t) + trades(t)["cash"] + np.array([vm(t).sum(), 0.0])


def shortfall(t):
    return max(0.0, -cash(t)[0])


# ----------------------------------------------------------------------------- reporting

def mv(t):
    """Market value of positions after month t (USD): total, cash-instrument and derivative."""
    q = qty(t)
    tot = np.zeros(3)
    for d in q:
        v = val(d, t)
        tot = tot + np.array([q[d] @ v["pv"], q[d] @ v["pvc"], q[d] @ v["pvd"]])
    return tot


def value(t):
    """Total value: cash (EUR at the value-today rate) + positions - collateral payable."""
    return float(cash(t) @ path.fxv(t) + mv(t)[0] - coll(t).sum())


def fx_delta(t):
    """Value change for a 1% EUR move (positions + EUR cash)."""
    q = qty(t)
    tot = cash(t)[1] * path.fxv(t)[1] * 0.01
    j = path.shock_labels.index("FX.EUR")
    for d in q:
        tot += q[d] @ val(d, t)["pk"][:, j]
    return float(tot)


# ----------------------------------------------------------------------------- identities

def id_cash(t):
    """Cash conservation by currency, collateral included: residual per currency."""
    acc = path.acc(t)
    tc = np.zeros(2)
    pl = trades(t)
    for d in pl["dq"]:
        b = cohort(d)
        tc = tc - pf.by_ccy(b, pf.leg_units(b, pl["dq"][d]) * val(d, t)["lv"])
    vm_usd = float((mtm_post(t) - coll(t - 1) * acc[0]).sum())
    fx_cost = abs(pl["conv"][1]) * path.fxv(t)[1] * P["fx_cost"]
    expect = (cash(t - 1) * acc + receipts(t) - liab_payment(t) + tc + pl["conv"]
              + np.array([vm_usd - (pl["cost"] - fx_cost), 0.0]))
    return cash(t) - expect


def id_value(t):
    """Trades, conversions and VM change total value only by their costs: post - pre + cost."""
    pre = (cash_pre(t) @ path.fxv(t) - coll_pre(t).sum())
    q = qty(t - 1)
    for d in q:
        pre += float(q[d] @ val(d, t)["pv"])
    return value(t) - pre + trades(t)["cost"]


def id_parts(t):
    """Value = sum of parts with collateral: flat leg-level sum (no package kernel) of cash
    instruments and derivatives, cash, minus collateral balances."""
    q = qty(t)
    m = path.market(t)
    tot = float(cash(t) @ path.fxv(t)) - float(coll(t).sum())
    for d in q:
        b = cohort(d)
        tot += pf.conv_leg_value(b, m, val(d, t)["lv"], pf.leg_units(b, q[d]))
    return value(t) - tot


def id_collateral(t):
    """Fully collateralised at the step: collateral = derivative MTM, per netting set."""
    q = qty(t)
    md = 0.0
    for d in q:
        md += float(q[d] @ val(d, t)["pvd"])
    return float(coll(t).sum()) - md
