"""Round-and-repair for blocks declared with ``m.declare(var, lot=, min_ticket=, max_names=)``.

LP -> keep the support of each declared block; drop entries below the minimum ticket; keep the
K largest by weight x value; re-solve with the support as the only allowed columns and minimum
tickets as lower bounds (drop the smallest and retry while infeasible, at most 5 times); round
down to lots and re-solve with the declared columns fixed; if that is infeasible, report the
elastic relaxation by named row.  Deterministic (stable sorts).
"""
import time

import numpy as np

from .lp import highs_run, Solution, relax


def round_and_repair(m, lp, *, options=None, time_limit=60.0, timings=None, pricing=None,
                     max_tries=5):
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
    cost = lp.cost + lp.tb
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=int(lp.A.nnz))
    if False:
        pass
    else:
        r0 = highs_run(cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A, options=options,
                       time_limit=time_limit)
    diag['lp_status'], diag['lp_obj'] = r0.status, r0.obj
    if r0.status != 'Optimal':
        sol = Solution(m, lp, r0, 'failed:' + r0.status, 'round', diag)
        T['solve'] = time.perf_counter() - t0
        sol.timings = T
        return sol
    lb, ub = lp.col_lb.copy(), lp.col_ub.copy()
    decl = [(m.blocks[k], d) for k, d in m.decl.items()]
    keeps = {}
    for blk, d in decl:
        s, e = blk.start, blk.start + blk.n
        xb = r0.x[s:e]
        mn = np.zeros(blk.n) if d['min_ticket'] is None else np.asarray(d['min_ticket'], float)
        keep = np.nonzero(xb > 1e-9)[0]
        keep = keep[xb[keep] >= mn[keep] * (1 - 1e-12)]
        K = d['max_names']
        if K is not None and len(keep) > K:
            w = np.ones(blk.n) if d['weight'] is None else np.asarray(d['weight'], float)
            keep = keep[np.argsort(-(xb[keep] * w[keep]), kind='stable')[:K]]
        keeps[blk.name] = (keep, mn)
        diag[f'{blk.name}.lp_support'] = int(np.sum(xb > 1e-9))
    res = None
    for tries in range(1, max_tries + 2):
        for blk, d in decl:
            keep, mn = keeps[blk.name]
            s = blk.start
            u = np.zeros(blk.n); u[keep] = lp.col_ub[s + keep]
            l = np.zeros(blk.n); l[keep] = mn[keep]
            lb[s:s + blk.n], ub[s:s + blk.n] = l, u
        res = highs_run(cost, lb, ub, lp.row_lo, lp.row_hi, lp.A, options=options,
                        time_limit=time_limit)
        if res.status == 'Optimal' or tries > max_tries:
            break
        for blk, d in decl:                      # drop the smallest and retry
            keep, mn = keeps[blk.name]
            if len(keep):
                keep = keep[np.argsort(-res.x[blk.start + keep] if res.x.size else
                                       -r0.x[blk.start + keep], kind='stable')[:-1]]
            keeps[blk.name] = (keep, mn)
    diag['repair_tries'] = tries
    status = 'optimal' if res.status == 'Optimal' else res.status
    if res.status == 'Optimal' and any(d['lot'] is not None for _, d in decl):
        x = res.x.copy()
        for blk, d in decl:
            if d['lot'] is None:
                continue
            s, e = blk.start, blk.start + blk.n
            lot = np.asarray(d['lot'], float)
            mn = keeps[blk.name][1]
            xr = np.floor(x[s:e] / lot * (1 + 1e-12)) * lot
            xr[xr < mn] = 0.0
            lb[s:e] = ub[s:e] = xr
        r2 = highs_run(cost, lb, ub, lp.row_lo, lp.row_hi, lp.A, options=options,
                       time_limit=time_limit)
        diag['lot_resolve'] = r2.status
        if r2.status == 'Optimal':
            res = r2
        else:
            saved = (lp.col_lb, lp.col_ub)
            lp.col_lb, lp.col_ub = lb, ub
            res, viol = relax(m, lp, options=options)
            lp.col_lb, lp.col_ub = saved
            diag['relaxation'] = viol
            status = 'relaxed'
    T['solve'] = time.perf_counter() - t0
    sol = Solution(m, lp, res, status, 'round', diag)
    sol.timings = T
    return sol
