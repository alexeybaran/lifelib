"""Cells of ``Path[s]``: what every run on path ``s`` shares (ARCHITECTURE 4.2, levels).

The path's market contexts at every close, its fixing table, the liabilities on it (through
``Liabilities[s]``), the opening book attached to the set's labels and its path-determined unit
economics (receipts, values, derivative values, risk).  Runs on the path (the outer
projection, funding trials, stressed reruns) are items of the child Space ``Run`` and read
these Cells through their parent; a collect over ``s`` releases a path item with its runs.
"""


def set_info():
    return Scenarios.set_info()


def fixings():
    return Scenarios.fixings(s)


def ctx(t):
    """Base context of the close of month t (node t + 1)."""
    return Market[s, t + 1, -1].context()


def ctx_shock(t, j):
    return Market[s, t + 1, j].context()


def acc(t):
    """Cash accumulation over month t per currency (cash rate observed at node t)."""
    return np.exp(np.asarray(Market[s, t, -1].context().cash) / 12.0)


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
    out[REP] = Liabilities[s].payment(t)
    return out


def liab_value(v):
    return Liabilities[s].value(v, -1)


def liab_kr(v):
    """Liability key-rate sensitivities at close v as [C*J] (reporting currency only)."""
    out = np.zeros(C * J)
    out[REP * J:(REP + 1) * J] = Liabilities[s].sensitivities(v)
    return out


def liab_ladder(v, edges):
    """Cumulative expected liability outflows after close v by ladder bucket, [C, B]."""
    f = Liabilities[s].expected_flows(v)
    B = len(edges)
    out = np.zeros((C, B))
    cum = np.concatenate([[0.0], np.cumsum(f)])
    for b, e in enumerate(edges):
        out[REP, b] = cum[min(int(e), len(f))]
    return out
