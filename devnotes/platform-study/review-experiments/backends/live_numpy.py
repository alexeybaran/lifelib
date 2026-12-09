"""Review experiment: the incumbent's style at its fair best. Memoised recursion in Python, one
function per variable (the study's liab_model.py, unchanged, in the study's live mode), but
  - arrays cover (scenario, policy) instead of one scenario at a time, as lifelib's vectorised
    models do with model points;
  - sums in index order use np.cumsum (sequential, same bits) instead of a Python loop;
  - the cache is a moving window (months older than t-1 are dropped), so memory stays bounded;
  - scenarios are split over PROCS worker processes.
Usage: python live_numpy.py N S T PROCS [engine_output.bin]
"""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from graph import data, compare, M
import relproj
import liab_model


def sum_over(a):
    a = np.asarray(a, dtype=float)
    return np.cumsum(a, axis=-1)[..., -1:]          # index order along policies; keeps (S, 1)


liab_model.sum_over = sum_over                       # the model's own source is not edited


def run(cols, rates, T):
    S = rates.shape[0]
    live = dict(cols, rate=[rates[:, t:t + 1] for t in range(T + 1)])
    M.live(live)
    out = np.zeros((2, S, T))
    v = M.vars
    for t in range(1, T + 1):
        out[0, :, t - 1] = np.broadcast_to(v["total_cf"](t), (S, 1))[:, 0]
        out[1, :, t - 1] = np.broadcast_to(v["pv_cf"](t), (S, 1))[:, 0]
        v["account_value"](t)
        if t >= 2:                                   # explicit disposal: keep months t-1 and t
            for name in v:
                M._memo.pop((name, t - 2), None)
    return out


def main():
    N, S, T, procs = (int(x) for x in sys.argv[1:5])
    cols, rates = data(N, S, T)
    best = 1e9
    for _ in range(2):
        t0 = time.perf_counter()
        if procs == 1:                               # CHUNK scenarios at a time keeps the arrays in cache
            chunk = int(os.environ.get("CHUNK", S))
            out = np.concatenate([run(cols, rates[k:k + chunk], T) for k in range(0, S, chunk)], axis=1)
        else:
            with ProcessPoolExecutor(procs) as ex:
                parts = list(ex.map(run, [cols] * procs, np.array_split(rates, procs), [T] * procs))
            out = np.concatenate(parts, axis=1)
        best = min(best, time.perf_counter() - t0)
    print(f"liab-live-numpy-2d N={N} S={S} T={T} procs={procs} compute_s={best:.4f} ns_per_variable_value={best * 1e9 / (N * S * T * 19):.3f}")
    if len(sys.argv) > 5:
        compare(out, sys.argv[5])


if __name__ == "__main__":
    main()
