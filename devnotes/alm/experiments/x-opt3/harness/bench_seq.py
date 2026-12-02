"""A sequence of decisions whose data change each time (``common.perturb``: same instruments
and book, a different market).  Decision 0 is built cold; each later decision uses the
candidate's ``update`` when it has one (reuse of model structure, parameters, basis) and a
fresh ``build`` otherwise.  Per-decision times; objectives checked against the hand-built
reference on every 7th decision.
Usage: bench_seq.py LIB[:variant] N M [ndec]"""
import gc
import sys
import time

import numpy as np

from common import instance, load_cand, emit, stats, perturb, reference_objective

lib, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ndec = int(sys.argv[4]) if len(sys.argv) > 4 else 50
D, p, R, md = instance(N, M)
Rs = [perturb(R, k) for k in range(ndec)]
check = list(range(0, ndec, 7))
refs = {k: reference_objective(Rs[k]) for k in check}
mod = load_cand(lib)
upd = getattr(mod, 'update', None)
times, diffs, upd_t, solve_t = [], [], [], []
m = None
gc.collect()
for k in range(ndec):
    t0 = time.perf_counter()
    m = mod.build(Rs[k]) if (m is None or upd is None) else upd(m, Rs[k])
    t1 = time.perf_counter()
    st = mod.solve(m)
    obj, xb, duals = mod.extract(m)
    t2 = time.perf_counter()
    times.append(t2 - t0)
    upd_t.append(t1 - t0)
    solve_t.append(t2 - t1)
    if k in refs:
        diffs.append(abs(obj - refs[k]) / abs(refs[k]))
emit('seq.jsonl', dict(lib=lib, N=N, M=M, ndec=ndec, first=times[0],
                       later=stats(times[1:]), later_build_or_update=stats(upd_t[1:]),
                       later_solve_extract=stats(solve_t[1:]), total=sum(times),
                       max_obj_rel_diff=max(diffs), reuse=upd is not None, status=str(st)))
