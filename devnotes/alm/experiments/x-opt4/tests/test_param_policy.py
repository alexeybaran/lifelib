"""The parametric path (compile once, update declared numbers), the exact/fast setting and
the inner-loop policy."""
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import decision as dc, xmandate as xm, NonLinearError, StructureChanged  # noqa
from almopt.param import ParamSession                                              # noqa
from almopt.policy import InnerLoop, FIRST_OF_TRIAL                                 # noqa
from almopt.state import LiabTarget, Candidates                                     # noqa


@pytest.fixture(scope='module')
def inst():
    i = dc.Instance(1500, 600)
    return i, dc.evaluate_pool(i.prepare(), i.path, 0, i.edges), i.state(), i.target(), i.mkt()


def trials(st):
    return [replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b)
            for b in (1.0, 0.9, 1.1, 0.95, 1.05)]


def shocked(ev, rng):
    kw = {k: getattr(ev, k) for k in ev.__dataclass_fields__}
    for k in ('v', 'vcash', 'vccy', 'kr', 'krd', 'lad', 'carry', 'cost'):
        kw[k] = kw[k] * (1 + 0.02 * rng.standard_normal(kw[k].shape))
    return type(ev)(**kw)


def test_param_trials_equal_cold_and_check_every_call(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, mode='param', declare=xm.DECLARE_TRIALS, check_every=1)
    for s2 in trials(st):
        p, ref = d.decide(s2, ca, lt, mk), xm.decide(md, s2, ca, lt, mk)
        assert abs(p.objective - ref.objective) <= 1e-9 * abs(ref.objective)
        assert np.allclose(p.sell_units.sum(), ref.sell_units.sum(), atol=1e-6)
    assert d.session.stats['record'] == 1 and d.session.stats['update'] == 4
    assert d.session.stats['checked'] == 5          # first recording + 4 full-rebuild checks


def test_param_shocks_equal_cold(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    rng = np.random.default_rng(1)
    d = xm.Decider(md, reproducibility='fast', declare=xm.DECLARE_SHOCKS, check_every=2)
    assert d.mode == 'param'
    for _ in range(4):
        st2 = replace(st, ev=shocked(st.ev, rng))
        ca2 = Candidates(book=ca.book, ev=shocked(ca.ev, rng), tiehash=ca.tiehash)
        lt2 = LiabTarget(value_ccy=lt.value_ccy, kr=lt.kr * (1 + 0.02 * rng.standard_normal(10)),
                         lad=lt.lad)
        p, ref = d.decide(st2, ca2, lt2, mk), xm.decide(md, st2, ca2, lt2, mk)
        assert abs(p.objective - ref.objective) <= 1e-9 * abs(ref.objective)
    assert d.session.stats['record'] == 1


def test_undeclared_change_is_caught(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, mode='param', declare={'held': ('q', 'free'), 'ccys': ('cash0',),
                                              '': ('base',)})
    s0, s1 = trials(st)[:2]
    d.decide(s0, ca, lt, mk)
    p = d.decide(s1, ca, lt, mk)                    # absq changed, not declared: solved cold
    reasons = d.session.stats['rebuild_reasons']
    assert reasons and reasons[0][0] == 'undeclared' and 'held.absq' in reasons[0][1]
    assert d.session.stats['rebuild'] == 1
    d.decide(s1, ca, lt, mk)                        # same inputs again: recorded again
    assert d.session.stats['record'] == 2
    assert abs(p.objective - xm.decide(md, s1, ca, lt, mk).objective) < 1e-9 * abs(p.objective)
    strict = ParamSession(d._build, d.session.declare, strict=True)
    strict.solve(xm.decision_data(md.params, s0, ca, lt, mk))
    with pytest.raises(StructureChanged, match='not declared'):
        strict.solve(xm.decision_data(md.params, s1, ca, lt, mk))


def test_structure_change_rebuilds_and_bilinear_falls_back(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, mode='param', declare=xm.DECLARE_TRIALS)
    d.decide(st, ca, lt, mk)
    st3 = replace(st, q=st.q[:-5], free=st.free[:-5], cohort=st.cohort[:-5], row=st.row[:-5],
                  attrs={k: v[:-5] for k, v in st.attrs.items()},
                  ev=type(st.ev)(**{k: (getattr(st.ev, k)[:-5] if k != 'flows' else st.ev.flows)
                                    for k in st.ev.__dataclass_fields__}))
    p = d.decide(st3, ca, lt, mk)
    assert d.session.stats['rebuild_reasons'][-1][0] == 'structure'
    assert d.session.stats['rebuild'] == 1 and d.session.stats['record'] == 1
    assert abs(p.objective - xm.decide(md, st3, ca, lt, mk).objective) < 1e-9 * abs(p.objective)
    both = dict(xm.DECLARE_SHOCKS)
    both['held'] = both['held'] + ('q', 'free', 'absq')       # q x kr: bilinear
    d2 = xm.Decider(md, mode='param', declare=both)
    p2 = d2.decide(st, ca, lt, mk)
    assert d2.session.stats['not_linear'] == 1 and 'not linear' in d2.session.stats['why_not_linear']
    assert abs(p2.objective - xm.decide(md, st, ca, lt, mk).objective) < 1e-9 * abs(p2.objective)


def test_exact_mode_is_bit_equal(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, reproducibility='exact')
    for s2 in trials(st)[:3]:
        assert xm.plan_digest(d.decide(s2, ca, lt, mk)) == xm.plan_digest(xm.decide(md, s2, ca, lt, mk))
    with pytest.raises(ValueError):
        xm.Decider(md, reproducibility='quick')
    with pytest.raises(ValueError):
        xm.Decider(md, mode='param')


def test_inner_loop_policies(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    seq = trials(st)[:3]
    for name, lp_count in (('optimiser', 6), ('rule', 0), ('first_of_trial', 2)):
        loop = InnerLoop(md, name, reproducibility='exact')
        methods = []
        for trial in range(2):
            for s2 in seq:
                methods.append(loop.decide(s2, ca, lt, mk, trial=trial).method)
        assert loop.counts['lp'] == lp_count and methods.count('lp') == lp_count
        assert set(methods) <= {'lp', 'rule'}
    loop = InnerLoop(md, FIRST_OF_TRIAL)
    assert loop.decide(st, ca, lt, mk, trial=5, k=3).method == 'rule'
    every = InnerLoop(md, lambda trial, k, as_of: as_of == 0)
    assert every.decide(st, ca, lt, mk).method == 'lp'
