"""Subset selection: cardinality (max new names), lot sizes and minimum tickets.

* ``milp``  : HiGHS branch-and-cut on the LP plus, per offered candidate, a binary z_i
              (x_i <= U_i z_i, x_i >= min_i z_i, sum z_i <= K) and, with lots, an integer
              n_i (x_i = lot_i n_i).  ``prefilter`` > 0 keeps only the candidates the LP
              priced best (smallest reduced cost) -- a heuristic, reported as such.
* ``round`` : LP; keep its support; drop purchases below the minimum ticket; keep the K
              largest; re-solve the LP on that support with minimum tickets as lower bounds
              (drop the smallest and retry if infeasible); round down to lots and re-solve
              with purchases fixed; relax (named rows) if still infeasible.
U_i is finite: the turnover limit for cash instruments, the notional limit for derivatives.
"""
import time

import numpy as np
import scipy.sparse as sp

from .builder import INF
from .solve import highs_solve, extract, binding, relax


def _upper(lay, mandate, cands):
    b = lay['b']
    inv = np.abs(b['vcash'] * lay['fx'][lay['b_ccy']])
    U = np.full(len(inv), INF)
    base = lay['base']
    cash_i = inv > 1e-12
    U[cash_i] = mandate.turnover_max * base / inv[cash_i]
    nd = b['notional'] > 1e-12
    U[nd] = np.minimum(U[nd], mandate.deriv_notional_max * base / b['notional'][nd])
    U[~np.isfinite(U)] = 10.0 * base
    return U


def _buy_attr(lay, cands, name):
    return cands.attrs[name][lay['buy_idx']].astype(float)


def solve_select(method, lp, lay, arr, A, mandate, state, cands, mkt, T, kw, *, mip_gap=1e-4,
                 prefilter=0, warm=False):
    md = mandate
    gb = lay['groups']['buy']
    M = gb.n
    K = md.max_new_names if md.max_new_names > 0 else M
    mn = _buy_attr(lay, cands, 'min') if md.min_ticket else np.zeros(M)
    lot = _buy_attr(lay, cands, 'lot') if md.lots else None
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=int(A.nnz), method=method)
    t1 = time.perf_counter()
    if method == 'milp':
        keep = np.arange(M)
        arr0 = arr
        if prefilter and prefilter < M:
            r0 = highs_solve(arr, A, **kw)
            rc = r0.col_dual[gb.start:gb.stop]
            xb = r0.x[gb.start:gb.stop]
            score = np.where(xb > 1e-9, -np.inf, rc)          # LP purchases first
            keep = np.sort(np.argsort(score, kind='stable')[:prefilter])
            arr0 = dict(arr)
            ub = arr['col_ub'].copy()
            mask = np.ones(M, bool); mask[keep] = False
            ub[gb.start + np.nonzero(mask)[0]] = 0.0
            arr0['col_ub'] = ub
            diag['prefilter'] = int(len(keep))
            diag['lp_time'] = r0.time
        x0 = None
        if warm:                                   # incumbent from round-and-repair
            w = np.abs(lay['b']['vcash'] * lay['fx'][lay['b_ccy']]) + lay['b']['notional']
            xr, st_r, ex_r = _round(lp, arr0, A, gb, mn, lot, K, md, kw, w)
            if st_r == 'optimal':
                x0 = xr
            diag['incumbent'] = dict(status=st_r, objective=float(arr['cost'] @ xr))
        x, res, extra = _milp(arr0, A, gb, keep, _upper(lay, md, cands)[keep], mn[keep],
                              None if lot is None else lot[keep], K, kw, mip_gap, x0)
        diag.update(extra)
        status = 'optimal' if res.status == 'Optimal' else res.status
        if extra.get('no_solution'):
            status = 'failed:no_solution'
        diag['iters'] = res.iters
        diag['mip_gap'] = res.mip_gap
    elif method == 'round':
        w = np.abs(lay['b']['vcash'] * lay['fx'][lay['b_ccy']]) + lay['b']['notional']
        x, status, extra = _round(lp, arr, A, gb, mn, lot, K, md, kw, w)
        diag.update(extra)
    else:
        raise ValueError(method)
    T['solve'] = time.perf_counter() - t1
    t2 = time.perf_counter()
    obj = float(arr['cost'] @ x)
    plan = extract(lay, x, state, cands, md, mkt, status=status, method=method, objective=obj,
                   diagnostics=diag)
    T['extract'] = time.perf_counter() - t2
    plan.diagnostics['timings'] = dict(T)
    plan.diagnostics['_lp'] = (lp, arr, A, lay)
    return plan


def _milp(arr, A, gb, keep, U, mn, lot, K, kw, mip_gap, x0=None):
    m, n = A.shape
    k = len(keep)
    cols_x = gb.start + keep
    nz = k
    ni = k if lot is not None else 0
    # new columns: z (k binaries), nlots (ni integers)
    # new rows: x - U z <= 0 (k); x - mn z >= 0 (k, if any mn > 0); sum z <= K; x - lot n = 0 (ni)
    has_min = bool(np.any(mn > 0))
    r_ub = np.arange(k)
    rows, cols, vals = [r_ub, r_ub], [cols_x, n + np.arange(k)], [np.ones(k), -U]
    nrow_new = k
    lo_new = [np.full(k, -INF)]
    hi_new = [np.zeros(k)]
    if has_min:
        r = nrow_new + np.arange(k)
        rows += [r, r]; cols += [cols_x, n + np.arange(k)]; vals += [np.ones(k), -mn]
        lo_new.append(np.zeros(k)); hi_new.append(np.full(k, INF))
        nrow_new += k
    if K < k:
        rows.append(np.full(k, nrow_new)); cols.append(n + np.arange(k)); vals.append(np.ones(k))
        lo_new.append([-INF]); hi_new.append([float(K)])
        nrow_new += 1
    if ni:
        r = nrow_new + np.arange(ni)
        rows += [r, r]; cols += [cols_x, n + k + np.arange(ni)]; vals += [np.ones(ni), -lot]
        lo_new.append(np.zeros(ni)); hi_new.append(np.zeros(ni))
        nrow_new += ni
    B = sp.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(nrow_new, n + nz + ni))
    A2 = sp.vstack([sp.hstack([A, sp.csc_matrix((m, nz + ni))]), B], format='csc')
    a2 = dict(cost=np.concatenate([arr['cost'], np.zeros(nz + ni)]),
              col_lb=np.concatenate([arr['col_lb'], np.zeros(nz + ni)]),
              col_ub=np.concatenate([arr['col_ub'], np.ones(nz),
                                     (U / lot + 1.0) if ni else np.zeros(0)]),
              integrality=np.concatenate([np.zeros(n, np.int32), np.ones(nz + ni, np.int32)]),
              row_lo=np.concatenate([arr['row_lo']] + [np.asarray(x, float) for x in lo_new]),
              row_hi=np.concatenate([arr['row_hi']] + [np.asarray(x, float) for x in hi_new]))
    start = None
    if x0 is not None:
        xb = x0[cols_x]
        z = (xb > 1e-9).astype(float)
        nl = np.round(xb / lot) if ni else np.zeros(0)
        start = np.concatenate([x0, z, nl])
    res = highs_solve(a2, A2, mip=True, mip_gap=mip_gap, time_limit=kw.get('time_limit', 60.0),
                      presolve='on', start=start)
    x = res.x[:n] if len(res.x) else np.zeros(n)
    return x, res, dict(milp_rows=int(A2.shape[0]), milp_cols=int(A2.shape[1]),
                        binaries=int(nz), integers=int(ni), highs_time=res.time,
                        mip_nodes=res.iters['mip_nodes'], no_solution=not len(res.x))


def _round(lp, arr, A, gb, mn, lot, K, md, kw, w):
    extra = {}
    r0 = highs_solve(arr, A, **kw)
    extra['lp_obj'] = r0.obj
    extra['lp_status'] = r0.status
    if r0.status != 'Optimal':
        return r0.x, 'failed:' + r0.status, extra
    xb = r0.x[gb.start:gb.stop]
    a = dict(arr)
    a['col_lb'] = arr['col_lb'].copy()
    a['col_ub'] = arr['col_ub'].copy()
    keep = np.nonzero(xb > 1e-9)[0]
    keep = keep[xb[keep] >= mn[keep] * (1 - 1e-12)] if np.any(mn > 0) else keep
    if len(keep) > K:
        val = xb[keep] * w[keep]                       # traded value
        keep = keep[np.argsort(-val, kind='stable')[:K]]
    extra['lp_support'] = int(np.sum(xb > 1e-9))
    tries = 0
    res = None
    while True:
        tries += 1
        ub = np.zeros(gb.n); ub[keep] = arr['col_ub'][gb.start + keep]
        lb = np.zeros(gb.n); lb[keep] = mn[keep]
        a['col_ub'][gb.start:gb.stop] = ub
        a['col_lb'][gb.start:gb.stop] = lb
        res = highs_solve(a, A, **kw)
        if res.status == 'Optimal' or len(keep) == 0 or tries > 5:
            break
        keep = keep[np.argsort(-res.x[gb.start + keep] if len(res.x) else -xb[keep],
                               kind='stable')[:-1]]            # drop the smallest and retry
    extra['repair_tries'] = tries
    status = 'optimal' if res.status == 'Optimal' else res.status
    x = res.x if res.status == 'Optimal' else r0.x * 0
    if lot is not None and res.status == 'Optimal':
        xb = x[gb.start:gb.stop]
        xr = np.floor(xb / lot * (1 + 1e-12)) * lot
        xr[xr < mn] = 0.0
        a['col_lb'][gb.start:gb.stop] = xr
        a['col_ub'][gb.start:gb.stop] = xr
        r2 = highs_solve(a, A, **kw)
        extra['lot_resolve'] = r2.status
        if r2.status == 'Optimal':
            x = r2.x
        else:
            rr, viol = relax(lp, a, A, md, **kw)
            x = rr.x
            status = 'relaxed'
            extra['relaxation'] = viol
    extra['highs_time'] = r0.time + res.time
    return x, status, extra

