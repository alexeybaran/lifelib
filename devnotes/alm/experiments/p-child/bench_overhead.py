"""Per-trial overhead of the mechanisms, on a trial of a few Cells (P-CHILD).

    PYTHONPATH=<modelx build> python bench_overhead.py [live|export] [--json OUT]

Path[k] collected over 20 paths; each path makes 50 trials with a small recursion (12 cached
Cells calls per trial). Shapes:
  keep     Trial[b].v()                      (child items kept until the path ends)
  release  Trial[b].v(); del Trial[b]        (P-CHILD release)
  nested   Trial.collect(b).sum.v            (P-CHILD nested collect, one-coordinate domain)
min of 7 repetitions; the per-trial figure is (time / 1,000 trials).
"""
import importlib
import json
import pathlib
import shutil
import sys
import tempfile
import time

import modelx as mx

N_PATHS, N_TRIALS = 20, 50

SOLVES = {
    'keep': 'lambda: sum(Trial[0.01 * n].v() for n in range(%d))' % N_TRIALS,
    'release': '''def solve():
    total = 0.0
    for n in range(%d):
        total += Trial[0.01 * n].v()
        del Trial[0.01 * n]
    return total''' % N_TRIALS,
    'nested': 'lambda: sum(Trial.collect(0.01 * n).sum.v for n in range(%d))' % N_TRIALS,
}


def _outputs():
    return {'sum': {'s': solve()}}


def _trial_outputs():
    return {'sum': {'v': v()}}


def build(shape):
    m = mx.new_model('Over_' + shape)
    Path = m.new_space('Path', formula=lambda k: None, refs={'ks': tuple(range(N_PATHS))})
    Path.new_cells('base', lambda: 1.0 + k)
    Path.new_cells('solve', SOLVES[shape])
    Path.set_collect(over={'k': 'ks'}, outputs=_outputs)
    formula = ('lambda b, one: None' if shape == 'nested' else 'lambda b: None')
    Trial = Path.new_space('Trial', formula=formula, refs={'P': Path, 'ones': (0,)})
    Trial.new_cells('x', 'lambda t: P.base() * b + (x(t - 1) if t else 0.0)')
    Trial.new_cells('v', 'lambda: x(10) + 1.0')
    if shape == 'nested':
        Trial.set_collect(over={'one': 'ones'}, outputs=_trial_outputs)
    return m


def timed(runtime, shape, tmp):
    m = build(shape)
    if runtime == 'live':
        def run():
            m.Path.clear_items()
            m.Path.Trial.clear_items()
            m.Path._impl.collect_runner.clear()
            t = time.perf_counter()
            v = m.Path.collect().sum.s
            return time.perf_counter() - t, v
    else:
        pkg = 'over_%s' % shape
        m.export(tmp / pkg)
        sys.path.insert(0, str(tmp))
        cls = type(importlib.import_module(pkg).mx_model)

        def run():
            e = cls()
            t = time.perf_counter()
            v = e.Path.collect().sum.s
            return time.perf_counter() - t, v
    times, values = [], set()
    for _ in range(7):
        dt, v = run()
        times.append(dt)
        values.add(v)
    if runtime == 'live':
        m.close()
    return min(times), values


def main():
    runtime = sys.argv[1] if len(sys.argv) > 1 else 'live'
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='pchild_over_'))
    out = {'runtime': runtime, 'modelx': mx.__file__}
    try:
        for shape in SOLVES:
            t, values = timed(runtime, shape, tmp)
            out[shape] = {'seconds': t, 'us_per_trial': 1e6 * t / (N_PATHS * N_TRIALS),
                          'value': sorted(values)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(out))
    if len(sys.argv) > 3 and sys.argv[2] == '--json':
        with open(sys.argv[3], 'a') as f:
            f.write(json.dumps(out) + '\n')


if __name__ == '__main__':
    main()
