"""In-collect hot path: 1,000 items x 300 cache-hit reads of a durable Cells with an
argument (the per-external-call cost that the patch changes: check_reachable +
key_owner + scoped_marks), min of 15.  PYTHONPATH=<build> python r08b_bench_collect.py"""
import json, time
import modelx as mx


def w():
    m = mx.new_model()
    d = m.new_space('Data')
    d.new_cells('rate', lambda t: 0.01 * t)
    p = m.new_space('P', formula=lambda i: None, refs={'Data': d, 'ids': tuple(range(1000))})
    p.new_cells('tot', lambda: sum(Data.rate(t % 50) for t in range(300)))
    p.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'tot': tot()}})
    for t in range(50):
        d.rate(t)
    t0 = time.perf_counter(); p.collect(); dt = time.perf_counter() - t0
    m.close(); return dt


print(json.dumps({'modelx': mx.__file__.split('/')[-3], 'collect_hits': min(w() for _ in range(15))}))
