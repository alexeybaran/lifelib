"""optlib.solve: stateless LP on HiGHS (highspy), explicit tie-break, diagnostics.

    solve(mandate, state, cands, liab, mkt, *, method='lp', solver='simplex',
          decompose=False, select=None) -> TradePlan
"""
import hashlib
import time

import highspy
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

from .builder import INF
from .problem import build
from .tradeplan import TradePlan

_HINF = highspy.kHighsInf


def _clip(a):
    a = np.asarray(a, float).copy()
    a[a == np.inf] = _HINF
    a[a == -np.inf] = -_HINF
    return a


class HighsResult:
    __slots__ = ('status', 'x', 'row_act', 'row_dual', 'col_dual', 'obj', 'iters', 'time',
                 'basis', 'highs', 'mip_gap')


def highs_solve(arr, A, *, solver='simplex', crossover=True, time_limit=60.0, mip_gap=1e-4,
                keep=False, basis=None, threads=1, presolve='off', mip=False, start=None):
    """One HiGHS run on arrays (CSC A).  Returns HighsResult (never raises on status)."""
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    h.setOptionValue('random_seed', 0)
    h.setOptionValue('threads', threads)
    h.setOptionValue('presolve', presolve)
    h.setOptionValue('time_limit', float(time_limit))
    if mip:
        h.setOptionValue('mip_rel_gap', mip_gap)
    else:
        h.setOptionValue('solver', solver)
        if solver == 'ipm':
            h.setOptionValue('run_crossover', 'on' if crossover else 'off')
    integ = arr['integrality'] if mip else np.zeros(A.shape[1], np.int32)
    st = h.passModel(int(A.shape[1]), int(A.shape[0]), int(A.nnz), 1, 1, 0.0,
                _clip(arr['cost']), _clip(arr['col_lb']), _clip(arr['col_ub']),
                _clip(arr['row_lo']), _clip(arr['row_hi']),
                A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32),
                A.data.astype(float), np.asarray(integ, np.int32))
    if st == highspy.HighsStatus.kError:
        raise RuntimeError(f'HiGHS rejected the model: {st}')
    if basis is not None:
        h.setBasis(basis)
    if start is not None:                          # MIP incumbent (e.g. round-and-repair)
        sol = highspy.HighsSolution()
        sol.col_value = list(map(float, start))
        sol.value_valid = True
        h.setSolution(sol)
    t0 = time.perf_counter()
    h.run()
    r = HighsResult()
    r.time = time.perf_counter() - t0
    r.status = h.modelStatusToString(h.getModelStatus())
    sol = h.getSolution()
    info = h.getInfo()
    r.x = np.asarray(sol.col_value) if sol.value_valid else np.zeros(0)
    r.row_act = np.asarray(sol.row_value)
    r.row_dual = np.asarray(sol.row_dual) if sol.dual_valid else np.zeros(A.shape[0])
    r.col_dual = np.asarray(sol.col_dual) if sol.dual_valid else np.zeros(A.shape[1])
    r.obj = info.objective_function_value
    r.iters = dict(simplex=info.simplex_iteration_count, ipm=info.ipm_iteration_count,
                   crossover=info.crossover_iteration_count, mip_nodes=int(info.mip_node_count))
    r.mip_gap = info.mip_gap if mip else 0.0
    r.basis = h.getBasis() if keep else None
    r.highs = h if keep else None
    return r


# ---------------------------------------------------------------------------- components

def components(A):
    """Connected components of the bipartite row-column graph: (ncomp, row_label, col_label)."""
    m, n = A.shape
    Ab = (A != 0).astype(np.int8)
    G = sp.bmat([[None, Ab], [Ab.T, None]], format='csr')
    k, lab = connected_components(G, directed=False)
    return k, lab[:m], lab[m:]


def solve_components(arr, A, **kw):
    """Solve each connected component as its own stateless LP; columns in no row sit at the
    bound their cost prefers.  Returns a HighsResult for the whole problem."""
    k, rl, cl = components(A)
    n, m = A.shape[1], A.shape[0]
    x = np.zeros(n); ra = np.zeros(m); rd = np.zeros(m); cd = np.zeros(n)
    status, obj, its, tt = 'Optimal', 0.0, {'simplex': 0, 'ipm': 0, 'crossover': 0,
                                            'mip_nodes': 0}, 0.0
    sizes = []
    for comp in range(k):
        cols = np.nonzero(cl == comp)[0]
        rows = np.nonzero(rl == comp)[0]
        if len(rows) == 0:                      # free-standing columns
            c = arr['cost'][cols]
            x[cols] = np.where(c < 0, arr['col_ub'][cols], arr['col_lb'][cols])
            if np.any(np.isinf(x[cols])):
                status = 'Unbounded'
            obj += float(c @ np.where(np.isinf(x[cols]), 0, x[cols]))
            continue
        sizes.append((len(rows), len(cols)))
        sub = {key: arr[key][cols] for key in ('cost', 'col_lb', 'col_ub', 'integrality')}
        sub['row_lo'] = arr['row_lo'][rows]
        sub['row_hi'] = arr['row_hi'][rows]
        As = A[rows][:, cols].tocsc()
        r = highs_solve(sub, As, **kw)
        if r.status != 'Optimal':
            status = r.status
        x[cols] = r.x; ra[rows] = r.row_act; rd[rows] = r.row_dual; cd[cols] = r.col_dual
        obj += r.obj
        for key in its:
            its[key] += r.iters[key]
        tt += r.time
    out = HighsResult()
    out.status, out.x, out.row_act, out.row_dual, out.col_dual = status, x, ra, rd, cd
    out.obj, out.iters, out.time, out.basis, out.highs, out.mip_gap = obj, its, tt, None, None, 0.0
    solve_components.last_sizes = sizes
    return out


# ---------------------------------------------------------------------------- relaxation

def _penalties(lp, mandate):
    pen = np.ones(lp.nrow)
    table = dict(mandate.relax_penalty)
    for g in lp.rows:
        p = 1.0
        for prefix, val in table.items():
            if g.name == prefix or g.name.startswith(prefix + '.'):
                p = val
        pen[g.start:g.stop] = p
    return pen


def relax(lp, arr, A, mandate, **kw):
    """Smallest weighted relaxation of the row bounds that restores feasibility (elastic LP:
    one pair of non-negative slacks per row, penalty by row group).  Returns
    (HighsResult on the relaxed LP restricted to the original columns, violations list)."""
    m, n = A.shape
    pen = _penalties(lp, mandate)
    lo, hi = arr['row_lo'], arr['row_hi']
    use_lo = np.isfinite(lo)
    use_hi = np.isfinite(hi)
    rl = np.nonzero(use_lo)[0]
    rh = np.nonzero(use_hi)[0]
    E = sp.hstack([A, sp.csc_matrix((np.ones(len(rl)), (rl, np.arange(len(rl)))), shape=(m, len(rl))),
                   sp.csc_matrix((-np.ones(len(rh)), (rh, np.arange(len(rh)))), shape=(m, len(rh)))],
                  format='csc')
    big = 1e3 * max(1.0, float(np.abs(arr['cost']).max(initial=0)))
    ea = dict(cost=np.concatenate([arr['cost'], big * pen[rl], big * pen[rh]]),
              col_lb=np.concatenate([arr['col_lb'], np.zeros(len(rl) + len(rh))]),
              col_ub=np.concatenate([arr['col_ub'], np.full(len(rl) + len(rh), INF)]),
              integrality=np.zeros(n + len(rl) + len(rh), np.int32), row_lo=lo, row_hi=hi)
    r = highs_solve(ea, E, **kw)
    sl = r.x[n:n + len(rl)]
    sh = r.x[n + len(rl):]
    viol = []
    for i, v in zip(rl, sl):
        if v > 1e-9:
            viol.append((lp.row_name(int(i)), 'lower', float(v)))
    for i, v in zip(rh, sh):
        if v > 1e-9:
            viol.append((lp.row_name(int(i)), 'upper', float(v)))
    viol.sort(key=lambda t: -t[2])
    r.x = r.x[:n]
    r.col_dual = r.col_dual[:n]
    return r, viol


# ---------------------------------------------------------------------------- checks

def check(lp, arr, A, x, tol=1e-7):
    """Evaluate every named row at x: [(row name, activity, lo, hi, violation)] for violated
    rows, scaled tolerance tol x max(1, |bound|)."""
    act = A @ x
    lo, hi = arr['row_lo'], arr['row_hi']
    out = []
    sc = np.maximum(1.0, np.maximum(np.where(np.isfinite(lo), np.abs(lo), 0),
                                    np.where(np.isfinite(hi), np.abs(hi), 0)))
    v = np.maximum(lo - act, act - hi)
    bad = np.nonzero(v > tol * sc)[0]
    for i in bad:
        out.append((lp.row_name(int(i)), float(act[i]), float(lo[i]), float(hi[i]), float(v[i])))
    cb = np.maximum(arr['col_lb'] - x, x - arr['col_ub'])
    for j in np.nonzero(cb > tol)[0]:
        out.append((lp.col_name(int(j)), float(x[j]), float(arr['col_lb'][j]),
                    float(arr['col_ub'][j]), float(cb[j])))
    return out


def binding(lp, arr, res, top=12, tol=1e-9):
    """Binding rows by |dual| (objective units per unit of the row), with activity."""
    d = res.row_dual
    idx = np.argsort(-np.abs(d), kind='stable')[:top]
    out = []
    for i in idx:
        if abs(d[i]) <= tol:
            break
        out.append((lp.row_name(int(i)), float(d[i]), float(res.row_act[i]),
                    float(arr['row_lo'][i]), float(arr['row_hi'][i])))
    nbind = int(np.sum(np.abs(d) > tol))
    return out, nbind


# ---------------------------------------------------------------------------- extraction

def digest(*arrays):
    h = hashlib.blake2b(digest_size=12)
    for a in arrays:
        a = np.ascontiguousarray(a)
        h.update(str(a.dtype).encode()); h.update(str(a.shape).encode()); h.update(a.tobytes())
    return h.hexdigest()


def extract(lay, x, state, cands, mandate, mkt, *, status, method, objective=float('nan'),
            diagnostics=None, buy_tol=1e-9):
    """TradePlan from a column vector (any method).  Cash, costs and FX are recomputed from the
    trades themselves, not read from the LP's cash variables (the difference is reported)."""
    g = lay['groups']
    C = lay['C']
    fx = lay['fx']
    xb = x[g['buy'].start:g['buy'].stop]
    xs = x[g['sell'].start:g['sell'].stop]
    xf = x[g['fx'].start:g['fx'].stop]
    xs = xs[lay['sc']] * lay['sw']                # per sellable unit
    nzb = np.nonzero(xb > buy_tol)[0]
    nzs = np.nonzero(xs > buy_tol)[0]
    rows = lay['buy_idx'][nzb]
    order = np.argsort(rows, kind='stable')
    nzb, rows = nzb[order], rows[order]
    bu = xb[nzb]
    b, s = lay['b'], lay['s']
    hidx = lay['sellable'][nzs]
    su = xs[nzs]
    sdq = -lay['s_sgn'][nzs] * su
    cost = np.zeros(C)
    cash = np.zeros(C)
    bc = lay['b_ccy'][nzb]
    sc = lay['s_ccy'][nzs]
    np.add.at(cost, bc, bu * b['cost'][nzb] / fx[bc])
    np.add.at(cost, sc, su * s['cost'][nzs] / fx[sc])
    np.add.at(cash, bc, -bu * b['vcash'][nzb])
    np.add.at(cash, sc, -sdq * s['vcash'][nzs])
    fxs = np.nonzero(xf > buy_tol)[0]
    pairs = lay['pairs']
    ffrom = np.array([pairs[k][0] for k in fxs], np.int64)
    fto = np.array([pairs[k][1] for k in fxs], np.int64)
    famt = xf[fxs]
    frate = fx[ffrom] / fx[fto] if len(fxs) else np.zeros(0)
    np.add.at(cash, ffrom, -famt)
    np.add.at(cash, fto, famt * frate * (1.0 - mandate.fx_cost))
    cash -= cost
    diag = dict(diagnostics or {})
    if np.isfinite(objective):                  # report the objective without the tie-break
        objective = objective - float(lay['tiebreak'] @ xb)
    b_, s_ = lay['b'], lay['s']
    parts = dict(cost=float(xb @ b_['cost'] + xs @ s_['cost'] + (xf * mandate.fx_cost *
                                                                 fx[[p[0] for p in lay['pairs']]]).sum()
                            if len(xf) else xb @ b_['cost'] + xs @ s_['cost']),
                 carry=float(xb @ b_['carry'] - xs @ (lay['s_sgn'] * s_['carry'])))
    if 'devp' in g:
        parts['kr_dev'] = float(x[g['devp'].start:g['devp'].stop].sum() +
                                x[g['devn'].start:g['devn'].stop].sum())
    lpcash = x[g['cash'].start:g['cash'].stop]
    diag['cash_residual'] = float(np.max(np.abs(state.cash + cash - lpcash))) if len(lpcash) else 0.0
    diag['n_buy'] = int(len(rows))
    diag['n_sell'] = int(len(hidx))
    return TradePlan(as_of=int(mkt.as_of), status=status, method=method, ncur=C,
                     buy_rows=rows.astype(np.int64), buy_units=bu, buy_price=b['v'][nzb],
                     buy_cash=b['vcash'][nzb], buy_ccy=bc,
                     sell_cohort=state.cohort[hidx], sell_row=state.row[hidx], sell_units=su,
                     sell_dq=sdq, sell_price=s['v'][nzs], sell_cash=s['vcash'][nzs], sell_ccy=sc,
                     fx_from=ffrom, fx_to=fto, fx_amount=famt, fx_rate=frate,
                     fx_cost_rate=mandate.fx_cost, cost=cost, cash_delta=cash,
                     objective=objective, objective_parts=parts, diagnostics=diag,
                     inputs_digest=digest(state.q, state.cash, cands.ev.v, cands.ev.kr,
                                          np.asarray(mkt.fx)))


# ---------------------------------------------------------------------------- entry point

def solve(mandate, state, cands, liab, mkt, *, method='lp', solver='simplex', crossover=True,
          decompose=False, time_limit=60.0, mip_gap=1e-4, timings=None, explain=True,
          prefilter=0, pricing=0, presolve='off', milp_start=False):
    """Stateless decision.  method: 'lp' | 'milp' | 'round' (see select.py)."""
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
    lp, lay = build(mandate, state, cands, liab, mkt)
    arr = lp.arrays()
    A = lp.matrix()
    T['assemble'] = time.perf_counter() - t0
    kw = dict(solver=solver, crossover=crossover, time_limit=time_limit, presolve=presolve)
    if method in ('milp', 'round'):
        from . import select
        return select.solve_select(method, lp, lay, arr, A, mandate, state, cands, mkt, T, kw,
                                   mip_gap=mip_gap, prefilter=prefilter, warm=milp_start)
    t1 = time.perf_counter()
    if pricing:
        res, cg = column_generation(arr, A, lay, pricing, **kw)
    else:
        res = solve_components(arr, A, **kw) if decompose else highs_solve(arr, A, **kw)
        cg = None
    status = 'optimal' if res.status == 'Optimal' else res.status
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=int(A.nnz), solver=solver, iters=res.iters,
                highs_time=res.time, decompose=decompose, pricing=cg)
    if decompose:
        diag['components'] = solve_components.last_sizes
    x = res.x
    if res.status == 'Optimal' and mandate.tiebreak == 'lex':
        x, extra = _lex(lp, arr, A, lay, res, kw)
        diag['lex'] = extra
    T['solve'] = time.perf_counter() - t1
    t2 = time.perf_counter()
    if res.status == 'Optimal':
        diag['binding'], diag['n_binding'] = binding(lp, arr, res)
    elif res.status == 'Infeasible' and explain:
        rr, viol = relax(lp, arr, A, mandate, **kw)
        diag['relaxation'] = viol
        diag['relaxed_status'] = rr.status
        x = rr.x
        status = 'relaxed'
    else:
        x = np.zeros(lp.ncol)
        status = 'failed:' + res.status
    obj = float(arr['cost'] @ x)
    plan = extract(lay, x, state, cands, mandate, mkt, status=status, method='lp',
                   objective=obj, diagnostics=diag)
    T['extract'] = time.perf_counter() - t2
    plan.diagnostics['timings'] = dict(T)
    plan.diagnostics['_lp'] = (lp, arr, A, lay)       # kept only on the plan object; not cached
    return plan


def _lex(lp, arr, A, lay, res, kw):
    """Lexicographic tie-break: fix the objective at its optimum (+ relative 1e-9) and minimise
    the terms hash over the purchases.  Exact, at the price of a second solve."""
    g = lay['groups']['buy']
    obj = float(arr['cost'] @ res.x)
    row = sp.csr_matrix(arr['cost'][None, :])
    A2 = sp.vstack([A.tocsr(), row], format='csc')
    a2 = dict(arr)
    a2['row_lo'] = np.append(arr['row_lo'], -INF)
    a2['row_hi'] = np.append(arr['row_hi'], obj + 1e-9 * max(1.0, abs(obj)))
    c2 = np.zeros(lp.ncol)
    c2[g.start:g.stop] = 1.0 + lay['hash']
    a2['cost'] = c2
    r2 = highs_solve(a2, A2, **kw)
    if r2.status != 'Optimal':
        return res.x, dict(status=r2.status)
    return r2.x, dict(status='ok', time=r2.time)


def column_generation(arr, A, lay, k0, max_rounds=30, add=None, tol=1e-9, **kw):
    """Exact LP over a large candidate pool by pricing: solve on the k0 purchase columns with
    the best stand-alone objective per unit of value (plus every derivative candidate), price
    every inactive purchase column with the duals (d = c - A^T y: one sparse product), add those
    with d < -tol (most negative first, at most ``add`` per round) to the same HiGHS instance
    (hot start from its basis), repeat until none prices in.  On exit the solution is optimal
    for the full LP; columns never added stay at 0 and are never handed to the solver."""
    g = lay['groups']['buy']
    M = g.n
    n = A.shape[1]
    b = lay['b']
    deriv = b['notional'] > 0
    score = arr['cost'][g.start:g.stop] / np.maximum(np.abs(b['vcash']) + b['notional'], 1e-12)
    order = np.argsort(score, kind='stable')
    active = np.zeros(M, bool)
    active[order[:k0]] = True
    active[deriv] = True
    add = add or max(k0 // 2, 50)
    keep = np.ones(n, bool)
    keep[g.start:g.stop] = False
    keep[g.start:g.stop][active] = True
    cols = np.nonzero(keep)[0]
    Acsc = A.tocsc()
    sub = {key: arr[key][cols] for key in ('cost', 'col_lb', 'col_ub', 'integrality')}
    sub['row_lo'], sub['row_hi'] = arr['row_lo'], arr['row_hi']
    r = highs_solve(sub, Acsc[:, cols], keep=True, **kw)
    h = r.highs
    rounds = [(int(active.sum()), r.status, r.iters['simplex'], r.time)]
    t_price = 0.0
    while r.status == 'Optimal':
        t0 = time.perf_counter()
        inact = np.nonzero(~active)[0]
        Ab = Acsc[:, g.start + inact]
        y = np.asarray(h.getSolution().row_dual)
        d = arr['cost'][g.start + inact] - Ab.T @ y
        t_price += time.perf_counter() - t0
        neg = np.nonzero(d < -tol)[0]
        if not len(neg) or len(rounds) >= max_rounds:
            break
        pick = np.sort(inact[neg[np.argsort(d[neg], kind='stable')[:add]]])
        active[pick] = True
        Ap = Acsc[:, g.start + pick]
        h.addCols(len(pick), _clip(arr['cost'][g.start + pick]), _clip(arr['col_lb'][g.start + pick]),
                  _clip(arr['col_ub'][g.start + pick]), int(Ap.nnz), Ap.indptr[:-1].astype(np.int32),
                  Ap.indices.astype(np.int32), Ap.data.astype(float))
        cols = np.concatenate([cols, g.start + pick])
        t1 = time.perf_counter()
        h.run()
        info = h.getInfo()
        status = h.modelStatusToString(h.getModelStatus())
        rounds.append((int(active.sum()), status, info.simplex_iteration_count, time.perf_counter() - t1))
        r.status = status
    sol = h.getSolution()
    x = np.zeros(n); x[cols] = np.asarray(sol.col_value)
    cd = np.zeros(n); cd[cols] = np.asarray(sol.col_dual)
    out = HighsResult()
    out.status, out.x, out.row_act = r.status, x, np.asarray(sol.row_value)
    out.row_dual, out.col_dual = np.asarray(sol.row_dual), cd
    out.obj = h.getInfo().objective_function_value
    out.time, out.basis, out.highs, out.mip_gap = sum(z[3] for z in rounds), None, None, 0.0
    out.iters = dict(simplex=sum(z[2] for z in rounds), ipm=0, crossover=0, mip_nodes=0)
    return out, dict(rounds=len(rounds), active=int(active.sum()), pool=M, price_time=t_price,
                     detail=rounds)
