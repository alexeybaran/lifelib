"""The X-OPT mandate (grouped sells) in OR-tools ``model_builder`` (C++ model, Python
expressions; solvers HiGHS, GLOP, PDLP, SCIP bundled in the ortools wheel).  The user code is
the row-wise coefficient generator (``rowwise.rows``); rows are added with
``LinearExpr.weighted_sum`` (vectorised in C++).  Variant = solver name (default highs)."""
import time

import numpy as np
from ortools.linear_solver.python import model_builder as mb

from cands.rowwise import rows

SOLVER = 'highs'


def variant(v):
    global SOLVER
    SOLVER = v


class M:
    pass


def build(R):
    m = mb.Model()
    inf = np.inf
    V = dict(buy=[m.new_num_var(0.0, inf, f'buy[{i}]') for i in range(R.nc)],
             sell=[m.new_num_var(0.0, 1.0, f'sell[{g}]') for g in range(R.ng)],
             cash=[m.new_num_var(0.0, inf, f'cash[{k}]') for k in range(R.C)],
             fx=[m.new_num_var(0.0, inf, f'fx[{k}]') for k in range(len(R.pf))],
             buf=[m.new_num_var(0.0, inf, 'buf')],
             under=[m.new_num_var(0.0, float(b), f'kr_under[{j}]') for j, b in enumerate(R.band)],
             over=[m.new_num_var(0.0, float(b), f'kr_over[{j}]') for j, b in enumerate(R.band)])
    out, obj, const = rows(R)
    cons = {}
    for name, sense, terms, rhs in out:
        xs, cs = [], []
        for k, cf in terms.items():
            nz = np.nonzero(cf)[0]
            xs.extend(V[k][i] for i in nz)
            cs.extend(cf[nz].tolist())
        e = mb.LinearExpr.weighted_sum(xs, cs)
        lo, hi = dict(eq=(rhs, rhs), le=(-inf, rhs), ge=(rhs, inf))[sense]
        cons[name] = m.add_linear_constraint(e, float(lo), float(hi), name=name)
    xs, cs = [], []
    for k, cf in obj.items():
        nz = np.nonzero(cf)[0]
        xs.extend(V[k][i] for i in nz)
        cs.extend(cf[nz].tolist())
    m.minimize(mb.LinearExpr.weighted_sum(xs, cs, constant=const))
    o = M()
    o.m, o.V, o.cons = m, V, cons
    return o


def solve(M_):
    s = mb.Solver(SOLVER)
    if SOLVER == 'highs':
        s.set_solver_specific_parameters('solver=simplex\npresolve=off\nthreads=1\nrandom_seed=0')
    elif SOLVER == 'glop':
        s.set_solver_specific_parameters('use_preprocessing: false')
    st = s.solve(M_.m)
    M_.s = s
    M_.t_solver = s.wall_time
    return str(st)


def extract(M_):
    s = M_.s
    xb = s.values(M_.V['buy']).to_numpy() if hasattr(s.values(M_.V['buy']), 'to_numpy') else np.array(s.values(M_.V['buy']))
    duals = {}
    for name, con in M_.cons.items():
        d = s.dual_value(con)
        if d:
            duals[name] = d
    return s.objective_value, xb, duals
