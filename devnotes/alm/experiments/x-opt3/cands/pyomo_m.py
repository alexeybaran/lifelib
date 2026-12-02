"""The X-OPT mandate (grouped sells) in Pyomo.  Variants:
default = ``ConcreteModel``, indexed Vars, one named Constraint per row with ``quicksum``
over the row-wise coefficients (``rowwise.rows``), solved by Pyomo's persistent HiGHS
interface (``pyomo.contrib.solver``; the model is walked and passed to highspy each solve);
``kernel`` = ``pyomo.kernel`` with one sparse ``matrix_constraint`` (the HiGHS interfaces
refuse kernel variables, so the hand-off is an MPS file read by highspy)."""
import os
import tempfile
import time

import numpy as np
import pyomo.environ as pyo

from cands.rowwise import rows
from harness.common import HIGHS_OPTS

KERNEL = False


def variant(v):
    global KERNEL
    KERNEL = v == 'kernel'


class M:
    pass


def build(R):
    if KERNEL:
        return build_kernel(R)
    m = pyo.ConcreteModel()
    m.buy = pyo.Var(range(R.nc), bounds=(0, None))
    m.sell = pyo.Var(range(R.ng), bounds=(0, 1))
    m.cash = pyo.Var(range(R.C), bounds=(0, None))
    m.fx = pyo.Var(range(len(R.pf)), bounds=(0, None))
    m.buf = pyo.Var(range(1), bounds=(0, None))
    m.under = pyo.Var(range(R.C * R.J), bounds=lambda m, j: (0, float(R.band[j])))
    m.over = pyo.Var(range(R.C * R.J), bounds=lambda m, j: (0, float(R.band[j])))
    out, obj, const = rows(R)
    m.rows = pyo.ConstraintList()          # positional; names kept alongside
    names = []

    def lin(terms):
        return pyo.quicksum((float(cf[i]) * getattr(m, k)[i] for k, cf in terms.items()
                             for i in np.nonzero(cf)[0]))
    for name, sense, terms, rhs in out:
        e = lin(terms)
        m.rows.add({'eq': e == float(rhs), 'le': e <= float(rhs), 'ge': e >= float(rhs)}[sense])
        names.append(name)
    m.obj = pyo.Objective(expr=lin(obj) + const, sense=pyo.minimize)
    o = M()
    o.m, o.names = m, names
    return o


def solve(M_):
    if KERNEL:
        return solve_kernel(M_)
    from pyomo.contrib.solver.solvers.highs import Highs
    opt = Highs()
    t0 = time.perf_counter()
    M_.res = opt.solve(M_.m, solver_options={k: v for k, v in HIGHS_OPTS.items()
                                             if k != 'output_flag'})
    M_.opt = opt
    h = opt._solver_model
    M_.t_solver = h.getRunTime()
    return str(M_.res.termination_condition)


def extract(M_):
    if KERNEL:
        return extract_kernel(M_)
    m = M_.m
    xb = np.array([m.buy[i].value for i in range(len(m.buy))])
    du = M_.res.solution_loader.get_duals()
    duals = {}
    for i, name in enumerate(M_.names):
        d = du[m.rows[i + 1]]
        if d:
            duals[name] = d
    return pyo.value(m.obj), xb, duals


# ------------------------------------------------------------------ pyomo.kernel

def build_kernel(R):
    import pyomo.kernel as pmo
    from pyomo.core.kernel.matrix_constraint import matrix_constraint
    from cands.matrices import lp_arrays
    lp = lp_arrays(R)                                   # the same matrices as the no-layer code
    b = pmo.block()
    b.x = pmo.variable_list(pmo.variable(lb=float(l), ub=None if np.isinf(u) else float(u))
                            for l, u in zip(lp.lb, lp.ub))
    b.c = matrix_constraint(lp.A.tocsr(), lb=np.where(np.isinf(lp.lo), -np.inf, lp.lo),
                            ub=np.where(np.isinf(lp.hi), np.inf, lp.hi), x=list(b.x))
    b.o = pmo.objective(pmo.expression(sum(float(c) * x for c, x in zip(lp.cost, b.x) if c)
                                       + lp.const))
    o = M()
    o.b, o.lp = b, lp
    return o


def solve_kernel(M_):
    import highspy
    d = tempfile.mkdtemp()
    fn = os.path.join(d, 'm.mps')
    M_.b.write(fn, format='mps', symbolic_solver_labels=True)
    h = highspy.Highs()
    for k, v in HIGHS_OPTS.items():
        h.setOptionValue(k, v)
    h.readModel(fn)
    t0 = time.perf_counter()
    h.run()
    M_.t_solver = time.perf_counter() - t0
    M_.h = h
    os.remove(fn)
    os.rmdir(d)
    return h.modelStatusToString(h.getModelStatus())


def extract_kernel(M_):
    """Rows come back split (r_l_c(i)_, r_u_c(i)_, c_e_c(i)_ ...) and columns may be
    reordered: map both by Pyomo's symbolic labels."""
    import re
    h, lp = M_.h, M_.lp
    L = h.getLp()
    sol = h.getSolution()
    xv = dict(zip(L.col_names_, sol.col_value))
    x = np.array([xv.get(f'x({j})', 0.0) for j in range(lp.n)])
    y = np.zeros(len(lp.names))
    for nm, d in zip(L.row_names_, sol.row_dual):
        mt = re.match(r'.*c\((\d+)\)_$', nm)
        if mt:
            y[int(mt.group(1))] += d
    duals = {lp.names[i]: float(y[i]) for i in np.nonzero(y)[0]}
    a, b = lp.cols['buy']
    return h.getInfo().objective_function_value, x[a:b], duals
