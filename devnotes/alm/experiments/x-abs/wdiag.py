"""Why compiled collect does not scale with workers here (3.14t, rep a, 10,000 loans).

For workers in (1, 4): time Pool.rows of the path view and of the date-0 base view on a fresh
instance, (i) cold, (ii) with the shared locked Spaces pre-warmed (every Data attribute, the
view's Mkt rows, the date's Hist states), so that the collect items only hit those caches.
usage: python wdiag.py N
"""
import json
import sys
import time

import runtime

P = runtime.P
R = runtime.Runtime('a', 'compiled')
import numpy as np   # noqa: E402
import pool as L     # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 10000
pool = L.make_pool(n)
s = 1
act = s * P.VIEWS_PER_PATH
FIELDS = ('kind', 'cpn0', 'margin', 'rfreq', 'floor_', 'cap', 'term', 'age0', 'io', 'fico', 'ltv',
          'sfee', 'bal0')


def warm(m, view, hist):
    for f in FIELDS:
        c = getattr(m.Data, f)
        for i in range(n):
            c(i)
    for w in range(P.NW):
        m.Mkt.mr(view, w), m.Mkt.idx(view, w)
    m.Views.vdate(view)
    if hist:
        m.Hist.date_state(s, 0)


out = []
for workers in (1, 4):
    for prewarm in (False, True):
        for which in ('path', 'cond0'):
            m = R.fresh(pool, workers=workers)
            m.Mkt.table(s)
            view = act if which == 'path' else m.Views.of(s, 0, -1)
            if which == 'cond0':
                m.Pool.rows(act)
                m.Hist.states(s)
            if prewarm:
                warm(m, view, which == 'cond0')
            t0, c0 = time.perf_counter(), time.process_time()
            m.Loan.collect(view)
            rec = {'workers': workers, 'prewarm': prewarm, 'view': which,
                   'wall': time.perf_counter() - t0, 'cpu': time.process_time() - c0}
            print(json.dumps(rec), flush=True)
            out.append(rec)
