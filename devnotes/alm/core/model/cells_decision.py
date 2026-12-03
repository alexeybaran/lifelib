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


def pool_struck():
    """(pool, cost per unit): the candidate leg pool offered at close dm, repriced to par on
    this path's market (bonds at a par coupon), derivative-only packages (swaps, FX
    forwards) struck at the dealer's side so that each is worth -its bid-offer at mid
    (``mh.struck_pool``; third review).  Computed once per path for the run's strike costs
    (``Path.pool_struck``; S3)."""
    return P.pool_struck(dm, mh.pool_key(R.param('swap_cost_bp_yr'), R.param('fx_cost'),
                                         R.param('xccy_cost_bp_yr')))


def pool():
    """The candidate pool, attached (struck; ``pool_struck``)."""
    return pool_struck()[0]


def pool_dcost():
    """[n]: the bid-offer of each candidate derivative-only package, reporting (0 otherwise)."""
    return pool_struck()[1]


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


def margin_kind():
    """How the derivatives' stressed change enters the decision's buffer (second review N1:
    always on the post-trade book): 'stress' -- the named stresses revalued (``buffer_method``
    'stress', or 'cashflow' with ``buffer_margin='stress'``, the default); 'linear' -- the
    parallel estimate both ways x ``buffer_mult`` ('linear', or 'cashflow' with
    ``buffer_margin='linear'``); 'none'."""
    m = R.param('buffer_method')
    if m in ('stress', 'linear'):
        return m
    if m == 'cashflow':
        return R.param('buffer_margin')
    return 'none'


def stresses():
    """Shock columns of the named stresses the buffer is sized on (margin kind 'stress')."""
    if margin_kind() != 'stress':
        return ()
    return tuple(Scenarios.shock_index(n) for n in R.param('stresses'))


def stress_names():
    """Names of the decision's stress columns (``DecisionInputs.stresses``)."""
    if margin_kind() == 'linear':
        return ('linear.up', 'linear.down')
    return tuple(Scenarios.shock_list[j].name() for j in stresses())


def linear_dvd(d):
    """[n, 2]: the linear estimate per unit of held cohort d (10**9: the pool) -- the parallel
    risk columns x ``stress_bp`` x ``buffer_mult``, up and down (``Run.linear_dmtm`` per unit)."""
    pkd = pool_risk().pkd if d == 10 ** 9 else R.rval(d, dm).pkd
    cols = [Scenarios.shock_index(f'par.{c}') for c in Scenarios.set_info().currencies]
    s = R.param('buffer_mult') * R.param('stress_bp') * np.asarray(pkd)[:, cols].sum(axis=1)
    return np.column_stack([s, -s])


def pool_dvd():
    """[n, S]: change of each candidate's derivative value under each stress column."""
    if margin_kind() == 'linear':
        return linear_dvd(10 ** 9)
    return unit_dvd(10 ** 9)                 # the pool (cohort ids may be negative)


def unit_dvd(d):
    """[n, S]: each unit's margin change under each named stress, for held cohort d (10**9:
    the pool) -- its derivative value stressed less today's at the stressed rate of its CSA's
    currency (``Run.stress_fx_ratio``; second review N7: the translation of the existing
    value is not a call)."""
    js = stresses()
    b = pool() if d == 10 ** 9 else R.cohort(d)
    if not js or getattr(b, 'kind', 'legs') == 'flows':      # supplied rows: no derivatives
        return np.zeros((b.npkg, len(js)))
    base = (mh.dval(b, Scenarios.set_info(), Universe.csas, ctx()) if d == 10 ** 9
            else R.dval(d, dm))
    ns = np.asarray(b.pk_netting, np.int64)
    cc = R.csa_ccy()
    cols = []
    for j in js:
        r = R.stress_fx_ratio(dm, j)
        f = np.where(ns >= 0, r[cc[np.maximum(ns, 0)]], 1.0)
        cols.append(mh.dval(b, Scenarios.set_info(), Universe.csas, P.ctx_shock(dm, j)) - base * f)
    return np.column_stack(cols)


def bracket():
    """The buffer is the cash-flow bracket (``buffer_method='cashflow'``, the default)."""
    return R.param('buffer_method') == 'cashflow'


def pool_window():
    """[n]: each candidate's expected receipts over the buffer window (reporting,
    non-derivative legs; as ``Run.window_receipts`` for a held cohort)."""
    H = R.param('buffer_months')
    pb = pool()
    edges = np.arange(1, H + 1)
    lad = dec.expected_ladder(pb, ctx(), edges, C)
    if np.any(pb.book.pk_has_deriv):
        dv = pb.deriv_view()
        if dv is not None and dv.nleg:
            att = assetlib.attach(dv, Scenarios.set_info(), Universe.csas, label='pool derivatives')
            lad = lad - dec.expected_ladder(att, ctx(), edges, C)
    return lad[:, :, -1] @ P.fxv(dm)


def settings():
    return dict(kr_cols=np.asarray(kr_cols), J=5, edges=np.asarray(R.param('ladder_edges')),
                bond_cost=R.param('bond_cost'), swap_cost_bp_yr=R.param('swap_cost_bp_yr'),
                fx_cost=R.param('fx_cost'), xccy_cost_bp_yr=R.param('xccy_cost_bp_yr'),
                codes=Universe.codes,
                bond_half_spread=tuple(R.param('bond_half_spread')))


def held():
    """Unit table of the units held before the decision (every cohort; free = held minus
    encumbered; haircut on sale proceeds; stressed derivative values)."""
    st = dec.Settings(**settings())
    q = R.qty(dm - 1)
    en = R.enc(dm - 1)
    lin = margin_kind() == 'linear'
    tabs = []
    for d in sorted(q):
        b = R.cohort(d)
        base = R.dval(d, dm)
        dvd = linear_dvd(d) if lin else unit_dvd(d)
        free = np.maximum(q[d], 0.0) - (en[d] if d in en else 0.0)
        hc = R.haircut_rates(d, dm, 'sales')
        tabs.append(dec.unit_table(b, R.rval(d, dm), ctx(), st, issuers=issuer_codes(), t=dm,
                                   q=q[d], free=np.where(q[d] < 0, np.abs(q[d]), free),
                                   cohort=d, dvd=dvd, haircut=hc,
                                   wcf=R.window_receipts(d, dm) if bracket() else None))
    out = dec.stack(tabs, canonical=True)
    # nothing held (every unit sold or matured): an empty table, never None (a Cell cannot
    # return None; FW-1's funding trials below the answer reach decisions on empty books)
    return out if out is not None else dec.empty_held(cands())


def issuer_codes():
    return dec.IssuerCodes(Universe.codes)


def cands():
    st = dec.Settings(**settings())
    pb = pool()
    dc = pool_dcost()
    t1 = dec.unit_table(pb, pool_risk(), ctx(), st, issuers=issuer_codes(), t=dm,
                        dvd=pool_dvd(), eligible=mh.eligible(pb, R.param('eligible')),
                        wcf=pool_window() if bracket() else None,
                        cost_deriv=np.where(dc > 0.0, dc, np.nan))
    fp = flow_pool()
    if not fp:
        return t1
    H = R.param('buffer_months')
    fw = (dec.expected_ladder(fp, ctx(), np.arange(1, H + 1), C)[:, :, -1] @ P.fxv(dm)
          if bracket() else None)
    t2 = dec.unit_table(fp, assetlib.value_risk(fp, ctx(), P.risk_plan()), ctx(), st,
                        issuers=issuer_codes(), t=dm, dvd=np.zeros((fp.npkg, len(stress_names()))),
                        eligible=mh.eligible(fp, R.param('eligible')), wcf=fw)
    t2.row = t2.row + pb.npkg
    return dec.stack([t1, t2])


def n_offered():
    return int(cands().n)


def buffer():
    """The buffer of the positions held before the decision (policy Cell; reported).  The
    strategy sizes the buffer on the POST-plan positions itself (second review N1): the
    cash-flow bracket from ``window`` and the per-unit ``wcf`` / stress columns, or the
    stressed margin from the stress columns; this number is the inputs' fixed ``buffer``,
    used only when neither is given (``buffer_method='none'``: 0)."""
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
        stresses=stress_names(),
        window=-float(R.liab_window(dm).sum()) if bracket() else None,
        cap_gains=bool(R.param('buffer_cap_gains')),
        sweep_cost=R.param('fx_cost'),        # liquidity as the model measures it (mh.liquidity)
        purchase_gains=bool(R.param('buffer_purchase_gains')),
        collateral_received=float(np.maximum(R.coll_pre(dm) + R.vm_pre(dm), 0.0).sum(axis=0)
                                  @ P.fxv(dm)),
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
    where = (f'strategy {st.kind!r}, run {R.trial_id()} ({R.run_spec().label}), decision at '
             f'month {dm}')
    try:
        pl = st.decide(inputs(), trial=R.trial_id(), k=R.decision_index(dm))
    except pf.PlanError as e:                   # e.g. plan_from_units (tenth check m-1)
        raise pf.PlanError(f'{where}: {e}') from e
    # ninth check M2: the plan is checked before it changes anything, and its bid-offer cost
    # (and its post-plan buffer: tenth check m-4) is the core's, not the strategy's
    return pf.take_plan(inputs(), pl, where)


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
