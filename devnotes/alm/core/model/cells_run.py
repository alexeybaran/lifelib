"""Cells of ``Path[s].Run[r]``: one projection (ARCHITECTURE 4.5, 4.6; levels).

**Inputs.**  ``run_spec()`` returns the run's ``RunSpec`` (opening node ``v0``, opening
position, strategy, horizon, decision frequency, valuation mode, merging policy).  Its default
formula looks the spec up in ``Runs.specs[r]``; a derived Space (a framework's funding trial)
overrides ``run_spec`` -- nothing else in the run is a fixed Reference.

References: ``P`` = the enclosing ``Path[s]`` item (relative), ``Decision`` (child Space),
``Scenarios``, ``Universe``, ``Strategy`` (defaults), ``Runs`` (registry and cross-path reads),
``assetlib``, ``pf`` (portfoliolib), ``pfs`` (portfoliolib.strategy), ``mh`` (helpers), ``np``,
``C``, ``REP``, ``NS``.

Month t (t = v0 .. last), in this order (fixed and visible):
  1. cash accrues at each currency's cash rate observed at node t; collateral at its CSA rate;
  2. leg receipts arrive in their currencies (less the haircut on receipts); 3. the liability
  payment is made; 4. trades at values as of the close (node t + 1): decision months run the
  strategy (``decision(t)``: a TradePlan from the child ``Decision[t]``), other months the
  funding rule if liquidity after the margin call is below the floor; foreign cash is swept
  to the reporting currency (policy); 5. variation margin resets each netting set's
  collateral to its post-trade derivative MTM; 6. cohorts are merged if the policy says so.
State after month t: ``qty(t)`` {cohort: units}, ``enc(t)`` encumbered units, ``cash(t)``
[C], ``coll(t)`` [NS, C] collateral held (cash by currency).  The opening state is month
``v0 - 1``.
"""


# ------------------------------------------------------------------------------ inputs

def run_spec():
    """INPUT: this run's RunSpec (override in a derived Space, or register in Runs.specs)."""
    return Runs.specs[r]


def v0():
    return run_spec().v0


def last():
    """Last month of the run."""
    return min(run_spec().horizon, horizon) - 1


def strategy():
    return pfs.make(run_spec().strategy, Strategy.defaults)


def param(name):
    return strategy().params[name]


def is_decision(t):
    return run_spec().is_decision(t)


def ctx(t):
    return P.ctx(t)


def csa_ccy():
    return Universe.csas.ccy(Scenarios.set_info().currencies)


def csa_rate_ccy():
    return Universe.csas.rate_ccy(Scenarios.set_info().currencies)


# ------------------------------------------------------------------------------ opening

def opening():
    """The opening position: {'books': {cohort: attached book}, 'q', 'enc', 'cash' [C] free
    cash (excluding collateral), 'coll' [NS, C] or None (fully collateralised at the opening
    MTM), 'coll_cash': whether the collateral's cash is still to be added to 'cash', 'stated':
    the net opening value the spec states (reporting; None: a carried state)}.

    Definition (review finding 2): the net opening value -- positions + cash - collateral
    owed -- equals the stated amount.  Collateral held is cash received for which the
    collateral is owed back: it adds equally to cash and to collateral owed, so it never
    changes the net value.  ``Scaled``: positions are scaled to ``amount - cash`` (``amount``
    or ``ratio`` x the liability value), ``cash`` held in the reporting currency.
    ``Position``: its ``cash`` is free cash; net = positions + free cash."""
    o = run_spec().opening
    info = Scenarios.set_info()
    t0 = v0() - 1
    if isinstance(o, mh.Scaled):
        b = P.opening_book()
        w = Universe.opening_weights
        v = P.opening_val(t0).pv
        target = o.amount if o.amount > 0 else o.ratio * P.liab_value(t0)
        cash = np.zeros(C)
        cash[REP] = o.cash
        return {'books': {0: b}, 'q': {0: w * ((target - o.cash) / float(w @ v))}, 'enc': {},
                'cash': cash, 'coll': None, 'shared': True, 'coll_cash': True,
                'stated': float(target)}
    if isinstance(o, mh.FromRun):
        if o.t != t0:
            raise ValueError(f'FromRun(s={o.s}, r={o.r}, t={o.t}): a run opening at node v0 = '
                             f'{v0()} starts from the state after month v0 - 1 = {t0}')
        src = Runs.state(o.s, o.r, o.t)
        books = {d: assetlib.attach(resupplied(b), info, Universe.csas, label=f'cohort {d}')
                 for d, b in src['books'].items()}
        return {'books': books, 'q': dict(src['q']), 'enc': dict(src['enc']),
                'cash': np.array(src['cash']), 'coll': np.array(src['coll']), 'shared': False,
                'coll_cash': False, 'stated': None}
    books, q, enc = {}, {}, {}
    for i, (cid, b) in enumerate(o.books):
        if v0() < cid < mh.FLOW_BASE or cid >= mh.FLOW_BASE:
            raise ValueError(f'opening cohort id {cid} collides with ids of cohorts the run '
                             f'creates (use ids <= v0 = {v0()})')
        if isinstance(b, str):            # rows supplied by a Cell-modelled asset on this path
            if b != 'supplier':
                raise ValueError(f'unknown book source {b!r}')
            b = P.Supplier.opening_rows()
        books[cid] = assetlib.attach(b.with_origin(cid) if b.pk_origin[0, 0] < 0 else b,
                                     info, Universe.csas, label=f'opening cohort {cid}')
        q[cid] = np.asarray(o.units[i], float)
        if o.encumbered:
            enc[cid] = np.asarray(o.encumbered[i], float)
    coll = (mh.coll_vector(o.collateral, Universe.csas, C, csa_ccy()) if o.collateral else None)
    cash = mh.ccy_vector(o.cash, info.currencies)
    f = P.fxv(t0)
    stated = float(cash @ f) + sum(float(q[d] @ assetlib.values(books[d], ctx(t0)).pv)
                                   for d in books)
    return {'books': books, 'q': q, 'enc': enc, 'cash': cash, 'coll': coll, 'shared': False,
            'coll_cash': True, 'stated': stated}


def resupplied(b):
    """A carried book on this path (core change 4, ABS-3).  A FlowBook's tables are the data
    of the path it was computed on: carried to another path (a forward view opening from a run
    on its base path), its receipts, values and expectations after the node would be the base
    path's future.  Rows that carry a ``supply_key`` (their supplier can state them on any
    path) are re-supplied by this path's supplier (``Supplier.resupply(keys)``), keeping their
    stable ids and the price paid; other books are carried as they are."""
    if getattr(b, 'kind', 'legs') != 'flows' or not b.npkg:
        return b
    keys = tuple(c.get('supply_key') for c in b.contracts)
    if any(k is None for k in keys):
        return b
    return assetlib.flowbook.restate(P.Supplier.resupply(keys), b)


def opening_coll():
    """Collateral [NS, C] at the opening: as stated, else the opening derivative MTM."""
    o = opening()
    if o['coll'] is not None:
        return o['coll']
    return pf.coll_matrix(mtm(v0() - 1, True) / P.fxv(v0() - 1)[csa_ccy()], csa_ccy(), C)


def opening_cash():
    """Cash [C] at the opening: free cash plus the cash held as collateral (unless carried)."""
    o = opening()
    if o['coll_cash']:
        return o['cash'] + opening_coll().sum(axis=0)
    return o['cash']


def id_opening():
    """Net opening value (positions + cash - collateral owed) minus the value the spec
    states (0 for a carried state, FromRun)."""
    st = opening()['stated']
    return 0.0 if st is None else value(v0() - 1) - st


# ------------------------------------------------------------------------------ cohorts

def cohort(d):
    """Attached book of cohort d: opening cohorts, purchases at a decision (id t + 1 for the
    leg pool, FLOW_BASE + t + 1 for supplied rows), merged cohorts (MERGE_BASE + t + 1)."""
    op = opening()['books']
    if d in op:
        return op[d]
    if d >= pf.MERGE_BASE:
        return merged(d)['book']
    if d >= mh.FLOW_BASE:
        return decision(d - mh.FLOW_BASE - 1)['flow_book']
    if not is_decision(d - 1):
        return reinvest(d - 1)['book']          # bought by the monthly reinvestment
    return decision(d - 1)['book']


def shared(d):
    """Cohort d is the path's opening book (its unit economics are shared by every run on
    the path)."""
    return d == 0 and opening()['shared']


def cohort_R(d):
    if shared(d):
        return P.opening_R()
    return assetlib.receipts(cohort(d), P.fixings(), 0, horizon)


def val(d, t):
    """Unit values of cohort d at the close of month t."""
    if shared(d):
        return P.opening_val(t)
    return assetlib.values(cohort(d), ctx(t))


def dval(d, t):
    """Derivative-part value per unit of cohort d at close t (every month: margin).  Mode
    'all': from the full valuation; 'selective': derivative legs only."""
    if run_spec().valuation == 'all':
        return val(d, t).pvd
    if shared(d):
        return P.opening_dval(t)
    return mh.dval(cohort(d), Scenarios.set_info(), Universe.csas, ctx(t))


def rval(d, t):
    """Unit values and risk of cohort d at close t (decisions)."""
    if shared(d):
        return P.opening_risk(t)
    return assetlib.value_risk(cohort(d), ctx(t), P.risk_plan(),
                               shocked=lambda j: P.ctx_shock(t, j))


def books(t):
    """Attached books of the cohorts held after month t."""
    return {d: cohort(d) for d in qty(t)}


def vals(t):
    """Unit values at close t of the cohorts held after month t - 1."""
    return {d: val(d, t) for d in qty(t - 1)}


# ------------------------------------------------------------------------------ state

def qty_pre(t):
    """Units after the trades of month t (matured packages dropped), before merging."""
    tr = trades(t)
    bk = {d: cohort(d) for d in set(qty(t - 1)) | set(tr['dq'])}
    return pf.apply(qty(t - 1), tr['dq'], bk, ctx(t).date)


def merge_ids(t):
    """Cohorts folded into one at the end of month t (policy ``run_spec().merge``): at
    decisions, or when more than ``threshold`` cohorts are live.  Leg books only."""
    m = run_spec().merge
    if not m.on:
        return ()
    q = qty_pre(t)
    keep = {d for d in q if cohort(d).kind != 'legs'}
    if m.at_decisions and is_decision(t):
        return tuple(pf.merge_candidates(q, 0, keep))
    if m.threshold > 0:
        return tuple(pf.merge_candidates(q, m.threshold, keep))
    return ()


def merged(d):
    """The merged cohort d = MERGE_BASE + t + 1: book (attached), rowmap [(part, row)] and the
    parts' ids; every package keeps its stable origin id."""
    t = d - pf.MERGE_BASE - 1
    q = qty_pre(t)
    ids = merge_ids(t)
    parts = [(cohort(i), np.nonzero(q[i])[0]) for i in ids]
    (book, rowmap), = assetlib.merge(parts)
    att = assetlib.attach(book, Scenarios.set_info(), Universe.csas, label=f'merged cohort {d}')
    return {'book': att, 'rowmap': rowmap, 'ids': ids}


def qty(t):
    """Units held after month t by cohort."""
    if t == v0() - 1:
        return opening()['q']
    q = qty_pre(t)
    ids = merge_ids(t)
    if not ids:
        return q
    M = pf.MERGE_BASE + t + 1
    rm = merged(M)['rowmap']
    out = {d: u for d, u in q.items() if d not in ids}
    out[M] = np.array([q[ids[i]][row] for i, row in rm])
    return out


def enc(t):
    """Encumbered units per cohort (posted or pledged; not sellable): the opening ones, kept
    while held (v1 posts none during the run)."""
    if t == v0() - 1:
        e = opening()['enc']
        return {d: np.minimum(e[d], np.maximum(opening()['q'][d], 0.0)) for d in e}
    prev = enc(t - 1)
    if not prev:
        return {}
    q = qty(t)
    ids = merge_ids(t)
    out = {d: np.minimum(prev[d], np.maximum(q[d], 0.0)) for d in prev if d in q}
    if ids and any(i in prev for i in ids):
        M = pf.MERGE_BASE + t + 1
        rm = merged(M)['rowmap']
        out[M] = np.minimum(np.array([prev[ids[i]][row] if ids[i] in prev else 0.0
                                      for i, row in rm]), np.maximum(q[M], 0.0))
    return {d: e for d, e in out.items() if np.any(e > 0)}


# ------------------------------------------------------------------------------ cash

def haircut_rates(d, t, on):
    """Haircut rate per package of cohort d in month t on 'receipts' or 'sales' (0.0: none)."""
    hc = run_spec().haircuts
    if hc is None or not hc.any(on):
        return 0.0
    b = cohort(d)
    return hc.apply(haircut_masks(d, on), b.npkg,
                    mh.months_held(b, t, v0() if hc.clock == 'run' else None))


def haircut_masks(d, on):
    """The haircut rules' attribute masks for cohort d (computed once per cohort)."""
    return run_spec().haircuts.masks(cohort(d), on)


def receipts_detail(t):
    """(received by currency, haircut on receipts by currency) in month t."""
    q = qty(t - 1)
    tot = np.zeros(C)
    lost = np.zeros(C)
    for d in q:
        a, l = pf.receipts_ccy(cohort(d), cohort_R(d), q[d], t, C,
                               haircut_rates(d, t, 'receipts'))
        tot = tot + a
        lost = lost + l
    return tot, lost


def receipts(t):
    return receipts_detail(t)[0]


def cash_pre(t):
    return cash(t - 1) * P.acc(t) + receipts(t) - P.liab_payment(t)


def coll_pre(t):
    """Collateral [NS, C] after interest at each CSA's rate, before the margin call."""
    return coll(t - 1) * P.acc(t)[csa_rate_ccy()][:, None]


def mtm(t, after):
    """Derivative MTM per netting set at close t of the positions held before (after=False)
    or after (True) the month's trades (reporting currency)."""
    q = qty(t) if after else qty(t - 1)
    out = np.zeros(NS)
    for d in q:
        out = out + pf.mtm_by_netting(cohort(d), q[d], dval(d, t), NS)
    return out


def coll(t):
    """Collateral held per netting set as cash by currency [NS, C] (> 0: held from the
    counterparty).  v1: cash variation margin, fully collateralised at the model step."""
    if t == v0() - 1:
        return opening_coll()
    return pf.coll_matrix(mtm(t, True) / P.fxv(t)[csa_ccy()], csa_ccy(), C)


def vm(t):
    """Variation margin received in month t per netting set and currency (< 0: paid)."""
    return coll(t) - coll_pre(t)


def call_pre(t):
    """Margin call on unchanged positions per netting set (received > 0), reporting."""
    return mtm(t, False) - coll_pre(t) @ P.fxv(t)


def vm_pre(t):
    """[NS, C] the margin call of month t on the positions held before its trades (cash
    received > 0): collateral reset to their MTM at close t."""
    f = P.fxv(t)[csa_ccy()]
    return pf.coll_matrix(mtm(t, False) / f, csa_ccy(), C) - coll_pre(t)


def cash_call(t):
    """Cash by currency after the month's receipts, liability payment and the margin call on
    the positions held before the trades: what the month's decision (or funding rule) sees."""
    return cash_pre(t) + vm_pre(t).sum(axis=0)


def liquidity_pre(t):
    """Reporting-currency liquidity before trades, after the margin call: reporting cash,
    foreign cash (a foreign CSA's margin included) at the sweep rate."""
    return float(mh.liquidity(cash_call(t), P.fxv(t), REP, param('fx_cost')))


def liquidity_before_call(t):
    """As ``liquidity_pre`` before the month's margin call."""
    return float(mh.liquidity(cash_pre(t), P.fxv(t), REP, param('fx_cost')))


def new_cohorts(t):
    """{cohort id: units} bought at close t: by the decision, or by the monthly reinvestment
    in another month."""
    if not is_decision(t):
        if param('between') == 'reinvest' and len(plan(t).buy_rows):
            return {t + 1: reinvest(t)['units']}
        return {}
    dec = decision(t)
    out = {}
    if dec['book']:
        out[t + 1] = dec['units']
    if dec['flow_book']:
        out[mh.FLOW_BASE + t + 1] = dec['flow_units']
    return out


def held_after_decision(t):
    """Units after the decision's trades at close t (sales and purchases; matured dropped)."""
    pl = decision(t)['plan']
    dq, _, _ = mh.plan_trades(pl, t, new_cohorts(t), cohort, lambda d: val(d, t),
                              lambda d: haircut_rates(d, t, 'sales'), qty(t - 1), C,
                              fx=P.fxv(t), csa_ccy=csa_ccy())
    bk = {d: cohort(d) for d in set(qty(t - 1)) | set(dq)}
    return pf.apply(qty(t - 1), dq, bk, ctx(t).date)


def after_decision(t):
    """(liquidity after the decision's trades at close t and the margin call on the positions
    they leave (reporting; foreign cash at the sweep rate), the foreign cash's value)."""
    pl = decision(t)['plan']
    _, tc, _ = mh.plan_trades(pl, t, new_cohorts(t), cohort, lambda d: val(d, t),
                              lambda d: haircut_rates(d, t, 'sales'), qty(t - 1), C,
                              fx=P.fxv(t), csa_ccy=csa_ccy())
    conv, _ = mh.plan_fx(pl, C, P.fxv(t))
    q = held_after_decision(t)
    m = sum((pf.mtm_by_netting(cohort(d), q[d], dval(d, t), NS) for d in q), np.zeros(NS))
    vm_ = pf.coll_matrix(m / P.fxv(t)[csa_ccy()], csa_ccy(), C) - coll_pre(t)
    c = cash_pre(t) + tc - np.asarray(pl.cost, float) + conv + vm_.sum(axis=0)
    return float(mh.liquidity(c, P.fxv(t), REP, param('fx_cost'))), \
        float(np.abs(np.delete(c * P.fxv(t), REP)).sum())


def liquidity_after_decision(t):
    """Reporting-currency liquidity after the decision's trades at close t and the margin
    call on the positions they leave (the funding rule tops it up)."""
    return after_decision(t)[0]


def sale_haircuts(t):
    return {d: haircut_rates(d, t, 'sales') for d in qty(t - 1)
            if np.any(haircut_rates(d, t, 'sales'))}


def plan(t):
    """The TradePlan of month t.  A decision month: the strategy's plan and, if liquidity
    after it and the month's margin call is still below the cash floor, the funding rule on
    the holdings left (``mh.with_funding``).  Other months: the funding rule if needed."""
    if is_decision(t):
        dp = decision(t)['plan']
        # the inputs the plan was decided on (FW-1, 4d9c8d8: not computed again for the
        # funding below), taken out of the decision's record here so that they are released
        # with this month instead of held for the run's life (+117 MB on W1's LP run); were
        # plan(t) computed again they would be rebuilt from the decision's item
        inp_kept = decision(t).pop('inputs', None)
        # the decision's requirement (second review N1): floor + the buffer of the book the
        # decision ends with (the strategy's post-plan number; the pre-trade one if absent)
        post = float(dp.diagnostics.get('buffer_after', decision(t)['buffer']))
        need = cash_floor(t) + post - liquidity_after_decision(t)
        # the strategy's cash and the model's replay of its trades agree per currency (third
        # review m1: a derivative's value booked in its CSA's currency): repair any real gap
        if need <= 1e-9 * max(cash_floor(t) + post, 1.0):
            return dp
        q = held_after_decision(t)
        q = {d: u for d, u in q.items() if d in qty(t - 1)}
        # third review F1, fourth review m1: each sale gives up its window receipts and its
        # derivative part's change under the worst stress, by which the post-trade buffer
        # rises once the bracket binds -- funding is sized exactly: the bracket's slack after
        # the decision absorbs relief first (``relief_free``), then each pass re-measures the
        # requirement on the book left (the decision's inputs) and sells what is still
        # missing, at most three passes; what remains is ``floor_gap``
        cashflow = param('buffer_method') in ('cashflow', 'stress')
        inp = inp_kept if inp_kept is not None else Decision[t].inputs()
        h = inp.held
        combined = dp
        pb0 = dec.post_buffer(inp, *dec.post_units(inp, dp))
        raised = 0.0
        for _pass in range(3):
            relief, free = None, 0.0
            if cashflow and h is not None and h.n:
                qh, qc = dec.post_units(inp, combined)
                free, k = dec.post_bracket(inp, qh, qc)
                wcf_ = (np.asarray(h.wcf, float) if inp.window is not None
                        else np.zeros(h.n))
                r_unit = wcf_ + (np.asarray(h.dvd, float)[:, k] if k is not None else 0.0)
                relief = {}
                for i, (c_, w_) in enumerate(zip(h.cohort, h.row)):
                    if int(c_) in q:
                        relief.setdefault(int(c_), np.zeros(cohort(int(c_)).npkg))[int(w_)] = r_unit[i]
            fp = strategy().fund(q, enc(t - 1), books(t - 1), vals(t), need, sale_haircuts(t),
                                 t, C, REP, relief=relief, fx=P.fxv(t), ctx=ctx(t),
                                 relief_free=free)
            mh.check_fund(fp, fund_where(t), strategy(), qty(t - 1), books(t - 1), vals(t),
                          P.fxv(t), t, ctx(t), C, REP)
            if not len(fp.sell_units):
                break
            combined = mh.with_funding(combined, fp)
            raised += float(fp.diagnostics.get('proceeds', fp.diagnostics.get('raised', 0.0)))
            for c_, w_, d_ in zip(fp.sell_cohort, fp.sell_row, fp.sell_dq):
                q[int(c_)] = q[int(c_)].copy()
                q[int(c_)][int(w_)] += d_
            pb = dec.post_buffer(inp, *dec.post_units(inp, combined))
            need = cash_floor(t) + post + (pb - pb0) - (liquidity_after_decision(t) + raised)
            if need <= 1e-9 * max(cash_floor(t) + post, 1.0):
                break
        return combined
    need = funding_need(t)
    if need <= 0:
        if param('between') == 'reinvest':
            return reinvest(t)['plan']
        return pf.empty_plan(t, C, status='none', method='none')
    fp = strategy().fund(qty(t - 1), enc(t - 1), books(t - 1), vals(t), need,
                         sale_haircuts(t), t, C, REP, fx=P.fxv(t), ctx=ctx(t))
    return mh.check_fund(fp, fund_where(t), strategy(), qty(t - 1), books(t - 1), vals(t),
                         P.fxv(t), t, ctx(t), C, REP)


def fund_where(t):
    """How an error in month t's funding plan names it."""
    return (f'strategy {strategy().kind!r}, run {trial_id()} ({run_spec().label}), funding '
            f'plan at month {t}')


# ------------------------------------------------------------------------------ SAA, reinvestment

def bucket_keys(d, t):
    """SAA bucket of each package of cohort d at close t (``saa_attrs``, ``saa_edges``)."""
    return pf.saa.bucket_keys(cohort(d), ctx(t).date, tuple(param('saa_edges')),
                              tuple(param('saa_attrs')))


def saa(dm):
    """The SAA stored at the decision of close dm: the post-trade allocation of the
    cash-instrument value by bucket (weights; cash excluded).  Read by the months up to the
    next decision (no look-ahead)."""
    q = qty(dm)
    return pf.saa.weights([(bucket_keys(d, dm), val(d, dm).pvc, q[d]) for d in q])


def cash_target(t):
    """Target liquidity of a reinvestment month (owner: the buffer is the target cash): the
    operating cash (``cash_floor``) plus the buffer on a rolling window (``target_buffer``)."""
    return cash_floor(t) + target_buffer(t)


def target_buffer(t):
    """The buffer in the reinvestment target at close t (owner: the buffer is the target cash,
    on a rolling window), recomputed every month on the positions held before the month's
    trades: the window's cash flows and the stressed change of the derivatives' value at the
    month (the derivative legs revalued under the named stresses).  Methods other than
    'cashflow': the buffer held since the latest decision.

    ``reinvest_target='next_decision'`` (default; fourth review M2): the same requirement
    function -- the decision's floor + buffer on the book held -- evaluated with this month's
    information for every month u up to the next decision: the cash needed now so that the
    requirement at u is met by the cash held plus the flows expected before u,
    ``max_k [bracket(cf[k:k+H]) - sum cf[:k]]`` (k = 0: this month's buffer).  The window
    rolling onto liability payments before the next decision no longer leaves the
    reinvestment to spend cash the decision then raises by selling what it bought.
    'current': this month's buffer only (the earlier target).  'at_next_decision' (fifth
    review F5, a setting; sixth check m3): this month's buffer, the requirement at the next
    decision date as projected now, ``bracket(cf[K:K+H]) - sum cf[:K]`` with K the months to
    it, and between them the floor only, ``-sum cf[:k]`` -- not the buffer of each month
    between, which is ordinary cash under policy B."""
    if param('buffer_method') != 'cashflow':
        return held_buffer(t)
    how = param('reinvest_target')
    if how == 'current':
        return buffer_on(t, False)
    if how not in ('next_decision', 'at_next_decision'):
        raise ValueError("reinvest_target must be 'next_decision', 'at_next_decision' or "
                         f"'current', not {how!r}")
    H = param('buffer_months')
    nd = run_spec().next_decision(t)
    K = max(0, min(nd - t, receipts_months() - H)) if nd >= 0 else 0
    if K == 0:
        return buffer_on(t, False)
    cf = cf_extended(t, H + K)
    sc = stressed_change(t, False)
    br = lambda k: pf.buffers.bracket(cf[k:k + H], sc, param('buffer_mode'),
                                      param('buffer_cap_gains')) - float(cf[:k].sum())
    if how == 'next_decision':
        need = [br(k) for k in range(K + 1)]
    else:
        # this month's rolling-window buffer (the owner's rule), the requirement at the next
        # decision date, and between them the floor alone (no flows may take the cash below
        # it): sixth check m3 -- the term K alone fell below the owner's rule, and reinvested
        # cash the next months then sold for the floor
        need = [br(0), br(K)] + [-float(cf[:k].sum()) for k in range(1, K)]
    return float(max(max(need), 0.0))


def receipts_months():
    """Months of expected receipts computed per cohort: the buffer's window, plus one
    decision interval where the run reinvests monthly (the reserve to the next decision)."""
    H = param('buffer_months')
    if param('between') == 'reinvest' and param('reinvest_target') in ('next_decision',
                                                                       'at_next_decision'):
        return H + run_spec().decision_every
    return H


def cf_extended(t, n):
    """[n]: the expected cash flow of each of the n months after close t (reporting):
    receipts of the positions held before the month's trades less the liability payments
    expected at the latest valuation close (the window's flows, ``buffer_cf``, extended)."""
    q = qty(t - 1)
    f = P.fxv(t)
    cum = np.zeros(n)
    for d in q:
        cum = cum + np.einsum('p,pch,c->h', q[d], expected_receipts(d, t)[:, :, :n], f)
    rec = np.diff(np.concatenate([[0.0], cum]))
    c = floor_close(t)
    fl = P.Liabilities.expected_flows(c)
    liab = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - c, t - c + n)])
    return rec - liab * f[REP]


def reinvest_pool(t):
    """The month's small pool: per SAA bucket the median-term row of each of the
    ``reinvest_issuers`` issuers with the most room under the issuer limit on the current
    holdings (exempt issuers first; second review N2) of the latest decision's candidate
    template (derivative-only packages only with ``reinvest_derivatives``), repriced to par
    on this month's market -- not the decision's full pool.  ``reinvest_source='decision'``
    (fourth round): the rows the latest decision bought instead.  Struck like the decision's
    pool."""
    tpl = Universe.template(last_decision(t))
    keys = pf.saa.bucket_keys(tpl, ctx(t).date, tuple(param('saa_edges')), tuple(param('saa_attrs')))
    ok = mh.eligible(tpl, param('eligible'))
    if not param('reinvest_derivatives'):
        ok &= np.array([not tpl.lg_deriv[tpl.pk_leg[tpl.pk_lo[p]:tpl.pk_lo[p + 1]]].all()
                        for p in range(tpl.npkg)], dtype=bool)
    iss = [c.get('issuer') for c in tpl.contracts]
    inv, base = holdings_by_label(t)
    lims = mh.named_limits(param('limits'), Universe.codes)   # keys as names (fifth review F8)
    room = {n: pf.saa.limit_caps(lims, 'issuer', n, base) - inv['issuer'].get(n, 0.0)
            for n in set(map(str, iss))}
    src = param('reinvest_source')
    if src not in ('saa', 'decision', 'hybrid'):
        raise ValueError(f"reinvest_source must be 'saa', 'decision' or 'hybrid', not {src!r}")
    rows = np.zeros(0, np.int64)
    if src in ('decision', 'hybrid'):
        # the latest decision's own purchases (the instruments it chose), repriced -- the
        # pool rows it bought, eligible ones only (fourth round)
        dp = decision(last_decision(t))['plan']
        br = np.unique(np.asarray(dp.buy_rows, np.int64))
        br = br[br < tpl.npkg]
        rows = br[ok[br]]
    if src == 'saa' or not len(rows) or src == 'hybrid':
        rep_rows = pf.saa.representatives(keys, tpl.pk_last_pay, ok, 1, issuer=iss,
                                          issuers=param('reinvest_issuers'), room=room)
        # 'hybrid': the SAA representatives after the decision's rows (what the clips leave)
        rows = np.concatenate([rows, np.setdiff1d(rep_rows, rows)]).astype(np.int64)
    if not len(rows):
        return 0
    # struck like the decision's pool (fourth round): a package's derivative part worth
    # -its bid-offer at mid, posted as margin
    return mh.struck_pool(assetlib.take(tpl, rows), ctx(t), Scenarios.set_info(), Universe.csas,
                          Universe.par_rates, param('swap_cost_bp_yr'), param('fx_cost'),
                          param('xccy_cost_bp_yr'))[0]


def reinvest_pool_ndec(t):
    """'hybrid' reinvestment: how many of ``reinvest_pool(t)``'s rows (the first) are the
    latest decision's own purchases."""
    if param('reinvest_source') != 'hybrid':
        return 0
    tpl = Universe.template(last_decision(t))
    ok = mh.eligible(tpl, param('eligible'))
    if not param('reinvest_derivatives'):
        ok &= np.array([not tpl.lg_deriv[tpl.pk_leg[tpl.pk_lo[p]:tpl.pk_lo[p + 1]]].all()
                        for p in range(tpl.npkg)], dtype=bool)
    br = np.unique(np.asarray(decision(last_decision(t))['plan'].buy_rows, np.int64))
    br = br[br < tpl.npkg]
    return int(ok[br].sum())


def reinvest(t):
    """Monthly reinvestment in a month without a decision (strategy parameter
    ``between='reinvest'``): liquidity above ``cash_target`` (beyond ``reinvest_tol`` x the
    target and ``reinvest_min_ticket``) is bought in the SAA proportions of the latest
    decision from ``reinvest_pool``.  {'plan', 'book' (the new cohort t + 1, or 0), 'units'}."""
    empty = {'plan': pf.empty_plan(t, C, status='none', method='none'), 'book': 0,
             'units': np.zeros(0)}
    d = last_decision(t)
    if d < 0:
        return empty
    tgt = cash_target(t)
    excess = liquidity_pre(t) - tgt
    if excess <= max(param('reinvest_min_ticket'), param('reinvest_tol') * tgt):
        return empty
    pool = reinvest_pool(t)
    if isinstance(pool, int):
        return empty
    v = assetlib.values(pool, ctx(t))
    f = P.fxv(t)
    keys = pf.saa.bucket_keys(pool, ctx(t).date, tuple(param('saa_edges')), tuple(param('saa_attrs')))
    inv, base = holdings_by_label(t)
    labels = {a: [c.get(a) for c in pool.contracts] for a in ('issuer', 'rating', 'sector')}
    # priced at the cash part's value with its half-spread as the fee; a package's derivative
    # part (struck: worth -its bid-offer) posts that bid-offer as margin (fourth round)
    hd = np.asarray(pool.book.pk_has_deriv, bool)
    posting = np.where(hd, np.maximum(-np.asarray(v.pvd, float), 0.0), 0.0)
    # the core's half-spreads (tenth check MAJOR-1(c): the base class's, also for a strategy
    # that overrides them -- the price of a purchase is not the strategy's)
    costs = pf.strategy.Strategy.half_spreads(strategy(), {0: pool}, (0,))[0]
    nd = reinvest_pool_ndec(t)            # 0 unless 'hybrid'

    def one(amount, ok_rows, held_inv, cash):
        return strategy().reinvest(t, amount, saa(d), keys, v.pvc, v.pvc / f[pool.pk_ccy],
                                   pool.pk_ccy, ok_rows, C, REP, last_pay=pool.book.pk_last_pay,
                                   labels=labels, held_inv=held_inv, base=base, fx=f, cash=cash,
                                   costs=costs, posting=posting, codes=Universe.codes)
    if param('reinvest_source') == 'hybrid':
        # fourth round: the latest decision's purchases first; what their clips leave
        # unplaced buys the SAA representatives (limits on the holdings after the first pass)
        first = np.arange(pool.npkg) < nd
        p1 = one(excess, first, inv, cash_call(t))
        left = p1.diagnostics['unplaced']
        if left > max(param('reinvest_min_ticket'), 0.0) and (~first).any():
            inv2 = {a: dict(x) for a, x in inv.items()}
            for r_, u_ in zip(p1.buy_rows, p1.buy_units):
                for a, names in labels.items():
                    inv2.setdefault(a, {})
                    inv2[a][names[r_]] = inv2[a].get(names[r_], 0.0) + u_ * float(v.pvc[r_])
            p2 = one(left, ~first, inv2, cash_call(t) + np.asarray(p1.cash_delta, float))
            pl = mh.merge_reinvest(p1, p2, f)
        else:
            pl = p1
    else:
        pl = one(excess, np.ones(pool.npkg, dtype=bool), inv, cash_call(t))
    # tenth check m-5, MAJOR-1(c): the plan's rows are the pool's, its cost the core's
    where = (f'strategy {strategy().kind!r}, run {trial_id()} ({run_spec().label}), '
             f'reinvestment plan at month {t}')
    pf.plancheck.check_shapes(pl, C, where)
    pf.plancheck.check_buy_rows(pl, pool.npkg, where)
    pf.plancheck.check_cost(pl, mh.core_buy_cost(pl, v.pvc, costs, C, REP), C, where)
    if not len(pl.buy_rows):
        return dict(empty, plan=pl)
    b = assetlib.take(pool, pl.buy_rows).with_origin(t + 1).with_cost(v.pv[pl.buy_rows])
    att = assetlib.attach(b, Scenarios.set_info(), Universe.csas, label=f'reinvested {t + 1}')
    return {'plan': pl, 'book': att, 'units': np.asarray(pl.buy_units, float)}


def holdings_by_label(t):
    """({attr: {name: invested value}}, assets) of the positions held before month t's
    trades at close t (reporting): the cash-instrument value by issuer / rating / sector name
    (the mandate's limit attributes) and the mandate's base -- that value plus liquidity."""
    q = qty(t - 1)
    inv = {a: {} for a in ('issuer', 'rating', 'sector')}
    tot = 0.0
    for d in q:
        b = cohort(d)
        x = np.maximum(q[d], 0.0) * np.maximum(val(d, t).pvc, 0.0)
        con = b.contracts
        for a in ('issuer', 'rating', 'sector'):
            dd = inv[a]
            for p in np.nonzero(x)[0]:
                nm = con[p].get(a) if p < len(con) else None
                dd[nm] = dd.get(nm, 0.0) + float(x[p])
        tot += float(x.sum())
    return inv, tot + liquidity_pre(t)


def limit_breaches(t):
    """{'attr:name': share} of the mandate's limits breached after month t (third review m3,
    fourth review m7): every ``Limit`` of the strategy -- issuer, rating, sector, currency --
    its maximum shares (``'attr:name'``) and its minimum shares (``'attr:name:min'``), on the
    mandate's base (the cash-instrument value at market + cash at spot, as the decision's
    limit rows read it).  Reported, never sold for (between decisions they arise from drift:
    the base shrinks with liability outflows; the next decision rebalances).  Keys are matched
    as the constraint builder codes them (fifth review F8): a limit may name its keys ('BBB')
    or give their codes (4); both sides are coded (``mh.limit_key``), the label is the name.
    Valued months only (empty otherwise)."""
    if not valued(t):
        return {}
    q = qty(t)
    lims = tuple(param('limits'))
    attrs = sorted({lim.attr for lim in lims})
    inv = {a: {} for a in attrs}
    tot = 0.0
    for d in q:
        b = cohort(d)
        con = b.contracts
        ccy = np.asarray(b.pk_ccy)
        x = np.asarray(q[d], float) * np.asarray(val(d, t).pvc, float)
        tot += float(x.sum())
        for a in attrs:
            dd = inv[a]
            for p in np.nonzero(x)[0]:
                nm = int(ccy[p]) if a == 'ccy' else (con[p].get(a) if p < len(con) else None)
                nm = mh.limit_key(a, nm, Universe.codes)
                dd[nm] = dd.get(nm, 0.0) + float(x[p])
    base = tot + float(cash(t) @ P.fxv(t))
    out = {}
    if base <= 0:
        return out
    for lim in lims:
        dd = inv.get(lim.attr, {})
        cd = Universe.codes
        keyed = {mh.limit_key(lim.attr, k, cd): (lo, hi) for k, lo, hi in lim.per_key}
        exempt = {mh.limit_key(lim.attr, k, cd) for k in lim.exempt}
        names = set(dd) | set(keyed)
        for nm in sorted(names, key=repr):
            if nm is None or nm in exempt:
                continue
            lo, hi = keyed.get(nm, (lim.min_share, lim.max_share))
            if nm not in keyed and lim.per_key and lim.max_share == float('inf') \
                    and lim.min_share <= 0:
                continue                      # only the listed labels
            v = dd.get(nm, 0.0)
            lb = mh.limit_label(lim.attr, nm, cd)
            if v > hi * base * (1 + 1e-9):
                out[f'{lim.attr}:{lb}'] = v / base
            if lo > 0 and v < lo * base * (1 - 1e-9):
                out[f'{lim.attr}:{lb}:min'] = v / base
    return out


def saa_drift(t):
    """Drift of the allocation after month t from the latest decision's SAA (half the L1
    distance of the bucket weights; a read-back: it values the book)."""
    d = last_decision(t)
    if d < 0:
        return 0.0
    q = qty(t)
    cur = pf.saa.weights([(bucket_keys(d_, t), val(d_, t).pvc, q[d_]) for d_ in q])
    return pf.saa.drift(saa(d), cur)


def trades(t):
    """The month's trades applied: dq by cohort (sales and the new cohorts), trade cash by
    currency (legs at value, sale proceeds less haircut), FX conversions, costs, sweep."""
    pl = plan(t)
    # ninth check M2: every plan (decision, funding, reinvestment) against the run's holdings
    pf.check_applied(pl, qty(t - 1), enc(t - 1), new_cohorts(t), C,
                     f'strategy {strategy().kind!r}, run {trial_id()} ({run_spec().label}), '
                     f'{pl.method} plan at month {t}', fx=P.fxv(t), fx_cost=param('fx_cost'))
    dq, tc, hl = mh.plan_trades(pl, t, new_cohorts(t), cohort, lambda d: val(d, t),
                                lambda d: haircut_rates(d, t, 'sales'), qty(t - 1), C,
                              fx=P.fxv(t), csa_ccy=csa_ccy())
    cost = np.asarray(pl.cost, float)
    tc = tc - cost
    conv, fxc = mh.plan_fx(pl, C, P.fxv(t))
    # the bid-offer of derivatives bought at off-mid terms (derivative-only packages and
    # packages' derivative parts): their day-one value at mid (-entry), lost in value at the
    # trade, posted through the margin (third review; fourth round)
    entry = 0.0
    for d, u in new_cohorts(t).items():
        b = cohort(d)
        hd = np.asarray(getattr(getattr(b, 'book', b), 'pk_has_deriv', np.zeros(0)), bool)
        if hd.any():
            entry -= float(np.asarray(u, float)[hd] @ val(d, t).pvd[hd])
    return {'dq': dq, 'trade_cash': tc, 'haircut': hl, 'conv': conv, 'cost': cost,
            'cost_rep': float(cost @ P.fxv(t)) + fxc + entry, 'entry_cost': entry,
            'cash': tc + conv, 'plan': pl}


def sweep(t):
    """Foreign cash swept to the reporting currency at the end of month t (policy
    ``sweep``), AFTER the variation margin: a margin call in a CSA's foreign currency is
    met from the swept reporting cash at one FX cost (review finding 5).  Returns (change of
    cash by currency, FX cost in reporting currency)."""
    out = np.zeros(C)
    fxc = 0.0
    if not Strategy.defaults['sweep']:
        return out, fxc
    pre = cash_pre(t) + trades(t)['cash'] + vm(t).sum(axis=0)
    f = P.fxv(t)
    for k in range(C):
        if k != REP and pre[k] != 0.0:
            ck, c1 = pf.fx_convert(pre[k], k, REP, f[k], param('fx_cost'), C)
            out = out + ck
            fxc += c1
    return out, fxc


def cash(t):
    """Cash by currency after month t."""
    if t == v0() - 1:
        return opening_cash()
    return cash_pre(t) + trades(t)['cash'] + vm(t).sum(axis=0) + sweep(t)[0]


def shortfall(t):
    """Borrowing needed at the end of month t (never hidden), reporting currency."""
    return float(np.maximum(0.0, -cash(t)) @ P.fxv(t))


# ------------------------------------------------------------------------------ decisions

def decision(t):
    """The decision at close t, read from the child ``Decision[t]`` and then released (in a
    run evaluated through collect; a run inspected directly keeps it)."""
    D = Decision[t]
    pl = D.plan()
    out = {'plan': pl, 'book': D.new_cohort(), 'units': D.new_units(),
           'flow_book': D.new_flow_cohort(), 'flow_units': D.new_flow_units(),
           'buffer': D.buffer(), 'floor': D.floor(), 'n_offered': D.n_offered(),
           'gap_pre': D.gap_pre(), 'gap_post': D.gap_post(),
           'reinvest_sold': mh.reinvested_sold(D.inputs(), pl, reinvest_born(t)),
           # the inputs the plan was decided on (computed above in any case), for the
           # funding after the decision in ``plan(t)``: read from the released item, they
           # were computed again -- the pool priced, the unit tables built twice (FW-1)
           'inputs': D.inputs()}
    try:
        del Decision[t]
    except TypeError:          # a Direct item (inspection): kept
        pass
    return out


def reinvest_born(t):
    """The cohorts the monthly reinvestment bought since the decision before t (cohort u + 1
    of each reinvesting month u)."""
    if param('between') != 'reinvest':
        return frozenset()
    d = last_decision(t - 1)
    out = set()
    for u in range(max(d + 1, v0()), t):
        if not is_decision(u):
            pl = plan(u)
            if pl.method == 'reinvest' and len(pl.buy_rows):
                out.add(u + 1)
    return frozenset(out)


def reinvest_sold(t):
    """At a decision month (sixth check m4; reporting currency): ``reinvested`` -- what the
    monthly reinvestment spent since the previous decision; ``sold`` -- the value of those
    units this decision sold; ``forced`` -- the part of it within the decision's forced sales,
    min(sold, forced sales); ``forced_need``.  Zeros in other months."""
    if not is_decision(t):
        return {'reinvested': 0.0, 'sold': 0.0, 'forced': 0.0, 'forced_need': 0.0}
    d = last_decision(t - 1)
    spent = 0.0
    if param('between') == 'reinvest':
        for u in range(max(d + 1, v0()), t):
            if not is_decision(u):
                pl = plan(u)
                if pl.method == 'reinvest':
                    spent += float(pl.diagnostics.get('spent', 0.0))
    out = decision(t)
    tv = out['plan'].diagnostics.get('turnover', {})
    sold = float(out['reinvest_sold'])
    return {'reinvested': spent, 'sold': sold,
            'forced': min(sold, float(tv.get('forced_sales', 0.0))),
            'forced_need': float(tv.get('forced_need', 0.0))}


def kr_gap_left(t):
    """{'currency:key': risk} the rule's key-rate overlay left beyond its band at the decision
    of month t (the derivative notional limit, the margin room, no swap at the key; sixth
    check: in a model output, not only in the plan's diagnostics); empty otherwise."""
    if not is_decision(t):
        return {}
    k = decision(t)['plan'].diagnostics.get('kr_rebalance', {})
    return dict(k.get('gap_left', {}))


def decision_index(t):
    """Index of the decision at close t within the run (0 for the first): the ``k`` of the
    strategy's selection policy ``use_optimiser(trial, k, as_of)``."""
    return run_spec().decisions_before(t)


def trial_id():
    """The run's id for the selection policy (its ``trial``): ``r`` in ``Path[s].Run[r]``; a
    Space derived by ``build.derive_run`` (``Trial[b]``) returns its own item key."""
    return r


def last_decision(t):
    """The latest decision month at or before t (-1: none since the opening)."""
    return run_spec().last_decision(t)


def held_buffer(t):
    """The margin buffer kept between decisions: the buffer policy applied to the positions
    held after the latest decision (0 before the first decision unless ``buffer_at_open``)."""
    d = last_decision(t)
    if d < 0:
        return buffer_after(v0() - 1) if param('buffer_at_open') else 0.0
    return buffer_after(d)


def funding_need(t):
    """Liquidity the funding rule raises in a month without a decision.  Buffer use between
    decisions (strategy parameter ``buffer_use``; owner, 2026-12-02):

    * ``'cash'`` (default, option B): the buffer sized at a decision is ordinary cash until
      the next decision rebuilds it -- one liquidity measure, one floor: sell only when
      liquidity after the month's flows and margin call is below the cash floor;
    * ``'margin'``: the buffer is reserved for margin calls -- liability payments and receipts
      must leave the held buffer intact (cash floor + buffer, before the call); the call
      itself may draw on it but never leaves liquidity below the cash floor.

    No buffer at all is ``buffer_method='none'``."""
    fl = cash_floor(t)
    use = param('buffer_use')
    if use == 'cash':
        return fl - liquidity_pre(t)
    if use == 'margin':
        return max(fl + held_buffer(t) - liquidity_before_call(t), fl - liquidity_pre(t))
    raise ValueError(f"buffer_use must be 'cash' or 'margin', not {use!r}")


def stress_dmtm(t, after=False):
    """[S, NS]: change of the derivative MTM per netting set under each named stress
    (revaluation: rates, FX and spreads together), positions held before the decision at
    close t (``after``: held after month t)."""
    q = qty(t) if after else qty(t - 1)
    js = [Scenarios.shock_index(n) for n in param('stresses')]
    out = np.zeros((len(js), NS))
    for k, j in enumerate(js):
        r = stress_fx_ratio(t, j)[csa_ccy()]
        for d in q:
            base = dval(d, t)
            st = mh.dval(cohort(d), Scenarios.set_info(), Universe.csas, P.ctx_shock(t, j))
            out[k] = out[k] + (pf.mtm_by_netting(cohort(d), q[d], st, NS)
                               - pf.mtm_by_netting(cohort(d), q[d], base, NS) * r)
    return out


def stress_fx_ratio(t, j):
    """[C]: each currency's FX rate under stress j at close t over today's (second review N7).
    The margin call of a CSA in currency c is the change of the value IN c, paid at the
    stressed rate: ``(V_s / fx_s - V / fx) x fx_s = V_s - V x fx_s / fx`` (reporting) -- the
    translation of the existing value, ``V (fx_s / fx - 1)``, is not a cash flow."""
    c0, cs = ctx(t), P.ctx_shock(t, j)
    return np.array([cs.fx_today(k) / c0.fx_today(k) for k in range(C)])


def linear_dmtm(t, sign, after=False):
    """[NS]: the linear estimate -- parallel risk columns times ``stress_bp`` -- on the
    positions held before the decision (setting)."""
    q = qty(t) if after else qty(t - 1)
    out = np.zeros(NS)
    cols = [Scenarios.shock_index(f'par.{c}') for c in Scenarios.set_info().currencies]
    for d in q:
        k = rval(d, t).pkd
        for j in cols:
            out = out + pf.mtm_by_netting(cohort(d), q[d], k[:, j], NS) * (sign * param('stress_bp'))
    return out


def buffer(t):
    """Liquidity buffer for margin calls (policy Cell): the worst named stress revalued
    (default) or the linear estimate times a multiplier (setting), netted across agreements
    (default) or gross (setting)."""
    return buffer_on(t, False)


def buffer_after(t):
    """The buffer policy on the positions held after month t."""
    return buffer_on(t, True)


def buffer_on(t, after):
    """The buffer above the cash floor at close t, on the positions held before
    (``after=False``) or after the month's trades.  ``buffer_method`` (owner, 2026-12-02):

    * ``'cashflow'`` (default): ``max(0, -[sum of the window's expected asset / liability
      cash flows (``buffer_cf``) + the worst change of the derivatives' value under an
      instantaneous named stress at t])`` -- the cash flows and the stressed value change
      offset before the single floor, a gain under every stress reducing the buffer (owner,
      2026-12-02; ``buffer_cap_gains=True`` counts a gain as 0); ``buffer_mode`` 'net' / 'gross' across netting sets;
      ``buffer_margin`` 'stress' (the named stresses revalued, default), 'linear' (the parallel
      estimate x ``buffer_mult``) or 'none'.  The owner's whole buffer is this plus the
      operating cash (the cash floor, ``cash_floor``);
    * ``'stress'`` / ``'linear'``: the instantaneous stressed margin call alone (the earlier
      default); ``'none'``."""
    method = param('buffer_method')
    mode = param('buffer_mode')
    if method == 'none':
        return 0.0
    if method == 'cashflow':
        return pf.buffers.bracket(buffer_cf(t, after), stressed_change(t, after), mode,
                                  param('buffer_cap_gains'))
    if method == 'stress':
        return pf.buffer(stress_dmtm(t, after), mode)
    if method == 'linear':
        return param('buffer_mult') * max(pf.buffer(linear_dmtm(t, 1, after), mode),
                                          pf.buffer(linear_dmtm(t, -1, after), mode))
    raise ValueError(f'unknown buffer method {method!r}')


def stressed_change(t, after):
    """[S, NS]: the change of the derivatives' value per netting set under each named stress
    at close t (``buffer_margin='stress'``: ``stress_dmtm``) or the parallel estimate x
    ``buffer_mult`` both ways ('linear'); none: no rows."""
    how = param('buffer_margin')
    if how == 'stress':
        return stress_dmtm(t, after)
    if how == 'linear':
        return param('buffer_mult') * np.vstack([linear_dmtm(t, 1, after), linear_dmtm(t, -1, after)])
    if how == 'none':
        return np.zeros((0, NS))
    raise ValueError(f'unknown buffer_margin {how!r}')


def expected_receipts(d, t):
    """Receipts expected from the assets of cohort d -- its non-derivative legs -- in each
    month after close t, by currency: [npkg, C, H] cumulative (floating coupons
    forward-projected, supplied rows' expectations as of the node).  Derivative settlements
    are not included (owner)."""
    edges = np.arange(1, receipts_months() + 1)
    lad = dec.expected_ladder(cohort(d), ctx(t), edges, C)
    dv = deriv_cohort(d)
    if not isinstance(dv, int):
        lad = lad - dec.expected_ladder(dv, ctx(t), edges, C)
    return lad


def buffer_cf(t, after):
    """Expected cash flow of each month of the window after close t (reporting; receipts > 0):
    the assets' expected receipts less the liability payments expected at the latest valuation
    close <= t, shifted to the window.  Unshocked: the stress acts on the derivatives' value
    only."""
    H = param('buffer_months')
    q = qty(t) if after else qty(t - 1)
    f = P.fxv(t)
    cum = np.zeros(H)
    for d in q:
        cum = cum + np.einsum('p,pch,c->h', q[d], expected_receipts(d, t)[:, :, :H], f)
    rec = np.diff(np.concatenate([[0.0], cum]))
    return rec - liab_window(t)


def liab_window(t):
    """[H]: the liability payments expected in each month of the buffer's window after close
    t (reporting): the product model's expected flows at the latest valuation close <= t,
    shifted to the window."""
    H = param('buffer_months')
    c = floor_close(t)
    fl = P.Liabilities.expected_flows(c)
    liab = np.array([fl[k] if 0 <= k < len(fl) else 0.0 for k in range(t - c, t - c + H)])
    return liab * P.fxv(t)[REP]


def window_receipts(d, t):
    """[npkg]: each unit of cohort d's expected receipts over the whole buffer window after
    close t (reporting; non-derivative legs) -- the decision's per-unit ``wcf``."""
    return expected_receipts(d, t)[:, :, param('buffer_months') - 1] @ P.fxv(t)


def deriv_cohort(d):
    """Cohort d's derivative legs as an attached book (0: none)."""
    b = cohort(d)
    if b.kind != 'legs' or not np.any(b.book.pk_has_deriv):
        return 0
    dv = b.deriv_view()
    if dv is None or dv.nleg == 0:
        return 0
    return assetlib.attach(dv, Scenarios.set_info(), Universe.csas, label=f'derivatives {d}')


def operating_base(t):
    """The operating cash's base at close t: the TOTAL portfolio value (owner, 2026-12-02),
    ``value_pre(t)`` -- after the month's flows, before its trades:

    * the positions at market value: cash instruments and the derivatives' MTM;
    * cash in every currency at spot -- cash collateral received included, as it sits in cash;
    * less the collateral held (owed back to the counterparty; posted collateral, < 0, is a
      claim and adds back).

    Each item counts once: the month's margin call moves cash and collateral equally and leaves
    the total unchanged.  ``operating_base`` setting: 'current' (default; second review N5) --
    the total of the month, every month (under selective valuation this values the book
    monthly, so selective and full valuation give the same run); 'decision' -- the total at a
    decision, held until the next one (the value after its trades; before the first decision
    the opening value): for a selective-valuation run that must not value the book monthly.
    'auto': 'current' under ``valuation='all'``, 'decision' under selective valuation."""
    how = param('operating_base')
    if how == 'auto':
        how = 'current' if run_spec().valuation == 'all' else 'decision'
    if how == 'current' or is_decision(t):
        return value_pre(t)
    if how != 'decision':
        raise ValueError(f"operating_base must be 'auto', 'current' or 'decision', not {how!r}")
    d = last_decision(t)
    return value(d) if d >= 0 else value(v0() - 1)


def cash_floor(t):
    """THE cash floor (reporting currency, excluding the margin buffer), one definition for
    decisions (``DecisionInputs.floor``), the funding rule after a decision and funding
    months: the operating cash, ``max(min_cash, operating_cash x operating_base(t))`` (owner,
    2026-12-02: 2% of the total portfolio, cash included, by default; it replaces the earlier
    ``cash_floor_ratio`` x liability value and ``reinvest_cash_share`` x assets)."""
    return max(param('min_cash'), param('operating_cash') * operating_base(t))


def floor_close(t):
    """The latest liability valuation close at or before month t."""
    return max(c for c in closes if c <= t)


# ------------------------------------------------------------------------------ read-backs

def valued(t):
    """Cash instruments are valued at close t: always in mode 'all'; in 'selective' only in
    months with sales, at decisions and at report months."""
    if run_spec().valuation == 'all' or is_decision(t) or t in run_spec().report_months:
        return True
    if t == v0() - 1:
        return True
    return len(plan(t).sell_units) > 0


def mv(t):
    """Market value of positions after month t: total, cash-instrument, derivative."""
    q = qty(t)
    tot = np.zeros(3)
    for d in q:
        v = val(d, t)
        tot = tot + np.array([q[d] @ v.pv, q[d] @ v.pvc, q[d] @ v.pvd])
    return tot


def value(t):
    """Total value after month t: cash + positions - collateral held (reporting); NaN in a
    month the selective mode does not value."""
    if not valued(t):
        return float('nan')
    f = P.fxv(t)
    return float(cash(t) @ f + mv(t)[0] - (coll(t) @ f).sum())


def value_pre(t):
    q = qty(t - 1)
    f = P.fxv(t)
    tot = float(cash_pre(t) @ f - (coll_pre(t) @ f).sum())
    for d in q:
        tot += float(q[d] @ val(d, t).pv)
    return tot


def position(t):
    """The state after month t as a plain dict (books unattached, units, encumbered, cash,
    collateral): what a run started from this one reads (``FromRun``)."""
    return {'books': {d: cohort(d).book for d in qty(t)}, 'q': dict(qty(t)),
            'enc': dict(enc(t)), 'cash': np.array(cash(t)), 'coll': np.array(coll(t))}


def live_packages(t):
    return int(sum(int((u != 0).sum()) for u in qty(t).values()))


def live_flows(t):
    date = ctx(t).date
    return int(sum(cohort(d).live_flows(date) for d in qty(t)))


# ------------------------------------------------------------------------------ identities

def id_cash(t):
    """Bookkeeping recomposition (not an independent check: it adds back the run's own
    conversions, costs and change of collateral): cash by currency from receipts, payments,
    leg values of trades, haircuts, costs, conversions and the change of collateral.  The
    independent check is ``model/replay.py``, which recomputes margin and collateral."""
    tr = trades(t)
    tc = np.zeros(C)
    cc = csa_ccy()
    for d in tr['dq']:
        b = cohort(d)
        dc = None
        if getattr(b, 'kind', 'legs') == 'legs' and b.pk_netting is not None:
            ns = np.asarray(b.pk_netting, np.int64)
            dc = np.where(ns >= 0, cc[np.maximum(ns, 0)], -1)
        tc = tc + pf.trade_cash(b, tr['dq'][d], val(d, t), C, None, fx=P.fxv(t), deriv_ccy=dc,
                                entry=d in new_cohorts(t))[0]
    dcoll = (coll(t) - coll(t - 1) * P.acc(t)[csa_rate_ccy()][:, None]).sum(axis=0)
    expect = (cash(t - 1) * P.acc(t) + receipts(t) - P.liab_payment(t) + tc - tr['haircut']
              - tr['cost'] + tr['conv'] + sweep(t)[0] + dcoll)
    return cash(t) - expect


def id_units(t):
    """Units conservation: qty(t) = qty(t-1) + dq except packages matured by the close; merged
    cohorts hold exactly the units of their parts."""
    q0, q1, dq = qty(t - 1), qty_pre(t), trades(t)['dq']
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
    ids = merge_ids(t)
    if ids:
        M = pf.MERGE_BASE + t + 1
        tot_parts = sum(float(q1[i].sum()) for i in ids)
        err = max(err, abs(float(qty(t)[M].sum()) - tot_parts))
    return err


def id_value(t):
    """Trades, conversions and margin move value only by their costs and the haircut on sale
    proceeds (NaN where not valued)."""
    if not valued(t):
        return float('nan')
    tr = trades(t)
    f = P.fxv(t)
    return value(t) - value_pre(t) + tr['cost_rep'] + sweep(t)[1] + float(tr['haircut'] @ f)


def floor_gap(t):
    """The decision's requirement left unmet after month t (third review F1), reporting: the
    cash floor + the buffer of the book held after the month's trades -- the decision's and
    the funding rule's together (``buffer_after``, the model's revaluation) -- less liquidity
    after the month (``mh.liquidity``: foreign cash at the sweep rate); 0 when met and in
    months without a decision.  It is positive only when nothing left can raise relief."""
    if not is_decision(t) or param('buffer_method') == 'none':
        return 0.0
    liq = float(mh.liquidity(cash(t), P.fxv(t), REP, param('fx_cost')))
    return max(0.0, cash_floor(t) + buffer_after(t) - liq)


def month_row(t):
    """One month of read-backs (reporting currency unless stated)."""
    c = cash(t)
    tr = trades(t)
    pl = tr['plan']
    return {'t': t, 'cash': [float(x) for x in c], 'shortfall': shortfall(t), 'value': value(t),
            'receipts': [float(x) for x in receipts(t)],
            'liab_payment': float(P.liab_payment(t)[REP]),
            'vm': [float(x) for x in vm(t).sum(axis=1)],
            'coll': [float(x) for x in coll(t).sum(axis=1)], 'liquidity_pre': liquidity_pre(t),
            'units_sold': float(np.sum(pl.sell_units)), 'cost': tr['cost_rep'] + sweep(t)[1],
            'haircut': float(tr['haircut'] @ P.fxv(t)), 'decision': bool(is_decision(t)),
            'live_packages': live_packages(t), 'cohorts': len(qty(t)),
            'id_cash': [float(x) for x in id_cash(t)], 'id_units': id_units(t),
            'id_value': id_value(t), 'floor_gap': floor_gap(t),
            'limit_breaches': limit_breaches(t), 'kr_gap_left': kr_gap_left(t)}
