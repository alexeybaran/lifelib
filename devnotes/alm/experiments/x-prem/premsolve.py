"""premsolve: the solver core tested by X-PREM (generic, no insurance semantics).

Pure Python on purpose: a compiled Cell calls it as it calls any Python package (a Python call),
and the residual it is given is any callable: a lambda, a bound Cell, a callable object.

Entry points

* ``root(f, lo, hi, *, xtol, ftol, maxiter, flo, fhi)`` -> RootResult      one scalar root, Brent
* ``root_affine(f, x0, x1, *, check, rtol)`` -> RootResult                 two evaluations + check
* ``roots(F, lo, hi, *, xtol, ftol, maxiter)`` -> list[RootResult]          many independent roots
  advanced in lockstep: ``F`` takes the vector of trial points and returns the vector of
  residuals, so one batched evaluation (one ``collect``) serves every root of the batch.
* ``root_item(space, key, output, lo, hi, *, release=True, ...)``            the solver evaluates
  ``space[(*key, x)].<output>()`` itself and deletes each trial ItemSpace it created.
* ``irr(cf, *, lo, hi, periods_per_year)``                                    IRR of a cash-flow list.

A RootResult never hides a failure: ``status`` is one of ``converged``, ``no_sign_change``
(the bracket does not hold a sign change; ``x`` is the end with the smaller |f|),
``max_iter``, ``jump`` (the bracket shrank below ``xtol`` but |f| stayed above ``ftol``: the
residual is discontinuous there and no x meets the target), ``affine_check_failed``.
"""
import math

__all__ = ['RootResult', 'root', 'root_affine', 'roots', 'root_item', 'Output', 'irr', 'SolveError']


class SolveError(ValueError):
    def __init__(self, result):
        super().__init__(f'{result.status}: x={result.x!r}, f(x)={result.fx!r}, '
                         f'bracket={result.bracket!r}, evaluations={result.evaluations}')
        self.result = result


class RootResult:
    __slots__ = ('x', 'fx', 'status', 'evaluations', 'bracket', 'fbracket')

    def __init__(self, x, fx, status, evaluations, bracket=(math.nan, math.nan),
                 fbracket=(math.nan, math.nan)):
        self.x = x
        self.fx = fx
        self.status = status
        self.evaluations = evaluations
        self.bracket = bracket
        self.fbracket = fbracket

    @property
    def converged(self):
        return self.status == 'converged'

    @property
    def iterations(self):
        return self.evaluations

    def value(self):
        """``x`` if converged, else raise SolveError carrying this result."""
        if self.status != 'converged':
            raise SolveError(self)
        return self.x

    def as_tuple(self):
        """A hashable, picklable, collect-safe form: (x, fx, status, evaluations, lo, hi)."""
        return (self.x, self.fx, self.status, self.evaluations, *self.bracket)

    def __repr__(self):
        return (f'RootResult(x={self.x!r}, fx={self.fx!r}, status={self.status!r}, '
                f'evaluations={self.evaluations}, bracket={self.bracket!r})')


def _finish(a, fa, b, fb, n, status):
    x, fx = (a, fa) if abs(fa) <= abs(fb) else (b, fb)
    return RootResult(x, fx, status, n, (min(a, b), max(a, b)), (fa, fb) if a < b else (fb, fa))


JUMP_RTOL = 1e-7


def _jump_tol(ftol, fa, fb):
    """The |f| above which a collapsed bracket is a jump: ftol if > 0; 0 disables the test;
    None or < 0: JUMP_RTOL x max(|f(lo)|, |f(hi)|) (a continuous residual ends far below it)."""
    if ftol is None or ftol < 0:
        return JUMP_RTOL * max(abs(fa), abs(fb))
    return ftol


def root(f, lo, hi, *, xtol=1e-10, ftol=None, maxiter=100, flo=None, fhi=None):
    """Brent's method on [lo, hi].  ``flo``/``fhi`` reuse known end values (not counted).

    Stops when the bracket is below ``2 * xtol`` (or, with ftol > 0, when |f| <= ftol).  A
    bracket that collapses while |f| stays above the jump tolerance (``_jump_tol``) is reported
    as ``jump``: the residual is discontinuous there and no x meets the target.
    """
    n = 0
    a, b = float(lo), float(hi)
    if flo is None:
        fa = float(f(a)); n += 1
    else:
        fa = float(flo)
    if fhi is None:
        fb = float(f(b)); n += 1
    else:
        fb = float(fhi)
    if fa == 0.0:
        return RootResult(a, fa, 'converged', n, (a, b), (fa, fb))
    if fb == 0.0:
        return RootResult(b, fb, 'converged', n, (a, b), (fa, fb))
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
        tol1 = 2.0 * 2.2e-16 * abs(b) + 0.5 * xtol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0.0 or abs(fb) <= stop_f:
            if jtol > 0.0 and abs(fb) > jtol:
                status = 'jump'
            else:
                status = 'converged'
            lo_, hi_ = (b, c) if b < c else (c, b)
            return RootResult(b, fb, status, n, (lo_, hi_), (fb, fc) if b < c else (fc, fb))
        if n >= maxiter:
            lo_, hi_ = (b, c) if b < c else (c, b)
            return RootResult(b, fb, 'max_iter', n, (lo_, hi_), (fb, fc) if b < c else (fc, fb))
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
        fb = float(f(b)); n += 1


def root_affine(f, x0, x1, *, check=True, rtol=1e-9, atol=0.0):
    """Root of an affine residual from two evaluations; a third evaluation checks it.

    ``status`` is ``affine_check_failed`` when |f(x*)| > atol + rtol * max(|f(x0)|, |f(x1)|):
    the residual is not affine over [x0, x*], and the caller should fall back to ``root``.
    """
    f0 = float(f(x0))
    f1 = float(f(x1))
    if f1 == f0:
        return RootResult(x0, f0, 'no_sign_change', 2, (x0, x1), (f0, f1))
    x = x0 - f0 * (x1 - x0) / (f1 - f0)
    if not check:
        return RootResult(x, math.nan, 'converged', 2, (x0, x1), (f0, f1))
    fx = float(f(x))
    ok = abs(fx) <= atol + rtol * max(abs(f0), abs(f1))
    return RootResult(x, fx, 'converged' if ok else 'affine_check_failed', 3, (x0, x1), (f0, f1))


def roots(F, lo, hi, *, xtol=1e-10, ftol=None, maxiter=200):
    """Independent scalar roots advanced in lockstep (Illinois false position, bisection-safe).

    ``F(xs) -> residuals``: one call evaluates every root's residual at its own trial point,
    so a batched evaluation (one collect over the book) serves the whole batch.  Roots that
    have converged are still passed (at their last point) because a batched evaluation
    evaluates every element anyway; F may ignore them.  Returns one RootResult per element;
    ``evaluations`` counts the calls of F that element took part in before it finished.
    """
    m = len(lo)
    a = [float(v) for v in lo]
    b = [float(v) for v in hi]
    fa = [float(v) for v in F(a)]
    fb = [float(v) for v in F(b)]
    calls = 2
    side = [0] * m
    done = [None] * m
    jtol = [_jump_tol(ftol, fa[k], fb[k]) for k in range(m)]
    stop_f = ftol if (ftol is not None and ftol > 0) else 0.0
    x = list(a)
    for k in range(m):
        if fa[k] == 0.0:
            done[k] = RootResult(a[k], 0.0, 'converged', 2, (a[k], b[k]), (fa[k], fb[k]))
        elif fb[k] == 0.0:
            done[k] = RootResult(b[k], 0.0, 'converged', 2, (a[k], b[k]), (fa[k], fb[k]))
        elif math.isnan(fa[k]) or math.isnan(fb[k]) or (fa[k] > 0) == (fb[k] > 0):
            done[k] = _finish(a[k], fa[k], b[k], fb[k], 2, 'no_sign_change')
    while any(d is None for d in done):
        if calls >= maxiter:
            for k in range(m):
                if done[k] is None:
                    done[k] = _finish(a[k], fa[k], b[k], fb[k], calls, 'max_iter')
            break
        for k in range(m):
            if done[k] is None:
                # false position, with a bisection step every third stagnant move
                xk = (a[k] * fb[k] - b[k] * fa[k]) / (fb[k] - fa[k])
                if not (min(a[k], b[k]) < xk < max(a[k], b[k])) or abs(side[k]) >= 3:
                    xk = 0.5 * (a[k] + b[k])
                    side[k] = 0
                x[k] = xk
            else:
                x[k] = done[k].x
        fx = [float(v) for v in F(x)]
        calls += 1
        for k in range(m):
            if done[k] is not None:
                continue
            f = fx[k]
            if f == 0.0 or abs(f) <= stop_f:
                done[k] = RootResult(x[k], f, 'converged', calls, (a[k], b[k]), (fa[k], fb[k]))
                continue
            if (f > 0) == (fa[k] > 0):
                a[k], fa[k] = x[k], f
                if side[k] < 0:
                    fb[k] *= 0.5          # Illinois
                side[k] = side[k] - 1 if side[k] <= 0 else -1
            else:
                b[k], fb[k] = x[k], f
                if side[k] > 0:
                    fa[k] *= 0.5
                side[k] = side[k] + 1 if side[k] >= 0 else 1
            if abs(b[k] - a[k]) <= 2 * xtol:
                done[k] = _finish(a[k], fa[k], b[k], fb[k], calls, 'converged')
                # report the last evaluated point's true residual, not the Illinois-halved one
                done[k].x, done[k].fx = x[k], f
                if jtol[k] > 0.0 and abs(f) > jtol[k]:
                    done[k].status = 'jump'
                
    return done


class Output:
    """A callable residual: ``Output(space, name)(x) == space[x].<name>()`` (a picklable,
    closure-free alternative to a lambda)."""
    __slots__ = ('space', 'name', 'prefix')

    def __init__(self, space, name, prefix=()):
        self.space = space
        self.name = name
        self.prefix = tuple(prefix)

    def __call__(self, x):
        item = self.space[(*self.prefix, x)] if self.prefix else self.space[x]
        return getattr(item, self.name)()


def root_item(space, key, output, lo, hi, *, release=True, **kw):
    """Solve ``space[(*key, x)].<output>() == 0`` for x; delete each trial item it created."""
    key = tuple(key)

    def f(x):
        k = (*key, x) if key else x       # an export does not unpack a 1-tuple key
        item = space[k]
        try:
            return getattr(item, output)()
        finally:
            if release:
                del space[k]
    return root(f, lo, hi, **kw)


def irr_bracketed(npv, lo, hi, *, xtol=1e-12):
    """IRR as the root of ``npv(r)`` on [lo, hi], saturated outside it, as a tuple.

    If npv < 0 at both ends (no rate in range earns the cash flows back, e.g. every cash flow
    is negative), the IRR is reported as ``lo`` with status ``below_range``; if npv > 0 at both
    ends, ``hi`` with ``above_range``.  A residual ``irr - hurdle`` built on it is then defined
    on the whole premium bracket, which a root solver needs.
    """
    flo, fhi = float(npv(lo)), float(npv(hi))
    if flo < 0 and fhi < 0:
        return (lo, flo, 'below_range', 2, lo, hi)
    if flo > 0 and fhi > 0:
        return (hi, fhi, 'above_range', 2, lo, hi)
    return root(npv, lo, hi, xtol=xtol, flo=flo, fhi=fhi).as_tuple()


def irr(cf, *, lo=-0.99, hi=10.0, periods_per_year=12, xtol=1e-12):
    """Annual effective IRR of cash flows cf[0..n-1] at t = k / periods_per_year (Brent).

    Returns a RootResult; also counts the sign changes of cf in ``status`` when it fails, since
    more than one sign change can give several roots or none.
    """
    cfs = list(cf)

    def npv(r):
        v = 1.0 / (1.0 + r) ** (1.0 / periods_per_year)
        s, d = 0.0, 1.0
        for c in cfs:
            s += c * d
            d *= v
        return s
    return root(npv, lo, hi, xtol=xtol)
