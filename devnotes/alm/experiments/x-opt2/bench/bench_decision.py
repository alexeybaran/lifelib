"""One decision at as-of 0, phase by phase, with the compiled kernel and the modelling layer.
Fresh process per configuration; one warm-up, then ``reps`` repeats; min and median.
Usage: bench_decision.py N M k0 gran [highs-option-set] [reps]
  k0   = 0: full LP; > 0: column pricing starting from k0 candidates
  gran = group | unit
  option sets: default | primal | devex | dantzig | presolve | ipm"""
import sys
import time
import tracemalloc

from common import emit, stats, cur_rss_mb
import numpy as np

from almopt import decision as dc, xmandate as xm, pool, fastev
from almopt.xmandate import plan_digest

N, M, k0, gran = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
oset = sys.argv[5] if len(sys.argv) > 5 else 'default'
reps = int(sys.argv[6]) if len(sys.argv) > 6 else 7
OPTS = dict(default={}, primal=dict(simplex_strategy=4),
            devex=dict(simplex_dual_edge_weight_strategy=1),
            dantzig=dict(simplex_dual_edge_weight_strategy=0), presolve=dict(presolve='on'),
            ipm=dict(solver='ipm'))[oset]
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
md = xm.default_mandate(sell_granularity=gran)
t0 = time.perf_counter()
prep = inst.prepare()                               # per path, ahead of the run
t_prepare = time.perf_counter() - t0


def one():
    T = {}
    t0 = time.perf_counter()
    ca = dc.evaluate_pool(prep, inst.path, 0, inst.edges)
    t1 = time.perf_counter()
    st = inst.state()
    t2 = time.perf_counter()
    p = xm.decide(md, st, ca, lt, mk, pricing=k0, options=OPTS, timings=T)
    t3 = time.perf_counter()
    coh = pool.to_book(prep.tb, p.buy_rows) if len(p.buy_rows) else None
    t4 = time.perf_counter()
    T.update(pool_eval=t1 - t0, state=t2 - t1, apply=t4 - t3, total=t4 - t0)
    T['layer'] = T['data'] + T['model'] + T['compile'] + T['extract']
    T['solve_highs'] = p.diagnostics.get('highs_time', 0.0)
    return T, p, ca, st


base = cur_rss_mb()
one()
Ts, digests = [], set()
for _ in range(reps):                    # keep only the last run's objects alive
    T, p, ca, st = one()
    Ts.append(T)
    digests.add(plan_digest(p))
same = len(digests) == 1
tracemalloc.start()
one()
cur, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
cg = p.diagnostics.get('pricing') or {}
emit('decision.jsonl', dict(
    N=N, M=M, k0=k0, gran=gran, options=oset, reps=reps, compiled=fastev.COMPILED,
    prepare_s=t_prepare, phases={k: stats([t[k] for t in Ts]) for k in Ts[0]},
    rows=p.diagnostics['rows'], cols=p.diagnostics['cols'], nnz=p.diagnostics['nnz'],
    iters=p.diagnostics['iters'], status=p.status, objective=p.objective,
    n_buy=len(p.buy_rows), n_sell=len(p.sell_row), n_binding=p.diagnostics.get('n_binding'),
    pricing={k: v for k, v in cg.items() if k not in ('detail', 'warm')}, held=len(st.q),
    held_flows=st.ev.flows, pool_units=ca.book.nu, pool_flows=ca.ev.flows,
    plans_identical=same, digest=plan_digest(p), decision_peak_traced_mb=peak / 2**20,
    rss_base_mb=base))
