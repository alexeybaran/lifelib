"""Concurrent decisions on worker threads (meant for free-threaded CPython 3.14t).
``ndec`` decisions of a sequence (``common.perturb``), first serially, then on ``T`` worker
threads; wall times, speed-up, whether every plan equals its serial twin bit for bit, and
whether the GIL is enabled after the candidate's imports.
Usage: bench_threads.py LIB[:variant] N M [T] [ndec] [reps]"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from common import instance, load_cand, emit, stats, perturb

lib, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
T = int(sys.argv[4]) if len(sys.argv) > 4 else 4
ndec = int(sys.argv[5]) if len(sys.argv) > 5 else 8
reps = int(sys.argv[6]) if len(sys.argv) > 6 else 3
D, p, R, md = instance(N, M)
Rs = [perturb(R, k) for k in range(ndec)]
mod = load_cand(lib)
gil = getattr(sys, '_is_gil_enabled', lambda: True)()


def decide(k):
    m = mod.build(Rs[k])
    mod.solve(m)
    obj, xb, _ = mod.extract(m)
    return obj, np.asarray(xb, float)


decide(0)
ser, par, equal = [], [], True
for _ in range(reps):
    t0 = time.perf_counter()
    s = [decide(k) for k in range(ndec)]
    ser.append(time.perf_counter() - t0)
    with ThreadPoolExecutor(T) as ex:
        t0 = time.perf_counter()
        q = list(ex.map(decide, range(ndec)))
        par.append(time.perf_counter() - t0)
    equal &= all(a[0] == b[0] and np.array_equal(a[1], b[1]) for a, b in zip(s, q))
emit('threads.jsonl', dict(lib=lib, N=N, M=M, threads=T, ndec=ndec, serial=stats(ser),
                           threaded=stats(par),
                           speedup=min(ser) / min(par), plans_bit_equal=bool(equal),
                           gil_enabled=gil))
