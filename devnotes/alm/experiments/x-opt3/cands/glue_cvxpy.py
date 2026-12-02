"""Glue that brings CVXPY to R2 (infeasibility explained by named row), R4 (round-and-repair)
and R6 (check a given plan) -- on a model built by ``cvxpy_m.build``."""
import cvxpy as cp
import numpy as np

from harness.common import HIGHS_OPTS

OPTS = {k: v for k, v in HIGHS_OPTS.items() if k != 'output_flag'}


def _elastic(M_, extra=(), big=1e3):
    cons, slack = [], []
    for name, c in M_.cons.items():
        e = c.expr                                    # lhs - rhs (<= 0, or == 0)
        s = cp.Variable(e.shape, nonneg=True)
        if isinstance(c, cp.constraints.Equality):
            t = cp.Variable(e.shape, nonneg=True)
            cons.append(e == s - t)
            slack += [(name, 'lower', t), (name, 'upper', s)]
        else:
            cons.append(e <= s)
            slack.append((name, 'violation', s))
    pen = big * sum(cp.sum(s) for _, _, s in slack)
    p = cp.Problem(cp.Minimize(M_.prob.objective.args[0] + pen), cons + list(extra))
    p.solve(solver=cp.HIGHS, highs_options=OPTS)
    out = []
    for name, side, s in slack:
        v = np.atleast_1d(s.value)
        lab = M_.labels.get(name)
        for i in np.nonzero(v > 1e-9)[0]:
            out.append((f'{name}[{lab[i]}]' if lab is not None and len(v) > 1 else name, side, float(v[i])))
    return sorted(out, key=lambda t: -t[2])


def explain(M_, big=1e3):
    return _elastic(M_, (), big)


def check(M_, plan, big=1e3):
    V = {v.name(): v for v in M_.prob.variables()}
    return _elastic(M_, [V[k] == np.asarray(v, float) for k, v in plan.items()], big)


def round_and_repair(M_, lot, min_ticket, max_names, weight):
    M_.prob.solve(solver=cp.HIGHS, highs_options=OPTS)
    buy = M_.buy
    x = buy.value
    keep = np.nonzero((x > 1e-9) & (x >= min_ticket * (1 - 1e-12)))[0]
    keep = keep[np.argsort(-x[keep] * weight[keep], kind='stable')[:max_names]]
    on = np.zeros(len(x)); on[keep] = 1.0
    cons = M_.prob.constraints
    p = cp.Problem(M_.prob.objective, cons + [buy >= min_ticket * on,
                                              cp.multiply(1 - on, buy) == 0])
    p.solve(solver=cp.HIGHS, highs_options=OPTS)
    xr = np.floor(buy.value / lot * (1 + 1e-12)) * lot
    xr[xr < min_ticket] = 0.0
    p = cp.Problem(M_.prob.objective, cons + [buy == xr])
    p.solve(solver=cp.HIGHS, highs_options=OPTS)
    return p.status, xr
