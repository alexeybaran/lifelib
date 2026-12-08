"""m2opt.numsolve -- the numerical solves around a model (axis S-num, option N2 with N3 as a
setting): least feasible input of a monotone run, the same over paths with only the maximum
wanted, and fixed points.  Pure Python over a ``run(x)`` callable; nothing here knows modelx,
the core's Spaces or any framework.  Results never raise on a numerical outcome.

    r = least_feasible(run, margin=lambda out: out.min_cash, x0=1.0, xtol=1e-7)
    r.x, r.lo, r.status, r.trials, r.rounds, r.history

* ``run(x)``: one (expensive) model run at input x; any object.  Trials are cached by x.
* ``margin(out)``: a continuous guide, increasing in x, >= 0 where feasible (the least
  liquidity over the run, a deflated surplus ...).  ``feasible(out)`` may be given when the
  predicate is not exactly ``margin >= 0`` (the guide then only accelerates; the answer is the
  predicate's switch, bracketed to ``xtol``).
* ``xtol``/``rtol``: the answer x is feasible and x - lo <= xtol + rtol |x| with lo
  infeasible (certified on the points run, as solverlib.least_feasible).
* ``parallel=k``: k trials per round (on ``executor``, a concurrent.futures executor, or
  serially when None -- rounds are then still counted as if parallel).
* ``slope``: d margin / dx at x0 if known (first step is a Newton step).

Statuses: converged, bracket_not_found, non_monotone, max_trials.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

STATUSES = ('converged', 'bracket_not_found', 'non_monotone', 'max_trials', 'diverged',
            'max_iter')


@dataclass
class Result:
    x: float
    lo: float
    status: str
    trials: int
    rounds: int
    history: list = field(default_factory=list)     # [(x, margin, feasible, phase, round)]
    phases: dict = field(default_factory=dict)

    @property
    def converged(self):
        return self.status == 'converged'


class _Trials:
    def __init__(self, run, margin, feasible, max_trials, parallel, executor):
        self.run, self.margin, self.feasible = run, margin, feasible
        self.cache = {}
        self.order = []
        self.max_trials, self.parallel, self.executor = max_trials, parallel, executor
        self.rounds = 0
        self.phase = 'bracket'
        self.phases = {}

    def eval_many(self, xs):
        """One round: the new x of ``xs`` run together (at most ``parallel``)."""
        xs = [float(x) for x in xs]
        new = []
        for x in xs:
            if x not in self.cache and x not in new:
                new.append(x)
        if new:
            if len(self.cache) + len(new) > self.max_trials:
                raise _Budget()
            self.rounds += 1
            if self.executor is not None and len(new) > 1:
                outs = list(self.executor.map(self.run, new))
            else:
                outs = [self.run(x) for x in new]
            for x, o in zip(new, outs):
                g = float(self.margin(o))
                f = bool(self.feasible(o)) if self.feasible is not None else g >= 0.0
                self.cache[x] = (g, f)
                self.order.append((x, g, f, self.phase, self.rounds))
                self.phases[self.phase] = self.phases.get(self.phase, 0) + 1
        return [self.cache[x] for x in xs]

    def bracket(self):
        inf = [x for x, (g, f) in self.cache.items() if not f]
        fea = [x for x, (g, f) in self.cache.items() if f]
        return (max(inf) if inf else None), (min(fea) if fea else None)


class _Budget(Exception):
    pass


def _secant_root(pts):
    """Root of the margin from the two finite points nearest the sign change (or the two
    nearest each other)."""
    (x1, g1), (x2, g2) = pts
    if g1 == g2:
        return None
    return x1 - g1 * (x2 - x1) / (g2 - g1)


def least_feasible(run, *, margin, x0, lo=None, hi=None, feasible=None, xtol=1e-7, rtol=0.0,
                   slope=None, step=0.02, parallel=1, executor=None, max_trials=80,
                   x_min=-math.inf, x_max=math.inf):
    T = _Trials(run, margin, feasible, max_trials, max(1, int(parallel)), executor)
    k = T.parallel

    def tol(x):
        return xtol + rtol * abs(x)

    def result(status):
        a, c = T.bracket()
        x = c if c is not None else math.nan
        if status == 'converged':
            for xx, (g, f) in T.cache.items():
                if (xx >= x and not f) or (a is not None and xx <= a and f):
                    status = 'non_monotone'
                    break
        return Result(x, a if a is not None else math.nan, status, len(T.cache), T.rounds,
                      list(T.order), dict(T.phases))

    try:
        # ---------------------------------------------------------------- 1. bracket
        T.phase = 'bracket'
        start = [x0] + ([lo] if lo is not None else []) + ([hi] if hi is not None else [])
        j = 0
        while len(start) < k:                  # parallel: spread the first round around x0
            for sgn in (1, -1):
                if len(start) < k:
                    start.append(x0 + sgn * step * max(1.0, abs(x0)) * 4.0 ** j)
            j += 1
        T.eval_many(start)
        n_expand = 0
        while True:
            a, c = T.bracket()
            if a is not None and c is not None:
                break
            n_expand += 1
            if n_expand > 30:
                return result('bracket_not_found')
            pts = sorted(((x, g) for x, (g, f) in T.cache.items()), key=lambda p: p[0])
            if len(pts) >= 2:
                near = sorted(pts, key=lambda p: abs(p[1]))[:2]
                e = _secant_root(near)
            elif slope:
                e = pts[0][0] - pts[0][1] / slope
            else:
                e = None
            side = 1.0 if c is None else -1.0          # all infeasible: go up
            ref = a if c is None else c
            if e is None or not math.isfinite(e) or (e - ref) * side <= 0:
                e = ref + side * step * max(1.0, abs(ref)) * 2 ** (n_expand - 1)
            # overshoot the estimate so that the bracket closes: spread k points beyond it
            d = abs(e - ref)
            cand = [e + side * d * (0.05 * 2 ** (j * 2)) for j in range(k)] if k > 1 else \
                [e + side * max(1e-3 * d, tol(e))]
            cand = [min(max(x, x_min), x_max) for x in cand]
            if all(x in T.cache for x in cand):
                return result('bracket_not_found')
            T.eval_many(cand)
        # ---------------------------------------------------------------- 2. narrow
        # Illinois regula falsi on the margin inside the predicate's bracket, with a bisection
        # safeguard (the bracket must halve every two rounds) and a closing step: once two
        # successive estimates agree to half a tolerance, the points e -/+ 0.45 tol are run
        # (one round when parallel), which brackets the switch within tol if the estimate is
        # right.  With k > 2 parallel trials the other k - 2 points split the bracket around
        # the estimate geometrically (k-section weighted towards the estimate).
        T.phase = 'narrow'
        stale = {'a': 0, 'c': 0}
        widths = []
        e_prev = None
        for _ in range(200):
            a, c = T.bracket()
            w = tol(c)
            if c - a <= w:
                return result('converged')
            widths.append(c - a)
            ga, gc = T.cache[a][0], T.cache[c][0]
            wa, wc = ga * 0.5 ** max(0, stale['a'] - 1), gc * 0.5 ** max(0, stale['c'] - 1)
            if wa < 0 < wc:
                e = a - wa * (c - a) / (wc - wa)
            else:
                e = 0.5 * (a + c)
            if len(widths) >= 3 and widths[-1] > 0.5 * widths[-3]:
                e = 0.5 * (a + c)                      # safeguard
                e_prev = None
            close = e_prev is not None and abs(e - e_prev) <= 0.5 * w
            lo_ok, hi_ok = a + 0.05 * w, c - 0.05 * w
            if close or (c - a) <= 2.5 * w:
                xs = [e - 0.45 * w, e + 0.45 * w]
            else:
                xs = [e]
            if k > len(xs):
                d = max(abs(e - e_prev) if e_prev is not None else 0.0, w)
                extra, j = [], 1
                while len(xs) + len(extra) < k:
                    for sgn in (-1, 1):
                        if len(xs) + len(extra) < k:
                            extra.append(e + sgn * d * 4.0 ** j)
                    j += 1
                xs = xs + extra
            elif k < len(xs):
                # serial close: the side the last move came from first
                xs = xs[:1] if T.cache[a][0] * 0 == 0 and (e - a) > (c - e) else xs[1:] \
                    if (e - a) <= (c - e) else xs[:1]
            xs = [min(max(x, lo_ok), hi_ok) for x in xs]
            e_prev = e
            before = (a, c)
            T.eval_many(xs)
            a2, c2 = T.bracket()
            stale['a'] = stale['a'] + 1 if a2 == before[0] else 0
            stale['c'] = stale['c'] + 1 if c2 == before[1] else 0
        return result('max_trials')
    except _Budget:
        return result('max_trials')


def max_least_feasible(runs, *, margin, x0, feasible=None, xtol=1e-7, rtol=0.0, order=None,
                       **kw):
    """max over paths p of least_feasible(runs[p]) when only the maximum is wanted (the
    Bermuda-type 'binding path').  Solves the path expected to bind first (``order``, else as
    given), then for every other path runs ONE trial at the current maximum: feasible there
    means that path's answer is not above it (no further trials); infeasible means it binds
    more, and it is solved from that bracket.  Returns (Result of the binding path,
    {p: 'below' | Result}, total trials)."""
    order = list(order) if order is not None else list(range(len(runs)))
    best, best_p, per, total = None, None, {}, 0
    for p in order:
        if best is None:
            r = least_feasible(runs[p], margin=margin, x0=x0, feasible=feasible, xtol=xtol,
                               rtol=rtol, **kw)
            per[p], total = r, total + r.trials
            if r.converged:
                best, best_p = r, p
            continue
        o = runs[p](best.x)
        total += 1
        g = float(margin(o))
        f = bool(feasible(o)) if feasible is not None else g >= 0
        if f:
            per[p] = 'below'
            continue
        r = least_feasible(runs[p], margin=margin, x0=best.x, lo=None, feasible=feasible,
                           xtol=xtol, rtol=rtol, **kw)
        per[p], total = r, total + r.trials
        if r.converged and r.x > best.x:
            best, best_p = r, p
    return best, best_p, per, total


# ------------------------------------------------------------------------------ fixed points

@dataclass
class FPResult:
    x: list
    status: str
    trials: int
    residual: float
    history: list = field(default_factory=list)   # [(iteration, ||T(x) - x||_inf)]

    @property
    def converged(self):
        return self.status == 'converged'


def fixed_point(T, x0, *, tol=1e-7, method='anderson', m=3, damping=1.0, max_iter=100,
                safeguard=True, stop='error'):
    """x = T(x) for a small vector x (a list or array).  ``method``: 'picard' (x <- (1-d)x +
    d T(x)), 'anderson' (type II, memory m, with a fall-back to a damped Picard step when the
    residual grows -- the safeguard), 'secant' (scalar only).  Each T call is a trial.

    ``stop='error'`` (default; X12): converged when the *estimated error in x* is at most
    tol (1 + ||x||_inf), and the residual ||T(x) - x||_inf is too.  The error estimate is
    ||r|| / (1 - L), with L the largest ratio ||T(x_i) - T(x_j)|| / ||x_i - x_j|| seen on
    consecutive trials (capped at 0.99), and for Anderson and secant at least the length of
    the next step their model predicts.  ``stop='residual'``: the residual test alone
    (X12 first run: |x - x*| up to 4.6e-7 at tol 1e-7)."""
    import numpy as np
    x = np.atleast_1d(np.asarray(x0, float)).copy()
    hist, trials = [], 0
    X, G = [], []                              # Anderson memory: iterates and residuals
    best = (math.inf, x.copy())
    prev_x = prev_r = prev_tx = None
    L = 0.0
    for it in range(max_iter):
        tx = np.atleast_1d(np.asarray(T(x if len(x) > 1 else float(x[0])), float))
        trials += 1
        r = tx - x
        rn = float(np.max(np.abs(r)))
        hist.append((it, rn))
        if not np.all(np.isfinite(tx)):
            return FPResult(best[1].tolist(), 'diverged', trials, best[0], hist)
        if rn < best[0]:
            best = (rn, x.copy())
        tolx = tol * (1 + float(np.max(np.abs(x))))
        if prev_x is not None:
            dx = float(np.max(np.abs(x - prev_x)))
            if dx > 0:
                L = max(L, float(np.max(np.abs(tx - prev_tx))) / dx)
        # ---- the next iterate
        if method == 'picard':
            nx = x + damping * r
        elif method == 'secant':
            if prev_x is None or len(x) != 1 or float(r[0] - prev_r[0]) == 0.0:
                nx = x + damping * r
            else:
                nx = x - r * (x - prev_x) / (r - prev_r)
        else:
            if safeguard and len(hist) >= 2 and rn > 2.0 * hist[-2][1]:
                X, G = [], []                  # restart the memory, damped step
                nx = x + 0.5 * damping * r
            else:
                X.append(x.copy())
                G.append(r.copy())
                if len(X) > m + 1:
                    X.pop(0)
                    G.pop(0)
                if len(X) == 1:
                    nx = x + damping * r
                else:
                    dG = np.array([G[i + 1] - G[i] for i in range(len(G) - 1)]).T
                    dX = np.array([X[i + 1] - X[i] for i in range(len(X) - 1)]).T
                    gamma, *_ = np.linalg.lstsq(dG, r, rcond=None)
                    nx = x + damping * r - (dX + damping * dG) @ gamma
        # ---- stop
        if stop == 'residual':
            done = rn <= tolx
        else:
            if method == 'picard' or (method == 'anderson' and len(X) <= 1) or \
                    (method == 'secant' and prev_x is None):
                est = rn / (1.0 - min(L, 0.99)) if it > 0 else math.inf
            else:
                # the model's step, but never less than the Lipschitz bound: X12 found the
                # step alone too optimistic for Anderson on 3 of 60 vector cases
                est = max(float(np.max(np.abs(nx - x))), rn / (1.0 - min(L, 0.99)))
            done = rn <= tolx and est <= tolx
        if done:
            return FPResult(x.tolist(), 'converged', trials, rn, hist)
        prev_x, prev_r, prev_tx = x, r, tx
        x = nx
    return FPResult(best[1].tolist(), 'max_iter', trials, best[0], hist)
