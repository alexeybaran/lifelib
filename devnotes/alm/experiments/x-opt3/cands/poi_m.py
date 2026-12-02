"""The X-OPT mandate (grouped sells) in PyOptInterface (C++ core, HiGHS loaded from the
``highsbox`` wheel).  The model lives in the solver from the first call (no hand-off).
Variants: default = fast idiom (``ScalarAffineFunction(coefficients, variable indices)``,
vectorised in C++); ``natural`` = operator idiom (``poi.quicksum(a * x for ...)``);
``update`` = keep the model between decisions and change the coefficients in place
(``set_normalized_coefficient``; HiGHS keeps its basis); right-hand sides are fixed columns
because ``set_normalized_rhs`` turns a one-sided row into an equality in 0.6.1 (REPORT)."""
import time

import numpy as np
import pyoptinterface as poi
from pyoptinterface import highs

from cands.rowwise import rows
from harness.common import HIGHS_OPTS

NATURAL = False
UPDATE = False


def variant(v):
    global NATURAL, UPDATE
    NATURAL = v == 'natural'
    UPDATE = v == 'update'


class M:
    pass


SENSE = dict(eq=poi.Eq, le=poi.Leq, ge=poi.Geq)


def build(R):
    m = highs.Model()
    m.set_model_attribute(poi.ModelAttribute.Silent, True)
    for k, v in HIGHS_OPTS.items():
        if k != 'output_flag':
            m.set_raw_parameter(k, v)
    V = dict(buy=m.add_m_variables(R.nc, lb=0.0), sell=m.add_m_variables(R.ng, lb=0.0, ub=1.0),
             cash=m.add_m_variables(R.C, lb=0.0), fx=m.add_m_variables(len(R.pf), lb=0.0),
             buf=m.add_m_variables(1, lb=0.0))
    V['under'] = np.array([m.add_variable(lb=0.0, ub=float(b)) for b in R.band])
    V['over'] = np.array([m.add_variable(lb=0.0, ub=float(b)) for b in R.band])
    V['sellh'] = V['sell'][R.h.grp[R.h.grp >= 0]]          # the group variable of each held unit
    I = {k: np.array([x.index for x in v]) for k, v in V.items()}
    out, obj, const = rows(R, per_held=NATURAL)
    cons, rhs_vars = {}, {}
    for name, sense, terms, rhs in out:
        if NATURAL:
            e = poi.quicksum(float(a) * x for k, cf in terms.items()
                             for a, x in zip(cf, V[k]) if a != 0)
        else:
            cf = np.concatenate(list(terms.values()))
            ix = np.concatenate([I[k] for k in terms])
            nz = cf != 0
            e = poi.ScalarAffineFunction(cf[nz].tolist(), ix[nz].tolist())
        if UPDATE:          # rhs as a fixed column: set_normalized_rhs turns one-sided rows
            r = m.add_variable(lb=float(rhs), ub=float(rhs))     # into equalities (0.6.1)
            e = poi.ScalarAffineFunction(cf[nz].tolist() + [-1.0], ix[nz].tolist() + [r.index])
            rhs_vars[name] = r
            rhs = 0.0
        cons[name] = m.add_linear_constraint(e, SENSE[sense], float(rhs), name=name)
    if NATURAL:
        e = poi.quicksum(float(a) * x for k, cf in obj.items() for a, x in zip(cf, V[k]) if a != 0)
        e += const
    else:
        cf = np.concatenate(list(obj.values()))
        ix = np.concatenate([I[k] for k in obj])
        nz = cf != 0
        e = poi.ScalarAffineFunction(cf[nz].tolist(), ix[nz].tolist(), const)
    m.set_objective(e, poi.ObjectiveSense.Minimize)
    out_ = M()
    out_.m, out_.V, out_.I, out_.cons = m, V, I, cons
    out_.sense = {o[0]: o[1] for o in out}
    out_.rhs_vars = rhs_vars
    out_.const0 = out_.const = const
    return out_


def solve(M_):
    t0 = time.perf_counter()
    M_.m.optimize()
    M_.t_solver = time.perf_counter() - t0
    return str(M_.m.get_model_attribute(poi.ModelAttribute.TerminationStatus))


def extract(M_):
    m = M_.m
    xb = np.array([m.get_value(x) for x in M_.V['buy']])
    duals = {}
    for name, con in M_.cons.items():
        d = m.get_constraint_attribute(con, poi.ConstraintAttribute.Dual)
        if d:
            duals[name] = d
    obj = m.get_model_attribute(poi.ModelAttribute.ObjectiveValue)
    return obj - M_.const0 + M_.const, xb, duals          # update changes the constant


def update(M_, R):
    """Change every coefficient, right-hand side and objective coefficient in place."""
    if not UPDATE:
        return build(R)
    m, V = M_.m, M_.V
    out, obj, const = rows(R)
    for name, sense, terms, rhs in out:
        con = M_.cons[name]
        for k, cf in terms.items():
            for a, x in zip(cf, V[k]):
                if a != 0:
                    m.set_normalized_coefficient(con, x, float(a))
        M_.m.set_variable_bounds(M_.rhs_vars[name], float(rhs), float(rhs))
    for k, cf in obj.items():
        for a, x in zip(cf, V[k]):
            m.set_objective_coefficient(x, float(a))
    for b, x, y in zip(R.band, V['under'], V['over']):
        m.set_variable_upper_bound(x, float(b)); m.set_variable_upper_bound(y, float(b))
    M_.const = const
    return M_
