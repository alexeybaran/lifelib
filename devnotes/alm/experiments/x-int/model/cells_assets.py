"""Cells of ``Assets[scen_id]``: path data of the asset side (ARCHITECTURE 4.2, D7).

The opening book (cohort 0) and its unit economics are path-determined; candidate pools are
evaluated at their decision date only, by one uncached Cell returning (book, unit values
with risk); nothing is kept for unselected candidates.  Decision-determined cohorts belong to
``Portfolio[scen_id]``.
"""


def ctx(t):
    """Base context of the close of month t (node t + 1)."""
    return Market[t + 1, scen_id, -1].context()


def opening():
    return opening_book


def opening_R():
    """R block of cohort 0: cash per unit of each leg by model month, on this path."""
    return assetlib.receipts(opening_book, Scenarios.fixings(scen_id), 0, horizon)


def opening_val(t):
    """V of cohort 0 at the close of month t (any month)."""
    return assetlib.values(opening_book, ctx(t))


def opening_risk(t):
    """V and K of cohort 0 at the close of month t."""
    return assetlib.value_risk(opening_book, ctx(t), plan(),
                               shocked=lambda j: Market[t + 1, scen_id, j].context())


def plan():
    return assetlib.RiskPlan(Scenarios.shock_list, Scenarios.set_info())


def candidate_eval(t):
    """Candidates offered at the close of month t, priced at par on this path's market:
    bonds at a par coupon (cash leg worth 1 unit of its currency), swaps at the par rate, the
    FX forward at the forward rate; returns (book, UnitValues with risk).  Uncached."""
    tpl = templates[t]
    c = ctx(t)
    n = tpl.npkg
    u0 = assetlib.values(assetlib.reprice(tpl, [0.0] * n), c)
    u1 = assetlib.values(assetlib.reprice(tpl, [1.0] * n), c)
    q0 = u0.pv.copy()
    q1 = u1.pv.copy()
    target = np.zeros(n)
    target[:15] = 1.0
    first_leg = tpl.pk_leg[tpl.pk_lo[15]]
    q0[15] = u0.lv[first_leg]
    q1[15] = u1.lv[first_leg]
    target[15] = 1.0
    r = (target - q0) / (q1 - q0)
    book = assetlib.reprice(tpl, [float(x) for x in r])
    return book, assetlib.value_risk(book, c, plan(),
                                     shocked=lambda j: Market[t + 1, scen_id, j].context())
