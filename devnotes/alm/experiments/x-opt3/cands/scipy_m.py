"""No layer: hand-built sparse matrices (``matrices.lp_arrays``) through
``scipy.optimize.linprog(method='highs-ds')`` (HiGHS dual simplex, bundled in SciPy).
Ranged rows are split into <= rows (linprog has no ranged rows); duals are the marginals."""
import time

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog

from cands.matrices import lp_arrays


class M:
    pass


def build(R):
    m = M()
    lp = m.lp = lp_arrays(R)
    eq = lp.lo == lp.hi
    up = ~eq & np.isfinite(lp.hi)
    dn = ~eq & np.isfinite(lp.lo)
    m.ieq, m.iup, m.idn = [np.nonzero(z)[0] for z in (eq, up, dn)]
    A = lp.A.tocsr()
    m.A_eq, m.b_eq = A[m.ieq], lp.lo[m.ieq]
    m.A_ub = sp.vstack([A[m.iup], -A[m.idn]], format='csr')
    m.b_ub = np.concatenate([lp.hi[m.iup], -lp.lo[m.idn]])
    m.bounds = np.column_stack([lp.lb, np.where(np.isinf(lp.ub), None, lp.ub)])
    return m


def solve(m):
    lp = m.lp
    m.res = linprog(lp.cost, A_ub=m.A_ub, b_ub=m.b_ub, A_eq=m.A_eq, b_eq=m.b_eq,
                    bounds=m.bounds, method='highs-ds',
                    options=dict(presolve=False, disp=False))
    m.t_solver = None
    return m.res.message if m.res.status else 'Optimal'


def extract(m):
    r, lp = m.res, m.lp
    duals = {}
    for i, d in zip(m.ieq, r.eqlin.marginals):
        if d:
            duals[lp.names[i]] = float(d)
    nu = len(m.iup)
    mu = r.ineqlin.marginals
    for i, d in zip(m.iup, mu[:nu]):
        if d:
            duals[lp.names[i]] = duals.get(lp.names[i], 0.0) + float(d)
    for i, d in zip(m.idn, mu[nu:]):
        if d:
            duals[lp.names[i]] = duals.get(lp.names[i], 0.0) - float(d)
    a, b = lp.cols['buy']
    return r.fun + lp.const, r.x[a:b], duals


def update(m, R):
    return build(R)
