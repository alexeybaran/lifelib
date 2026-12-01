"""solverlib -- generic bracketed scalar solvers (no insurance semantics).

Two entry points, both plain Python on plain callables:

* :func:`least_feasible` -- bisection for the least ``x`` in ``[lo, hi]`` at which a
  boolean predicate becomes true, assuming the predicate is monotone (false ... false,
  true ... true).  It returns a certified bracket: ``pred(result.lo)`` is False and
  ``pred(result.x)`` is True, ``result.x - result.lo <= tolerance``.
* :func:`root` -- a bracketed root of a continuous scalar function (Brent's zeroin:
  inverse quadratic / secant steps, bisection fallback) returning a sign-certified
  bracket, so that "least feasible" can be read off for an increasing residual.

Neither caches anything; each evaluation is the caller's business.  Every evaluation is
recorded in ``result.history`` so that a caller can audit monotonicity afterwards.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

__all__ = ['BracketError', 'NonConvergence', 'Result', 'least_feasible', 'root', 'tolerance']


class BracketError(ValueError):
    """The initial interval does not bracket the answer."""


class NonConvergence(RuntimeError):
    """The iteration budget ran out before the tolerance was met."""


@dataclass
class Result:
    x: float                       # the answer: least feasible point / feasible-side root end
    lo: float                      # infeasible side (pred False / f < 0 for increasing f)
    hi: float                      # feasible side (pred True / f >= 0)
    nfev: int                      # evaluations of pred or f, bracket checks included
    iterations: int                # evaluations after the bracket checks
    converged: bool
    history: list = field(default_factory=list)   # (x, value) in evaluation order

    @property
    def width(self):
        return abs(self.hi - self.lo)


def tolerance(x, xtol, rtol):
    """The stopping width at ``x``: ``xtol + rtol * |x|``."""
    return xtol + rtol * abs(x)


def _check_interval(lo, hi, xtol, rtol):
    for name, value in (('lo', lo), ('hi', hi)):
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('%s must be a finite number, not %r' % (name, value))
    if not lo < hi:
        raise ValueError('need lo < hi, got lo=%r hi=%r' % (lo, hi))
    if xtol < 0 or rtol < 0 or (xtol == 0 and rtol == 0):
        raise ValueError('need xtol >= 0, rtol >= 0 and not both zero')


def least_feasible(pred, lo, hi, *, xtol=0.0, rtol=0.0, maxiter=200, check_bracket=True):
    """Least ``x`` in ``(lo, hi]`` with ``pred(x)`` True, by bisection.

    ``pred`` must be monotone on ``[lo, hi]``: once true, true for every larger ``x``.  The
    function cannot verify that; ``result.history`` lets the caller look for violations.

    Bracket checks (``check_bracket=True``): ``pred(hi)`` must be True (else
    :class:`BracketError`, "hi is infeasible") and ``pred(lo)`` must be False (else
    :class:`BracketError`, "lo is already feasible"); both evaluations count in ``nfev``.
    With ``check_bracket=False`` the caller asserts both, and they are not evaluated.

    Stops when ``hi - lo <= xtol + rtol * |hi|``.  Returns :class:`Result` with ``x = hi``.
    """
    _check_interval(lo, hi, xtol, rtol)
    history = []

    def ev(x):
        v = bool(pred(x))
        history.append((x, v))
        return v

    if check_bracket:
        if not ev(hi):
            raise BracketError('least_feasible: hi=%r is infeasible; widen the interval' % hi)
        if ev(lo):
            raise BracketError('least_feasible: lo=%r is already feasible; the least '
                               'feasible point is at or below lo' % lo)
    nbracket = len(history)
    it = 0
    while hi - lo > tolerance(hi, xtol, rtol):
        if it >= maxiter:
            return Result(hi, lo, hi, len(history), it, False, history)
        mid = lo + 0.5 * (hi - lo)
        if mid <= lo or mid >= hi:          # interval at float resolution
            break
        if ev(mid):
            hi = mid
        else:
            lo = mid
        it += 1
    return Result(hi, lo, hi, len(history), len(history) - nbracket, True, history)


def root(f, lo, hi, *, xtol=0.0, rtol=0.0, maxiter=200, f_lo=None, f_hi=None):
    """Bracketed root of a continuous ``f`` on ``[lo, hi]`` (Brent's zeroin).

    ``f(lo)`` and ``f(hi)`` must have opposite signs or one be zero
    (else :class:`BracketError`).  Pass ``f_lo``/``f_hi`` if already known (they are then
    not evaluated and not counted).  Each step is inverse quadratic interpolation or secant
    when it falls safely inside the bracket and shrinks it fast enough, else bisection; a
    step shorter than the tolerance is lengthened to the tolerance, so the final bracket
    is sign-certified, not just a small step.

    Stops when the bracket ``[a, b]`` with ``f(a) * f(b) <= 0`` is at most
    ``xtol + rtol * |b|`` wide (or ``f`` is exactly zero somewhere).  Returns
    :class:`Result` where ``hi`` is the end with ``f >= 0`` and ``lo`` the end with
    ``f < 0`` (for an increasing residual: hi = least feasible point within tolerance),
    and ``x = hi``.
    """
    _check_interval(lo, hi, xtol, rtol)
    history = []

    def ev(x):
        v = float(f(x))
        if math.isnan(v):
            raise ValueError('root: f(%r) is NaN' % x)
        history.append((x, v))
        return v

    a, b = float(lo), float(hi)
    fa = ev(a) if f_lo is None else float(f_lo)
    fb = ev(b) if f_hi is None else float(f_hi)
    nbracket = len(history)
    if fa * fb > 0:
        raise BracketError('root: f(lo)=%r and f(hi)=%r have the same sign; '
                           'no bracket on [%r, %r]' % (fa, fb, lo, hi))

    def result(conv, it, pair):
        # Sign-labelled ends of the final bracket: hi where f >= 0, lo where f < 0.  An
        # exact zero is returned as lo = hi = x (a caller that needs an evaluated
        # infeasible neighbour evaluates x - tolerance itself).
        (x1, f1), (x2, f2) = pair
        if f1 >= 0 and f2 < 0:
            return Result(x1, x2, x1, len(history), it, conv, history)
        if f2 >= 0 and f1 < 0:
            return Result(x2, x1, x2, len(history), it, conv, history)
        xz = x1 if f1 == 0.0 else x2       # an exact zero: a zero-width bracket
        return Result(xz, xz, xz, len(history), it, conv, history)

    if fa == 0.0 or fb == 0.0:
        return result(True, 0, ((a, fa), (b, fb)))
    c, fc = a, fa
    d = e = b - a
    it = 0
    while True:
        if fb * fc > 0:
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 0.5 * tolerance(b, xtol, rtol)
        m = 0.5 * (c - b)
        if abs(m) <= tol1 or fb == 0.0:
            return result(True, it, ((b, fb), (c, fc)))
        if it >= maxiter:
            return result(False, it, ((b, fb), (c, fc)))
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:                         # secant
                p = 2.0 * m * s
                q = 1.0 - s
            else:                              # inverse quadratic interpolation
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * m * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0:
                q = -q
            else:
                p = -p
            if 2.0 * p < min(3.0 * m * q - abs(tol1 * q), abs(e * q)):
                e, d = d, p / q                # accept interpolation
            else:
                d = e = m                      # bisection
        else:
            d = e = m
        a, fa = b, fb
        b = b + (d if abs(d) > tol1 else math.copysign(tol1, m))
        fb = ev(b)
        it += 1
