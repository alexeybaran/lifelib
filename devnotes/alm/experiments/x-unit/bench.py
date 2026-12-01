"""One X-UNIT measurement in this (fresh) process; prints one JSON line.

usage: python bench.py REP RUNTIME N WHAT [--repeats 7] [--workers 1] [--mem]
  REP      a | b | brows | c
  RUNTIME  live | export | compiled
  WHAT     R | V | K | total | collect  (collect: (b) only, the collect alone without assembly)
  --mem    one run only, for peak RSS / retained RSS (no timing repeats)

Timing: one warm-up run on its own model instance, then `repeats` runs, each on a fresh
instance (live: a newly built model; export/compiled: type(mx_model)() with inputs bound).
Inputs (contracts, curve) are generated and bound before the timer starts.
"""
import argparse
import gc
import json
import statistics
import sys
import time

import env

p = argparse.ArgumentParser()
p.add_argument('rep')
p.add_argument('runtime')
p.add_argument('n', type=int)
p.add_argument('what')
p.add_argument('--repeats', type=int, default=7)
p.add_argument('--workers', type=int, default=1)
p.add_argument('--mem', action='store_true')
p.add_argument('--kernel', default='compiled')
args = p.parse_args()

env.use_kernel(args.kernel == 'compiled')
import book as B  # noqa: E402

REPMOD = {'a': 'a', 'b': 'b', 'brows': 'b', 'c': 'c'}[args.rep]
mod = __import__(f'model_{REPMOD}')
c = B.make_contracts(args.n)
mkt = B.market()

if args.runtime != 'live':
    sys.path.insert(0, str(env.BUILD / f'{REPMOD}{env.TAG}'))
    pkg = __import__('model_cy' if args.runtime == 'compiled' else 'model')
    base = pkg.mx_model
    if args.runtime == 'compiled':
        import model_cy._mx_classes as cls
        assert cls.__file__.endswith('.so'), cls.__file__

_live = []


def fresh():
    if args.runtime == 'live':
        while _live:
            _live.pop().close()
        m = mod.build_model(c, mkt)
        _live.append(m)
    else:
        m = type(base)()
        mod.set_inputs(m, c, mkt)
    if args.workers != 1:
        m._mx_collect_workers = args.workers
    return m


def run(m):
    w = args.what
    if args.rep == 'a':
        A = m.Assets
        if w == 'R':
            return A.R()
        if w == 'V':
            return A.V()
        if w == 'K':
            return A.VK()
        if w == 'total':
            return A.R(), A.VK()
    if args.rep in ('b', 'brows'):
        part = {'total': 0, 'R': 1, 'V': 2, 'K': 3}.get(w, 0)
        if w == 'collect':
            return (m.Bond if args.rep == 'b' else m.BondRows).collect(0)
        if args.rep == 'b':
            return m.Book.outputs(part)
        return m.Book.outputs_rows(part)
    if args.rep == 'c':
        A = m.Arr
        if w == 'total':
            return A.R(), A.V(), A.K()
        return getattr(A, w)()
    raise ValueError(w)


out = {'rep': args.rep, 'runtime': args.runtime, 'n': args.n, 'what': args.what,
       'workers': args.workers, 'python': env.TAG, 'kernel': args.kernel,
       'load_before': env.load()}
if args.mem:
    m = fresh()
    gc.collect()
    rss0 = env.rss_mb()
    t = time.perf_counter()
    c0 = time.process_time()
    res = run(m)
    out['seconds'] = time.perf_counter() - t
    out['cpu_seconds'] = time.process_time() - c0
    gc.collect()
    out['rss_before_mb'] = rss0
    out['rss_after_mb'] = env.rss_mb()
    out['retained_mb'] = out['rss_after_mb'] - rss0
    out['peak_rss_mb'] = env.peak_rss_mb()
else:
    m = fresh()
    t = time.perf_counter()
    run(m)
    out['warmup_s'] = time.perf_counter() - t
    del m
    times, cpu = [], []
    for _ in range(args.repeats):
        m = fresh()
        gc.collect()
        t = time.perf_counter()
        c0 = time.process_time()
        run(m)
        cpu.append(time.process_time() - c0)
        times.append(time.perf_counter() - t)
        del m
    out['times'] = times
    out['cpu_times'] = cpu
    out['cpu_min_s'] = min(cpu)
    out['cpu_median_s'] = statistics.median(cpu)
    out['min_s'] = min(times)
    out['median_s'] = statistics.median(times)
    out['peak_rss_mb'] = env.peak_rss_mb()
out['load_after'] = env.load()
print(json.dumps(out))
