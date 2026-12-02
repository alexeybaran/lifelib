"""A domain passed as a parameter is also an argument of every item: each item's
key holds the whole domain tuple, and every hash of that key is O(len(domain)),
so collect over N coordinates costs O(N^2).  Compare with a Reference domain.

Run:  /home/user/alm_build/p-scope/venv/bin/python r12_param_domain_quadratic.py
"""
import time
import modelx as mx

for n in (2000, 8000, 32000, 64000):
    m = mx.new_model()
    P = m.new_space('P', formula=lambda i, live: None)
    P.new_cells('v', lambda: i)
    P.set_collect(over={'i': 'live'}, outputs=lambda: {'sum': {'v': v()}})
    R = m.new_space('R', formula=lambda i: None, refs={'ids': tuple(range(n))})
    R.new_cells('v', lambda: i)
    R.set_collect(over={'i': 'ids'}, outputs=lambda: {'sum': {'v': v()}})
    dom = tuple(range(n))
    t = time.perf_counter(); P.collect(dom); tp = time.perf_counter() - t
    t = time.perf_counter(); R.collect(); tr = time.perf_counter() - t
    print('N=%6d  parameter domain %.3f s   reference domain %.3f s   ratio %.1f' % (n, tp, tr, tp / tr))
    m.close()
