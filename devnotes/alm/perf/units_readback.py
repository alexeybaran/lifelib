"""Unit costs of the read-back (``Run.month_row``), by direct calls of its Cells on the W1 model
after the run phase: for sample months t, first the limit check ``limit_breaches(t)`` alone
(a Python loop over every package held x the limits' four attributes), then the rest of
``month_row(t)``.  Items: the packages held after month t.  Library calls inside are timed by
instr and taken out (exclusive Cell time).  Fit time = a + b x packages.

usage: python units_readback.py DIR PKG RUN      (one JSON line)
"""
import json
import sys
import time

import _paths  # noqa: F401
import numpy as np

import instr
from model import export

pc = time.perf_counter


def main():
    folder, pkg, r = sys.argv[1], sys.argv[2], int(sys.argv[3])
    instr.library(raw=False)
    m = export.load(folder, pkg)
    P = m.Path[0]
    R = P.Run[r]
    T = int(m.Path.horizon)
    for t in range(R.v0(), R.last() + 1):
        R.cash(t)
        R.coll(t)
    months = list(range(R.v0() + 5, R.last() + 1, 24))
    out = dict(folder=folder, pkg=pkg, run=r, T=T, points=[])

    def lib_s():
        return sum(x.excl for x in instr.REC.values()) + instr.OVER[0]

    for t in months:
        pk = int(sum(len(v) for v in R.qty(t).values()))
        nz = int(sum(int(np.count_nonzero(v)) for v in R.qty(t).values()))
        l0 = lib_s()
        t0 = pc()
        R.limit_breaches(t)
        t1 = pc()
        l1 = lib_s()
        R.month_row(t)
        t2 = pc()
        l2 = lib_s()
        out['points'].append(dict(t=t, packages=pk, nonzero=nz, cohorts=len(R.qty(t)),
                                  limit_s=t1 - t0, limit_lib_s=l1 - l0,
                                  rest_s=t2 - t1, rest_lib_s=l2 - l1))
    pts = out['points']
    n = np.array([p['nonzero'] for p in pts], float)
    y = np.array([p['limit_s'] - p['limit_lib_s'] for p in pts])
    A = np.column_stack([np.ones_like(n), n])
    (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
    pred = a + b * n
    out['fit_limit'] = dict(a=float(a), b=float(b), r2=float(1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()),
                            max_rel_resid=float(np.max(np.abs(pred - y) / y)), item='nonzero package held')
    y2 = np.array([p['rest_s'] - p['rest_lib_s'] for p in pts])
    c = np.array([p['cohorts'] for p in pts], float)
    A2 = np.column_stack([np.ones_like(c), c])
    (a2, b2), *_ = np.linalg.lstsq(A2, y2, rcond=None)
    pred2 = a2 + b2 * c
    out['fit_rest'] = dict(a=float(a2), b=float(b2), r2=float(1 - ((y2 - pred2) ** 2).sum() / ((y2 - y2.mean()) ** 2).sum()),
                           max_rel_resid=float(np.max(np.abs(pred2 - y2) / np.abs(y2))), item='cohort held')
    print(json.dumps(out))


if __name__ == '__main__':
    sys.setrecursionlimit(100_000)
    main()
