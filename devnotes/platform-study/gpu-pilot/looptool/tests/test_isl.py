"""Numerical and structural tests for the streaming schedule."""
from itertools import product
from random import Random
from types import SimpleNamespace
import pytest

from ..absint import add, const, floordiv, mod, mul, offset_of, sub, sym
from ..schedule import _clock, _distance, _sequence
from .run_diagnostics import report


def test_cyclic_and_declared_reads():
    raw = report('toy_config.json')
    assert {'z', 'd', 's', 'w', 'rr'} <= {p['cell'] for p in raw.problems}
    assert {'p', 'q'} & {p['cell'] for p in raw.problems}
    assert raw.delayed['y'] == 1
    declared = report('toy_config_declared.json')
    assert not declared.problems
    assert declared.hist_depth['x', ()] == 6


def test_offsets_with_policy_symbols():
    t = sym('t')
    m = add(t, sym('initial_month'))
    start = sub(mul(floordiv(m, const(12), ()), const(12)), sym('initial_month'))
    assert offset_of(start, 't') == (-11, 0)
    # A congruence, not independent rounding errors.
    assert offset_of(add(start, mod(m, const(12), ())), 't') == (0, 0)


def test_same_point_self_read_is_rejected():
    problems = []
    _sequence([0], {0: {0}}, {0: SimpleNamespace(name='a')}, problems)
    assert problems and problems[0]['cell'] == 'a'


def test_multidimensional_read():
    cells = {key: SimpleNamespace(cell=SimpleNamespace(name='position'), bind={'timing': (key, str(key))})
             for key in range(2)}
    cfg = {'dense_phases': {'position': {'name':'j', 'width':9}}}
    ref = SimpleNamespace(callee=0, offset=(-13, 1))
    assert _distance(cells, cfg, {0: 0, 1: 1}, 1, ref) == (0, 14)


def test_integer_retiming_against_enumeration():
    rng = Random(8421)
    for _ in range(80):
        pairs = [(r, SimpleNamespace(callee=p, offset=(-2, rng.randrange(-2, 3))))
                 for r in range(3) for p in range(3) if rng.random() < 0.45]
        feasible = [v for v in product(range(5), repeat=3)
                    if all(v[r] >= v[x.callee] + x.offset[1] for r, x in pairs)]
        if feasible:
            assert tuple(_clock(range(3), pairs).values()) == min(feasible, key=sum)
        else:
            with pytest.raises(ValueError):
                _clock(range(3), pairs)
