"""almcore tests: oracle parity, risk routes, no look-ahead, solver, portfolio helpers.

Run with the compiled copy (default when built) or ALMCORE_PURE=1 for the Python fallback."""
import numpy as np
import pytest

import oracle
import oracle_set as os_
from almcore import marketlib as mkl, portfoliolib as pf, scenariolib as scl, solverlib
from almcore.assetlib import books, risk


@pytest.fixture(scope='module')
def oracle_rows():
    return oracle.run()


def test_value_parity_quantlib(oracle_rows):
    rows, _ = oracle_rows
    assert {r['date'] for r in rows} == {'t0', 'later'}
    assert len(rows) == 2 * len(oracle.contracts())
    assert max(r['abs_diff'] for r in rows) < 1e-14


def test_risk_routes_agree_and_match_quantlib(oracle_rows):
    _, rr = oracle_rows
    assert max(r['abs_diff'] for r in rr) < 1e-13
    assert max(r['ql_abs_diff'] for r in rr if r['ql_abs_diff'] is not None) < 1e-13


def _book():
    sset, info, path, fix, labels = os_.setup()
    return sset, info, path, fix, books.prepare(list(oracle.contracts().values()), labels)


def test_no_lookahead_fixings_and_curves():
    sset, info, path, fix, book = _book()
    node = oracle.LATER
    ctx = mkl.make_context(info, path, node, None, fix=fix)
    base = risk.values(book, ctx).pv
    # corrupt every fixing after the context date and every later node
    fix2 = mkl.FixingTable(fix.base, fix.table.copy(), fix.names)
    fix2.table[:, ctx.date - fix.base + 1:] = 99.0
    zero = np.array(path.zero, copy=True)
    zero[node + 1:] += 0.05
    p2 = scl.ScenarioPath(path.months, zero, path.fx, path.cash)
    ctx2 = mkl.make_context(info, p2, node, None, fix=fix2)
    assert np.array_equal(risk.values(book, ctx2).pv, base)
    with pytest.raises(ValueError):
        ctx.fixing_at(0, ctx.date + 1)


def test_annual_shock_routes_to_context():
    sset, info, path, fix, book = _book()
    sh = [mkl.Shock('keyrate', 1e-4, key=2, ccy='USD', compounding='annual'),
          mkl.Shock('keyrate', 1e-4, key=2, ccy='USD')]
    plan = risk.RiskPlan(sh, info)
    assert plan.route == ('context', 'analytic')
    ctx = mkl.make_context(info, path, 0, None, fix=fix)
    u = risk.value_risk(book, ctx, plan, shocked=lambda j: mkl.make_context(info, path, 0, sh[j], fix=fix))
    # a 1bp continuous bump is a (1 + R) bp annual bump (owner's note, 2026-12-02), so the
    # annual-compounding sensitivity of a cash bond is smaller by about 1 / (1 + R)
    ratio = u.pk[:2, 0] / u.pk[:2, 1]       # the two USD fixed bonds
    assert np.all((ratio > 0.93) & (ratio < 0.99))


def test_fx_quote_fixed_under_rate_shock():
    sset, info, path, fix, book = _book()
    c0 = mkl.make_context(info, path, 0, None, fix=fix)
    c1 = mkl.make_context(info, path, 0, mkl.Shock('parallel', 1e-2), fix=fix)
    c2 = mkl.make_context(info, path, 0, mkl.Shock('fx', 0.01, ccy='EUR'), fix=fix)
    assert np.array_equal(np.asarray(c0.fxq), np.asarray(c1.fxq))
    assert abs(c2.fxq[1] / c0.fxq[1] - 1.01) < 1e-15


def test_spread_views():
    sset = os_.make_set(24)
    a = scl.conditional(sset, 0, 12, 24, scl.SpreadView('flat'))
    g = scl.conditional(sset, 0, 12, 24, scl.SpreadView('graded', (('A.CORP', 0.02),), 12))
    f = scl.conditional(sset, 0, 12, 24, scl.SpreadView('forward'))
    c = sset.role_index('A.CORP.USD')
    pa, pg, pf_ = a.path(0), g.path(0), f.path(0)
    i = 12
    assert np.array_equal(pa.zero[i + 5, c], pa.zero[i, c])
    assert np.allclose(pg.zero[i + 12:, c], 0.02)
    assert np.allclose(pg.zero[i + 6, c], 0.5 * pg.zero[i, c] + 0.01)
    assert not np.allclose(pf_.zero[i + 12, c], pa.zero[i, c])


def test_buffer_net_and_gross():
    d = np.array([-5.0, 3.0])
    assert pf.buffer(d, 'net') == 2.0
    assert pf.buffer(d, 'gross') == 5.0


def test_solver_statuses():
    r = solverlib.root(lambda x: x ** 3 - 2, 0, 2, xtol=1e-14)
    assert r.status == 'converged' and abs(r.x ** 3 - 2) < 1e-12
    assert solverlib.root(lambda x: 1.0 if x > 0.5 else -1.0, 0, 1, xtol=1e-12).status == 'jump'
    assert solverlib.root(lambda x: x + 5, 0, 1).status == 'no_sign_change'
    r = solverlib.least_feasible(lambda x: x >= 0.3, 0, 1, xtol=1e-9)
    assert r.status == 'converged' and r.lo < 0.3 <= r.x and r.x - r.lo <= 1e-9
    assert solverlib.least_feasible(lambda x: False, 0, 1, xtol=1e-9).status == 'no_sign_change'
    assert solverlib.root_affine(lambda x: 3 * x - 1, 0, 1).status == 'converged'
    assert solverlib.root_affine(lambda x: x * x - 0.25, 0, 1).status == 'affine_check_failed'


def test_take_concat_reprice_roundtrip():
    sset, info, path, fix, book = _book()
    ctx = mkl.make_context(info, path, 0, None, fix=fix)
    pv = risk.values(book, ctx).pv
    t = books.take(book, [3, 0, 7])
    assert np.array_equal(risk.values(t, ctx).pv, pv[[3, 0, 7]])
    c = books.concat([books.take(book, [0, 1]), books.take(book, [2])])
    assert np.array_equal(risk.values(c, ctx).pv, pv[[0, 1, 2]])
    import pickle
    b2 = pickle.loads(pickle.dumps(book))
    assert np.array_equal(risk.values(b2, ctx).pv, pv)


def test_framework_layer_plugs_into_shifted_paths():
    """A framework's prescribed paths are data on the core's generic mechanism; the core
    imports nothing regulatory."""
    import almcore.scenariolib.derived as d
    from frameworks import bermuda_sba as sba
    assert not hasattr(d, 'SBA_SCENARIOS')
    sset = os_.make_set(24)
    ps = sba.paths(sset, 0, 12, 120)
    assert ps.n_scen == 9 and ps.meta['paths'][2] == 'c_up'
    base, up = ps.path(0), ps.path(2)
    c = sset.role_index('USD.OIS')
    i = 12 + 120                                 # 10 years after v: the full shift
    r0, r1 = np.expm1(base.zero[i, c]), np.expm1(up.zero[i, c])
    g = np.searchsorted(sset.grid, 10.0)
    assert abs((r1[g] - r0[g]) - 0.015) < 1e-12
    assert np.array_equal(base.zero[:13], up.zero[:13])      # history unchanged
