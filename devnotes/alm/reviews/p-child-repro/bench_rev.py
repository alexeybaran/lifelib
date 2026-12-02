"""Reviewer micro-benchmark: base vs head. min of N reps, fresh model per rep. Prints JSON."""
import json, time, sys
import modelx as mx

def best(fn, reps=7):
    return min(fn() for _ in range(reps))

def w_first_calls():
    m = mx.new_model(); s = m.new_space('S')
    s.new_cells('f', 'lambda i: i + 1')
    s.new_cells('g', 'lambda n: sum(f(i) for i in range(n))')
    t = time.perf_counter(); s.g(100_000); dt = time.perf_counter() - t; m.close(); return dt

def w_items():
    # Direct ItemSpace creation with a child Space (Path[k] with Trial)
    m = mx.new_model(); p = m.new_space('P', formula=lambda i: None)
    p.new_cells('x', lambda: i * 2.0)
    c = p.new_space('C')
    c.new_cells('y', 'lambda: 1.0')
    t = time.perf_counter()
    for i in range(3000):
        p[i].x()
    dt = time.perf_counter() - t; m.close(); return dt

def w_private_items():
    # plain collect whose items have a child Space and make 5 child items each
    m = mx.new_model(); p = m.new_space('P', formula=lambda i: None, refs={'ids': tuple(range(500))})
    c = p.new_space('C', formula='lambda b: None')
    c.new_cells('y', 'lambda: b * 1.0')
    p.new_cells('tot', lambda: sum(C[b].y() for b in range(5)))
    p.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'tot': tot()}})
    t = time.perf_counter(); p.collect(); dt = time.perf_counter() - t; m.close(); return dt

def w_collect_plain():
    m = mx.new_model(); d = m.new_space('Data')
    d.new_cells('rate', 'lambda t: 0.01 * t')
    p = m.new_space('P', formula=lambda i: None, refs={'Data': d, 'ids': tuple(range(2000))})
    p.new_cells('a', lambda t: Data.rate(t % 40) + t)
    p.new_cells('tot', lambda: sum(a(t) for t in range(20)))
    p.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'tot': tot()}})
    for t in range(40): d.rate(t)
    t0 = time.perf_counter(); p.collect(); dt = time.perf_counter() - t0; m.close(); return dt

print(json.dumps({'modelx': mx.__path__[0].split('/')[-2],
                  'first_calls': best(w_first_calls), 'direct_items': best(w_items),
                  'collect_child_items': best(w_private_items), 'collect_plain': best(w_collect_plain)}))
