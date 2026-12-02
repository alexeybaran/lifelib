"""Method comparisons on one decision.  Usage: bench_compare.py SECTION N M
SECTION: solvers | decompose | warm | select | rules | qp"""
import sys
import time
from dataclasses import replace

from common import emit, stats
import numpy as np
import scipy.sparse as sp

import optlib
from optlib import rules, select
from optlib.qp import solve_qp
from optlib.rules import plan_to_x
from optlib.solve import check, highs_solve, solve_components, components, binding
from optlib.problem import build
from xo import gen

SEC, N, M = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
REPS = 5
inst = gen.Instance(N=N, M=M, ncur=2, B=12)
st, ca, lt, mk = inst.state(), inst.cands(), inst.target(), inst.mkt()
MD = optlib.default_mandate(carry_weight=0.2)


def timed(fn, reps=REPS):
    out = None
    ts = []
    for _ in range(reps):
        t = time.perf_counter()
        out = fn()
        ts.append(time.perf_counter() - t)
    return out, stats(ts)


def viol_groups(p, md=MD):
    lp, arr, A, lay = p.diagnostics['_lp']
    v = check(lp, arr, A, plan_to_x(p, lp, lay, st), tol=1e-6)
    groups = {}
    for name, act, lo, hi, amt in v:
        gname = name.split('[')[0]
        groups[gname] = groups.get(gname, 0) + 1
    return groups, v


def kr_gap(p):
    """Post-trade |assets - liabilities| key-rate gap, sum over currencies x keys (1e4 x per bp)."""
    post = st.q @ st.ev.kr
    for r, u in zip(p.buy_rows, p.buy_units):
        post = post + u * ca.ev.kr[r]
    for row, dq in zip(p.sell_row, p.sell_dq):
        post = post + dq * st.ev.kr[row]
    return float(np.abs(post - lt.kr).sum() * 1e4)


base = float(st.q @ (st.ev.vcash * mk.fx[st.attrs['ccy']]) + st.cash @ mk.fx)
common = dict(N=N, M=M, base=base)

if SEC == 'solvers':
    for name, kw in [('simplex', dict()), ('simplex+presolve', dict(presolve='on')),
                     ('ipm', dict(solver='ipm')), ('ipm-nocross', dict(solver='ipm', crossover=False)),
                     ('simplex+pricing300', dict(pricing=300)),
                     ('bucket+pricing300', dict(pricing=300, md=replace(MD, sell_granularity='bucket')))]:
        md = kw.pop('md', MD)
        T = {}
        p, s_ = timed(lambda: optlib.solve(md, st, ca, lt, mk, timings=T, **kw))
        lp, arr, A, lay = p.diagnostics['_lp']
        gb = lay['groups']['buy']
        emit('compare.jsonl', dict(common, section=SEC, variant=name, wall=s_, solve=T['solve'],
                                   iters=p.diagnostics['iters'], objective=p.objective,
                                   n_buy=len(p.buy_rows), n_buy_1e6=int(np.sum(p.buy_units > 1e-6)),
                                   n_sell=len(p.sell_row), rows=lp.nrow, cols=lp.ncol,
                                   n_binding=p.diagnostics.get('n_binding'),
                                   buy_rows=p.buy_rows[:40].tolist()))

elif SEC == 'decompose':
    # (a) the default mandate: how many components does one decision have?
    lp, lay = build(MD, st, ca, lt, mk)
    A = lp.matrix(); arr = lp.arrays()
    k, rl, cl = components(A)
    sizes = np.bincount(cl)
    emit('compare.jsonl', dict(common, section=SEC, variant='single-fund', components=int(k),
                               largest_cols=int(sizes.max()), rows=lp.nrow, cols=lp.ncol))
    # (b) the same mandate with FX conversion off and the ccy limit / reporting floor dropped
    md2 = replace(MD, fx_conversion=False, limits=tuple(l for l in MD.limits if l.name != 'ccy'))
    lp2, _ = build(md2, st, ca, lt, mk)
    k2, _, cl2 = components(lp2.matrix())
    emit('compare.jsonl', dict(common, section=SEC, variant='no-fx-conversion', components=int(k2),
                               largest_cols=int(np.bincount(cl2).max())))
    # (c) F segregated funds in one decision (block-diagonal): whole LP vs components
    for F in (2, 4, 8):
        insts = [gen.Instance(N=N // F, M=M, ncur=2, B=12, seed=f) for f in range(F)]
        blocks = []
        for it in insts:
            lpi, _ = build(MD, it.state(), it.cands(), it.target(), it.mkt())
            blocks.append((lpi.arrays(), lpi.matrix()))
        Aw = sp.block_diag([b[1] for b in blocks], format='csc')
        aw = {key: np.concatenate([b[0][key] for b in blocks]) for key in blocks[0][0]}
        rw, sw_ = timed(lambda: highs_solve(aw, Aw), reps=3)
        rc, sc_ = timed(lambda: solve_components(aw, Aw), reps=3)
        rs, ss_ = timed(lambda: [highs_solve(b[0], b[1]) for b in blocks], reps=3)
        emit('compare.jsonl', dict(common, section=SEC, variant=f'{F}-funds', cols=int(Aw.shape[1]),
                                   rows=int(Aw.shape[0]), whole=sw_, components=sc_,
                                   separate_sum=ss_, obj_whole=rw.obj, obj_comp=rc.obj,
                                   ncomp=len(solve_components.last_sizes)))

elif SEC == 'warm':
    lp, lay = build(MD, st, ca, lt, mk)
    A = lp.matrix(); arr = lp.arrays()
    r0 = highs_solve(arr, A, keep=True)
    h = r0.highs
    kr = lp.row_group['kr']
    rng = np.random.default_rng(5)
    warm, cold, its_w, its_c, same = [], [], [], [], 0
    for i in range(10):
        f = 1 + rng.normal(0, 0.002, kr.n)
        lo = arr['row_lo'].copy(); hi = arr['row_hi'].copy()
        lo[kr.start:kr.stop] *= f; hi[kr.start:kr.stop] *= f
        t = time.perf_counter()
        h.changeRowsBounds(kr.n, np.arange(kr.start, kr.stop, dtype=np.int32),
                           lo[kr.start:kr.stop], hi[kr.start:kr.stop])
        h.run()
        warm.append(time.perf_counter() - t)
        its_w.append(h.getInfo().simplex_iteration_count)
        xw = np.asarray(h.getSolution().col_value)
        a2 = dict(arr); a2['row_lo'] = lo; a2['row_hi'] = hi
        t = time.perf_counter()
        rc = highs_solve(a2, A)
        cold.append(time.perf_counter() - t)
        its_c.append(rc.iters['simplex'])
        same += int(np.allclose(xw, rc.x, atol=1e-7))
    emit('compare.jsonl', dict(common, section=SEC, variant='kr-rhs-0.2%', warm=stats(warm),
                               cold=stats(cold), iters_warm=its_w, iters_cold=its_c,
                               same_solution=same, cols=lp.ncol))

elif SEC == 'select':
    T = {}
    plp = optlib.solve(MD, st, ca, lt, mk, timings=T)
    emit('compare.jsonl', dict(common, section=SEC, variant='lp', K=0, objective=plp.objective,
                               n_buy=len(plp.buy_rows), min_units=float(plp.buy_units.min()),
                               n_binding=plp.diagnostics['n_binding'], rows=plp.diagnostics['rows'],
                               solve=T['solve']))
    import os
    for K in [int(k) for k in os.environ.get('XOPT_SELECT_K', '100 20 10 5').split()]:
        md = replace(MD, max_new_names=K, lots=True, min_ticket=True)
        for name, kw in [('round', dict(method='round')),
                         ('milp-prefilter300', dict(method='milp', prefilter=300, time_limit=30)),
                         ('milp+incumbent', dict(method='milp', time_limit=30, milp_start=True)),
                         ('milp', dict(method='milp', time_limit=30))]:
            if name.startswith('milp') and M > 1000 and K < 20:
                continue                                # full MILP at 10k: see K=100 row
            T = {}
            t = time.perf_counter()
            p = optlib.solve(md, st, ca, lt, mk, timings=T, **kw)
            w = time.perf_counter() - t
            g, v = viol_groups(p)
            lots_ok = bool(np.all(np.abs(p.buy_units / ca.book.u_lot[p.buy_rows] -
                                         np.round(p.buy_units / ca.book.u_lot[p.buy_rows])) < 1e-6))
            emit('compare.jsonl', dict(common, section=SEC, variant=name, K=K, status=p.status,
                                       objective=p.objective,
                                       loss_bp=(p.objective - plp.objective) / base * 1e4,
                                       wall=w, n_buy=len(p.buy_rows),
                                       min_units=float(p.buy_units.min()) if len(p.buy_units) else 0,
                                       lots_ok=lots_ok, violations=g,
                                       mip_gap=p.diagnostics.get('mip_gap'),
                                       nodes=p.diagnostics.get('mip_nodes'),
                                       extra={k: p.diagnostics.get(k) for k in ('lp_support', 'repair_tries', 'prefilter', 'binaries', 'integers')}))

elif SEC == 'rules':
    T = {}
    plp, s1 = timed(lambda: optlib.solve(MD, st, ca, lt, mk, timings=T))
    prl, s2 = timed(lambda: rules.decide(MD, st, ca, lt, mk))
    lp, arr, A, lay = plp.diagnostics['_lp']
    xr = plan_to_x(prl, lp, lay, st)
    for name, p, x, s_ in (('lp', plp, plan_to_x(plp, lp, lay, st), s1), ('rule', prl, xr, s2)):
        v = check(lp, arr, A, x, tol=1e-6)
        g = {}
        for row in v:
            g[row[0].split('[')[0]] = g.get(row[0].split('[')[0], 0) + 1
        cost = float(p.cost @ mk.fx) + float((p.fx_amount * mk.fx[p.fx_from]).sum() * MD.fx_cost)
        tb = lay['tiebreak']
        emit('compare.jsonl', dict(common, section=SEC, variant=name, wall=s_,
                                   objective=float(arr['cost'] @ x - tb @ x[lay['groups']['buy'].start:lay['groups']['buy'].stop]),
                                   cost=cost, n_buy=len(p.buy_rows), n_sell=len(p.sell_row),
                                   kr_gap=kr_gap(p), violations=g,
                                   worst=[(r[0], r[4]) for r in sorted(v, key=lambda r: -r[4])[:5]]))

elif SEC == 'qp':
    T = {}
    plp = optlib.solve(MD, st, ca, lt, mk, timings=T)
    for w in (1e-4, 1e-3):
        T2 = {}
        t = time.perf_counter()
        pq = solve_qp(MD, st, ca, lt, mk, w=w, timings=T2)
        wall = time.perf_counter() - t
        g, v = viol_groups(pq)
        emit('compare.jsonl', dict(common, section=SEC, variant=f'osqp w={w}', wall=wall,
                                   status=pq.status, iters=pq.diagnostics['iters'],
                                   n_buy=len(pq.buy_rows), n_buy_1e3=int(np.sum(pq.buy_units > 1e-3)),
                                   n_sell=len(pq.sell_row), kr_gap=kr_gap(pq),
                                   kr_gap_lp=kr_gap(plp), objective_linear=pq.objective,
                                   objective_lp=plp.objective, violations=g,
                                   cost=float(pq.cost @ mk.fx), cost_lp=float(plp.cost @ mk.fx)))
