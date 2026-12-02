"""Cells of ``Path[s].Run[r].Decision[dm]``: one decision at the close of month ``dm``.

The decision is its own level (owner's direction, D7 revised): the candidate pool, its values
and its risk are **separate cached Cells** of this child Space, shared by everything the
decision computes (buffer, inputs, plan, the new cohort), and released with the item when the
run has read the plan (``Run.decision`` deletes ``Decision[dm]`` in a run evaluated through
collect).  Only the selected rows survive, as the new cohort.

References: ``P`` = the enclosing ``Path[s]`` item, ``R`` = the enclosing ``Run[r]`` item.
"""


def ctx():
    return P.ctx(dm)


def pool():
    """The candidate leg pool offered at close dm, repriced to par on this path's market
    (bonds at a par coupon, swaps and FX forwards at their par rate), attached."""
    return mh.par_pool(Universe.template(dm), ctx(), Scenarios.set_info(), Universe.csas,
                       Universe.par_rates)


def pool_values():
    return assetlib.values(pool(), ctx())


def pool_risk():
    """Values and risk per unit of the pool on the decision's risk columns."""
    return assetlib.value_risk(pool(), ctx(), P.risk_plan(),
                               shocked=lambda j: P.ctx_shock(dm, j))


def flow_pool():
    """Rows a Cell-modelled asset offers as candidates at dm (a FlowBook, attached), or 0
    (a Cell does not return None)."""
    fb = P.Supplier.candidates(dm) if Universe.flow_candidates else 0
    if not fb:
        return 0
    return assetlib.attach(fb, Scenarios.set_info(), Universe.csas, label='flow candidates')


def stresses():
    """Shock columns of the named stresses the buffer is sized on (none unless the buffer
    method is 'stress')."""
    if R.param('buffer_method') != 'stress':
        return ()
    return tuple(Scenarios.shock_index(n) for n in R.param('stresses'))


def pool_dvd():
    """[n, S]: change of each candidate's derivative value under each named stress."""
    base = mh.dval(pool(), Scenarios.set_info(), Universe.csas, ctx())
    return np.column_stack([mh.dval(pool(), Scenarios.set_info(), Universe.csas,
                                    P.ctx_shock(dm, j)) - base for j in stresses()]) \
        if stresses() else np.zeros((pool().npkg, 0))


def settings():
    return dict(kr_cols=np.asarray(kr_cols), J=5, edges=np.asarray(R.param('ladder_edges')),
                bond_cost=R.param('bond_cost'), swap_cost_bp_yr=R.param('swap_cost_bp_yr'),
                fx_cost=R.param('fx_cost'), codes=Universe.codes)


def held():
    """Unit table of the units held before the decision (every cohort; free = held minus
    encumbered; haircut on sale proceeds; stressed derivative values)."""
    st = dec.Settings(**settings())
    q = R.qty(dm - 1)
    en = R.enc(dm - 1)
    js = stresses()
    tabs = []
    for d in sorted(q):
        b = R.cohort(d)
        base = R.dval(d, dm)
        dvd = np.column_stack([mh.dval(b, Scenarios.set_info(), Universe.csas, P.ctx_shock(dm, j)) - base
                               for j in js]) if js else np.zeros((b.npkg, 0))
        free = np.maximum(q[d], 0.0) - (en[d] if d in en else 0.0)
        hc = R.haircut_rates(d, dm, 'sales')
        tabs.append(dec.unit_table(b, R.rval(d, dm), ctx(), st, issuers=issuer_codes(), t=dm,
                                   q=q[d], free=np.where(q[d] < 0, np.abs(q[d]), free),
                                   cohort=d, dvd=dvd, haircut=hc))
    return dec.stack(tabs, canonical=True)


def issuer_codes():
    return dec.IssuerCodes(Universe.codes)


def cands():
    st = dec.Settings(**settings())
    pb = pool()
    t1 = dec.unit_table(pb, pool_risk(), ctx(), st, issuers=issuer_codes(), t=dm,
                        dvd=pool_dvd(), eligible=mh.eligible(pb, R.param('eligible')))
    fp = flow_pool()
    if not fp:
        return t1
    t2 = dec.unit_table(fp, assetlib.value_risk(fp, ctx(), P.risk_plan()), ctx(), st,
                        issuers=issuer_codes(), t=dm, dvd=np.zeros((fp.npkg, len(stresses()))),
                        eligible=mh.eligible(fp, R.param('eligible')))
    t2.row = t2.row + pb.npkg
    return dec.stack([t1, t2])


def n_offered():
    return int(cands().n)


def buffer():
    """The margin buffer of the positions held before the decision (policy Cell).  The
    strategy uses it as the fixed buffer only when the inputs carry no stress columns
    (``buffer_method`` 'linear'); with named stresses it sizes the buffer on the post-plan
    positions itself."""
    return R.buffer(dm)


def floor():
    """The decision's liquidity floor, excluding the margin buffer (the floor contract,
    ``DecisionInputs.floor``): the run's one cash floor ``R.cash_floor(dm)``."""
    return R.cash_floor(dm)


def inputs():
    """The framework-neutral decision inputs (portfoliolib.decision.DecisionInputs)."""
    edges = np.asarray(R.param('ladder_edges'))
    lv = np.zeros(C)
    lv[REP] = P.liab_value(dm)
    return dec.DecisionInputs(
        as_of=dm, held=held(), cand=cands(), cash=R.cash_call(dm), fx=P.fxv(dm),
        liab_value_ccy=lv, liab_kr=P.liab_kr(dm), liab_lad=P.liab_ladder(dm, tuple(int(e) for e in edges)),
        floor=floor(), buffer=buffer(), buffer_mode=R.param('buffer_mode'),
        stresses=tuple(Scenarios.shock_list[j].name() for j in stresses()),
        currencies=Scenarios.set_info().currencies, reporting=REP,
        settings=dec.Settings(**settings()))


def plan():
    """The strategy's TradePlan (one interface: the rule or the mandate optimiser, chosen per
    decision by the strategy's policy ``use_optimiser(trial, k, as_of)`` with the run's id and
    the decision's index within the run).  A strategy that never trades (kind 'none') needs no
    decision inputs (no pool, no liability key rates)."""
    st = R.strategy()
    if st.kind == 'none':
        return pf.empty_plan(dm, C, status='none', method='none')
    return st.decide(inputs(), trial=R.trial_id(), k=R.decision_index(dm))


def bought():
    p = plan()
    n = pool().npkg
    return p, p.buy_rows < n


def new_cohort():
    """The candidates bought: the new cohort (id dm + 1), with its stable origin ids and the
    price paid per unit (reserved book-value column); 0 if nothing is bought."""
    p, legs = bought()
    rows = p.buy_rows[legs]
    if not len(rows):
        return 0
    b = assetlib.take(pool(), rows).with_origin(dm + 1)
    b = b.with_cost(pool_values().pv[rows])
    return assetlib.attach(b, Scenarios.set_info(), Universe.csas, label=f'cohort {dm + 1}')


def new_units():
    p, legs = bought()
    return np.asarray(p.buy_units[legs], float)


def new_flow_cohort():
    p, legs = bought()
    rows = p.buy_rows[~legs] - pool().npkg
    if not len(rows):
        return 0
    fb = assetlib.take(flow_pool(), rows).with_origin(mh.FLOW_BASE + dm + 1)
    return assetlib.attach(fb, Scenarios.set_info(), Universe.csas,
                           label=f'flow cohort {mh.FLOW_BASE + dm + 1}')


def new_flow_units():
    p, legs = bought()
    return np.asarray(p.buy_units[~legs], float)


def gap_pre():
    """Key-rate gap (assets - liabilities, per bp, [C*J]) of the units held before."""
    h = held()
    a = h.q @ h.kr if h is not None else 0.0
    return a - P.liab_kr(dm)


def gap_post():
    """Key-rate gap after the plan (held units after sales plus purchases)."""
    h = held()
    p = plan()
    k = h.q @ h.kr if h is not None else np.zeros(len(kr_cols))
    if h is not None and len(p.sell_units):
        key = {(int(c), int(r_)): i for i, (c, r_) in enumerate(zip(h.cohort, h.row))}
        for c, r_, x in zip(p.sell_cohort, p.sell_row, p.sell_dq):
            k = k + x * h.kr[key[(int(c), int(r_))]]
    cd = cands()
    if len(p.buy_rows):
        pos = np.searchsorted(cd.row, p.buy_rows)
        k = k + p.buy_units @ cd.kr[pos]
    return k - P.liab_kr(dm)
