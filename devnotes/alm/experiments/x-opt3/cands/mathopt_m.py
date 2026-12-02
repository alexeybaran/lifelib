"""The X-OPT mandate (grouped sells) in OR-tools MathOpt (Python model objects; solvers GLOP,
HiGHS, PDLP, GSCIP bundled).  The user code is the row-wise coefficient generator
(``rowwise.rows``); rows are added with ``mathopt.fast_sum`` over coefficient x variable.
Variant = solver: ``glop`` (default), ``highs``, ``pdlp``; ``glop-update`` keeps an
IncrementalSolver and changes coefficients in place between decisions."""
import time

import numpy as np
from ortools.math_opt.python import mathopt

from cands.rowwise import rows

SOLVER = 'glop'
UPDATE = False


def variant(v):
    global SOLVER, UPDATE
    UPDATE = v.endswith('-update')
    SOLVER = v.replace('-update', '')


ST = dict(glop=mathopt.SolverType.GLOP, highs=mathopt.SolverType.HIGHS,
          pdlp=mathopt.SolverType.PDLP)


class M:
    pass


def build(R):
    m = mathopt.Model(name='xopt')
    V = dict(buy=[m.add_variable(lb=0.0, name=f'buy[{i}]') for i in range(R.nc)],
             sell=[m.add_variable(lb=0.0, ub=1.0, name=f'sell[{g}]') for g in range(R.ng)],
             cash=[m.add_variable(lb=0.0, name=f'cash[{k}]') for k in range(R.C)],
             fx=[m.add_variable(lb=0.0, name=f'fx[{k}]') for k in range(len(R.pf))],
             buf=[m.add_variable(lb=0.0, name='buf')],
             under=[m.add_variable(lb=0.0, ub=float(b)) for b in R.band],
             over=[m.add_variable(lb=0.0, ub=float(b)) for b in R.band])
    out, obj, const = rows(R)
    cons = {}
    inf = np.inf
    for name, sense, terms, rhs in out:
        e = mathopt.fast_sum(float(a) * V[k][i] for k, cf in terms.items()
                             for i, a in zip(np.nonzero(cf)[0], cf[np.nonzero(cf)[0]]))
        lo, hi = dict(eq=(rhs, rhs), le=(-inf, rhs), ge=(rhs, inf))[sense]
        cons[name] = m.add_linear_constraint(lb=float(lo), ub=float(hi), expr=e, name=name)
    m.minimize(mathopt.fast_sum(float(a) * V[k][i] for k, cf in obj.items()
                                for i, a in zip(np.nonzero(cf)[0], cf[np.nonzero(cf)[0]])) + const)
    o = M()
    o.m, o.V, o.cons = m, V, cons
    return o


def _params():
    if SOLVER == 'highs':
        # threads=1 is refused by the HiGHS interface (and its error path then raises
        # AttributeError: 'StatusNotOk' object has no attribute 'canonical_code')
        return mathopt.SolveParameters(random_seed=0, presolve=mathopt.Emphasis.OFF,
                                       lp_algorithm=mathopt.LPAlgorithm.DUAL_SIMPLEX)
    if SOLVER == 'glop':
        return mathopt.SolveParameters(threads=1, random_seed=0, presolve=mathopt.Emphasis.OFF,
                                       lp_algorithm=mathopt.LPAlgorithm.DUAL_SIMPLEX)
    return mathopt.SolveParameters(threads=1)


def solve(M_):
    if UPDATE:
        if getattr(M_, 'inc', None) is None:
            M_.inc = mathopt.IncrementalSolver(M_.m, ST[SOLVER])
        r = M_.inc.solve(params=_params())
    else:
        r = mathopt.solve(M_.m, ST[SOLVER], params=_params())
    M_.r = r
    M_.t_solver = r.solve_stats.solve_time.total_seconds()
    return str(r.termination.reason)


def extract(M_):
    r = M_.r
    vals = r.variable_values(M_.V['buy'])
    xb = np.array(vals)
    duals = {}
    dv = r.dual_values(list(M_.cons.values()))
    for name, d in zip(M_.cons, dv):
        if d:
            duals[name] = d
    return r.objective_value(), xb, duals


def update(M_, R):
    if not UPDATE:
        return build(R)
    m, V = M_.m, M_.V
    out, obj, const = rows(R)
    inf = np.inf
    for name, sense, terms, rhs in out:
        con = M_.cons[name]
        for k, cf in terms.items():
            for i in np.nonzero(cf)[0]:
                con.set_coefficient(V[k][i], float(cf[i]))
        lo, hi = dict(eq=(rhs, rhs), le=(-inf, rhs), ge=(rhs, inf))[sense]
        con.lower_bound, con.upper_bound = float(lo), float(hi)
    for k, cf in obj.items():
        for i in np.nonzero(cf)[0]:
            m.objective.set_linear_coefficient(V[k][i], float(cf[i]))
    m.objective.offset = const
    for b, x, y in zip(R.band, V['under'], V['over']):
        x.upper_bound = float(b); y.upper_bound = float(b)
    return M_
