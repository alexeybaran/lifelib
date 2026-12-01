"""Unit tests for solverlib (run: python -m pytest -q test_solverlib.py)."""
import math

import pytest

from solverlib import BracketError, least_feasible, root


# ---------------------------------------------------------------- least_feasible

@pytest.mark.parametrize('x0', [0.0, 1e-9, 0.3333333, 0.5, 0.9999999, 1.0])
def test_least_feasible_finds_threshold(x0):
    r = least_feasible(lambda x: x >= x0, -1.0, 2.0, xtol=1e-9) if x0 > -1 else None
    assert r.converged
    assert r.hi - r.lo <= 1e-9
    assert r.lo < x0 <= r.hi
    assert r.x == r.hi


def test_least_feasible_counts_and_history():
    r = least_feasible(lambda x: x >= 0.25, 0.0, 1.0, xtol=1e-6)
    # ceil(log2(1/1e-6)) = 20 bisections plus 2 bracket checks
    assert r.iterations == 20 and r.nfev == 22 and len(r.history) == 22
    assert r.history[0] == (1.0, True) and r.history[1] == (0.0, False)


def test_least_feasible_relative_tolerance():
    r = least_feasible(lambda x: x >= 12345.678, 0.0, 1e5, rtol=1e-6)
    assert r.hi - r.lo <= 1e-6 * r.hi
    assert abs(r.x - 12345.678) <= 1e-6 * 12345.678


def test_least_feasible_bracket_errors():
    with pytest.raises(BracketError, match='hi=.*infeasible'):
        least_feasible(lambda x: x >= 5, 0.0, 1.0, xtol=1e-3)
    with pytest.raises(BracketError, match='lo=.*already feasible'):
        least_feasible(lambda x: x >= -5, 0.0, 1.0, xtol=1e-3)


def test_least_feasible_argument_errors():
    with pytest.raises(ValueError):
        least_feasible(lambda x: True, 1.0, 1.0, xtol=1e-3)
    with pytest.raises(ValueError):
        least_feasible(lambda x: True, 0.0, 1.0)            # no tolerance
    with pytest.raises(ValueError):
        least_feasible(lambda x: True, 0.0, math.inf, xtol=1)


def test_least_feasible_without_bracket_check():
    calls = []
    r = least_feasible(lambda x: calls.append(x) or x >= 0.5, 0.0, 1.0, xtol=0.25,
                       check_bracket=False)
    assert 0.0 not in calls and 1.0 not in calls
    assert r.lo < 0.5 <= r.hi


def test_least_feasible_maxiter():
    r = least_feasible(lambda x: x >= 0.3, 0.0, 1.0, xtol=1e-12, maxiter=5)
    assert not r.converged and r.iterations == 5


def test_least_feasible_nonmonotone_returns_a_boundary_not_the_least():
    # feasible on [0.2, 0.3) and [0.6, 1]: bisection lands on a True/False boundary.
    pred = lambda x: 0.2 <= x < 0.3 or x >= 0.6
    r = least_feasible(pred, 0.0, 1.0, xtol=1e-6)
    assert pred(r.hi) and not pred(r.lo)
    assert abs(r.x - 0.6) < 1e-6       # misses the least feasible point 0.2


# ---------------------------------------------------------------- root

def test_root_affine_needs_one_interpolation():
    f = lambda x: 3.0 * x - 1.07
    r = root(f, 0.0, 1.0, xtol=1e-9)
    assert r.converged and f(r.hi) >= 0 and r.hi - r.lo <= 1e-9
    assert r.width == 0.0 or f(r.lo) < 0
    # 2 bracket checks + secant (exact) + one tolerance step
    assert r.nfev <= 4


@pytest.mark.parametrize('f,lo,hi,x0', [
    (lambda x: x ** 3 - 2 * x - 5, 2.0, 3.0, 2.0945514815423265),
    (lambda x: math.exp(x) - 10, 0.0, 5.0, math.log(10)),
    (lambda x: math.atan(x - 1.3), -10.0, 50.0, 1.3),
    (lambda x: min(x - 0.4, 0.1 * (x - 0.4)), 0.0, 1.0, 0.4),          # concave kink
    (lambda x: x - 0.7 if x > 0.7 else 50 * (x - 0.7), 0.0, 1.0, 0.7),
])
def test_root_known_roots(f, lo, hi, x0):
    r = root(f, lo, hi, xtol=1e-10)
    assert r.converged
    assert f(r.hi) >= 0 > f(r.lo)
    assert r.lo - 1e-10 <= x0 <= r.hi + 1e-10 or abs(r.hi - x0) < 2e-10
    assert r.hi - r.lo <= 1e-10 * 1.0001
    assert r.nfev < 60


def test_root_decreasing_function_labels_ends_by_sign():
    r = root(lambda x: 1.0 - x, 0.0, 3.0, xtol=1e-9)
    assert (1.0 - r.hi) >= 0 > (1.0 - r.lo)


def test_root_bracket_error():
    with pytest.raises(BracketError, match='same sign'):
        root(lambda x: x * x + 1, -1.0, 1.0, xtol=1e-6)


def test_root_exact_zero_at_end():
    r = root(lambda x: x - 1.0, 0.0, 1.0, xtol=1e-6)
    assert r.x == 1.0 and r.lo == 0.0 and r.nfev == 2


def test_root_discontinuous_still_brackets():
    f = lambda x: -1.0 if x < 0.123456 else 1.0
    r = root(f, 0.0, 1.0, xtol=1e-9)
    assert f(r.hi) > 0 > f(r.lo) and r.hi - r.lo <= 1e-9
    assert r.nfev < 80


def test_root_known_bracket_values_not_reevaluated():
    calls = []
    f = lambda x: calls.append(x) or 2 * x - 1
    r = root(f, 0.0, 1.0, xtol=1e-9, f_lo=-1.0, f_hi=1.0)
    assert 0.0 not in calls and 1.0 not in calls
    assert r.lo < 0.5 <= r.hi


def test_root_nan_raises():
    with pytest.raises(ValueError, match='NaN'):
        root(lambda x: float('nan') if x > 0.5 else x - 0.7, 0.0, 1.0, xtol=1e-6)


def test_root_relative_tolerance_large_scale():
    r = root(lambda x: x - 1.234567e9, 0.0, 1e10, rtol=1e-6)
    assert r.hi - r.lo <= 1e-6 * r.hi * 1.0001


def test_root_exact_interior_zero_is_zero_width():
    r = root(lambda x: 3.0 * x - 1.0, 0.0, 1.0, xtol=1e-9)
    assert r.x == r.lo == r.hi == 1.0 / 3.0
