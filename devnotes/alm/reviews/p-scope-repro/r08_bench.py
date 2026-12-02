"""Hot-path micro-benchmark, base vs patched (run once per build; prints JSON).

  PYTHONPATH=<build> python r08_bench.py
Workloads:
  cells   : 100,000 first-time cached Cells calls outside any collect (recursion-free chain)
  hits    : 200,000 cache-hit reads of a durable Cells from a durable formula
  collect : plain collect over 2,000 items; each item makes 40 cache-hit reads of a
            durable Data Cells with an argument and 10 private Cells evaluations
            (the path every existing collect model takes; no scoped calls)
min of 7 repetitions; each repetition builds a fresh model.
"""
import json, sys, time
import modelx as mx


def best(fn, reps=7):
    out = []
    for _ in range(reps):
        out.append(fn())
    return min(out)


def w_cells():
    m = mx.new_model()
    s = m.new_space('S')
    s.new_cells('f', lambda i: i + 1)
    s.new_cells('g', lambda n: sum(f(i) for i in range(n)))
    t = time.perf_counter(); s.g(100_000); dt = time.perf_counter() - t
    m.close(); return dt


def w_hits():
    m = mx.new_model()
    s = m.new_space('S')
    s.new_cells('f', lambda i: i + 1)
    s.new_cells('g', lambda n: sum(f(i % 100) for i in range(n)))
    t = time.perf_counter(); s.g(200_000); dt = time.perf_counter() - t
    m.close(); return dt


def w_collect():
    m = mx.new_model()
    d = m.new_space('Data')
    d.new_cells('rate', lambda t: 0.01 * t)
    p = m.new_space('P', formula=lambda i: None, refs={'Data': d, 'ids': tuple(range(2000))})
    p.new_cells('x', lambda t: i * Data.rate(t % 40) + t)
    p.new_cells('tot', lambda: sum(Data.rate(t) for t in range(40)) + sum(x(t) for t in range(10)))
    p.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'tot': tot()}})
    for t in range(40):
        d.rate(t)
    t0 = time.perf_counter(); p.collect(); dt = time.perf_counter() - t0
    m.close(); return dt


print(json.dumps({'modelx': mx.__file__, 'cells': best(w_cells), 'hits': best(w_hits),
                  'collect': best(w_collect)}))
