"""The funding solve of one path (FW-1): the least opening amount b at which a trial meets
every liability payment, by ``solverlib.least_feasible`` on the trial's predicate.

Pure Python over a callable ``trial(b) -> TrialSummary``; nothing here knows modelx, the core's
Spaces or the Bermuda rules (the model wiring is ``model.py``, the rules ``assumptions.py``).

Algorithm (``funding_solve``):

1. **Bracket.**  Evaluate ``b0`` (the path's liability value at the opening, unless given).
   Move towards the root by the trial's *residual* -- the deflated terminal surplus, a
   continuous guide that is negative below the answer and positive above it when the binding
   event is the run-off of the assets: to the secant (or, from one trial, slope-1) estimate
   overshot by 1e-4 (x10 at each further move), at most ``max_step`` from the bound; without
   a usable estimate by a geometric step -- until one infeasible and one feasible trial
   bracket the answer (``bracket_not_found`` after ``max_bracket`` trials or when b would
   leave ``(b_min, b_max)``).
2. **Narrow** (``narrow=True``): Brent (``solverlib.root``) on the residual inside the
   bracket, to ``max(narrow_rtol * b, xtol)`` -- a few trials, superlinear -- then the
   tightest bracket of the *predicate* is read back from every trial made so far; if it is
   still wide (the residual's root is not the predicate's switch), one trial a little either
   side of the residual's root.  The residual only accelerates: the answer is the
   predicate's.
3. **Certify.**  ``solverlib.least_feasible`` on the predicate from that bracket to ``xtol``
   (currency units).  Its bracket check re-reads the two ends from the cache (no new trial).
4. **Monotonicity.**  Every trial made is checked against the answer: an infeasible trial at
   b >= x, or a feasible one at b < lo, makes the status ``non_monotone`` (the predicate is
   not monotone in b on the points seen).  ``verify`` adds trials at x (1 + rel) for the
   given relative steps (above x each must be feasible, below lo infeasible).  A violation
   the trials never visit is invisible here: the grid scan (``scan``) is the check.

Statuses: ``converged``, ``bracket_not_found``, ``non_monotone``, ``max_iter`` (the trial
budget or least_feasible's iteration cap).  Every trial is cached by b, so a b is never run
twice and the trial count is the number of distinct b.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

from almcore import solverlib

STATUSES = ('converged', 'bracket_not_found', 'non_monotone', 'max_iter')


@dataclass(frozen=True)
class TrialSummary:
    """What a funding trial reports (all reporting currency).

    ``feasible``: no month with a shortfall above the tolerance and the terminal condition met;
    ``first_fail``: the first failing month (-1: none; ``horizon`` for the terminal test);
    ``peak_shortfall``: the largest shortfall (borrowing) at a month end; ``min_liquidity``:
    the least cash at a month end; ``end_value``: net value after the last month;
    ``end_liability``: the liability value then owed (0 when the liabilities have run off);
    ``residual``: (end_value - end_liability) deflated to the opening by the path's
    reporting-currency cash account (the solver's guide); ``sale_months``: the number of months
    with a sale; ``digest``: a hash of the run's monthly cash (bit-identical within one almcore
    build: the pure-Python and compiled kernels differ by ~1e-10); ``seconds``."""
    b: float
    feasible: bool
    first_fail: int
    peak_shortfall: float
    min_liquidity: float
    end_value: float
    end_liability: float
    residual: float
    sale_months: float = 0.0
    digest: str = ''
    seconds: float = 0.0

    def as_tuple(self):
        return tuple(asdict(self).values())

    @classmethod
    def from_tuple(cls, t):
        return cls(*t)


@dataclass
class FundingResult:
    """The answer of one path: ``x`` the least feasible b found (to ``xtol``), ``lo`` the
    largest infeasible b seen, ``status``, ``trials`` (distinct b run), ``history`` [(b,
    feasible, residual, phase, digest)], ``flags`` (e.g. 'residual_sign' when the residual's sign
    disagreed with the predicate at some trial: the guide was not used there)."""
    x: float
    lo: float
    status: str
    trials: int
    xtol: float
    history: list = field(default_factory=list)
    flags: tuple = ()
    phases: dict = field(default_factory=dict)
    monotonicity_verified: bool = False

    def as_dict(self):
        d = asdict(self)
        d['history'] = [tuple(h) for h in self.history]
        d['flags'] = tuple(self.flags)
        return d


def _sign_ok(s):
    return (s.residual >= 0.0) == s.feasible and math.isfinite(s.residual)


def funding_solve(trial, b0, *, xtol, b_min=0.0, b_max=math.inf, step=0.02, max_step=0.5,
                  max_bracket=12,
                  narrow=True, narrow_rtol=0.0, narrow_maxiter=10, max_trials=80,
                  maxiter=200, verify=(), lo=None, hi=None, probe_min=0.0, close=True):
    """The least feasible b of ``trial`` (see the module docstring).  ``lo``/``hi`` given: an
    explicit bracket (both are evaluated; it must bracket).  ``probe_min``: the least distance
    of the narrowing probes from the residual's root (currency units; the model passes the
    borrowing tolerance, by which the predicate's switch can lie below that root).  Never
    raises on a numerical outcome: the status says what happened.

    ``close`` (F2, fewer trials): Brent stops as soon as the *predicate's* bracket is within
    xtol (it used to go on to its own tolerance on the residual), or when one closing trial
    0.95 xtol across from a trial clears that trial's secant estimate of the residual's root
    by an error allowance (and the borrowing tolerance on the feasible side): it then brackets
    the switch within xtol.
    Deterministic (it reads only this path's trials); ``least_feasible`` still certifies.

    ``monotonicity_verified`` is True only when ``verify`` held a step below the answer and
    every verification trial agreed: 'converged' certifies the points visited, not the
    predicate between them (review m2)."""
    if not xtol > 0:
        raise ValueError('xtol (currency units) must be > 0')
    cache = {}
    order = []
    phase = ['bracket']
    flags = set()
    counts = {}

    class _Budget(Exception):
        pass

    class _Stop(Exception):         # (close) the narrowing has done what it is for
        pass

    closing = []

    def ev(b):
        b = float(b)
        s = cache.get(b)
        if s is None:
            if len(cache) >= max_trials:
                raise _Budget()
            s = trial(b)
            cache[b] = s
            order.append((b, bool(s.feasible), float(s.residual), phase[0], s.digest))
            counts[phase[0]] = counts.get(phase[0], 0) + 1
            if not _sign_ok(s):
                flags.add('residual_sign')
        return s

    def best():
        inf = [b for b, s in cache.items() if not s.feasible]
        fea = [b for b, s in cache.items() if s.feasible]
        return (max(inf) if inf else None), (min(fea) if fea else None)

    def result(x, lo_, status, verified=False):
        # monotonicity on every point seen
        if status == 'converged':
            for b, s in cache.items():
                if (b >= x and not s.feasible) or (b < lo_ and s.feasible):
                    status = 'non_monotone'
                    break
        return FundingResult(x=x, lo=lo_ if lo_ is not None else math.nan, status=status,
                             trials=len(cache), xtol=xtol, history=list(order),
                             flags=tuple(sorted(flags)), phases=dict(counts),
                             monotonicity_verified=bool(verified and status == 'converged'))

    def _closing_point(x, s, a, c):
        # the residual's root estimated from trial x and the trial nearest it (secant);
        # x infeasible: the point 0.95 xtol above x, if it clears the estimate by the error
        # allowance (it is then above the switch and brackets it with x); x feasible: 0.95
        # xtol below x, if below the estimate by the allowance plus probe_min (the switch can
        # lie below the root by the borrowing tolerance).  None unless that point lies inside
        # the predicate's bracket (a, c).
        if not _sign_ok(s):
            return None
        others = [(abs(bb - x), bb) for bb, ss in cache.items() if bb != x and _sign_ok(ss)]
        if not others:
            return None
        x2 = min(others)[1]
        r1, r2 = s.residual, cache[x2].residual
        if r1 == r2:
            return None
        e = x - r1 * (x - x2) / (r1 - r2)
        # the estimate's error allowance: a quarter of the distance to it, at least 0.05 xtol
        margin = max(0.25 * abs(e - x), 0.05 * xtol)
        if not s.feasible and e >= x and x + 0.95 * xtol >= e + margin:
            cp = x + 0.95 * xtol
        elif s.feasible and e <= x and x - 0.95 * xtol <= e - probe_min - margin:
            cp = x - 0.95 * xtol
        else:
            return None
        return cp if a < cp < c else None

    try:
        # ---------------------------------------------------------------- 1. bracket
        if lo is not None or hi is not None:
            if lo is None or hi is None or not lo < hi:
                raise ValueError('an explicit bracket needs lo < hi')
            ev(lo)
            ev(hi)
        else:
            b = float(b0)
            k = 0
            while True:
                s = ev(b)
                lo_, hi_ = best()
                if lo_ is not None and hi_ is not None:
                    break
                k += 1
                if k >= max_bracket:
                    return result(math.nan, lo_, 'bracket_not_found')
                # the residual's estimate of the root, from the last two trials on one side
                # (secant) or one trial (slope 1: a unit of b at the opening is worth about a
                # unit of deflated surplus), pushed past by a safety step that doubles
                pts = [(bb, cache[bb]) for bb, *_ in order[-2:]]
                est = None
                if all(_sign_ok(ss) for _, ss in pts):
                    if len(pts) == 2 and pts[0][1].residual != pts[1][1].residual:
                        (x1, s1), (x2, s2) = pts
                        est = x2 - s2.residual * (x2 - x1) / (s2.residual - s1.residual)
                    else:
                        est = pts[-1][0] - pts[-1][1].residual
                # to the estimate, overshot by eps (x10 each further move: a miss means the
                # residual is not linear there), at most max_step from the bound; without a
                # usable estimate a geometric step (step, doubling)
                eps = 1e-4 * (10.0 ** (k - 1))
                pad = step * (2.0 ** (k - 1))
                ok = est is not None and math.isfinite(est)
                if hi_ is not None:               # only feasible so far: go down
                    b = hi_ * (1.0 - pad)
                    if ok and est < hi_:
                        b = max(est * (1.0 - eps), hi_ * (1.0 - max_step))
                else:                             # only infeasible so far: go up
                    b = lo_ * (1.0 + pad)
                    if ok and est > lo_:
                        b = min(est * (1.0 + eps), lo_ * (1.0 + max_step))
                if not (b_min < b < b_max):
                    return result(math.nan, lo_, 'bracket_not_found')
        lo_, hi_ = best()
        if lo_ is None or hi_ is None:
            return result(math.nan, lo_, 'bracket_not_found')
        if lo_ > hi_:
            return result(hi_, lo_, 'non_monotone')

        # ---------------------------------------------------------------- 2. narrow
        if narrow and hi_ - lo_ > 4.0 * xtol:
            phase[0] = 'narrow'
            sl, sh = cache[lo_], cache[hi_]
            if _sign_ok(sl) and _sign_ok(sh) and sl.residual < 0.0 < sh.residual:
                def fres(x):
                    s = ev(x)
                    if close:
                        a, c = best()
                        if c - a <= xtol:
                            raise _Stop()
                        c = _closing_point(x, s, a, c)
                        if c is not None:
                            closing.append(c)
                            raise _Stop()
                    return s.residual
                try:
                    solverlib.root(fres, lo_, hi_, flo=sl.residual, fhi=sh.residual,
                                   xtol=max(narrow_rtol * abs(hi_), 0.5 * xtol),
                                   maxiter=narrow_maxiter, ftol=0.0)
                except _Stop:
                    pass
                for c in closing:
                    ev(c)
            lo_, hi_ = best()
            if lo_ > hi_:
                return result(hi_, lo_, 'non_monotone')
            # a residual root close to the answer: probe a hair either side of it so that
            # the predicate's bracket shrinks to about the narrowing tolerance
            if hi_ - lo_ > 8.0 * max(narrow_rtol * abs(hi_), xtol):
                inf_r = [(abs(s.residual), b) for b, s in cache.items() if _sign_ok(s)]
                if inf_r:
                    _, bc = min(inf_r)
                    d = 4.0 * max(narrow_rtol * abs(bc), xtol, probe_min)
                    for bb in (bc - d, bc + d):
                        if lo_ < bb < hi_:
                            ev(bb)
                    lo_, hi_ = best()
                    # the lower probe feasible (the switch lies further below the residual's
                    # root, e.g. by the borrowing tolerance): step down x4 until infeasible
                    # rather than bisect the whole bracket (review m3)
                    k = 0
                    while hi_ - lo_ > 8.0 * max(narrow_rtol * abs(hi_), xtol) and k < 8 \
                            and cache.get(bc - d) is not None and cache[bc - d].feasible:
                        d *= 4.0
                        k += 1
                        if not lo_ < bc - d < hi_:
                            break
                        ev(bc - d)
                        lo_, hi_ = best()
                    if lo_ > hi_:
                        return result(hi_, lo_, 'non_monotone')

        # ---------------------------------------------------------------- 3. certify
        phase[0] = 'bisect'
        r = solverlib.least_feasible(lambda x: ev(x).feasible, lo_, hi_, xtol=xtol,
                                     maxiter=maxiter)
        if r.status == 'no_sign_change':          # cannot happen with a cached bracket
            return result(r.x, r.lo, 'non_monotone')
        if r.status == 'max_iter':
            return result(r.x, r.lo, 'max_iter')
        x, lo_x = r.x, r.lo

        # ---------------------------------------------------------------- 4. verify
        phase[0] = 'verify'
        for rel in verify:
            ev(x * (1.0 + rel))
        return result(x, lo_x, 'converged', verified=any(rel < 0 for rel in verify))
    except _Budget:
        lo_, hi_ = best()
        return result(hi_ if hi_ is not None else math.nan, lo_, 'max_iter')


def scan(trial, grid):
    """Evaluate ``trial`` on a grid of b: [(b, feasible, residual, first_fail)], and where the
    predicate switches (indices i with feasible[i] != feasible[i + 1]): a monotone predicate
    switches once, from infeasible to feasible."""
    rows = []
    for b in grid:
        s = trial(float(b))
        rows.append((float(b), bool(s.feasible), float(s.residual), int(s.first_fail)))
    sw = [i for i in range(len(rows) - 1) if rows[i][1] != rows[i + 1][1]]
    monotone = len(sw) <= 1 and (not sw or (not rows[sw[0]][1] and rows[sw[0] + 1][1]))
    return {'rows': rows, 'switches': sw, 'monotone': monotone}
