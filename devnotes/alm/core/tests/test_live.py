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
        L = model.Liabilities[0]
        e = L.compression_error()
        assert e['policies'] == 14 and 7 <= e['points'] <= 8      # >= 1 point per stratum
        assert 0.0 <= e['value_rel_err'] < 1.0 and np.isfinite(e['kr_err_over_parallel'])
        w = model.Compression.weights()
        assert len(w) == e['points'] and all(x > 0 for x in w.values())
        assert np.isfinite(L.payment(3))
    finally:
        model.close()
    full = build.build_model(model_name='CORE1full', horizon=12,
                             templates=U.template_books(12, n_issuers=1),
                             specs={0: RunSpec(horizon=12)})
    try:
        e = full.Liabilities[0].compression_error()
        assert e['points'] == e['policies'] == 14 and e['value_rel_err'] == 0.0
    finally:
        full.close()
