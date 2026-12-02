"""Glue that brings PyOptInterface (HiGHS) to R2 (infeasibility explained by named row),
R4 (round-and-repair) and R6 (check a given plan) -- on a model built by ``poi_m.build``."""
import numpy as np
import pyoptinterface as poi


def explain(M_, big=1e3):
    """Elastic re-solve: a penalised slack on every named row; violated rows by name."""
    m, sl = M_.m, []
    for name, con in M_.cons.items():
        sides = dict(eq=(('lower', 1.0), ('upper', -1.0)), le=(('upper', -1.0),),
                     ge=(('lower', 1.0),))[M_.sense[name]]
        for side, a in sides:
            s = m.add_variable(lb=0.0)
            m.set_normalized_coefficient(con, s, a)
            m.set_objective_coefficient(s, big)
            sl.append((name, side, s))
    m.optimize()
    v = [(n, side, m.get_value(s)) for n, side, s in sl if m.get_value(s) > 1e-9]
    return sorted(v, key=lambda t: -t[2])


def check(M_, plan, big=1e3):
    """Fix the plan's blocks ({'buy': x, 'sell': s, 'fx': f}), complete the rest, explain."""
    for k, vals in plan.items():
        for x, v in zip(M_.V[k], vals):
            M_.m.set_variable_bounds(x, float(v), float(v))
    return explain(M_, big)


def round_and_repair(M_, lot, min_ticket, max_names, weight):
    """LP support -> minimum tickets and the K largest names -> re-solve -> round down to
    lots -> re-solve with purchases fixed (deterministic, stable sorts)."""
    m, xs = M_.m, M_.V['buy']
    m.optimize()
    x = np.array([m.get_value(v) for v in xs])
    keep = np.nonzero((x > 1e-9) & (x >= min_ticket * (1 - 1e-12)))[0]
    keep = keep[np.argsort(-x[keep] * weight[keep], kind='stable')[:max_names]]
    on = np.zeros(len(xs), bool)
    on[keep] = True
    for i, v in enumerate(xs):
        m.set_variable_bounds(v, float(min_ticket[i]) if on[i] else 0.0,
                              float('inf') if on[i] else 0.0)
    m.optimize()
    x = np.array([m.get_value(v) for v in xs])
    xr = np.floor(x / lot * (1 + 1e-12)) * lot
    xr[xr < min_ticket] = 0.0
    for v, a in zip(xs, xr):
        m.set_variable_bounds(v, float(a), float(a))
    m.optimize()
    return str(m.get_model_attribute(poi.ModelAttribute.TerminationStatus)), xr
