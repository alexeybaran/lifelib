"""One annual decision at as-of 0, phase by phase, for a held book of N units, a candidate pool
of M units, C currencies and B ladder buckets.  Fresh process per configuration; one warm-up,
then ``reps`` repeats; min and median per phase.  Usage: bench_decision.py N M C B [reps]
[solver] [pricing]"""
import sys
import time
import tracemalloc

from common import emit, stats
import numpy as np

import optlib
from xo import gen, ue

N, M, C, B = (int(x) for x in sys.argv[1:5])
reps = int(sys.argv[5]) if len(sys.argv) > 5 else 7
solver = sys.argv[6] if len(sys.argv) > 6 else 'simplex'
pricing = int(sys.argv[7]) if len(sys.argv) > 7 else 0
gran = sys.argv[8] if len(sys.argv) > 8 else 'unit'

inst = gen.Instance(N=N, M=M, ncur=C, B=B)
md = optlib.default_mandate(carry_weight=0.2, sell_granularity=gran)
lt = inst.target()
mk = inst.mkt()


def one():
    T = {}
    t0 = time.perf_counter()
    b = gen.pool(inst.uni, inst.path, inst.a, M, seed=inst.seed)
    t1 = time.perf_counter()
    ca = gen.evaluate_pool(b, inst.path, inst.a, inst.edges)
    t2 = time.perf_counter()
    st = inst.state()
    t3 = time.perf_counter()
    p = optlib.solve(md, st, ca, lt, mk, solver=solver, timings=T, pricing=pricing)
    t4 = time.perf_counter()
    coh = ue.take(ca.book, p.buy_rows) if len(p.buy_rows) else None
    t5 = time.perf_counter()
    T.update(pool_terms=t1 - t0, pool_eval=t2 - t1, state=t3 - t2, apply=t5 - t4,
             total=t5 - t0)
    return T, p, ca, st


one()                                   # warm-up
runs = [one() for _ in range(reps)]
Ts = [r[0] for r in runs]
p, ca, st = runs[-1][1], runs[-1][2], runs[-1][3]
plans_equal = all(np.array_equal(r[1].buy_rows, p.buy_rows) and np.array_equal(r[1].buy_units, p.buy_units)
                  and np.array_equal(r[1].sell_units, p.sell_units) for r in runs)
# memory of one decision (separate pass; tracemalloc slows it)
tracemalloc.start()
one()
cur, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
lp, arr, A, lay = p.diagnostics['_lp']
emit('decision.jsonl', dict(
    N=N, M=M, C=C, B=B, reps=reps, solver=solver, pricing=pricing, gran=gran,
    phases={k: stats([t[k] for t in Ts]) for k in Ts[0]},
    rows=p.diagnostics['rows'], cols=p.diagnostics['cols'], nnz=p.diagnostics['nnz'],
    iters=p.diagnostics['iters'], status=p.status, objective=p.objective,
    n_buy=len(p.buy_rows), n_sell=len(p.sell_row), n_binding=p.diagnostics.get('n_binding'),
    sell_full=int(np.sum(np.isclose(p.sell_units, st.free[p.sell_row]))) if len(p.sell_row) else 0,
    pricing_info={k: v for k, v in (p.diagnostics.get('pricing') or {}).items() if k != 'detail'},
    held=len(st.q), held_flows=st.ev.flows, pool_units=ca.book.nu, pool_flows=ca.ev.flows,
    pool_legs=ca.book.nl, plans_equal_across_reps=plans_equal,
    decision_peak_traced_mb=peak / 2**20))
