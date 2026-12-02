"""Round-and-repair for blocks declared with ``m.discrete(var, lot=, min_ticket=, max_names=)``.

1. Solve the LP.  2. Keep the support of each declared block: drop entries below the minimum
ticket; keep the K largest by weight x value.  3. Re-solve with the support as the only allowed
columns and minimum tickets as lower bounds; while infeasible, drop the smallest entry of each
block and retry (at most ``max_tries`` times).  4. Round down to lots (an entry rounded below
its ticket becomes 0) and re-solve with the declared columns fixed; if that is infeasible,
report the elastic relaxation by named row.  Deterministic (stable sorts).
"""
import time

import numpy as np

from .lp import lp_run
from .solve import Solution, relax


def _support(x, mn, K, weight):
    keep = np.nonzero(x > 1e-9)[0]
    keep = keep[x[keep] >= mn[keep] * (1 - 1e-12)]
    if K is not None and len(keep) > K:
        keep = keep[np.argsort(-(x[keep] * weight[keep]), kind='stable')[:K]]
    return keep


class _Decl:
    """One declared block: its support, ticket sizes and lots."""

    def __init__(self, blk, d, x):
        self.blk = blk
        n = blk.n
        self.mn = np.zeros(n) if d['min_ticket'] is None else \
            np.broadcast_to(np.asarray(d['min_ticket'], float), (n,))
        self.lot = None if d['lot'] is None else np.broadcast_to(np.asarray(d['lot'], float),
                                                                 (n,))
        w = np.ones(n) if d['weight'] is None else np.asarray(d['weight'], float)
        self.lp_support = int(np.sum(x > 1e-9))
        self.keep = _support(x, self.mn, d['max_names'], w)

    @property
    def sl(self):
        return slice(self.blk.start, self.blk.start + self.blk.n)

    def restrict(self, lp, lb, ub):
        u = np.zeros(self.blk.n)
        u[self.keep] = lp.col_ub[self.sl][self.keep]
        l = np.zeros(self.blk.n)
        l[self.keep] = self.mn[self.keep]
        lb[self.sl], ub[self.sl] = l, u

    def drop_smallest(self, x):
        if len(self.keep):
            v = x[self.sl][self.keep]
            self.keep = self.keep[np.argsort(-v, kind='stable')[:-1]]

    def round(self, x, lb, ub):
        if self.lot is None:
            return
        xr = np.floor(x[self.sl] / self.lot * (1 + 1e-12)) * self.lot
        xr[xr < self.mn] = 0.0
        lb[self.sl] = ub[self.sl] = xr


def round_and_repair(m, lp, *, options=None, time_limit=60.0, timings=None, max_tries=5):
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz)
    r0 = lp_run(lp, options=options, time_limit=time_limit)
    diag['lp_status'], diag['lp_obj'] = r0.status, r0.obj
    if r0.status != 'Optimal':
        return _done(m, lp, r0, 'failed:' + r0.status, diag, T, t0)
    decl = [_Decl(m.blocks[k], d, r0.x[m.blocks[k].start:m.blocks[k].start + m.blocks[k].n])
            for k, d in m.decl.items()]
    for d in decl:
        diag[f'{d.blk.name}.lp_support'] = d.lp_support
    lb, ub = lp.col_lb.copy(), lp.col_ub.copy()
    res, tries = _repair_support(lp, decl, lb, ub, r0, options, time_limit, max_tries)
    diag['repair_tries'] = tries
    if res.status != 'Optimal':                    # no support of the declared size holds
        res, status = _relaxed(m, lp, lb, ub, options, diag)
    elif any(d.lot is not None for d in decl):
        res, status = _lots(m, lp, decl, lb, ub, res, options, time_limit, diag)
    else:
        status = 'optimal'
    return _done(m, lp, res, status, diag, T, t0)


def _repair_support(lp, decl, lb, ub, r0, options, time_limit, max_tries):
    res = None
    for tries in range(1, max_tries + 2):
        for d in decl:
            d.restrict(lp, lb, ub)
        res = lp_run(lp, options=options, time_limit=time_limit, lb=lb, ub=ub)
        if res.status == 'Optimal' or tries > max_tries:
            return res, tries
        for d in decl:                            # drop the smallest and retry
            d.drop_smallest(res.x if res.x.size else r0.x)
    return res, tries                             # pragma: no cover


def _lots(m, lp, decl, lb, ub, res, options, time_limit, diag):
    for d in decl:
        d.round(res.x, lb, ub)
    r2 = lp_run(lp, options=options, time_limit=time_limit, lb=lb, ub=ub)
    diag['lot_resolve'] = r2.status
    if r2.status == 'Optimal':
        return r2, 'optimal'
    return _relaxed(m, lp, lb, ub, options, diag)


def _relaxed(m, lp, lb, ub, options, diag):
    """The least weighted relaxation with the repaired column bounds, by named row."""
    saved = (lp.col_lb, lp.col_ub)
    lp.col_lb, lp.col_ub = lb, ub
    try:
        rr, viol = relax(m, lp, options=options)
    finally:
        lp.col_lb, lp.col_ub = saved
    diag['relaxation'] = viol
    return rr, 'relaxed'


def _done(m, lp, res, status, diag, T, t0):
    T['solve'] = time.perf_counter() - t0
    sol = Solution(m, lp, res, status, 'round', diag)
    sol.timings = T
    return sol
