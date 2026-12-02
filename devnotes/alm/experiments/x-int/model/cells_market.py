"""Cells of the static Space ``Scenarios`` and of ``Market[as_of_month, scen_id, shock=-1]``.

Scenarios holds the scenario sets as Cells (built from the model's own ESG factors, so the
liabilities and the assets read one generator) and builds contexts.  Market is dv01_sec's
Space, keyed as dv01_sec keys it, with its Cells replaced by a context plus the thin
``price`` / ``rate`` Cells the liability formulas call unchanged.

Scenario ids: 0 = the deterministic forward path; 1..N = G2++ paths (ESG ids); STRESS_ID =
the deterministic path with an instantaneous, persistent stress from ``stress_month``.
"""


# ---- Scenarios (static) ----------------------------------------------------------------

def dom_factors():
    """USD (reporting currency) G2++ factors read from the model's ESG Cells.  lifelib's
    shipped ESG curve is labelled EUR_BASE; here it drives the USD liabilities (as in
    dv01_sec) and is relabelled USD."""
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
    grid = schema.monthly_grid(grid_months)
    return g2pp.two_currency(dom_factors(), for_factors(), grid, two_ccy,
                             months=np.arange(n_nodes, dtype=np.int32), base_date=base_date)


def det_set():
    return derived.forward_path(g2_set(), n_nodes - 1, spread_view)


def stress_set():
    return derived.stressed(det_set(), stress_shock, stress_month)


def set_info():
    return mkl.SetInfo(g2_set(), spot_days=spot_days, memo_days=memo_days)


def path(scen_id):
    if scen_id == 0:
        return det_set().path(0)
    if scen_id == stress_id:
        return stress_set().path(0)
    return g2_set().path(scen_id - 1)


def fixings(scen_id):
    """The path's fixing table, every day from 400 days before the base date to the last node."""
    i = set_info()
    return mkl.fixings.build(i, path(scen_id), indices, base_date - 400,
                             i.node_date(n_nodes - 1) + 5)


def shock_def(shock):
    if shock < 0:
        return mkl.Shock('none')       # (a modelx Cell may not return None)
    return shock_list[shock]


def context_for(as_of_month, scen_id, shock):
    return mkl.make_context(set_info(), path(scen_id), as_of_month, shock_def(shock), n_table,
                            fixings(scen_id))


def node_date(m):
    return set_info().node_date(m)


# ---- Market[as_of_month, scen_id, shock] -------------------------------------------------

def context():
    """The market observed at node as_of_month on path scen_id with shock ``shock``."""
    return Scenarios.context_for(as_of_month, scen_id, shock)


def price(maturity_month):
    """dv01_sec's zero-coupon price to an absolute month on the USD discount curve."""
    if maturity_month < as_of_month:
        raise ValueError('maturity_month must be a whole month on or after as_of_month')
    return context().df_month(0, maturity_month - as_of_month)


def rate(tenor_month, forward_month):
    """dv01_sec's annually compounded rate: observed before the cut, this curve after."""
    return context().annual_rate_months(0, tenor_month, forward_month)
