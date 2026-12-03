"""Live-modelx tests (CORE-1): aggregation through collect with release of finished decision
items, a framework's derived run Space, and liability compression.  T = 24, small books."""
import gc

import numpy as np
import pytest

import model_fixture as F  # noqa: F401  (sets the path, compiled kernels)
from almcore.portfoliolib import RunSpec, Scaled, StrategySpec
from model import build, universe as U

T = 24


@pytest.fixture(scope='module')
def m():
    import modelx as mx
    specs = {0: RunSpec(horizon=T), 2: RunSpec(horizon=T, strategy=StrategySpec('mandate'))}
    model = build.build_model(model_name='CORE1live', horizon=T, specs=specs,
                              templates=U.template_books(T, n_issuers=2), agg_runs=(0, 2),
                              agg_months=(0, 11, 23))
    yield model
    model.close()


def _decision_items():
    from modelx.core.space import ItemSpaceImpl
    gc.collect()
    n = 0
    for o in gc.get_objects():
        if isinstance(o, ItemSpaceImpl):
            try:
                base = o._dynbase if hasattr(o, '_dynbase') else None
                nm = getattr(base, 'name', '') if base is not None else ''
            except Exception:
                nm = ''
            if nm == 'Decision':
                n += 1
    return n


def test_collect_aggregates_and_releases(m):
    """Framework call 5: Path.collect over path ids returns the declared outputs per path and
    their sums; inside the private path items the finished decisions are released (del
    Decision[t] from the run's formula), so none survives the collect."""
    m.Path.path_ids = (0, 9001)
    before = _decision_items()
    res = m.Path.collect()
    assert _decision_items() == before
    for s in (0, 9001):
        ind = res.individual[s]
        R = m.Path[s].Run[0]
        for t in (0, 11, 23):
            assert ind.runs[0]['cash'][t] == pytest.approx(float(R.cash(t) @ m.Path[s].fxv(t)),
                                                          rel=1e-12)
        assert ind.runs[2]['shortfall'][23] == m.Path[s].Run[2].shortfall(23)
    # the direct (inspected) items keep their decisions (and the detector sees them)
    assert m.Path[0].Run[0].Decision[11].plan() is not None
    assert _decision_items() > before
    from almcore import aggregate
    ind = {s: res.individual[s].runs[0] for s in (0, 9001)}
    worst = aggregate.reduce(ind, 'shortfall', 'max')
    assert set(worst) == {0, 11, 23}
    tot = res.sum.shortfall
    assert tot[23] == pytest.approx(sum(res.individual[s].runs[r]['shortfall'][23]
                                        for s in (0, 9001) for r in (0, 2)))


def _items_by_space():
    """Live ItemSpace objects counted by the name of the Space they are items of."""
    from modelx.core.space import ItemSpaceImpl
    gc.collect()
    out = {}
    for o in gc.get_objects():
        if isinstance(o, ItemSpaceImpl):
            try:
                nm = o._dynbase.name if getattr(o, '_dynbase', None) is not None else o.name
            except Exception:
                continue
            out[nm] = out.get(nm, 0) + 1
    return out


def test_collect_releases_everything_per_path():
    """Review finding 3: everything per path (scenario path, fixings, market contexts,
    liabilities with the product model's items, supplier, runs, decisions) lives below the
    path item, so collecting N paths leaves nothing per path behind: no new items of any
    Space and no per-path entries in the static Spaces' Cells.  On 30e0f88 Market[s, ...],
    Liabilities[s] and Scenarios.path / fixings / context_for entries remained."""
    model = build.build_model(model_name='CORE1mem', horizon=T, specs={0: RunSpec(horizon=T)},
                              templates=U.template_books(T, n_issuers=1), agg_runs=(0,),
                              agg_months=(0, 11, 23), n_g2=6)
    try:
        sc = model.Scenarios
        model.Path.path_ids = (1, 2, 3, 4, 5, 6)
        before = _items_by_space()
        res = model.Path.collect()
        assert sorted(res.individual) == [1, 2, 3, 4, 5, 6]
        after = _items_by_space()
        grown = {k: after.get(k, 0) - before.get(k, 0) for k in after
                 if after.get(k, 0) > before.get(k, 0)}
        assert not grown, grown
        for name in ('path', 'fixings', 'context_for'):   # built only with compression
            assert name not in sc.cells or len(sc.cells[name]) == 0, name
    finally:
        model.close()


def test_trial_space_derived_from_run(m):
    """A framework's funding trial: a Space derived from Run whose only change is the input
    Cell ``run_spec`` (opening value b); everything else, the Decision child included, is the
    core's."""
    if 'Trial' not in m.Path.spaces:
        build.derive_run(m, 'Trial', lambda b: None,
                         lambda: RunSpec(horizon=T_, opening=Scaled(amount=b)),
                         refs=dict(RunSpec=RunSpec, Scaled=Scaled, T_=T))
    t = m.Path[0].Trial[2.0e6]
    assert abs(float(t.qty(-1)[0] @ m.Path[0].opening_val(-1).pv) - 2.0e6) < 1e-6
    c = t.cash(T - 1)
    assert np.all(np.isfinite(c))
    assert t.decision(11)['plan'].method == 'rule'
    t2 = m.Path[0].Trial[3.0e6]
    assert t2.value(T - 1) > t.value(T - 1)
    # the selection policy sees the trial's key as ``trial`` (Cell trial_id, set by derive_run)
    assert (t.trial_id(), t2.trial_id(), m.Path[0].Run[0].trial_id()) == (2.0e6, 3.0e6, 0)
    if 'Trial2' not in m.Path.spaces:
        pol = (('use_optimiser', lambda trial, k, as_of: trial > 2.5e6),)
        build.derive_run(m, 'Trial2', lambda b: None,
                         lambda: RunSpec(horizon=T_, opening=Scaled(amount=b),
                                         strategy=StrategySpec('rule', pol_)),
                         refs=dict(RunSpec=RunSpec, Scaled=Scaled, StrategySpec=StrategySpec,
                                   T_=T, pol_=pol))
    assert [m.Path[0].Trial2[b].decision(11)['plan'].method for b in (2.0e6, 3.0e6)] == \
        ['rule', 'lp']


def test_compression_option():
    """Liability compression (owner's decision: an option, full precision by default): with
    ratio 2 the 14 policies are represented by 7 weighted points; the error against full
    precision is reported by a Cell."""
    model = build.build_model(model_name='CORE1comp', horizon=12, compression=2.0,
                              templates=U.template_books(12, n_issuers=1),
                              specs={0: RunSpec(horizon=12)})
    try:
        L = model.Path[0].Liabilities
        e = L.compression_error()
        assert e['policies'] == 14 and 7 <= e['points'] <= 8      # >= 1 point per stratum
        # measured 0.97% (value) and 3.6% (key rates over the parallel sum): ~3x margin
        assert 0.0 < e['value_rel_err'] < 0.03 and 0.0 < e['kr_err_over_parallel'] < 0.10
        w = model.Compression.weights()
        assert len(w) == e['points'] and all(x > 0 for x in w.values())
        assert np.isfinite(L.payment(3))
    finally:
        model.close()
    full = build.build_model(model_name='CORE1full', horizon=12,
                             templates=U.template_books(12, n_issuers=1),
                             specs={0: RunSpec(horizon=12)})
    try:
        e = full.Path[0].Liabilities.compression_error()
        assert e['points'] == e['policies'] == 14 and e['value_rel_err'] == 0.0
    finally:
        full.close()


def test_fromrun_node_and_view_ids_checked():
    """Review finding 10: a run opening at node v0 from another run's state after a month other
    than v0 - 1 raises (it was accepted silently); a registered view id that collides with the
    model's own path ids raises (it replaced that path silently)."""
    from almcore.portfoliolib import FromRun
    with pytest.raises(ValueError, match='collides'):
        build.build_model(model_name='CORE1v', horizon=12, views_={5: lambda sc: None},
                          templates=U.template_books(12, n_issuers=1),
                          specs={0: RunSpec(horizon=12)})
    model = build.build_model(model_name='CORE1f', horizon=12,
                              templates=U.template_books(12, n_issuers=1),
                              specs={0: RunSpec(horizon=12),
                                     1: RunSpec(horizon=12, v0=6, opening=FromRun(0, 0, 3))})
    try:
        with pytest.raises(Exception, match='v0 - 1'):          # (modelx wraps it)
            model.Path[0].Run[1].cash(6)
    finally:
        model.close()


def test_decision_with_no_units_held():
    """FW-1: a funding trial below the answer sells every unit before a decision is reached
    (one zero-coupon bond maturing in month 2, sold and matured by month 5; annuity
    payments far larger).  The decision
    must run on the empty book -- rule and optimiser -- and the run must report its
    borrowing; it raised before (``Decision.held()`` returned None, which a Cell may not; with
    cohorts left at zero units the mandate index failed to reshape its 0-row columns)."""
    from almcore.assetlib import books
    from almcore.portfoliolib import Position
    T_ = 24
    z = dict(type='BOND', ccy='USD', disc='USD.OIS', tenor='6M', dc='Thirty360.BondBasis',
             coupon=0.0, zs=0.0, effective=U.serial(2024, 6, 28),
             termination=U.serial(2025, 3, 28), liq_rank=4, issuer='UST', rating='GOV',
             sector='GOV', par=('pvc', 1.0), label='zcb', **U.USD_KW)
    b = books.prepare([z], U.conventions())
    lean = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
    specs = {r: RunSpec(horizon=T_, opening=Position(books=((0, b),), units=(np.array([500.0]),)),
                        strategy=StrategySpec(kind, lean), label=kind)
             for r, kind in ((0, 'rule'), (1, 'mandate'))}
    # an empty book with cash to invest: the decision buys
    specs.update({r: RunSpec(horizon=T_, opening=Position(books=(), units=(),
                                                          cash=(('USD', 5000.0),)),
                             strategy=StrategySpec(kind, lean), label=kind + ', cash only')
                  for r, kind in ((2, 'rule'), (3, 'mandate'))})
    model = build.build_model(model_name='CORE1empty', horizon=T_, specs=specs,
                              templates=U.template_books(T_, n_issuers=1),
                              liabilities='annuity', annuity=dict(amount=100.0, decay=0.0,
                                                                  term=T_))
    try:
        for r in (0, 1):
            R = model.Path[0].Run[r]
            q5 = R.qty(5)                                      # matured at month 2
            assert R.qty(-1)[0][0] == 500.0 and (0 not in q5 or not np.any(q5[0]))
            pl = R.plan(11)                                    # the first decision
            assert len(pl.sell_units) == 0 and len(pl.buy_units) == 0
            assert R.shortfall(11) > 0.0 and R.shortfall(T_ - 1) > R.shortfall(11)
            assert np.isfinite(R.value(T_ - 1))
            assert np.allclose(model.Path[0].Run[r].Decision[11].gap_pre(),
                               -model.Path[0].liab_kr(11))
        for r in (2, 3):
            R = model.Path[0].Run[r]
            assert not R.qty(10)                             # nothing held before month 11
            pl = R.plan(11)
            assert len(pl.buy_units) > 0 and R.qty(11)       # bought from cash
            assert R.shortfall(T_ - 1) < 1e-9 and R.value(T_ - 1) > 0.0
    finally:
        model.close()


def test_decision_inputs_not_recomputed():
    """FW-1 (orchestrator's measurement): when a decision leaves a funding need, ``Run.plan``
    read ``Decision[t].inputs()`` after ``Run.decision`` had released ``Decision[t]`` -- the
    item was made again and the candidate pool priced, the unit tables built and the stressed
    values taken a second time (W1 trial: 90 pool pricings for 49 decisions).  The decision
    now hands its inputs to the plan: one pricing per decision; the run is unchanged."""
    from almcore.assetlib import books
    from almcore.portfoliolib import Position
    from model import helpers
    T_ = 36
    z = dict(type='BOND', ccy='USD', disc='USD.OIS', tenor='6M', dc='Thirty360.BondBasis',
             coupon=0.0, zs=0.0, effective=U.serial(2024, 6, 28),
             termination=U.serial(2034, 3, 28), liq_rank=4, issuer='UST', rating='GOV',
             sector='GOV', par=('pvc', 1.0), label='zcb')
    z.update(U.USD_KW)
    b = books.prepare([z], U.conventions())
    lean = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
    # a long bond, payments from cash: the funding rule sells after decisions; the two runs
    # strike their pools with different swap costs (their pools are not the same pool)
    specs = {r: RunSpec(horizon=T_, opening=Position(books=((0, b),), units=(np.array([3000.0]),)),
                        strategy=StrategySpec(kind, lean + extra), label=kind)
             for r, kind, extra in ((0, 'rule', ()), (1, 'mandate', (('swap_cost_bp_yr', 0.3),)))}
    model = build.build_model(model_name='CORE1inputs', horizon=T_, specs=specs,
                              templates=U.template_books(T_, n_issuers=1), liabilities='annuity',
                              annuity=dict(amount=100.0, decay=0.0, term=T_))
    calls = []
    real = helpers.struck_pool

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    helpers.struck_pool = counted
    try:
        model.Path.path_ids = (0,)
        model.Path.agg_runs = (0, 1)
        model.Path.agg_months = (T_ - 1,)
        res = model.Path.collect()              # released decisions, as a solve reads them
        n_dec = 2 * len([t for t in range(T_) if specs[0].is_decision(t)])
        assert len(calls) == n_dec, (len(calls), n_dec)
        for r in (0, 1):
            assert np.isfinite(res.individual[0].runs[r]['shortfall'][T_ - 1])
    finally:
        helpers.struck_pool = real
        model.close()


def test_pool_priced_once_per_path():
    """FW-1 (orchestrator, owner: instrument valuation not repeated per trial): the candidate
    pool offered at a decision month is struck on the path's market from the month's template
    with the run's bid-offer costs only -- nothing of the run's state -- so it is priced once
    per (path, month, costs) and shared by every run (and funding trial) on the path:
    ``Path.pool_struck_at`` / ``pool_values_at`` / ``pool_risk_at``.  Two runs with the same
    costs price each month's pool once; a run with other costs prices its own; the runs'
    results equal those of runs priced separately (another model, one run each)."""
    from model import helpers
    T_ = 36
    lean = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
    sp = {0: RunSpec(horizon=T_, strategy=StrategySpec('rule', lean), label='rule'),
          1: RunSpec(horizon=T_, strategy=StrategySpec('mandate', lean), label='mandate'),
          2: RunSpec(horizon=T_, strategy=StrategySpec('rule', lean + (('swap_cost_bp_yr', 0.3),)),
                     label='rule, other swap cost')}
    n_dec = len([t for t in range(T_) if sp[0].is_decision(t)])
    calls = []
    real = helpers.struck_pool

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)
    tpl = U.template_books(T_, n_issuers=1)
    model = build.build_model(model_name='CORE1pool', horizon=T_, specs=sp, templates=tpl)
    helpers.struck_pool = counted
    try:
        P = model.Path[0]
        rows = {r: [float(P.Run[r].cash(t) @ P.fxv(t)) for t in range(T_)] for r in sp}
        assert len(calls) == 2 * n_dec, (len(calls), n_dec)      # runs 0 and 1 share
    finally:
        helpers.struck_pool = real
        model.close()
    for r in sp:                                    # each run alone in its own model
        m1 = build.build_model(model_name=f'CORE1pool{r}', horizon=T_, specs={0: sp[r]},
                               templates=tpl)
        try:
            P1 = m1.Path[0]
            assert [float(P1.Run[0].cash(t) @ P1.fxv(t)) for t in range(T_)] == rows[r]
        finally:
            m1.close()
