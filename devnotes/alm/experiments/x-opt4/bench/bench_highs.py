"""HiGHS options for this LP family: one compiled LP (the X-OPT mandate at as-of 0), solved
cold and from the basis of a neighbouring decision (targets x1.01, cash x1.02), per option set.
Usage: bench_highs.py N M OPTSET [reps]      (fresh process per option set)"""
import sys
import time
from dataclasses import replace

from common import emit, stats, rss_mb
import numpy as np

from almopt import decision as dc, xmandate as xm
from almopt.lp import lp_run, new_highs, pass_model, run
from almopt.state import LiabTarget

N, M, OPT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
REPS = int(sys.argv[4]) if len(sys.argv) > 4 else 7
SETS = {
    'default (dual, no presolve, 1 thread)': {},
    'presolve on': dict(presolve='on'),
    'primal simplex': dict(simplex_strategy=4),
    'dual: Dantzig pricing': dict(simplex_dual_edge_weight_strategy=0),
    'dual: Devex pricing': dict(simplex_dual_edge_weight_strategy=1),
    'dual: steepest edge': dict(simplex_dual_edge_weight_strategy=2),
    'no scaling': dict(simplex_scale_strategy=0),
    'max-value scaling': dict(simplex_scale_strategy=4),
    'crash (LTSF)': dict(simplex_crash_strategy=2),
    'crash (Bixby)': dict(simplex_crash_strategy=1),
    'parallel dual (SIP), 4 threads': dict(simplex_strategy=2, threads=4,
                                            simplex_max_concurrency=4),
    'parallel dual (PAMI), 4 threads': dict(simplex_strategy=3, threads=4,
                                             simplex_max_concurrency=4),
    'interior point': dict(solver='ipm', run_crossover='on'),
    'interior point, no crossover': dict(solver='ipm', run_crossover='off'),
    'PDLP': dict(solver='pdlp'),
}
opts = SETS[OPT]
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
md = xm.default_mandate()
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
st = inst.state()


def lp_of(st_, lt_):
    D = xm.decision_data(md.params, st_, ca, lt_, mk)
    m, _ = md.build(D)
    return m, m.compile()


m0, lp0 = lp_of(st, lt)
lt1 = LiabTarget(value_ccy=lt.value_ccy, kr=lt.kr * 1.01, lad=lt.lad)
m1, lp1 = lp_of(replace(st, cash=st.cash * 1.02), lt1)
# HiGHS fixes its thread count per process at the first instance: keep it for all
TH = dict(threads=opts.get('threads', 1))
ref = lp_run(lp1, options=TH)                              # default options: the reference
h0 = new_highs(dict(TH, **{k: v for k, v in opts.items() if k != 'solver'}))
pass_model(h0, lp0.cost + lp0.tb, lp0.col_lb, lp0.col_ub, lp0.row_lo, lp0.row_hi,
           lp0.A_indptr, lp0.A_indices, lp0.A_data)
r0 = run(h0, (lp0.nrow, lp0.ncol), keep=True)
B = r0.basis


def cold():
    return lp_run(lp1, options=opts)


def warm():
    return lp_run(lp1, options=opts, basis=B)


def med(f):
    f()
    xs, out = [], None
    for _ in range(REPS):
        t = time.perf_counter()
        out = f()
        xs.append(time.perf_counter() - t)
    return stats([1e3 * x for x in xs]), out


rec = dict(N=N, M=M, options=OPT, rows=lp1.nrow, cols=lp1.ncol, nnz=lp1.nnz)
for name, f in (('cold', cold), ('warm', warm)):
    if 'ipm' in str(opts) or 'pdlp' in str(opts):
        if name == 'warm':
            continue
    try:
        t, r = med(f)
        rec[name] = dict(ms=t, status=r.status, iters=r.iters,
                         obj_rel_diff=abs(r.obj - ref.obj) / max(1, abs(ref.obj)),
                         max_x_diff=float(np.abs(r.x - ref.x).max()))
    except Exception as e:                                   # noqa: BLE001
        rec[name] = dict(error=repr(e)[:200])
rec['peak_rss_mb'] = rss_mb()
emit('highs.jsonl', rec)
