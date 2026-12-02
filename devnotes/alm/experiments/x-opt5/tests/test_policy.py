"""The exact/fast reproducibility setting and the inner-loop policy."""
import os
import sys
from dataclasses import replace

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from almopt import decision as dc, xmandate as xm                                    # noqa
from almopt.policy import InnerLoop, FIRST_OF_TRIAL                                 # noqa


@pytest.fixture(scope='module')
def inst():
    i = dc.Instance(1500, 600)
    return i, dc.evaluate_pool(i.prepare(), i.path, 0, i.edges), i.state(), i.target(), i.mkt()


def trials(st):
    return [replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b)
            for b in (1.0, 0.9, 1.1, 0.95, 1.05)]


def test_fast_mode_equals_cold_to_1e8(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, reproducibility='fast')
    assert d.mode == 'warm'
    for s2 in trials(st):
        p, ref = d.decide(s2, ca, lt, mk), xm.decide(md, s2, ca, lt, mk)
        assert abs(p.objective - ref.objective) <= 1e-9 * abs(ref.objective)
        assert np.allclose(p.sell_units.sum(), ref.sell_units.sum(), atol=1e-6)


def test_exact_mode_is_bit_equal(inst):
    i, ca, st, lt, mk = inst
    md = xm.default_mandate()
    d = xm.Decider(md, reproducibility='exact')
    for s2 in trials(st)[:3]:
        assert xm.plan_digest(d.decide(s2, ca, lt, mk)) == xm.plan_digest(xm.decide(md, s2, ca, lt, mk))
    with pytest.raises(ValueError):
        xm.Decider(md, reproducibility='quick')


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
