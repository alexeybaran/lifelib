"""Many decisions in parallel: threads (free-threaded 3.14t or 3.13 with the GIL) against
processes and serial, and which part of a decision scales.
Usage: bench_threads.py N M WORK [P] [reps]
  WORK decide   : xmandate.decide on P prepared decisions (pools of P seeds)
       build    : decision data + model + compile only (no HiGHS)
       solve    : HiGHS only, on P pre-compiled LPs
       session  : P decisions each through its own warm Session (one per worker)
       np_small : 2,000 numpy ops on 5,000-element arrays per task (layer-like)
       np_big   : 20 numpy ops on 2,000,000-element arrays per task
Prints speed-up over serial for 2 and 4 workers.  Process workers are spawned (each builds
its own inputs, as a worker computing its own path would): forked workers inherit the
parent's heap and pay copy-on-write faults, 3-4x per decision (an artifact)."""
import multiprocessing as mp
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

from common import emit, stats, rss_mb
import numpy as np

from almopt import decision as dc, xmandate as xm
from almopt.lp import lp_run

N, M, WORK = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
P = int(sys.argv[4]) if len(sys.argv) > 4 else 8
REPS = int(sys.argv[5]) if len(sys.argv) > 5 else 5
md = xm.default_mandate()
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
st = inst.state()
DATA = None
if WORK in ('decide', 'build', 'solve', 'session'):
    DATA = [dc.evaluate_pool(inst.prepare(seed=s), inst.path, 0, inst.edges) for s in range(P)]
LPS = None
if WORK == 'solve':
    LPS = []
    for ca in DATA:
        m, _ = md.build(xm.decision_data(md.params, st, ca, lt, mk))
        LPS.append(m.compile())
DECIDERS = {}


def job(i):
    if WORK == 'decide':
        return xm.plan_digest(xm.decide(md, st, DATA[i], lt, mk))
    if WORK == 'build':
        m, _ = md.build(xm.decision_data(md.params, st, DATA[i], lt, mk))
        return m.compile().nnz
    if WORK == 'solve':
        return float(lp_run(LPS[i]).obj)
    if WORK == 'session':
        d = DECIDERS.setdefault(i, xm.Decider(md, mode='warm'))
        return xm.plan_digest(d.decide(st, DATA[i], lt, mk))
    if WORK == 'np_small':
        x = np.full(5000, 1.0 + i)
        s = 0.0
        for _ in range(2000):
            s += float((x * 1.0001 + 1.0).sum())
        return s
    x = np.full(2_000_000, 1.0 + i)
    s = 0.0
    for _ in range(20):
        s += float((x * 1.0001 + 1.0).sum())
    return s


def batch(ex=None):
    return list(map(job, range(P))) if ex is None else list(ex.map(job, range(P)))


def med(f, n=REPS):
    f()
    xs, out = [], None
    for _ in range(n):
        t = time.perf_counter()
        out = f()
        xs.append(time.perf_counter() - t)
    return stats([1e3 * x for x in xs]), out


def main():
    gil = getattr(sys, '_is_gil_enabled', lambda: True)()
    ser, d0 = med(batch)
    rec = dict(N=N, M=M, work=WORK, P=P, gil=gil, serial_ms=ser,
               malloc_arena_max=os.environ.get('MALLOC_ARENA_MAX'), preload=os.environ.get('LD_PRELOAD'))
    for w in (2, 4):
        with ThreadPoolExecutor(w) as ex:
            th, d1 = med(lambda: batch(ex))
        rec[f'threads{w}_ms'] = th
        rec[f'threads{w}_speedup'] = ser['median'] / th['median']
        rec[f'threads{w}_same'] = d1 == d0
        if WORK != 'session':
            with ProcessPoolExecutor(w, mp_context=mp.get_context("spawn")) as ex:
                batch(ex)                                       # workers forked and warm
                pr, d2 = med(lambda: batch(ex))
            rec[f'processes{w}_ms'] = pr
            rec[f'processes{w}_speedup'] = ser['median'] / pr['median']
            rec[f'processes{w}_same'] = d2 == d0
    rec['peak_rss_mb'] = rss_mb()
    emit('threads.jsonl', rec)


if __name__ == '__main__':
    main()
