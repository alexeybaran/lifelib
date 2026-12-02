"""Quadratic tracking variant (OSQP): the same rows and bounds as the LP, with the key-rate
deviations penalised quadratically (w/2 (devp^2 + devn^2)) instead of linearly, and an
optional small ridge on purchases and sales (strictly convex: unique and stable solutions).
Approximate (first-order solver, eps 1e-7); purchases below ``buy_tol`` are dropped."""
import time

import numpy as np
import osqp
import scipy.sparse as sp

from .problem import build
from .solve import extract


def solve_qp(mandate, state, cands, liab, mkt, *, w=1e-3, ridge=1e-6, eps=1e-7,
             timings=None, buy_tol=1e-6, max_iter=200000):
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
    lp, lay = build(mandate, state, cands, liab, mkt)
    arr = lp.arrays()
    A = lp.matrix()
    n = lp.ncol
    q = arr['cost'].copy()
    pdiag = np.zeros(n)
    g = lay['groups']
    for key in ('devp', 'devn'):
        if key in g:
            q[g[key].start:g[key].stop] = 0.0
            pdiag[g[key].start:g[key].stop] = w
    for key in ('buy', 'sell'):
        pdiag[g[key].start:g[key].stop] = ridge
    P = sp.diags(pdiag, format='csc')
    big = 1e20
    l = np.concatenate([np.maximum(arr['row_lo'], -big), np.maximum(arr['col_lb'], -big)])
    u = np.concatenate([np.minimum(arr['row_hi'], big), np.minimum(arr['col_ub'], big)])
    AA = sp.vstack([A, sp.identity(n, format='csc')], format='csc')
    T['assemble'] = time.perf_counter() - t0
    t1 = time.perf_counter()
    m = osqp.OSQP()
    m.setup(P=P, q=q, A=AA, l=l, u=u, eps_abs=eps, eps_rel=eps, verbose=False,
            max_iter=max_iter, polishing=True)
    r = m.solve()
    T['solve'] = time.perf_counter() - t1
    x = np.clip(r.x, arr['col_lb'], arr['col_ub'])
    st = r.info.status
    plan = extract(lay, x, state, cands, mandate, mkt, status='optimal' if st == 'solved' else st,
                   method='qp', objective=float(arr['cost'] @ x), buy_tol=buy_tol,
                   diagnostics=dict(iters=r.info.iter, polished=r.info.status_polish,
                                    rows=lp.nrow, cols=n, nnz=int(A.nnz)))
    plan.diagnostics['timings'] = dict(T)
    plan.diagnostics['_lp'] = (lp, arr, A, lay)
    return plan
