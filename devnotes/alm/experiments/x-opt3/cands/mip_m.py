"""The X-OPT mandate (grouped sells) in python-mip (CFFI to CBC/Clp bundled; HiGHS optional).
The user code is the row-wise coefficient generator (``rowwise.rows``); rows are added as
``LinExpr(variables, coeffs)``.  Variant = solver: ``cbc`` (Clp for an LP; default),
``highs``."""
import time

import numpy as np
import mip

from cands.rowwise import rows

SOLVER = 'cbc'


def variant(v):
    global SOLVER
    SOLVER = v


class M:
    pass


def build(R):
    m = mip.Model('xopt', sense=mip.MINIMIZE, solver_name=dict(cbc=mip.CBC, highs='HiGHS')[SOLVER])
    m.verbose = 0
    m.threads = 1
    inf = mip.INF
    V = dict(buy=[m.add_var(lb=0.0) for i in range(R.nc)],
             sell=[m.add_var(lb=0.0, ub=1.0) for g in range(R.ng)],
             cash=[m.add_var(lb=0.0) for k in range(R.C)],
             fx=[m.add_var(lb=0.0) for k in range(len(R.pf))],
             buf=[m.add_var(lb=0.0)],
             under=[m.add_var(lb=0.0, ub=float(b)) for b in R.band],
             over=[m.add_var(lb=0.0, ub=float(b)) for b in R.band])
    out, obj, const = rows(R)
    cons = {}
    for name, sense, terms, rhs in out:
        xs, cs = [], []
        for k, cf in terms.items():
            nz = np.nonzero(cf)[0]
            xs.extend(V[k][i] for i in nz)
            cs.extend(cf[nz].tolist())
        e = mip.LinExpr(variables=xs, coeffs=cs)
        c = {'eq': e == float(rhs), 'le': e <= float(rhs), 'ge': e >= float(rhs)}[sense]
        cons[name] = m.add_constr(c, name=name.replace('[', '(').replace(']', ')'))
    xs, cs = [], []
    for k, cf in obj.items():
        nz = np.nonzero(cf)[0]
        xs.extend(V[k][i] for i in nz)
        cs.extend(cf[nz].tolist())
    m.objective = mip.minimize(mip.LinExpr(variables=xs, coeffs=cs, const=const))
    o = M()
    o.m, o.V, o.cons = m, V, cons
    return o


def solve(M_):
    t0 = time.perf_counter()
    st = M_.m.optimize(relax=True)
    M_.t_solver = time.perf_counter() - t0
    return str(st)


def extract(M_):
    xb = np.array([v.x for v in M_.V['buy']])
    duals = {}
    for name, con in M_.cons.items():
        d = con.pi
        if d:
            duals[name] = d
    return M_.m.objective_value, xb, duals
