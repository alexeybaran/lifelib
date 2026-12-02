"""Solvers on the same LP (the hand-built arrays, written once to MPS): HiGHS (dual simplex
default, with presolve, primal simplex, IPM + crossover, PDLP), GLOP and PDLP (OR-tools),
Clp (python-mip / cbcbox), SoPlex inside SCIP (pyscipopt).  Then the integer step: lots,
minimum tickets and at most K new names as a MIP (HiGHS, SCIP, CBC; time limit) against
round-and-repair around the LP (the minimal layer).  Solve time only (model already loaded).
Usage: solvers.py N M [reps] [K] [time_limit]  -> results/raw/solvers.jsonl"""
import os
import sys
import tempfile
import time

import numpy as np

from common import instance, emit, stats

N, M = int(sys.argv[1]), int(sys.argv[2])
reps = int(sys.argv[3]) if len(sys.argv) > 3 else 5
K = int(sys.argv[4]) if len(sys.argv) > 4 else 15
TL = float(sys.argv[5]) if len(sys.argv) > 5 else 60.0
PARTS = os.environ.get('PARTS', 'lp,highs-mip,scip-mip,cbc-mip,repair').split(',')
D, p, R, md = instance(N, M)
from cands.matrices import lp_arrays           # noqa: E402
import highspy                                  # noqa: E402

lp = lp_arrays(R)
INF = highspy.kHighsInf
cl = lambda a: np.clip(a, -INF, INF)
tmp = tempfile.mkdtemp()


def highs_model(A, cost, lb, ub, lo, hi, integ=None, opts=None):
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    for k, v in (opts or {}).items():
        h.setOptionValue(k, v)
    h.passModel(A.shape[1], A.shape[0], A.nnz, 1, 1, 0.0, cl(cost), cl(lb), cl(ub), cl(lo),
                cl(hi), A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32), A.data,
                np.zeros(A.shape[1], np.int32) if integ is None else integ.astype(np.int32))
    return h


h0 = highs_model(lp.A, lp.cost, lp.lb, lp.ub, lp.lo, lp.hi,
                 opts=dict(solver='simplex', presolve='off', threads=1))
h0.run()
ref = h0.getInfo().objective_function_value
xref = np.array(h0.getSolution().col_value)[:R.nc]
mps = os.path.join(tmp, 'lp.mps')
h0.writeModel(mps)


def record(name, times, obj, xb, note=''):
    emit('solvers.jsonl', dict(solver=name, N=N, M=M, solve=stats(times), objective=obj,
                               obj_rel_diff=abs(obj - ref) / abs(ref),
                               same_buys='yes' if xb is not None and np.allclose(xb, xref, atol=1e-6)
                               else ('no' if xb is not None else '–'), note=note))


# ------------------------------------------------------------------ HiGHS variants
HV = {'HiGHS dual simplex, no presolve (default)': dict(solver='simplex', presolve='off'),
      'HiGHS dual simplex, presolve': dict(solver='simplex', presolve='on'),
      'HiGHS primal simplex': dict(solver='simplex', presolve='off', simplex_strategy=4),
      'HiGHS IPM + crossover': dict(solver='ipm', presolve='off'),
      'HiGHS PDLP': dict(solver='pdlp', presolve='off')}
for name, o in (HV.items() if 'lp' in PARTS else ()):
    ts = []
    for _ in range(reps):
        h = highs_model(lp.A, lp.cost, lp.lb, lp.ub, lp.lo, lp.hi, opts=dict(o, threads=1,
                                                                             random_seed=0))
        t0 = time.perf_counter()
        h.run()
        ts.append(time.perf_counter() - t0)
    st = h.modelStatusToString(h.getModelStatus())
    record(name, ts, h.getInfo().objective_function_value,
           np.array(h.getSolution().col_value)[:R.nc], st)

# ------------------------------------------------------------------ OR-tools (GLOP, PDLP)
try:
    assert 'lp' in PARTS
    from ortools.linear_solver.python import model_builder as mb
    for sname, params in (('glop', 'use_preprocessing: false'), ('glop', ''), ('pdlp', '')):
        ts = []
        for _ in range(reps):
            m = mb.Model()
            m.import_from_mps_file(mps)
            s = mb.Solver(sname)
            if params:
                s.set_solver_specific_parameters(params)
            t0 = time.perf_counter()
            s.solve(m)
            ts.append(time.perf_counter() - t0)
        x = s.values(m.get_variables()).to_numpy()[:R.nc]
        record(f'OR-tools {sname.upper()}' + (' (no preprocessing)' if params else ''), ts,
               s.objective_value, x)
except Exception as e:
    print('ortools', e)

# ------------------------------------------------------------------ Clp (python-mip)
import mip
try:
    assert 'lp' in PARTS
    ts = []
    for _ in range(reps):
        m = mip.Model(solver_name=mip.CBC)
        m.verbose = 0
        m.read(mps)
        t0 = time.perf_counter()
        m.optimize(relax=True)
        ts.append(time.perf_counter() - t0)
    x = np.array([v.x for v in m.vars])[:R.nc]
    record('Clp (python-mip, CBC relax)', ts, m.objective_value + 0.0, x)
except Exception as e:
    print('mip', e)

# ------------------------------------------------------------------ SoPlex in SCIP
import pyscipopt
try:
    assert 'lp' in PARTS
    ts = []
    for _ in range(reps):
        s = pyscipopt.Model()
        s.hideOutput()
        s.readProblem(mps)
        s.setParam('lp/threads', 1)
        t0 = time.perf_counter()
        s.optimize()
        ts.append(time.perf_counter() - t0)
    v = {x.name: s.getVal(x) for x in s.getVars()}
    record('SCIP (SoPlex) as LP', ts, s.getObjVal(), None, s.getStatus())
except Exception as e:
    print('scip', e)

# ------------------------------------------------------------------ integer step
c = R.c
lot = np.maximum(np.asarray(c.lot, float), 1.0)
mn = np.asarray(c.min, float)
nc, n = R.nc, lp.n
U = p.turnover_max * R.base / np.maximum(c.absinv + c.notional, 1e-9)      # big-M per candidate
U = np.minimum(U, 1e7)
import scipy.sparse as sp                                                   # noqa: E402
I = sp.identity(nc, format='csc')
Zc = sp.csc_matrix((nc, n - nc))
# columns: [lp columns | n_i (lots, integer) | z_i (binary)]
A2 = sp.vstack([sp.hstack([lp.A, sp.csc_matrix((lp.A.shape[0], 2 * nc))]),
                sp.hstack([I, Zc, -sp.diags(lot), sp.csc_matrix((nc, nc))]),      # buy = lot n
                sp.hstack([I, Zc, sp.csc_matrix((nc, nc)), -sp.diags(mn)]),       # buy >= min z
                sp.hstack([I, Zc, sp.csc_matrix((nc, nc)), -sp.diags(U)]),        # buy <= U z
                sp.hstack([sp.csc_matrix((1, n + nc)), sp.csc_matrix(np.ones((1, nc)))])],
               format='csc')
lo2 = np.concatenate([lp.lo, np.zeros(nc), np.zeros(nc), np.full(nc, -np.inf), [-np.inf]])
hi2 = np.concatenate([lp.hi, np.zeros(nc), np.full(nc, np.inf), np.zeros(nc), [K]])
cost2 = np.concatenate([lp.cost, np.zeros(2 * nc)])
lb2 = np.concatenate([lp.lb, np.zeros(2 * nc)])
ub2 = np.concatenate([lp.ub, np.full(nc, np.inf), np.ones(nc)])
integ = np.concatenate([np.zeros(n), np.ones(2 * nc)])
hm = highs_model(A2, cost2, lb2, ub2, lo2, hi2, integ,
                 opts=dict(threads=1, random_seed=0, time_limit=TL, mip_rel_gap=1e-4))
mipf = os.path.join(tmp, 'mip.mps')
hm.writeModel(mipf)
if 'highs-mip' in PARTS:
    t0 = time.perf_counter()
    hm.run()
    info = hm.getInfo()
    emit('solvers.jsonl', dict(solver=f'MIP HiGHS (K={K}, lots, min tickets)', N=N, M=M,
                               solve=stats([time.perf_counter() - t0]),
                               objective=info.objective_function_value, obj_rel_diff=abs(
                                   info.objective_function_value - ref) / abs(ref),
                               note=f"{hm.modelStatusToString(hm.getModelStatus())}, gap "
                                    f"{info.mip_gap:.1e}, nodes {info.mip_node_count}"))
if 'scip-mip' in PARTS:
    s = pyscipopt.Model()
    s.hideOutput()
    s.readProblem(mipf)
    s.setParam('limits/time', TL)
    s.setParam('limits/gap', 1e-4)
    s.setParam('lp/threads', 1)
    t0 = time.perf_counter()
    s.optimize()
    ok = s.getNSols() > 0
    o = s.getObjVal() if ok else float('nan')
    emit('solvers.jsonl', dict(solver=f'MIP SCIP (K={K})', N=N, M=M,
                               solve=stats([time.perf_counter() - t0]), objective=o,
                               obj_rel_diff=abs(o - ref) / abs(ref) if ok else float('nan'),
                               note=f'{s.getStatus()}, gap {s.getGap():.1e}'))
if 'cbc-mip' in PARTS:
    m = mip.Model(solver_name=mip.CBC)
    m.verbose = 0
    m.threads = 1
    m.read(mipf)
    m.max_mip_gap = 1e-4
    t0 = time.perf_counter()
    st = m.optimize(max_seconds=TL)
    o = m.objective_value if m.num_solutions else float('nan')
    emit('solvers.jsonl', dict(solver=f'MIP CBC (K={K})', N=N, M=M,
                               solve=stats([time.perf_counter() - t0]), objective=o,
                               obj_rel_diff=abs(o - ref) / abs(ref) if m.num_solutions else float('nan'),
                               note=f'{st}, bound {m.objective_bound:.6g}'))
# round-and-repair around the LP (the minimal layer's declare + method='round')
from cands import mini_m                       # noqa: E402
ts = []
for _ in range(reps if 'repair' in PARTS else 0):
    mm = mini_m.build(R)
    mm.m.declare(mm.buy, lot=lot, min_ticket=mn, max_names=K, weight=c.absinv + c.notional)
    t0 = time.perf_counter()
    s = mm.m.solve(method='round')
    ts.append(time.perf_counter() - t0)
if 'repair' in PARTS:
    o = s.objective + float(s[mm.buy] @ R.tb) - lp.const       # as the LP/MIP above: no constant
    xb = s[mm.buy]
    emit('solvers.jsonl', dict(solver=f'round-and-repair around the LP (K={K})', N=N, M=M,
                               solve=stats(ts), objective=o, obj_rel_diff=abs(o - ref) / abs(ref),
                               note=f"{s.status}; {int(np.sum(xb > 1e-9))} names, lots "
                                    f"{bool(np.allclose(xb / lot, np.round(xb / lot)))}"))
