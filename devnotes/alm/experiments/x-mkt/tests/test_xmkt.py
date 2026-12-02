"""X-MKT tests: no look-ahead, interpolation and shock identities, QuantLib parity, FX
forward parity, prescribed SBA paths against the BMA template and a hand calculation."""
import csv
import math
from pathlib import Path

import numpy as np
import pytest

import marketlib
from marketlib import Shock, SetInfo, make_context, shocks as sh
from scenariolib import schema as sc, derived, curves, g2pp, bondportfolio as bpa

DATA = Path(__file__).resolve().parent / 'data'
LIFELIB = Path(__file__).resolve().parents[5]
ESG_XLSX = LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'g2pp_input.xlsx'
RNG = np.random.default_rng(7)


def curve_row(grid, level=0.03, slope=0.012, hump=0.004):
    g = np.asarray(grid)
    return level + slope * (1 - np.exp(-g / 4)) + hump * g * np.exp(-g / 6) / 6


def one_ccy_set(grid, months, n_scen=1, interp='linear_zero', noise=0.002):
    T, G = len(months), len(grid)
    z = np.empty((n_scen, T, 1, G))
    for s in range(n_scen):
        for i in range(T):
            z[s, i, 0] = curve_row(grid) + noise * RNG.standard_normal() + 0.0005 * np.sin(i + s)
    return sc.from_arrays(base_date=45657, months=months, grid=grid,
                          roles=[sc.CurveRole('USD.OIS', 'disc', 'USD')], currencies=('USD',),
                          reporting_ccy='USD', zero=z, interp=interp)


def two_ccy_set(grid, beta=-0.0015, fx0=1.1, spread=0.012):
    g = np.asarray(grid)
    roles = [sc.CurveRole('USD.OIS', 'disc', 'USD'), sc.CurveRole('EUR.OIS', 'disc', 'EUR'),
             sc.CurveRole('EUR.USDcsa', 'disc', 'EUR', csa='USD'),
             sc.CurveRole('A.CORP.USD', 'spread', 'USD', bucket='A.CORP', base='USD.OIS',
                           spread_comp=1, spread_freq=1)]
    z = np.empty((1, 2, 4, len(g)))
    for i in range(2):
        z[0, i, 0] = curve_row(g, 0.04)
        z[0, i, 1] = curve_row(g, 0.025)
        z[0, i, 2] = z[0, i, 1] + beta
        z[0, i, 3] = spread + 0.002 * g / (g + 5)
    fx = np.array([[[1.0, fx0], [1.0, fx0 * 1.01]]])
    return sc.from_arrays(base_date=45657, months=[0, 1], grid=g, roles=roles,
                          currencies=('USD', 'EUR'), reporting_ccy='USD', zero=z, fx=fx)


# ---------------------------------------------------------------------------- no look-ahead

def _observables(ctx, t):
    taus = np.linspace(0, 60, 241)
    out = [ctx.df(0, x) for x in taus]
    out += [ctx.fixing(0, m, ten, marketlib.SIMPLE, 0) for m in range(t + 1) for ten in (1, 3, 12)]
    out += [ctx.annual_rate_months(0, ten, f) for f in range(t + 30) for ten in (12, 60)]
    out += [ctx.df_month(0, m) for m in range(0, 400, 7)]
    return np.array(out)


def test_no_lookahead():
    grid, months, t = sc.standard_grid(), np.arange(25), 10
    a = one_ccy_set(grid, months)
    za = a.path(0).zero.copy()
    zb = za.copy()
    zb[t + 1:] += RNG.normal(0, 0.01, zb[t + 1:].shape)       # change only the future
    b = sc.from_arrays(base_date=45657, months=months, grid=grid, roles=a.roles,
                       currencies=('USD',), reporting_ccy='USD', zero=zb[None])
    ia, ib = SetInfo(a), SetInfo(b)
    ca = make_context(ia, a.path(0), t, n_table=400)
    cb = make_context(ib, b.path(0), t, n_table=400)
    assert np.array_equal(_observables(ca, t), _observables(cb, t))
    assert np.asarray(ca.hist).shape[0] == t + 1
    assert np.shares_memory(np.asarray(ca.hist), a.path(0).zero)     # a view, not a copy
    with pytest.raises(ValueError):
        ca.fixing(0, t + 1, 3, marketlib.SIMPLE, 0)
    with pytest.raises(ValueError):
        ca.hist_index(t + 5)


def test_conditional_view_ignores_later_outer_path():
    grid, months, v = sc.standard_grid(), np.arange(40), 12
    a = one_ccy_set(grid, months)
    zb = a.path(0).zero.copy()
    zb[v + 1:] += 0.01
    b = sc.from_arrays(base_date=45657, months=months, grid=grid, roles=a.roles,
                       currencies=('USD',), reporting_ccy='USD', zero=zb[None])
    pa = derived.conditional(a, 0, v, 120).path(0)
    pb = derived.conditional(b, 0, v, 120).path(0)
    assert np.array_equal(pa.zero, pb.zero) and np.array_equal(pa.months, pb.months)
    # forward-implied: the curve at v + u is the forward curve of the curve at v
    ctx = make_context(SetInfo(a), a.path(0), v)
    # exactly at grid nodes; between nodes the derived curve is re-interpolated (DESIGN 3.4)
    for u in (1, 7, 60):
        cu = make_context(SetInfo(a), pa, v + u)
        for tau in grid[1:]:
            assert cu.df(0, tau) == pytest.approx(ctx.df(0, u / 12 + tau) / ctx.df(0, u / 12),
                                                  rel=1e-13)
        for tau in (0.4, 9.5, 33.0):
            assert cu.df(0, tau) == pytest.approx(ctx.df(0, u / 12 + tau) / ctx.df(0, u / 12),
                                                  rel=5e-4)


# --------------------------------------------------------------------- interpolation

@pytest.mark.parametrize('interp', ['linear_zero', 'loglinear_df'])
def test_interpolation_identities(interp):
    grid = sc.standard_grid()
    s = one_ccy_set(grid, [0], interp=interp)
    ctx = make_context(SetInfo(s), s.path(0), 0, n_table=1201)
    z = np.asarray(ctx.zero)[0]
    for g, x in enumerate(grid):
        assert ctx.df(0, x) == pytest.approx(math.exp(-z[g] * x), rel=1e-15, abs=0)
    for m in range(0, 1201, 13):                     # table == per-flow interpolation, bitwise
        assert ctx.df_month(0, m) == ctx.df(0, m / 12.0)
    taus = np.linspace(0, 150, 997)
    ref = curves.lnp(grid, z, taus, interp)          # the numpy restatement
    got = np.array([ctx.logdf(0, x) for x in taus])
    np.testing.assert_allclose(got, ref, rtol=1e-14, atol=1e-16)
    if interp == 'linear_zero':                      # zero rate linear between nodes
        mid = 0.5 * (grid[10] + grid[11])
        assert ctx.zero_rate(0, mid) == pytest.approx(0.5 * (z[10] + z[11]), rel=1e-14)
    else:                                            # forward flat between nodes
        f1 = ctx.fwd_rate(0, grid[12] + 0.1, grid[12] + 0.3, marketlib.CONTINUOUS, -1)
        f2 = ctx.fwd_rate(0, grid[12] + 0.5, grid[12] + 0.9, marketlib.CONTINUOUS, -1)
        assert f1 == pytest.approx(f2, rel=1e-12)
    # flat-forward extrapolation: the instantaneous forward is constant after the last node
    f1 = ctx.fwd_rate(0, 110.0, 111.0, marketlib.CONTINUOUS, -1)
    f2 = ctx.fwd_rate(0, 140.0, 141.0, marketlib.CONTINUOUS, -1)
    assert f1 == pytest.approx(f2, rel=1e-11)


# ---------------------------------------------------------------------------- shocks

@pytest.mark.parametrize('comp', ['continuous', 'annual'])
def test_keyrates_sum_to_parallel_and_round_trip(comp):
    s = two_ccy_set(sc.standard_grid())
    info = SetInfo(s)
    p = s.path(0)
    b = 1e-4
    kr = Shock('composite', parts=tuple(Shock('keyrate', size=b, key=j, compounding=comp)
                                        for j in range(5)))
    par = Shock('parallel', size=b, compounding=comp)
    c1 = make_context(info, p, 0, kr)
    c2 = make_context(info, p, 0, par)
    np.testing.assert_allclose(np.asarray(c1.zero), np.asarray(c2.zero), rtol=0, atol=1e-15)
    for tau in np.linspace(0, 120, 301):
        for c in range(4):
            assert c1.df(c, tau) == pytest.approx(c2.df(c, tau), rel=1e-14)
    # weights: sum to one on the grid, zero outside each key's support
    w = np.array([sh.keyrate_weight(s.grid, sh.KEY_TENORS, j) for j in range(5)])
    np.testing.assert_allclose(w.sum(0), 1.0, rtol=0, atol=1e-15)
    # bumped then unbumped
    rt = Shock('composite', parts=(Shock('keyrate', size=b, key=2, compounding=comp),
                                   Shock('keyrate', size=-b, key=2, compounding=comp)))
    c3 = make_context(info, p, 0, rt)
    c0 = make_context(info, p, 0)
    np.testing.assert_allclose(np.asarray(c3.zero), np.asarray(c0.zero), rtol=0, atol=5e-16)
    # spread role follows the base curve through ZeroSpreaded; a spread shock moves only it
    cs = make_context(info, p, 0, Shock('spread', size=b, bucket='A.CORP'))
    assert cs.df(0, 7.0) == c0.df(0, 7.0) and cs.df(3, 7.0) < c0.df(3, 7.0)
    # a 2y key rate does not move tenors at or beyond the 5y node
    k0 = make_context(info, p, 0, Shock('keyrate', size=b, key=0, compounding=comp))
    for tau in (5.0, 5.5, 8.0, 40.0):
        assert k0.df(0, tau) == c0.df(0, tau)


def test_annual_bump_matches_dv01_formula():
    """dv01_sec: P' = (P**(-12/tenor) + bump)**(-tenor/12) at whole-month tenors."""
    grid = sc.monthly_grid(480)
    s = one_ccy_set(grid, [0])
    info = SetInfo(s)
    keys = tuple(m / 12 for m in (12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 180, 240))
    c0 = make_context(info, s.path(0), 0)
    for j in (0, 4, 11):
        c1 = make_context(info, s.path(0), 0, Shock('keyrate', 1e-4, key=j, keys=keys,
                                                    compounding='annual'))
        for m in range(1, 481, 7):
            w = sh.keyrate_weight(np.array([m / 12]), keys, j)[0]
            P = c0.df_month(0, m)
            assert c1.df_month(0, m) == pytest.approx((P ** (-12.0 / m) + 1e-4 * w) ** (-m / 12.0),
                                                      rel=1e-14)


# ------------------------------------------------------------------- QuantLib parity

ql = pytest.importorskip('QuantLib')


def _ql_setup(days, rates):
    ref = ql.Date(15, 3, 2025)
    ql.Settings.instance().evaluationDate = ref
    dates = [ref + int(d) for d in days]
    curve = ql.ZeroCurve(dates, list(map(float, rates)), ql.Actual365Fixed(), ql.NullCalendar(),
                         ql.Linear(), ql.Continuous, ql.Annual)
    curve.enableExtrapolation()
    return ref, curve


def _day_set(days, rates, interp='linear_zero'):
    grid = bpa.day_grid(days)
    z = np.asarray(rates)[None, None, None, :]
    return sc.from_arrays(base_date=bpa.date_to_serial(__import__('datetime').date(2025, 3, 15)),
                          months=[0], grid=grid, roles=[sc.CurveRole('USD.OIS', 'disc', 'USD')],
                          currencies=('USD',), reporting_ccy='USD', zero=z, interp=interp)


DAYS = [0, 30, 91, 182, 365, 730, 1095, 1826, 2557, 3652, 5479, 7305, 10957, 14610, 18262]


def test_quantlib_discount_parity():
    rates = curve_row(np.array(DAYS) / 365.0)
    ref, curve = _ql_setup(DAYS, rates)
    ctx = make_context(SetInfo(_day_set(DAYS, rates)), _day_set(DAYS, rates).path(0), 0)
    worst = 0.0
    for d in list(range(0, 20000, 37)) + [30000, 36500]:
        q = curve.discount(ref + d)
        worst = max(worst, abs(ctx.df(0, d / 365.0) / q - 1))
    assert worst <= 1e-12, worst
    # log-linear discount curve
    dfs = [math.exp(-r * d / 365.0) for r, d in zip(rates, DAYS)]
    dc = ql.DiscountCurve([ref + d for d in DAYS], dfs, ql.Actual365Fixed())
    dc.enableExtrapolation()
    s2 = _day_set(DAYS, rates, 'loglinear_df')
    c2 = make_context(SetInfo(s2), s2.path(0), 0)
    worst = max(abs(c2.df(0, d / 365.0) / dc.discount(ref + d) - 1)
                for d in list(range(0, 20000, 37)) + [30000])
    assert worst <= 1e-12, worst


@pytest.mark.parametrize('comp,freq', [(ql.Continuous, ql.NoFrequency), (ql.Compounded, ql.Annual),
                                       (ql.Compounded, ql.Semiannual), (ql.Simple, ql.Annual)])
def test_quantlib_spread_parity(comp, freq):
    rates = curve_row(np.array(DAYS) / 365.0)
    ref, curve = _ql_setup(DAYS, rates)
    sprd = ql.ZeroSpreadedTermStructure(ql.YieldTermStructureHandle(curve),
                                        ql.QuoteHandle(ql.SimpleQuote(0.0125)), comp, freq,
                                        ql.Actual365Fixed())
    sprd.enableExtrapolation()
    s = _day_set(DAYS, rates)
    ctx = make_context(SetInfo(s), s.path(0), 0)
    mcomp = {ql.Continuous: 2, ql.Compounded: 1, ql.Simple: 0}[comp]
    mfreq = {ql.NoFrequency: -1, ql.Annual: 1, ql.Semiannual: 2}[freq]
    worst = max(abs(ctx.df_spread(0, d / 365.0, 0.0125, mcomp, mfreq) / sprd.discount(ref + d) - 1)
                for d in range(1, 20000, 41))
    assert worst <= 1e-12, worst


def _book_from_ql(bonds, ref):
    row_ptr, day, amt = [0], [], []
    for b in bonds:
        for cf in b.cashflows():
            day.append(cf.date().serialNumber())
            amt.append(cf.amount())
        row_ptr.append(len(day))
    return (np.array(row_ptr, dtype=np.int64), np.array(day, dtype=np.int64),
            np.array(amt, dtype=np.float64))


@pytest.mark.parametrize('spread', [None, (ql.Compounded, ql.Annual, 1, 1)])
def test_quantlib_fixed_bond_npv_parity(spread):
    import assetkern
    rates = curve_row(np.array(DAYS) / 365.0)
    ref, curve = _ql_setup(DAYS, rates)
    h = ql.YieldTermStructureHandle(curve)
    if spread is not None:
        ts = ql.ZeroSpreadedTermStructure(h, ql.QuoteHandle(ql.SimpleQuote(0.0175)), spread[0],
                                          spread[1], ql.Actual365Fixed())
        ts.enableExtrapolation()
        h = ql.YieldTermStructureHandle(ts)
    engine = ql.DiscountingBondEngine(h)
    bonds = []
    specs = [(ql.Period(6, ql.Months), ql.Thirty360(ql.Thirty360.BondBasis), 0.04, 10),
             (ql.Period(1, ql.Years), ql.Actual365Fixed(), 0.031, 30),
             (ql.Period(3, ql.Months), ql.Actual360(), 0.055, 5),
             (ql.Period(6, ql.Months), ql.ActualActual(ql.ActualActual.ISMA), 0.0275, 25)]
    for k, (tenor, dc, cpn, years) in enumerate(specs):
        issue = ql.Date(10, 1 + k, 2021)
        sched = ql.Schedule(issue, issue + ql.Period(years, ql.Years), tenor, ql.TARGET(),
                            ql.Following, ql.Following, ql.DateGeneration.Backward, False)
        b = ql.FixedRateBond(0, 100.0, sched, [cpn], dc)
        b.setPricingEngine(engine)
        bonds.append(b)
    row_ptr, day, amt = _book_from_ql(bonds, ref)
    s = _day_set(DAYS, rates)
    ctx = make_context(SetInfo(s), s.path(0), 0)
    out = np.empty(len(bonds))
    n = len(bonds)
    assetkern.npv_dates(ctx, row_ptr, day, amt, np.zeros(n, np.int32),
                        np.full(n, 0.0175), np.full(n, 1 if spread else 0, np.int8),
                        spread[2] if spread else 2, spread[3] if spread else -1,
                        ref.serialNumber(), out)
    for b, v in zip(bonds, out):
        assert v == pytest.approx(b.NPV(), rel=1e-12)


# ------------------------------------------------------------------------- FX parity

def test_fx_forward_covered_interest_parity():
    beta = -0.0015
    s = two_ccy_set(sc.standard_grid(), beta=beta)
    info = SetInfo(s)
    ctx = make_context(info, s.path(0), 0)
    s0 = two_ccy_set(sc.standard_grid(), beta=0.0)
    ctx0 = make_context(SetInfo(s0), s0.path(0), 0)
    usd, eur = 0, 1
    for tau in (0.0, 0.25, 1.0, 7.3, 30.0, 60.0):
        F = ctx.fx_forward(eur, usd, tau)
        # replication: receive 1 EUR at tau (USD-collateralised), pay F USD at tau -> value 0
        v = ctx.fx_spot(eur, usd) * ctx.df(2, tau) - F * ctx.df(0, tau)
        assert abs(v) <= 1e-15 * ctx.fx_spot(eur, usd)
        # textbook CIP on OIS curves when the basis is zero
        assert ctx0.fx_forward(eur, usd, tau) == pytest.approx(
            1.1 * ctx0.df(1, tau) / ctx0.df(0, tau), rel=1e-15)
        # the basis enters as exp(-beta tau)
        assert F / ctx0.fx_forward(eur, usd, tau) == pytest.approx(math.exp(-beta * tau), rel=1e-13)
    assert math.isnan(ctx.fx_forward(usd, eur, 1.0))      # no USD-in-EUR-CSA curve in the set
    # FX and basis shocks
    cf = make_context(info, s.path(0), 0, Shock('fx', size=0.01, ccy='EUR'))
    assert cf.fx_forward(eur, usd, 2.0) == pytest.approx(1.01 * ctx.fx_forward(eur, usd, 2.0), rel=1e-15)
    cb = make_context(info, s.path(0), 0, Shock('basis', size=1e-4))
    assert cb.fx_forward(eur, usd, 2.0) / ctx.fx_forward(eur, usd, 2.0) == pytest.approx(
        math.exp(-1e-4 * 2.0), rel=1e-13)
    # conditional view: future FX nodes are the forwards observed at v
    p = derived.conditional(s, 0, 0, 24).path(0)
    for u in (1, 12, 24):
        assert p.fx[u, eur] == pytest.approx(ctx.fx_forward(eur, usd, u / 12.0), rel=1e-14)


@pytest.mark.skipif(not ESG_XLSX.exists(), reason='lifelib economic workbook not found')
def test_two_currency_g2pp_martingale():
    kt_u, kl_u = g2pp.read_knots(ESG_XLSX, 'USD_BASE')
    kt_e, kl_e = g2pp.read_knots(ESG_XLSX, 'EUR_BASE')
    par = dict(a=0.773, b=0.082, sigma=0.022, eta=0.0104, rho=-0.7)
    dom = g2pp.G2ppFactors.simulate('USD', kt_u, kl_u, n_steps=360, n_scen=1000, seed=1, **par)
    fo = g2pp.G2ppFactors.simulate('EUR', kt_e, kl_e, n_steps=360, n_scen=1000, seed=2, **par)
    p = g2pp.TwoCcyParams()
    s = g2pp.two_currency(dom, fo, sc.standard_grid(), p)
    for m in (60, 120, 360):
        vals = np.array([math.exp(dom.log_deflator(np.array([m]), k)[0]) * s.path(k).fx[m, 1]
                         for k in range(0, 1000, 1)])
        target = p.fx0 * math.exp(fo.lnpm(m * g2pp.DT)) * math.exp(-p.basis * m * g2pp.DT)
        se = vals.std(ddof=1) / math.sqrt(len(vals))
        assert abs(vals.mean() - target) < 4 * se, (m, vals.mean(), target, se)


def test_g2pp_adapter_matches_lifelib_esg():
    mx = pytest.importorskip('modelx')
    m = mx.read_model(LIFELIB / 'lifelib' / 'libraries' / 'economic' / 'CashValue_ME_G2PP')
    try:
        esg = m.ESG
        f = g2pp.G2ppFactors.from_esg(esg)
        f2 = g2pp.G2ppFactors.simulate(f.ccy, f.knots_t, f.knots_lnp, f.a, f.b, f.sigma, f.eta,
                                       f.rho, f.n_steps, f.n_scen, int(esg.seed()))
        assert np.array_equal(f.x, f2.x) and np.array_equal(f.accum, f2.accum)
        s = g2pp.one_currency(f, sc.monthly_grid(600))
        info = SetInfo(s)
        for k in (0, 17):
            p = s.path(k)
            for i in (0, 13, 240):
                ctx = make_context(info, p, i, n_table=601)
                for mm in (1, 12, 61, 600):
                    assert ctx.df_month(0, mm) == pytest.approx(float(esg.P_t_T(i, i + mm)[k]),
                                                                rel=1e-14)
    finally:
        m.close()


# --------------------------------------------------------------- prescribed SBA paths

def _template():
    inp = np.loadtxt(DATA / 'bma_template_input.csv', delimiter=',', skiprows=1)
    rows = np.loadtxt(DATA / 'bma_template_extract.csv', delimiter=',', skiprows=1)
    return inp[:, 0], inp[:, 1], rows


def _template_set():
    T, spot = _template()[:2]
    grid = np.concatenate([[0.0], T])
    z = np.log1p(np.concatenate([[spot[0]], spot]))
    return sc.from_arrays(base_date=45657, months=[0], grid=grid,
                          roles=[sc.CurveRole('USD.RFR', 'disc', 'USD')], currencies=('USD',),
                          reporting_ccy='USD', zero=z[None, None, None, :], interp='loglinear_df')


def test_prescribed_paths_match_bma_template():
    _, _, rows = _template()
    pp = derived.prescribed(_template_set(), 0, 0, 12 * 60)
    paths = {k: pp.path(k) for k in range(9)}
    worst = 0.0
    n = 0
    for k, Y, T, R in rows:
        k, Y = int(k), int(Y)
        if Y + T > 100:
            continue
        p = paths[k]
        g = int(np.searchsorted(pp.grid, T))
        assert pp.grid[g] == T
        got = math.expm1(p.zero[12 * Y, 0, g])
        worst = max(worst, abs(got - R))
        n += 1
    assert n > 1500
    assert worst < 1e-13, worst


def _hand(spot_T, spot, k, years, T):
    """R1 section 2 rule text, by hand: forward-implied annual spot + shift(k, year, tenor)."""
    lnp = np.concatenate([[0.0], -spot_T * np.log1p(spot)])
    kn = np.concatenate([[0.0], spot_T])
    P = lambda t: math.exp(np.interp(t, kn, lnp))          # log-linear between annual knots
    R = (P(years) / P(years + T)) ** (1.0 / T) - 1.0
    name, kind, (a1, a10, a30) = derived.SBA_SCENARIOS[k]
    x = min(years / 10.0, 1.0)
    prof = x if kind == 'ramp' else (2 * x if x <= 0.5 else 2 * (1 - x))
    if T <= 1:
        sh_ = a1
    elif T <= 10:
        sh_ = a1 + (a10 - a1) * (T - 1) / 9
    elif T <= 30:
        sh_ = a10 + (a30 - a10) * (T - 10) / 20
    else:
        sh_ = a30
    return R + prof * sh_


def test_prescribed_paths_monthly_hand_calculation():
    spot_T, spot, _ = _template()
    s = _template_set()
    pp = derived.prescribed(s, 0, 0, 240)
    for k in range(9):
        p = pp.path(k)
        info = SetInfo(pp)
        for u in (1, 7, 30, 61, 119, 120, 121, 200):
            ctx = make_context(info, p, u)
            for T in (1.0, 2.0, 5.0, 12.0, 30.0, 45.0):
                got = math.expm1(-ctx.logdf(0, T) / T)
                assert got == pytest.approx(_hand(spot_T, spot, k, u / 12.0, T), abs=2e-14), (k, u, T)


# ------------------------------------------------------------------ adapter to BondPortfolio

def test_bondportfolio_adapter_files(tmp_path):
    s = two_ccy_set(bpa.day_grid(DAYS))
    s.roles[3].__class__  # flat spread required for an exact mapping:
    z = s.path(0).zero
    z[:, 3, :] = 0.0125
    res = bpa.write_curve_inputs(s, tmp_path, disc_role='USD.OIS', scenarios=[0], months=[0, 1])
    assert res['exact_curve'] and res['flat_spreads']
    rows = list(csv.DictReader(open(tmp_path / 'curve_nodes.csv')))
    assert len(rows) == 2 * len(DAYS) and rows[0]["date"] == "2024-12-31"
    s2 = two_ccy_set(sc.standard_grid())
    res2 = bpa.write_curve_inputs(s2, tmp_path / 'b', disc_role='USD.OIS', scenarios=[0], months=[0])
    assert not res2['exact_curve'] and not res2['flat_spreads']
