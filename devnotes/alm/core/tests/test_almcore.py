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


# ---------------------------------------------------------------------------- CORE-1 additions

def _permuted_set(sset):
    """The same market with its curve roles in another order (and the same names)."""
    import dataclasses
    order = list(reversed(range(len(sset.roles))))
    roles = tuple(sset.roles[i] for i in order)
    src = sset.source

    def source(s):
        p = src(s)
        return scl.ScenarioPath(p.months, p.zero[:, order, :], p.fx, p.cash)
    return dataclasses.replace(sset, roles=roles, source=source)


def test_names_resolved_by_name_not_position():
    """Item 2: a book stores names; attached to a set whose roles are in another order it
    gives the same values (integer codes would silently pick the wrong curves)."""
    sset, info, path, fix, book = _book()
    s2 = _permuted_set(sset)
    info2 = mkl.SetInfo(s2, spot_days=os_.spot_date, indices=os_.INDICES)
    p2 = s2.path(0)
    fix2 = mkl.fixings.build(info2, p2, None, fix.base, fix.base + fix.table.shape[1] - 1)
    for node in (0, oracle.LATER):
        v1 = risk.values(book, mkl.make_context(info, path, node, None, fix=fix)).pv
        v2 = risk.values(book, mkl.make_context(info2, p2, node, None, fix=fix2)).pv
        assert np.array_equal(v1, v2)
    a1 = assetlib_attach(book, info)
    a2 = assetlib_attach(book, info2)
    assert not np.array_equal(a1.sa['lg_disc'], a2.sa['lg_disc'])       # different set codes
    with pytest.raises(Exception, match='other labels'):
        risk.values(a1, mkl.make_context(info2, p2, 0, None, fix=fix2))


def assetlib_attach(book, info, csa=None):
    from almcore.assetlib import attach
    return attach(book, info, csa)


def test_missing_name_raises():
    """Item 2: a name the set (or the CSA table) does not define raises, naming it."""
    from almcore.assetlib import LabelError, attach
    sset, info, path, fix, book = _book()
    labels = os_.setup()[4]
    bad = dict(oracle.contracts()['usd_fixed_ois'], disc='GBP.OIS', ccy='USD') \
        if 'usd_fixed_ois' in oracle.contracts() else None
    c0 = list(oracle.contracts().values())[0]
    bad = dict(c0, disc='USD.SONIA')
    b = books.prepare([bad], labels)
    with pytest.raises(LabelError, match='USD.SONIA'):
        attach(b, info)
    with pytest.raises(LabelError, match='CPTY1'):              # netting set not in the CSA table
        attach(book, info, pf.CSATable((pf.CSA('OTHER', 'USD'),)))
    ok = attach(book, info, pf.CSATable((pf.CSA('CPTY1', 'USD'),)))
    assert set(ok.pk_netting.tolist()) <= {-1, 0}


def test_merge_keeps_values_and_origins():
    """Item 5: a merged book values its rows exactly as the parts did; origins are stable."""
    from almcore import assetlib
    sset, info, path, fix, book = _book()
    ctx = mkl.make_context(info, path, oracle.LATER, None, fix=fix)
    a = book.with_origin(3)
    b = book.with_origin(7)
    (mb, rowmap), = assetlib.merge([(a, [0, 2, 5]), (b, [1, 4])])
    va, vb, vm = (risk.values(x, ctx).pv for x in (a, b, mb))
    assert np.array_equal(vm, np.concatenate([va[[0, 2, 5]], vb[[1, 4]]]))
    assert mb.pk_origin.tolist() == [[3, 0], [3, 2], [3, 5], [7, 1], [7, 4]]
    assert rowmap.tolist() == [[0, 0], [0, 2], [0, 5], [1, 1], [1, 4]]


def test_deriv_view_equals_derivative_part():
    """Item 6: valuing only the derivative legs gives the derivative part of the full value."""
    sset, info, path, fix, book = _book()
    ctx = mkl.make_context(info, path, oracle.LATER, None, fix=fix)
    full = risk.values(book, ctx)
    dv = risk.values(book.deriv_view(), ctx)
    assert np.allclose(dv.pv, full.pvd, rtol=0, atol=1e-15)


def test_flowbook_required_columns():
    """Q5 (orchestrator's working answer): a supplier may omit only the optional columns (E, K);
    attach raises on a missing required one (R, V)."""
    from almcore.assetlib import FlowBook, attach
    from almcore.assetlib.attach import LabelError
    from almcore.assetlib import flowbook as fbm
    sset, info, path, fix, book = _book()
    labels = os_.setup()[4]
    fb = FlowBook([dict(type='FLOWS', label='a')], ('USD',), np.zeros((1, 30)),
                  np.ones((1, 31)), labels)
    attach(fb, info)                                   # no E, no K: accepted
    assert fbm.REQUIRED == ('R', 'V') and set(fbm.OPTIONAL) == {'E', 'K'}
    fb2 = FlowBook([dict(type='FLOWS', label='a')], ('USD',), np.zeros((1, 30)),
                   np.ones((1, 31)), labels)
    fb2.V = None                                       # a supplier that did not provide V
    with pytest.raises(LabelError, match='required column V'):
        attach(fb2, info)


def test_flowbook_rows():
    """Item 12: supplied rows (R, V, K) are read through the same entry points."""
    from almcore.assetlib import FlowBook, attach
    sset, info, path, fix, book = _book()
    labels = os_.setup()[4]
    R = np.zeros((2, 30)); R[:, 3] = [0.5, 0.25]
    V = np.full((2, 31), np.nan); V[:, :] = [[1.0], [2.0]]
    K = np.zeros((2, 31, 1)); K[:, :, 0] = [[-0.01], [-0.02]]
    fb = FlowBook([dict(type='FLOWS', label='a'), dict(type='FLOWS', label='b')],
                  ('USD', 'EUR'), R, V, labels, K=K, k_labels=('kr5y.USD',))
    at = attach(fb, info)
    ctx = mkl.make_context(info, path, 4, None, fix=fix)
    u = risk.values(at, ctx)
    assert u.lv.tolist() == [1.0, 2.0] and u.pv[0] == 1.0 and abs(u.pv[1] - 2.0 * ctx.fx_today(1)) < 1e-15
    plan = risk.RiskPlan([mkl.Shock('keyrate', 1e-4, key=1, ccy='USD', label='kr5y.USD'),
                          mkl.Shock('fx', 0.01, ccy='EUR')], info)
    k = risk.value_risk(at, ctx, plan)
    assert k.pk[0, 0] == -0.01 and abs(k.pk[1, 1] - u.pv[1] * 0.01) < 1e-15
    assert risk.receipts(at, fix, 0, 10)[:, 3].tolist() == [0.5, 0.25]
    with pytest.raises(Exception, match='EUR|USD|GBP'):
        attach(FlowBook([dict(type='FLOWS')], ('GBP',), R[:1], V[:1], labels), info)


def test_haircut_rules():
    """Item 9: haircuts by attribute and by time since purchase; the largest rule wins."""
    sset, info, path, fix, book = _book()
    hc = pf.Haircuts((pf.HaircutRule('sales', 'family', 'BOND', 0.02),
                      pf.HaircutRule('sales', '*', '*', 0.05, max_months_held=6),
                      pf.HaircutRule('receipts', 'type', 'FRN', 0.1)))
    fam = np.array([f == 'BOND' for f in book.pk_family])
    r1 = hc.rates(book, 'sales', held=np.full(book.npkg, 12))
    r2 = hc.rates(book, 'sales', held=np.full(book.npkg, 3))
    assert np.array_equal(r1, np.where(fam, 0.02, 0.0)) and np.all(r2 == 0.05)
    rr = hc.rates(book, 'receipts')
    assert np.array_equal(rr, np.array([0.1 if c['type'] == 'FRN' else 0.0 for c in book.contracts]))
    assert not hc.any('none') and hc.any('sales')
    # the attribute masks are computed once per book; the holding period applied per month
    for held in (3, 12):
        h = np.full(book.npkg, held)
        assert np.array_equal(pf.Haircuts.apply(hc.masks(book, 'sales'), book.npkg, h),
                              hc.rates(book, 'sales', held=h))


def test_prepare_is_thread_safe():
    """Review finding 12: ``books.prepare`` kept the book being prepared in module globals;
    two threads preparing different books at once must each get their own (serialised)."""
    import threading
    sset, info, path, fix, labels = os_.setup()
    cs = list(oracle.contracts().values())
    a_ref = books.prepare(cs[:3], labels)
    b_ref = books.prepare(cs[3:], labels)
    out = {}

    def run(k, c):
        for _ in range(3):
            out[k] = books.prepare(c, labels)
    th = [threading.Thread(target=run, args=('a', cs[:3])), threading.Thread(target=run, args=('b', cs[3:]))]
    for t in th:
        t.start()
    for t in th:
        t.join()
    for k, ref in (('a', a_ref), ('b', b_ref)):
        assert out[k].npkg == ref.npkg and out[k].names == ref.names
        assert np.array_equal(out[k].a['cf_amount'], ref.a['cf_amount'])


def test_sched_cache_is_versioned():
    """Review finding 12: the schedule cache file records the generator's version; a cache
    of another version is not read."""
    from almcore.assetlib import sched
    assert len(sched.VERSION) == 12


def test_buffer_named_stresses_net_gross():
    """Item 7: the worst named stress sets the buffer, net across agreements by default."""
    d = np.array([[-5.0, 3.0], [1.0, -4.0]])         # [stress, netting set]
    assert pf.buffer(d, 'net') == 3.0                  # worst net: stress 1 (-3)
    assert pf.buffer(d, 'gross') == 5.0                # worst gross: stress 0 (-5)


def test_funding_sale_respects_encumbrance_and_modes():
    """Items 7, 10: funding sales never sell encumbered units; priority vs pro rata;
    haircut on sale proceeds reduces what a sale raises."""
    from types import SimpleNamespace as NS
    b = NS(npkg=3, pk_liq_rank=np.array([1, 2, 3]), pk_origin=np.array([[0, 0], [0, 1], [0, 2]]))
    vals = {0: NS(pvc=np.array([1.0, 1.0, 1.0]))}
    q = {0: np.array([10.0, 10.0, 10.0])}
    enc = {0: np.array([10.0, 4.0, 0.0])}
    dq, raised, cost, hl = pf.funding_sale(q, enc, {0: b}, vals, 8.0, 0.0, 'priority')
    assert dq[0].tolist() == [0.0, -6.0, -2.0] and raised == 8.0
    dq, raised, _, _ = pf.funding_sale(q, enc, {0: b}, vals, 8.0, 0.0, 'pro_rata')
    assert np.allclose(dq[0], [0.0, -3.0, -5.0]) and abs(raised - 8.0) < 1e-12
    dq, raised, _, hl = pf.funding_sale(q, None, {0: b}, vals, 9.0, 0.0, 'priority',
                                        {0: np.array([0.1, 0.1, 0.1])})
    assert abs(dq[0][0] + 10.0) < 1e-12 and abs(hl - 1.0) < 1e-12


def test_short_dense_grid_and_spread_auto():
    """Items 1, 8: the stored-set grid holds the key tenors; with no spread paths in the set
    the forward view grades spreads to their long-term level by default."""
    g = scl.short_dense_grid()
    assert len(g) == 107 and all(np.any(np.isclose(g, k)) for k in (2, 5, 10, 20, 30))
    sset = os_.make_set(24)
    c = sset.role_index('A.CORP.USD')
    lt = (('A.CORP', 0.02),)
    auto = scl.conditional(sset, 0, 12, 24, scl.SpreadView('auto', lt, 12)).path(0)
    assert np.allclose(auto.zero[12 + 12:, c], 0.02)
    import dataclasses
    sp = dataclasses.replace(sset, meta={**sset.meta, 'spread_paths': True})
    scen = scl.conditional(sp, 0, 12, 12, scl.SpreadView('auto', lt, 12)).path(0)
    assert np.array_equal(scen.zero[13:25, c], sset.path(0).zero[13:25, c])



def test_compiled_kernels_in_use():
    """The compiled kernels are the ones imported unless ALMCORE_PURE=1 (a script that puts the
    source tree first must not silently fall back to the Python kernels)."""
    import os
    import almcore_path
    import almcore.assetlib.legkern as lk
    import almcore.marketlib.context as mc
    if os.environ.get('ALMCORE_PURE') == '1' or not (almcore_path.BUILD / 'almcore').is_dir():
        pytest.skip('pure-Python run')
    assert lk.__file__.endswith('.so') and mc.__file__.endswith('.so')


def test_net_outflow_buffer_rules():
    """Owner (2026-12-02, second refinement): net_s(h) = cumulative expected cash flow (the
    derivatives' settlements included) + (MTM_s(v + h) - MTM(v)); buffer = max(0, -min_s
    net_s(H)) ('total') or over every h ('peak').  (i) no derivatives: max(0, net outflow);
    (ii) a cash-flow surplus larger than the stressed margin loss: 0; (iv) today's MTM level
    does not matter; (v) 'peak' >= 'total'.  (iii) and (vi) are model tests."""
    from almcore.portfoliolib import buffers as bf
    H = 12
    pts = np.arange(1, H + 1)
    cf = np.full(H, -40.0)                    # receipts 60 - payments 100 a month
    cf[5] += 300.0
    # (i) no derivatives
    assert bf.buffer_from(cf, pts) == pytest.approx(12 * 40.0 - 300.0)
    assert bf.buffer_from(np.full(H, 5.0), pts) == 0.0
    # (ii) offsetting: surplus 600 over the window, stressed margin loss 250 -> 0
    surplus = np.full(H, 50.0)
    mtm0 = np.array([100.0, -20.0])
    fut = np.zeros((3, H, 2))                 # [none, stress_up, stress_down] x months x sets
    fut[:, :, 0], fut[:, :, 1] = 100.0, -20.0
    fut[2, :, 0] = 100.0 - 250.0 * pts / H    # a stress losing 250 by the horizon
    assert bf.buffer_from(surplus, pts, fut, mtm0) == 0.0
    # with the cash-flow ladder above, the stressed loss adds: 180 + 250
    assert bf.buffer_from(cf, pts, fut, mtm0) == pytest.approx(180.0 + 250.0)
    # (iv) today's MTM level does not matter: shift MTM today and at every point alike
    assert bf.buffer_from(cf, pts, fut + 1e6, mtm0 + 1e6) == pytest.approx(180.0 + 250.0)
    # (v) peak >= total; outflows first: peak is the cumulative outflow before the receipt
    late = np.full(H, -100.0)
    late[-1] += 1500.0
    assert bf.buffer_from(late, pts) == 0.0
    assert bf.buffer_from(late, pts, mode='peak') == pytest.approx(1100.0)
    # gross: one set's received margin does not offset another's payments
    fut2 = fut.copy()
    fut2[2, :, 1] = -20.0 + 250.0 * pts / H   # the other set gains what the first loses
    assert bf.buffer_from(cf, pts, fut2, mtm0, 'net') == pytest.approx(180.0)
    assert bf.buffer_from(cf, pts, fut2, mtm0, 'gross') == pytest.approx(430.0)
    # horizon points: the same at H
    p4 = np.array([1, 3, 6, 12])
    assert bf.buffer_from(cf, p4, fut[:, p4 - 1], mtm0) == pytest.approx(430.0)
