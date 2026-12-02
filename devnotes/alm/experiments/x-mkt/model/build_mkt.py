"""dv01_sec with its scalar-Cell Market replaced by a Market over a vector MarketContext.

``build_model(market='context', grid='monthly')`` builds dv01_sec's model (the library is not
edited: ``dv01_sec.model.build_model`` is called and its ``Market`` Space is changed in the
built model) and then

* adds a static Space ``Scenarios``: the G2++ factors read from the model's own ``ESG`` Cells,
  the ``ScenarioSet`` over them (``scenariolib.g2pp.one_currency``), its ``SetInfo``, one
  cached ``path(scen_id)`` per scenario and the shock definitions;
* replaces ``Market``'s Cells by ``context()`` plus thin ``price`` / ``rate`` Cells with
  **the same names and arguments**, so ``Actual``, ``Valuation`` and ``Outer`` are unchanged.

``market='scalar'`` returns dv01_sec's model as it is (the baseline).
``grid``: 'monthly' (every month to 1,200: whole-month tenors are never interpolated, so values
match the scalar market to rounding) or 'standard' (30 nodes: the schema's default).
``keys``: 'dv01' (dv01_sec's twelve key months, annually compounded bumps: same shocks as the
scalar market) or 'five' (the owner's five tenors 2/5/10/20/30 years, continuous bumps).
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
XMKT = HERE.parent
LIFELIB = XMKT.parents[3]

N_TABLE = 1801          # per-month discount table length (dv01_sec's curve_months)


# ---- Cells of Scenarios ------------------------------------------------------------------

def factors():
    """The G2++ factors of the model's ESG, all months and paths."""
    n, N = ESG.step_size(), ESG.scen_size()
    x = np.empty((n + 1, N))
    y = np.empty((n + 1, N))
    acc = np.empty((n + 1, N))
    for i in range(n + 1):
        x[i] = ESG.x(i)
        y[i] = ESG.y(i)
        acc[i] = ESG.accum_xy(i)
    kt, kl = ESG.curve_knots()
    return g2pp.G2ppFactors(str(ESG.curve_id()).split('_')[0], kt, kl, float(ESG.a()),
                            float(ESG.b()), float(ESG.sigma()), float(ESG.eta()),
                            float(ESG.rho()), x, y, acc)


def scenario_set():
    grid = schema.monthly_grid(grid_months) if grid_kind == 'monthly' else schema.standard_grid()
    return g2pp.one_currency(factors(), grid)


def info():
    return mkl.SetInfo(scenario_set())


def path(scen_id):
    """One scenario's arrays (ESG path scen_id is scenario scen_id - 1 of the set)."""
    return scenario_set().path(scen_id - 1)


def shock_def(shock):
    if shock < 0:
        return mkl.Shock('none')       # (a modelx Cell may not return None)
    if key_kind == 'dv01':
        keys = tuple(m / 12.0 for m in data.shock_key_months())
        return mkl.Shock('keyrate', shock_bp, key=shock, keys=keys, compounding='annual')
    return mkl.Shock('keyrate', shock_bp, key=shock, compounding='continuous')


# ---- Cells of Market (the vector-context version) ----------------------------------------

def context():
    """The market observed after month as_of_month on path scen_id with the key-rate shock."""
    return Scenarios.context_for(as_of_month, scen_id, shock)


def price(maturity_month):
    """Bond price from the cut to an absolute maturity, with the selected bump."""
    if maturity_month < as_of_month:
        raise ValueError('maturity_month must be a whole month on or after as_of_month')
    return context().df_month(0, maturity_month - as_of_month)


def rate(tenor_month, forward_month):
    """The observed spot rate before the cut and the selected curve thereafter (annual)."""
    return context().annual_rate_months(0, tenor_month, forward_month)


def df_curve(n):
    """Discount factors for months as_of .. as_of + n - 1 as one array (X-SKEL's measure:
    built from n scalar ``price`` calls in either Market)."""
    out = np.empty(n)
    for m in range(n):
        out[m] = price(as_of_month + m)
    return out


def df_table(n):
    """The same from the context's per-month table in one call (context Market only)."""
    return np.array(context().df_table(0)[:n])


def context_for(as_of_month, scen_id, shock):
    return mkl.make_context(info(), path(scen_id), as_of_month, shock_def(shock), n_table)


def five_keys():
    return tuple(int(round(12 * t)) for t in mkl.KEY_TENORS)


def asset_values(as_of_month, scen_id, shock):
    """Value per unit of every bond of the demo book on Market[as_of_month, scen_id, shock]:
    the asset kernel reads the same context object the liability Cells read."""
    out = np.empty(len(row_ptr) - 1)
    assetkern.npv_months(Market[as_of_month, scen_id, shock].context(), row_ptr, flow_month,
                         flow_amt, curve, out)
    return out


def demo_book(n=200, seed=3):
    """Fixed-rate bonds per unit of face: semiannual coupons, maturities 1..30 years."""
    rng = np.random.default_rng(seed)
    mat = rng.integers(12, 361, n)
    cpn = rng.uniform(0.02, 0.06, n)
    rp, fm, fa = [0], [], []
    for b in range(n):
        ms = np.arange(mat[b], 0, -6)[::-1]
        a = np.full(len(ms), cpn[b] / 2)
        a[-1] += 1.0
        fm.extend(ms.tolist())
        fa.extend(a.tolist())
        rp.append(len(fm))
    return (np.array(rp, np.int64), np.array(fm, np.int32), np.array(fa),
            np.zeros(n, np.int32))


def build_model(market='context', grid='monthly', keys='dv01', model_name=None, assets=False):
    sys.path.insert(0, str(LIFELIB))
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import model as dv01
    name = model_name or f'MKT_{market}_{grid}_{keys}'
    m = dv01.build_model(model_name=name)
    m.Market.new_cells('df_curve', df_curve)
    if market == 'scalar':
        return m
    import marketlib
    import scenariolib.g2pp
    import scenariolib.schema
    if keys == 'five':     # the owner's five key tenors for the liability's shock index
        m.Data.shock_key_months.set_formula(lambda: [24, 60, 120, 240, 360])
    scen = m.new_space('Scenarios')
    scen.ESG = m.ESG
    scen.data = m.Data
    scen.np = np
    scen.mkl = marketlib
    scen.g2pp = scenariolib.g2pp
    scen.schema = scenariolib.schema
    scen.grid_kind = grid
    scen.grid_months = 1200
    scen.key_kind = keys
    scen.shock_bp = 1e-4
    scen.n_table = N_TABLE
    for f in (factors, scenario_set, info, path, shock_def, context_for):
        scen.new_cells(f.__name__, f)
    mk = m.Market
    for cname in list(mk.cells):
        del mk.cells[cname]      # base_price, unshocked, affected, shock_weight, price, rate
    for f in (context, price, rate, df_curve, df_table):
        mk.new_cells(f.__name__, f)
    mk.Scenarios = scen
    if assets:
        import assetkern
        sp = m.new_space('Assets')
        sp.Market = mk
        sp.np = np
        sp.assetkern = assetkern
        sp.row_ptr, sp.flow_month, sp.flow_amt, sp.curve = demo_book()
        sp.new_cells('values', asset_values)
    return m
