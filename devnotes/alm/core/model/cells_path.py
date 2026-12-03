"""Cells of ``Path[s]``: what every run on path ``s`` shares (ARCHITECTURE 4.2, levels).

The path's scenario path and fixing table, its market contexts (child ``Market[v, shock]``),
the liabilities on it (child ``Liabilities``), the supplier of Cell-modelled rows (child
``Supplier``), the opening book attached to the set's labels and its path-determined unit
economics (receipts, values, derivative values, risk).  Runs on the path (the outer
projection, funding trials, stressed reruns) are items of the child Space ``Run`` and read
these Cells through their parent.  Everything per path lives in the path item: a collect over
``s`` releases it with all of it (review finding 3).
"""


def set_info():
    return Scenarios.set_info()


def scen_source():
    """(ScenarioSet, index) of this path: a registered view or a forward view is built here
    (released with the path item); the model's own sets are shared (``Scenarios.source``)."""
    if s in views:
        return views[s](Scenarios)
    if s >= forward_base:
        s0, v = divmod(s - forward_base, 1000)
        base, i = Scenarios.source(s0)
        return (derived.conditional(base, i, v, n_nodes - 1 - v, spread_view), 0)
    return Scenarios.source(s)


def scen_path():
    st, i = scen_source()
    return st.path(i)


def fixings():
    """The path's fixing table, every day from 400 days before the base date to the last node
    (rows: the set's indices, the order books are attached to)."""
    i = Scenarios.set_info()
    return mkl.fixings.build(i, scen_path(), None, base_date - 400, i.node_date(n_nodes - 1) + 5)


def ctx(t):
    """Base context of the close of month t (node t + 1)."""
    return Market[t + 1, -1].context()


def ctx_shock(t, j):
    return Market[t + 1, j].context()


def acc(t):
    """Cash accumulation over month t per currency (cash rate observed at node t)."""
    return np.exp(np.asarray(Market[t, -1].context().cash) / 12.0)


def fxv(t):
    """Value today, in the reporting currency, of one unit of each currency at close t."""
    c = ctx(t)
    return np.array([c.fx_today(k) for k in range(C)])


def risk_plan():
    """Risk columns of decisions: the risk shocks (no stresses), routed analytic / context."""
    return assetlib.RiskPlan(Scenarios.shock_list[:n_risk], set_info())


# ---- the opening book (cohort 0 of a run that opens from it) --------------------------

def opening_book():
    """The model's opening book attached to this path's set labels and the CSA table (names
    resolved here, once; a missing name raises)."""
    return assetlib.attach(Universe.opening_book.with_origin(0), set_info(), Universe.csas,
                           label='opening book')


def opening_R():
    return assetlib.receipts(opening_book(), fixings(), 0, horizon)


def opening_val(t):
    return assetlib.values(opening_book(), ctx(t))


def opening_dval(t):
    """Derivative-leg values of the opening book (selective valuation: monthly margin)."""
    return dval_of(opening_book(), t)


def opening_risk(t):
    return assetlib.value_risk(opening_book(), ctx(t), risk_plan(),
                               shocked=lambda j: ctx_shock(t, j))


def dval_of(book, t):
    """Derivative-part value per unit (reporting) of an attached book at close t, valuing only
    its derivative legs."""
    dv = book.deriv_view()
    if dv is None or dv.nleg == 0:
        return np.zeros(book.npkg)
    att = assetlib.attach(dv, set_info(), Universe.csas)
    return assetlib.values(att, ctx(t)).pv


# ---- liabilities on this path (one-way) ------------------------------------------------

def liab_payment(t):
    out = np.zeros(C)
    out[REP] = Liabilities.payment(t)
    return out


def liab_value(c):
    return Liabilities.value(c, -1)


def liab_kr(c):
    """Liability key-rate sensitivities at close c as [C*J] (reporting currency only)."""
    out = np.zeros(C * J)
    out[REP * J:(REP + 1) * J] = Liabilities.sensitivities(c)
    return out


def liab_ladder(c, edges):
    """Cumulative expected liability outflows after close c by ladder bucket, [C, B]."""
    f = Liabilities.expected_flows(c)
    B = len(edges)
    out = np.zeros((C, B))
    cum = np.concatenate([[0.0], np.cumsum(f)])
    for b, e in enumerate(edges):
        out[REP, b] = cum[min(int(e), len(f))]
    return out



# ------------------------------------------------------------------ the candidate pool, shared

def pool_struck_at(t, costs):
    """(attached pool, derivative cost per unit) offered at the close of month t: the
    candidate template of t struck on this path's market with the bid-offer ``costs`` =
    (swap bp a year, FX, cross-currency bp a year) (``helpers.struck_pool``).  Nothing of a
    run's state enters it, so it is priced once per (path, month, costs) and shared by every
    run on the path -- the funding trials of a framework included (FW-1; owner: instrument
    valuation is not repeated per trial).  Released with the path item."""
    return mh.struck_pool(Universe.template(t), ctx(t), Scenarios.set_info(), Universe.csas,
                          Universe.par_rates, costs[0], costs[1], costs[2])


def pool_values_at(t, costs):
    """Unit values of the pool offered at close t (``pool_struck_at``), at close t."""
    return assetlib.values(pool_struck_at(t, costs)[0], ctx(t))


def pool_risk_at(t, costs):
    """Unit values and risk of the pool offered at close t on the path's risk columns."""
    return assetlib.value_risk(pool_struck_at(t, costs)[0], ctx(t), risk_plan(),
                               shocked=lambda j: ctx_shock(t, j))
