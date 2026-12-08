"""P0 A2 §7 (H3 threshold): what the output reductions of B2 cost per month at W1 size, before X3.

usage: /home/user/alm_build/quiet-run taskset -c 1 /root/.venv-alm/bin/python measure_reduce_cost.py

Rows per month: 6,081 package rows (run 0's mean: 3,648,536 package-months / 600,
results/monthly_floor_run0.json).  Figures per row: 8 (value, pv cash part, pv derivative part,
receipts, units, trade units, trade cash, haircut).  Reductions:
  portfolio  one sum per figure (8 sums)
  class      bincount by a class key with 12 classes x 2 currencies (24 groups), 8 figures
  cohort     bincount by cohort (25 groups), 8 figures
  all        the three together, plus a weighted mean (duration-like ratio of sums)
Minimum of 7 repeats of 600 months each; prints one JSON line (seconds per run of 600 months).
No model, no capture: synthetic arrays of the right size (the cost depends on sizes only).
"""
import json
import time

import numpy as np

N, F, M = 6081, 8, 600
rng = np.random.default_rng(0)
X = rng.standard_normal((F, N))
cls = rng.integers(0, 24, N)
coh = np.sort(rng.integers(0, 25, N))
w = rng.random(N)


def portfolio():
    return X.sum(axis=1)


def by(key, G):
    return np.stack([np.bincount(key, weights=X[f], minlength=G) for f in range(F)])


def allr():
    a = portfolio()
    b = by(cls, 24)
    c = by(coh, 25)
    d = (X[0] * w).sum() / w.sum()
    return a, b, c, d


def best(fn, n=7):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        for _m in range(M):
            fn()
        ts.append(time.perf_counter() - t0)
    return min(ts)


out = {'rows': N, 'figures': F, 'months': M,
       'portfolio_s': best(portfolio), 'class_s': best(lambda: by(cls, 24)),
       'cohort_s': best(lambda: by(coh, 25)), 'all_s': best(allr),
       'loadavg': open('/proc/loadavg').read().split()[:3]}
print(json.dumps(out))
