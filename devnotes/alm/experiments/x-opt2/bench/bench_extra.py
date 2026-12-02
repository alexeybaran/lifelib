"""What is left after the kernel and the layer: (1) basis reuse across similar decisions,
(2) parallel decisions across scenarios (threads, processes), (3) pool pre-screening on terms.
Usage: bench_extra.py warm|parallel|prescreen N M [reps]"""
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from dataclasses import replace

from common import emit, stats
import numpy as np

from almopt import decision as dc, xmandate as xm, pool
from almopt.lp import highs_run
from almopt.state import LiabTarget

what, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 7
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
md = xm.default_mandate()


def med(f, n=reps):
    f()
    xs = []
    for _ in range(n):
        t = time.perf_counter(); out = f(); xs.append(time.perf_counter() - t)
    return stats(xs), out


if what == 'warm':
    prep = inst.prepare()
    ca = dc.evaluate_pool(prep, inst.path, 0, inst.edges)
    st = inst.state()
    out = []
    for label, scale_kr, scale_lad in (('kr x1.001', 1.001, 1.0), ('kr x1.01', 1.01, 1.0),
                                       ('kr x1.01, ladder x1.01', 1.01, 1.01),
                                       ('kr x1.05', 1.05, 1.0)):
        lt2 = LiabTarget(value_ccy=lt.value_ccy, kr=lt.kr * scale_kr, lad=lt.lad * scale_lad)
        D1 = xm.decision_data(md.params, st, ca, lt, mk)
        m1, _ = md.build(D1)
        lp1 = m1.compile()
        r1 = highs_run(lp1.cost + lp1.tb, lp1.col_lb, lp1.col_ub, lp1.row_lo, lp1.row_hi, lp1.A,
                       keep=True)
        D2 = xm.decision_data(md.params, st, ca, lt2, mk)
        m2, _ = md.build(D2)
        lp2 = m2.compile()
        same_shape = lp1.A.shape == lp2.A.shape
        cold, rc = med(lambda: highs_run(lp2.cost + lp2.tb, lp2.col_lb, lp2.col_ub, lp2.row_lo,
                                         lp2.row_hi, lp2.A))
        warm, rw = med(lambda: highs_run(lp2.cost + lp2.tb, lp2.col_lb, lp2.col_ub, lp2.row_lo,
                                         lp2.row_hi, lp2.A, basis=r1.basis))
        price, pc = med(lambda: xm.decide(md, st, ca, lt2, mk, pricing=300))
        p1 = xm.decide(md, st, ca, lt, mk, pricing=300)
        w = p1.diagnostics['pricing']['warm']
        pwarm, pw = med(lambda: xm.decide(md, st, ca, lt2, mk, pricing=300, warm=w))
        out.append(dict(change=label, same_shape=same_shape, cold_highs=stats([rc.time]),
                        cold=cold, warm=warm, warm_iters=rw.iters['simplex'],
                        cold_iters=rc.iters['simplex'], same_x=bool(np.allclose(rc.x, rw.x, atol=1e-7)),
                        decision_with_pricing=price, decision_pricing_warm=pwarm,
                        pricing_warm_same_buys=bool(np.array_equal(pc.buy_rows, pw.buy_rows)),
                        pricing_warm_max_diff=float(max(np.abs(pc.buy_units - pw.buy_units).max(initial=0),
                                                        np.abs(pc.cash_delta - pw.cash_delta).max()))
                        if len(pc.buy_rows) == len(pw.buy_rows) else None,
                        pricing_warm_obj_diff=abs(pc.objective - pw.objective),
                        pricing_warm_solve=pw.diagnostics['timings']['solve'],
                        pricing_cold_solve=pc.diagnostics['timings']['solve'],
                        pricing_warm_rounds=pw.diagnostics['pricing']['rounds']))
    emit('extra.jsonl', dict(what='warm', N=N, M=M, results=out))

elif what == 'parallel':
    P = int(os.environ.get('XOPT2_P', 8))
    seeds = list(range(P))

    def job(seed):
        prep = inst.prepare(seed=seed)
        ca = dc.evaluate_pool(prep, inst.path, 0, inst.edges)
        st = inst.state()
        p = xm.decide(md, st, ca, lt, mk, pricing=300)
        return xm.plan_digest(p)

    ser, d0 = med(lambda: [job(s) for s in seeds], n=3)
    res = dict(what='parallel', N=N, M=M, decisions=P, serial=ser)
    for w in (2, 4):
        with ThreadPoolExecutor(w) as ex:
            th, d1 = med(lambda: list(ex.map(job, seeds)), n=3)
        with ProcessPoolExecutor(w) as ex:
            list(ex.map(job, seeds))                    # workers warm (fork, imports)
            pr, d2 = med(lambda: list(ex.map(job, seeds)), n=3)
        res[f'threads{w}'] = th
        res[f'processes{w}'] = pr
        res[f'same_plans{w}'] = (d0 == d1 == d2)
    res['cores'] = os.cpu_count()
    res['blas_threads'] = os.environ.get('OPENBLAS_NUM_THREADS', 'default')
    emit('extra.jsonl', res)

elif what == 'prescreen':
    prep = inst.prepare()
    st = inst.state()
    ca = dc.evaluate_pool(prep, inst.path, 0, inst.edges)
    exact = xm.decide(md, st, ca, lt, mk, pricing=300)
    tb = prep.tb
    spread = tb.l_spread[tb.P.indices[tb.P.indptr[:-1]]]
    out = []
    for K in (5, 20, 100):
        def screen():
            # per (currency, tenor, rating, kind) keep the K best spreads; all derivatives
            key = ((tb.u_ccy * 100 + tb.u_tenor) * 10 + np.maximum(tb.u_rating, 0)) * 10 + tb.u_kind
            o = np.lexsort((prep.tiehash, -spread, key))
            ks = key[o]
            first = np.r_[0, np.nonzero(np.diff(ks))[0] + 1]
            rank = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)]))
            keep = np.sort(o[(rank < K) | tb.u_deriv[o]])
            return keep
        tk, keep = med(screen)
        rows = keep
        # evaluate and decide on the screened pool (rows map back to the full pool)
        from almopt.state import Candidates
        from almopt import fastev
        Ps = tb.P[rows]
        legs = np.unique(Ps.indices)
        remap = -np.ones(tb.nl, np.int64); remap[legs] = np.arange(len(legs))
        import scipy.sparse as sp
        P2 = sp.csr_matrix((Ps.data, remap[Ps.indices], Ps.indptr), shape=(len(rows), len(legs)))
        kw = {f: getattr(tb, f)[legs] for f in tb.__dataclass_fields__ if f.startswith('l_')}
        kw.update({f: getattr(tb, f)[rows] for f in tb.__dataclass_fields__ if f.startswith('u_')})
        sub = pool.TermBook(nl=len(legs), nu=len(rows), P=P2, **kw)
        prep2 = dc.Prepared(tb=sub, tiehash=prep.tiehash[rows], a=0)

        def run():
            c2 = dc.evaluate_pool(prep2, inst.path, 0, inst.edges)
            return xm.decide(md, st, c2, lt, mk, pricing=300)
        t2, p2 = med(run)
        out.append(dict(K=K, kept=int(len(rows)), screen=tk, decision=t2,
                        loss_bp=(p2.objective - exact.objective) / inst.liab.target(0, inst.edges).value_ccy.sum() * 1e4,
                        objective=p2.objective, exact=exact.objective))
    full, _ = med(lambda: xm.decide(md, st, dc.evaluate_pool(prep, inst.path, 0, inst.edges), lt, mk,
                                    pricing=300))
    emit('extra.jsonl', dict(what='prescreen', N=N, M=M, full=full, results=out))
