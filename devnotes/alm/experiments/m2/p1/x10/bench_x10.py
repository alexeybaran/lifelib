"""X10 (as dispatched; see RECORD.md for the label conflict): the least-feasible search of a
Bermuda-type solve, options N1-N3 of PLAN §6 S-num, on the STAND-IN inner run (standin.py).

Methods (all to xtol = 1e-7 on b, about 1.0, certified: an infeasible trial within 1e-7
below the answer, the answer itself feasible):
  N0   certified bisection, solverlib.least_feasible on [0.5, 2.0] (bracket handed to it)
  N1a  the existing generic pieces composed by the user: solverlib.root (Brent) on the margin
       over [0.5, 2.0], then solverlib.least_feasible from Brent's bracket to certify
  N1b  the existing framework search: frameworks/bermuda/solve.py funding_solve (secant
       bracket from b0, Brent narrowing, certification, cache), b0 = 1.0
  N2   m2opt.numsolve.least_feasible, serial, x0 = 1.0
  N3a  the same with parallel=4 (rounds counted; 4 trials per round)
  N3b  plain 4-section from [0.5, 2.0] (5 sub-intervals per round)
Scenarios: kinked (default), jump (1e-3 step 3e-4 below the root), noise (1e-8, an inner
optimiser in fast mode), flat (slope / 1000 within |margin| < 0.02); 9 paths each.
Max over paths: 9 independent N2 solves against numsolve.max_least_feasible.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALM = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ALM)
sys.path.insert(0, os.path.join(ALM, 'core'))
sys.path.insert(0, HERE)

from standin import InnerRun, TRIAL_SECONDS          # noqa: E402
from m2opt.numsolve import least_feasible, max_least_feasible  # noqa: E402
from almcore.solverlib import core as slc             # noqa: E402
from frameworks.bermuda.solve import funding_solve, TrialSummary  # noqa: E402

XTOL = 1e-7
SCEN = dict(kinked={}, jump=dict(jump=1e-3), noise=dict(noise=1e-8), flat=dict(flat=True),
            noise_1e6=dict(noise=1e-6))
# noise_1e6 (orchestrator, plan v9): X16 measured plans of a warm solve differing from a cold
# one by up to 1e-6 (units), so an inner optimiser can move the margin by about that much


def n0(f):
    r = slc.least_feasible(lambda b: f(b) >= 0, 0.5, 2.0, xtol=XTOL)
    return dict(x=r.x, lo=r.lo, status=r.status, trials=f.calls, rounds=f.calls)


def n1a(f):
    r = slc.root(f, 0.5, 2.0, xtol=XTOL / 4)
    lo, hi = r.lo, r.hi
    cache = {b: v for b, v in r.history}
    def pred(b):
        v = cache.get(b)
        return (f(b) if v is None else v) >= 0
    # widen to a predicate bracket if Brent's ends do not bracket the switch
    if not (pred(hi) and not pred(lo)):
        lo, hi = r.x - XTOL, r.x + XTOL
    c = slc.least_feasible(pred, lo, hi, xtol=XTOL)
    return dict(x=c.x, lo=c.lo, status=(r.status, c.status), trials=f.calls, rounds=f.calls)


def n1b(f):
    def trial(b):
        g = f(b)
        return TrialSummary(b=b, feasible=g >= 0, first_fail=-1 if g >= 0 else 0,
                            peak_shortfall=max(0.0, -g), min_liquidity=g, end_value=g,
                            end_liability=0.0, residual=g)
    r = funding_solve(trial, 1.0, xtol=XTOL)
    return dict(x=r.x, lo=r.lo, status=r.status, trials=r.trials, rounds=r.trials,
                calls=f.calls)


def n2(f, k=1):
    r = least_feasible(f, margin=lambda g: g, x0=1.0, xtol=XTOL, parallel=k)
    return dict(x=r.x, lo=r.lo, status=r.status, trials=r.trials, rounds=r.rounds,
                phases=r.phases)


def n3b(f, k=4):
    lo, hi = 0.5, 2.0
    rounds = 0
    if not f(hi) >= 0 or f(lo) >= 0:
        return dict(status='no_sign_change')
    rounds += 1                                   # the two ends in one round
    while hi - lo > XTOL:
        xs = [lo + (hi - lo) * (j + 1) / (k + 1) for j in range(k)]
        fs = [f(x) >= 0 for x in xs]
        rounds += 1
        pts = [(lo, False)] + list(zip(xs, fs)) + [(hi, True)]
        for (x1, f1), (x2, f2) in zip(pts, pts[1:]):
            if not f1 and f2:
                lo, hi = x1, x2
                break
    return dict(x=hi, lo=lo, status='converged', trials=f.calls, rounds=rounds)


METHODS = dict(N0=n0, N1a=n1a, N1b=n1b, N2=n2, N3a=lambda f: n2(f, 4), N3b=n3b)


def check(res, f):
    """Certified and correct: the bracket is within xtol and contains the true switch (for
    the noise scenario, the noise-free switch within 2 x noise / least slope (>= 1))."""
    x = f.root_exact()
    d = 1e-14 + 2 * f.noise
    ok = (res.get('x') is not None and math.isfinite(res['x'])
          and res['x'] - res['lo'] <= XTOL * (1 + 1e-9)
          and res['lo'] - d <= x <= res['x'] + d)
    return x, ok


def main():
    out = dict(xtol=XTOL, trial_seconds=TRIAL_SECONDS, scenarios={})
    for sname, kw in SCEN.items():
        rows = {}
        for mname, fn in METHODS.items():
            per = []
            for seed in range(9):
                f = InnerRun(seed, **kw)
                res = fn(f)
                x, ok = check(res, f)
                res.update(seed=seed, true_root=x, ok=bool(ok), err=res.get('x', math.nan) - x)
                per.append(res)
            t = np.array([p['trials'] for p in per], float)
            r = np.array([p['rounds'] for p in per], float)
            rows[mname] = dict(
                trials_mean=float(t.mean()), trials_max=float(t.max()),
                rounds_mean=float(r.mean()), rounds_max=float(r.max()),
                all_certified_correct=all(p['ok'] for p in per),
                n_ok=sum(p['ok'] for p in per),
                max_abs_err=float(max(abs(p['err']) for p in per)),
                serial_wall_s_mean=float(t.mean() * TRIAL_SECONDS),
                parallel_wall_s_mean_ideal=float(r.mean() * TRIAL_SECONDS),
                parallel_wall_s_mean_xlevels=(float(r.mean() * TRIAL_SECONDS * 4 / 1.85)
                                              if mname in ('N3a', 'N3b') else None),
                per_path=per)
            print(sname, mname, rows[mname]['trials_mean'], rows[mname]['rounds_mean'],
                  rows[mname]['n_ok'], flush=True)
        out['scenarios'][sname] = rows
    # maximum over 9 paths
    mx = {}
    for sname in ('kinked', 'noise', 'noise_1e6'):
        runs = [InnerRun(s, **SCEN[sname]) for s in range(9)]
        truth = max(f.root_exact() for f in runs)
        ind = [least_feasible(f, margin=lambda g: g, x0=1.0, xtol=XTOL) for f in runs]
        runs2 = [InnerRun(s, **SCEN[sname]) for s in range(9)]
        best, bp, per, total = max_least_feasible(runs2, margin=lambda g: g, x0=1.0, xtol=XTOL)
        # with the paths ordered by one cheap probe each (the margin at b = 1.0, lowest first)
        runs3 = [InnerRun(s, **SCEN[sname]) for s in range(9)]
        probe = [f(1.0) for f in runs3]
        order = list(np.argsort(probe))
        best3, bp3, per3, total3 = max_least_feasible(runs3, margin=lambda g: g, x0=1.0,
                                                      xtol=XTOL, order=order)
        rng = np.random.default_rng(7)
        perm_trials, perm_ok = [], []
        for _ in range(50):
            runs4 = [InnerRun(s, **SCEN[sname]) for s in range(9)]
            b4, p4, per4, tot4 = max_least_feasible(runs4, margin=lambda g: g, x0=1.0, xtol=XTOL,
                                                     order=list(rng.permutation(9)))
            perm_trials.append(tot4)
            perm_ok.append(abs(b4.x - truth) <= 1.01 * XTOL + 2 * runs4[0].noise)
        mx[sname] = dict(
            random_orders=dict(n=50, trials_mean=float(np.mean(perm_trials)),
                               trials_max=int(np.max(perm_trials)),
                               trials_min=int(np.min(perm_trials)), all_ok=bool(all(perm_ok))),
            truth=truth,
            independent=dict(x=max(r.x for r in ind), trials=sum(r.trials for r in ind),
                             rounds_if_paths_parallel=max(r.rounds for r in ind)),
            max_aware=dict(x=best.x, path=bp, trials=total,
                           paths_below=sum(1 for v in per.values() if v == 'below')),
            max_aware_probe_order=dict(x=best3.x, path=int(bp3), trials=total3 + 0,
                                       note='the 9 probes at b=1.0 are counted in trials'
                                            ' (they are cached by the runs\' own counters)',
                                       calls=sum(f.calls for f in runs3)),
            ok=dict(independent=abs(max(r.x for r in ind) - truth) <= 1.01 * XTOL,
                    max_aware=abs(best.x - truth) <= 1.01 * XTOL,
                    probe=abs(best3.x - truth) <= 1.01 * XTOL))
        print('max', sname, mx[sname]['independent']['trials'], mx[sname]['max_aware']['trials'],
              mx[sname]['max_aware_probe_order']['calls'], mx[sname]['ok'], flush=True)
    out['max_over_paths'] = mx
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    with open(os.path.join(HERE, 'results', 'x10_search.json'), 'w') as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == '__main__':
    main()
