"""No layer: hand-built sparse matrices (``matrices.lp_arrays``) passed to HiGHS in one call
(``Highs.passModel``).  Duals by the row names built alongside.  ``update`` rebuilds the arrays
and keeps the previous optimal basis (warm start)."""
import time

import highspy
import numpy as np

from harness.common import HIGHS_OPTS
from cands.matrices import lp_arrays

WARM = False


def variant(v):
    global WARM
    WARM = (v == 'warm')


def _clip(a):
    a = np.array(a, float)
    a[a == np.inf] = highspy.kHighsInf
    a[a == -np.inf] = -highspy.kHighsInf
    return a


class M:
    pass


def build(R):
    m = M()
    m.lp = lp_arrays(R)
    m.basis = getattr(m, 'basis', None)
    return m


def solve(m):
    lp = m.lp
    t0 = time.perf_counter()
    h = highspy.Highs()
    for k, v in HIGHS_OPTS.items():
        h.setOptionValue(k, v)
    A = lp.A
    h.passModel(int(A.shape[1]), int(A.shape[0]), int(A.nnz), 1, 1, float(lp.const),
                _clip(lp.cost), _clip(lp.lb), _clip(lp.ub), _clip(lp.lo), _clip(lp.hi),
                A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32), A.data,
                np.zeros(A.shape[1], np.int32))
    if WARM and getattr(m, 'basis', None) is not None:
        h.setBasis(m.basis)
    t1 = time.perf_counter()
    h.run()
    m.t_solver = time.perf_counter() - t1
    m.h = h
    return h.modelStatusToString(h.getModelStatus())


def extract(m):
    h, lp = m.h, m.lp
    sol = h.getSolution()
    x = np.asarray(sol.col_value)
    y = np.asarray(sol.row_dual)
    nz = np.nonzero(y)[0]
    duals = {lp.names[i]: float(y[i]) for i in nz}
    if WARM:
        m.basis = h.getBasis()
    a, b = lp.cols['buy']
    return h.getInfo().objective_function_value, x[a:b], duals


def update(m, R):
    m2 = build(R)
    m2.basis = getattr(m, 'basis', None)
    return m2
