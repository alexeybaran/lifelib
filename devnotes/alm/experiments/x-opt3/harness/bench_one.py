"""One decision per candidate: build, solve call (hand-off + solver), extraction.
Fresh process per (lib, N, M); one warm-up, then ``reps`` repeats; objective against the
hand-built reference; peak RSS above the process's state after the instance is built.
Usage: bench_one.py LIB[:variant] N M [reps]"""
import gc
import sys
import time

import numpy as np

from common import instance, load_cand, emit, stats, rss_mb, cur_rss_mb, reference_objective

lib, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 7
D, p, R, md = instance(N, M)
ref = reference_objective(R)
mod = load_cand(lib)
gc.collect()
base = cur_rss_mb()
peak0 = rss_mb()


def one():
    t0 = time.perf_counter()
    m = mod.build(R)
    t1 = time.perf_counter()
    st = mod.solve(m)
    t2 = time.perf_counter()
    obj, xb, duals = mod.extract(m)
    t3 = time.perf_counter()
    ts = getattr(m, 't_solver', None)
    return dict(build=t1 - t0, call=t2 - t1, solver=ts,
                handoff=None if ts is None else (t2 - t1) - ts,
                extract=t3 - t2, total=t3 - t0, status=str(st), obj=obj, xb=xb,
                nduals=sum(1 for d in duals.values() if abs(d) > 1e-12),
                dual_names=sorted(k for k, d in duals.items() if abs(d) > 1e-12)[:4])


w = one()
runs = []
for _ in range(reps):
    gc.collect()
    runs.append(one())
r = runs[-1]
xb0 = runs[0]['xb']
emit('one.jsonl', dict(
    lib=lib, N=N, M=M, reps=reps,
    **{k: stats([x[k] for x in runs]) for k in ('build', 'call', 'solver', 'handoff',
                                                 'extract', 'total')},
    warmup_total=w['total'], status=r['status'], objective=r['obj'], ref_objective=ref,
    obj_rel_diff=abs(r['obj'] - ref) / abs(ref),
    repeat_bit_equal=all(np.array_equal(x['xb'], xb0) for x in runs),
    n_buy=int(np.sum(r['xb'] > 1e-9)), n_duals=r['nduals'], dual_names=r['dual_names'],
    rss_base_mb=base, model_peak_mb=rss_mb() - max(base, 0), peak_rss_mb=rss_mb(),
    peak_before_mb=peak0))
