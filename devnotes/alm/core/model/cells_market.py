"""Cells of the static Space ``Scenarios`` and of ``Path[s].Market[v, shock=-1]``.

Scenarios holds the scenario sets as Cells (built from the model's own ESG factors, so the
liabilities and the assets read one generator), the registry of paths (``path(s)``) and the
set labels.  ``Path[s].Market[v, shock]`` (ARCHITECTURE 2.1 names: path s, node v, shock) is
the market observed at node ``v`` of path ``s`` under shock ``shock`` (an index of
``shock_list``; -1: none): one context read by assets and liabilities alike, built from the
path item's own scenario path and fixings and released with it.  ``Scenarios.path`` /
``fixings`` / ``context_for`` serve only the compression calibration (``CalibMarket``) and
reads of another path's set (a forward view's base).

Path ids ``s``: 0 = the deterministic forward path; 1..N = G2++ paths (ESG ids); ``stress_id``
= path 0 with an instantaneous, persistent stress from ``stress_month``; ids in ``views``
(a Reference: id -> callable(Scenarios) -> (ScenarioSet, index)) = registered derived sets
(a framework's prescribed paths, ...); ids >= ``views.FORWARD_BASE`` = the forward view from a
node of another path (``model.views.forward_id(s, v)``), generated on demand.
"""


# ---- Scenarios (static) ----------------------------------------------------------------

def dom_factors():
    """USD (reporting currency) G2++ factors read from the model's ESG Cells (lifelib's
    shipped curve, relabelled USD as in dv01_sec)."""
    n = int(ESG.step_size())
    N = int(ESG.scen_size())
    x = np.empty((n + 1, N))
    y = np.empty((n + 1, N))
    acc = np.empty((n + 1, N))
    for i in range(n + 1):
        x[i] = ESG.x(i)
        y[i] = ESG.y(i)
        acc[i] = ESG.accum_xy(i)
    kt, kl = ESG.curve_knots()
    return g2pp.G2ppFactors('USD', np.asarray(kt), np.asarray(kl), float(ESG.a()), float(ESG.b()),
                            float(ESG.sigma()), float(ESG.eta()), float(ESG.rho()), x, y, acc)


def for_factors():
    """EUR factors: the NumPy restatement of the ESG's simulation on a lower curve."""
    d = dom_factors()
    p = eur_params
    return g2pp.G2ppFactors.simulate('EUR', d.knots_t, d.knots_lnp - p['curve_shift'] * d.knots_t,
                                     p['a'], p['b'], p['sigma'], p['eta'], p['rho'],
                                     d.n_steps, d.n_scen, p['seed'])


def g2_set():
    """The model-generated set: monthly tenor grid, each path generated when read."""
    grid = schema.monthly_grid(grid_months)
    return g2pp.two_currency(dom_factors(), for_factors(), grid, two_ccy,
                             months=np.arange(n_nodes, dtype=np.int32), base_date=base_date)


def det_set():
    return derived.forward_path(g2_set(), n_nodes - 1, spread_view)


def stress_set():
    return derived.stressed(det_set(), stress_shock, stress_month)


def set_info():
    return mkl.SetInfo(g2_set(), spot_days=spot_days, memo_days=memo_days, indices=indices)


def source(s):
    """(ScenarioSet, index) of path id s."""
    if s == 0:
        return (det_set(), 0)
    if s == stress_id:
        return (stress_set(), 0)
    if s in views:
        return views[s](Scenarios)
    if s >= forward_base:
        s0, v = divmod(s - forward_base, 1000)
        base, i = source(s0)
        return (derived.conditional(base, i, v, n_nodes - 1 - v, spread_view), 0)
    if 1 <= s <= n_g2:
        return (g2_set(), s - 1)
    raise KeyError(f'no path with id {s}')


def path(s):
    st, i = source(s)
    return st.path(i)


def fixings(s):
    """The path's fixing table, every day from 400 days before the base date to the last node
    (rows: the set's indices, the order books are attached to)."""
    i = set_info()
    return mkl.fixings.build(i, path(s), None, base_date - 400, i.node_date(n_nodes - 1) + 5)


def shock_def(shock):
    if shock < 0:
        return mkl.Shock('none')       # (a modelx Cell may not return None)
    return shock_list[shock]


def shock_index(label):
    """Column of a shock or stress by its label (a missing name raises)."""
    for j, s in enumerate(shock_list):
        if s.name() == label:
            return j
    raise KeyError(f'no shock named {label!r}')


def context_for(s, v, shock):
    return mkl.make_context(set_info(), path(s), v, shock_def(shock), n_table, fixings(s))


def node_date(m):
    return set_info().node_date(m)


def liab_curve():
    """Curve role the liabilities are discounted on (a name; framework layers set it)."""
    return set_info().role_index[liab_disc_role]


def liab_rate_curve():
    return set_info().role_index[liab_rate_role]


# ---- Path[s].Market[v, shock] -------------------------------------------------------------

def context():
    """The market observed at node v on this path (``P``: the enclosing Path[s]) with shock
    ``shock``."""
    return mkl.make_context(Scenarios.set_info(), P.scen_path(), v, Scenarios.shock_def(shock),
                            n_table, P.fixings())


def calib_context():
    """CalibMarket[s, v, shock]: the calibration pair's market."""
    return Scenarios.context_for(s, v, shock)


def price(maturity_month):
    """dv01_sec's zero-coupon price to an absolute month on the liability discount role."""
    if maturity_month < v:
        raise ValueError('maturity_month must be a whole month on or after v')
    return context().df_month(Scenarios.liab_curve(), maturity_month - v)


def rate(tenor_month, forward_month):
    """dv01_sec's annually compounded market rate: observed before the cut, this curve after."""
    return context().annual_rate_months(Scenarios.liab_rate_curve(), tenor_month, forward_month)
