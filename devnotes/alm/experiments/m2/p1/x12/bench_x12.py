"""X12 (as dispatched; see RECORD.md for the label conflict): fixed points around an expensive
run, and what the user writes.  STAND-IN: x10/standin.py CreditedRate (credited rates of n
buckets -> asset yields earned; kinked; contraction factor set), 5 s per call (counted).

Methods (numsolve.fixed_point, tol 1e-7 relative on ||T(x) - x||_inf):
  picard          x <- T(x)
  picard_damped   x <- x + 0.5 (T(x) - x)
  anderson        type II, memory 3, safeguarded restart
  secant          (scalar only)
Cases: n = 1, 5, 10 buckets; contraction 0.5, 0.9, 0.98; 5 seeds each.  A case where plain
iteration does not converge (an expanding map, factor 1.3, reversed sign: x <- T(x) oscillates)
is included to show what each method reports.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALM = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ALM)
sys.path.insert(0, os.path.join(HERE, '..', 'x10'))

from standin import CreditedRate, TRIAL_SECONDS   # noqa: E402
from m2opt.numsolve import fixed_point            # noqa: E402

TOL = 1e-7
METHODS = dict(picard=dict(method='picard'), picard_damped=dict(method='picard', damping=0.5),
               anderson=dict(method='anderson', m=3), secant=dict(method='secant'))
STOP = sys.argv[1] if len(sys.argv) > 1 else 'error'     # 'error' (fixed rule) | 'residual'


def exact(T, n):
    """Reference fixed point on the cheap closed form (not trials): scipy's hybrid method to
    1e-14, checked by its residual."""
    from scipy.optimize import root
    s = root(lambda x: T(x) - x, np.full(n, 0.03), method='hybr', tol=1e-14)
    res = float(np.max(np.abs(T(s.x) - s.x)))
    return s.x if res < 1e-12 else None


def main():
    out = dict(tol=TOL, trial_seconds=TRIAL_SECONDS, stop=STOP, cases=[])
    for n in (1, 5, 10):
        for c in (0.5, 0.9, 0.98, -1.3):
            for mname, kw in METHODS.items():
                if mname == 'secant' and n > 1:
                    continue
                rows = []
                for seed in range(5):
                    T = CreditedRate(n, seed, contraction=abs(c))
                    if c < 0:
                        T.A = -T.A                        # oscillating, expanding
                    ref = exact(T, n)
                    T.calls = 0
                    r = fixed_point(T, np.full(n, 0.03), tol=TOL, max_iter=300, stop=STOP, **kw)
                    err = (float(np.max(np.abs(np.array(r.x) - ref))) if ref is not None
                           else None)
                    rows.append(dict(seed=seed, status=r.status, trials=r.trials,
                                     residual=r.residual, err_vs_reference=err))
                t = [r['trials'] for r in rows]
                rec = dict(n=n, contraction=c, method=mname,
                           statuses=sorted(set(r['status'] for r in rows)),
                           trials_mean=float(np.mean(t)), trials_max=int(np.max(t)),
                           wall_s_mean=float(np.mean(t) * TRIAL_SECONDS),
                           max_err=max((r['err_vs_reference'] or 0) for r in rows),
                           n_converged=sum(r['status'] == 'converged' for r in rows),
                           n_converged_within_tol=sum(
                               r['status'] == 'converged' and r['err_vs_reference'] is not None
                               and r['err_vs_reference'] <= TOL * 1.05 for r in rows),
                           rows=rows)
                out['cases'].append(rec)
                print(n, c, mname, rec['statuses'], rec['n_converged'], rec['n_converged_within_tol'],
                      rec['trials_mean'], rec['max_err'], flush=True)
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    name = 'x12_fixed_point.json' if STOP == 'residual' else 'x12_fixed_point_stop_error.json'
    with open(os.path.join(HERE, 'results', name), 'w') as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == '__main__':
    main()
