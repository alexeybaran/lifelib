"""solverlib core: one generic bracketed-solver interface for funding and premium solves.

Reconciled from X-SBA (``least_feasible``, monotone-predicate bisection with a certified
bracket) and X-PREM (``root`` = Brent with jump detection, ``root_affine``).  Every entry
point returns a ``Result`` and **never raises** on a numerical outcome (inside ``collect`` a
raise loses the whole domain): the caller reads ``status``.

    root(f, lo, hi, *, xtol, rtol=0, ftol=None, maxiter=100)      -> Result   # Brent
    least_feasible(pred, lo, hi, *, xtol, rtol=0, maxiter=200)    -> Result   # bisection
    root_affine(f, x0, x1, *, check=True, rtol=1e-9, atol=0)      -> Result   # 2 (+1) evals
    Result: x, fx, lo, hi, flo, fhi, evaluations, status, history
    status: converged | jump | no_sign_change | max_iter | affine_check_failed

``least_feasible`` returns ``x = hi`` with ``pred(lo)`` False and ``pred(hi)`` True
(``fx`` = 1.0 for True); a bracket that does not bracket (``pred(hi)`` False or ``pred(lo)``
True) is ``no_sign_change``.  No caching: each evaluation is the caller's business.
"""
from __future__ import annotations

import math

__all__ = ['Result', 'root', 'least_feasible', 'root_affine', 'STATUSES']

STATUSES = ('converged', 'jump', 'no_sign_change', 'max_iter', 'affine_check_failed')


class Result:
    __slots__ = ('x', 'fx', 'status', 'evaluations', 'lo', 'hi', 'flo', 'fhi', 'history')

    def __init__(self, x, fx, status, evaluations, bracket=(math.nan, math.nan),
                 fbracket=(math.nan, math.nan), history=()):
        self.x = x
        self.fx = fx
        self.status = status
        self.evaluations = evaluations
        self.lo, self.hi = bracket
        self.flo, self.fhi = fbracket
        self.history = list(history)

    @property
    def converged(self):
        return self.status == 'converged'

    def value(self):
        """x if converged, else raise (for code that cannot handle a failed solve)."""
        if self.status != 'converged':
            raise ValueError(f'{self.status}: x={self.x!r}, fx={self.fx!r}')
        return self.x

    def as_tuple(self):
        """Hashable, picklable, collect-safe: (x, fx, status, evaluations, lo, hi)."""
        return (self.x, self.fx, self.status, self.evaluations, self.lo, self.hi)

    def __repr__(self):
        return (f'Result(x={self.x!r}, fx={self.fx!r}, status={self.status!r}, '
                f'evaluations={self.evaluations}, bracket=({self.lo!r}, {self.hi!r}))')


def _ev(f, x, hist):
    v = float(f(x))
    hist.append((x, v))
    return v


def _finish(a, fa, b, fb, n, status, hist=()):
    x, fx = (a, fa) if abs(fa) <= abs(fb) else (b, fb)
    return Result(x, fx, status, n, (min(a, b), max(a, b)), (fa, fb) if a < b else (fb, fa), hist)


JUMP_RTOL = 1e-7


def _jump_tol(ftol, fa, fb):
    """|f| above which a collapsed bracket is a jump: ftol if > 0; 0 disables the test;
    None or < 0: JUMP_RTOL x max(|f(lo)|, |f(hi)|)."""
    if ftol is None or ftol < 0:
        return JUMP_RTOL * max(abs(fa), abs(fb))
    return ftol


def root(f, lo, hi, *, xtol=1e-10, rtol=0.0, ftol=None, maxiter=100, flo=None, fhi=None):
    """Brent's method on [lo, hi].  ``flo``/``fhi`` reuse known end values (not counted).

    Stops when the bracket is below ``2 * xtol`` (or, with ftol > 0, when |f| <= ftol).  A
    bracket that collapses while |f| stays above the jump tolerance (``_jump_tol``) is reported
    as ``jump``: the residual is discontinuous there and no x meets the target.
    """
    n = 0
    hist = []
    a, b = float(lo), float(hi)
    if flo is None:
        fa = _ev(f, a, hist); n += 1
    else:
        fa = float(flo)
    if fhi is None:
        fb = _ev(f, b, hist); n += 1
    else:
        fb = float(fhi)
    if fa == 0.0:
        return Result(a, fa, 'converged', n, (a, b), (fa, fb))
    if fb == 0.0:
        return Result(b, fb, 'converged', n, (a, b), (fa, fb))
    if math.isnan(fa) or math.isnan(fb) or (fa > 0) == (fb > 0):
        return _finish(a, fa, b, fb, n, 'no_sign_change')
    jtol = _jump_tol(ftol, fa, fb)
    stop_f = ftol if (ftol is not None and ftol > 0) else 0.0
    c, fc = a, fa
    d = e = b - a
    while True:
        if (fb > 0) == (fc > 0):
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 2.0 * 2.2e-16 * abs(b) + 0.5 * (xtol + rtol * abs(b))
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0.0 or abs(fb) <= stop_f:
            if jtol > 0.0 and abs(fb) > jtol:
                status = 'jump'
            else:
                status = 'converged'
            lo_, hi_ = (b, c) if b < c else (c, b)
            return Result(b, fb, status, n, (lo_, hi_), (fb, fc) if b < c else (fc, fb), hist)
        if n >= maxiter:
            lo_, hi_ = (b, c) if b < c else (c, b)
            return Result(b, fb, 'max_iter', n, (lo_, hi_), (fb, fc) if b < c else (fc, fb), hist)
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * xm * s
                q = 1.0 - s
            else:
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * xm * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0:
                q = -q
            p = abs(p)
            if 2.0 * p < min(3.0 * xm * q - abs(tol1 * q), abs(e * q)):
                e, d = d, p / q
            else:
                d = xm
                e = d
        else:
            d = xm
            e = d
        a, fa = b, fb
        if abs(d) > tol1:
            b += d
        else:
            b += tol1 if xm > 0 else -tol1
        fb = _ev(f, b, hist); n += 1


def least_feasible(pred, lo, hi, *, xtol=0.0, rtol=0.0, maxiter=200, check_bracket=True):
    """Least ``x`` in ``(lo, hi]`` with ``pred(x)`` True, by bisection on a predicate assumed
    monotone (false ... false, true ... true).  Stops when hi - lo <= xtol + rtol |hi|."""
    if not (xtol > 0 or rtol > 0) or not lo < hi:
        raise ValueError('need lo < hi and a positive tolerance')   # a usage error, not a result
    hist = []

    def ev(x):
        v = bool(pred(x))
        hist.append((x, v))
        return v

    if check_bracket:
        if not ev(hi):
            return Result(hi, 0.0, 'no_sign_change', len(hist), (lo, hi), (math.nan, 0.0), hist)
        if ev(lo):
            return Result(lo, 1.0, 'no_sign_change', len(hist), (lo, hi), (1.0, 1.0), hist)
    it = 0
    while hi - lo > xtol + rtol * abs(hi):
        if it >= maxiter:
            return Result(hi, 1.0, 'max_iter', len(hist), (lo, hi), (0.0, 1.0), hist)
        mid = lo + 0.5 * (hi - lo)
        if mid <= lo or mid >= hi:
            break
        if ev(mid):
            hi = mid
        else:
            lo = mid
        it += 1
    return Result(hi, 1.0, 'converged', len(hist), (lo, hi), (0.0, 1.0), hist)


def root_affine(f, x0, x1, *, check=True, rtol=1e-9, atol=0.0):
    """Root of an affine residual from two evaluations; a third checks it
    (``affine_check_failed`` when |f(x*)| > atol + rtol max(|f(x0)|, |f(x1)|))."""
    f0 = float(f(x0))
    f1 = float(f(x1))
    if f1 == f0:
        return Result(x0, f0, 'no_sign_change', 2, (x0, x1), (f0, f1))
    x = x0 - f0 * (x1 - x0) / (f1 - f0)
    if not check:
        return Result(x, math.nan, 'converged', 2, (x0, x1), (f0, f1))
    fx = float(f(x))
    ok = abs(fx) <= atol + rtol * max(abs(f0), abs(f1))
    return Result(x, fx, 'converged' if ok else 'affine_check_failed', 3, (x0, x1), (f0, f1))
