"""almopt.pricing -- exact column generation over the expression terms.

Compile only the starting columns of each priced block (the ``k0`` best by ``score``, default
the objective coefficient, plus ``always``); solve; price every other column of the block from
the terms (d = c - A^T y, nothing assembled); add the most negative (at most ``add`` per
round, default k0 / 2) to the same HiGHS instance; repeat until none prices in.  Equal to the
full LP.  ``warm``: an earlier decision's ``info['warm']`` (same columns): start from its
column set and basis.
"""
import time

import numpy as np

from .expr import SCALAR
from .lp import compile_model, highs_run, clip, HighsResult, term_triplets


def reduced_costs(lp, blk, cost, y):
    """c - A^T y over every column of ``blk``, from the expression terms (A not needed)."""
    d = cost[blk.start:blk.start + blk.n].copy()
    n = blk.n
    for start, R, t in lp.terms_of.get(blk.name, ()):
        yg = y[start:start + R]
        if t.kind == 'map':
            if t.a is None:
                d[:R] -= t.b * yg
            else:
                ok = t.a >= 0
                d -= np.bincount(t.a[ok], t.b[ok] * yg[ok], minlength=n)
        elif t.kind == 'coo':
            d -= np.bincount(t.b, t.c * yg[t.a], minlength=n)
        else:
            d -= yg @ t.a
    return d


def columns(lp, blk, idx):
    """CSC (indptr, indices, data) [nrow x len(idx)] of the block's columns ``idx``."""
    mask = np.zeros(blk.n, bool)
    mask[idx] = True
    pos = np.full(blk.n, -1, np.int64)
    pos[idx] = np.arange(len(idx))
    R_, C_, V_ = [], [], []
    for start, R, t in lp.terms_of.get(blk.name, ()):
        r, c, v = term_triplets(t, R, (mask, idx))
        R_.append(r + start)
        C_.append(pos[c])
        V_.append(v)
    rows = np.concatenate(R_) if R_ else np.zeros(0, np.int64)
    cols = np.concatenate(C_) if C_ else np.zeros(0, np.int64)
    vals = np.concatenate(V_) if V_ else np.zeros(0)
    key = cols * lp.nrow + rows
    o = np.argsort(key, kind='stable')
    key, vals = key[o], vals[o]
    first = np.ones(len(key), bool)
    first[1:] = key[1:] != key[:-1]
    slot = np.cumsum(first) - 1
    data = np.bincount(slot, vals, minlength=int(first.sum()))
    uk = key[first]
    indptr = np.zeros(len(idx) + 1, np.int64)
    np.cumsum(np.bincount(uk // lp.nrow, minlength=len(idx)), out=indptr[1:])
    return indptr, (uk % lp.nrow).astype(np.int32), data


def select_cols(lp, cols):
    """CSC arrays of the compiled matrix restricted to columns ``cols``."""
    ip = lp.A_indptr
    ln = ip[cols + 1] - ip[cols]
    indptr = np.concatenate([[0], np.cumsum(ln)])
    src = np.repeat(ip[cols] - indptr[:-1], ln) + np.arange(indptr[-1])
    return indptr, lp.A_indices[src], lp.A_data[src]


def objective_vector(m):
    """Objective coefficients of the user blocks (block starts as compile_model assigns them)."""
    start = 0
    for b in m.blocks.values():
        b.start = start
        start += b.n
    cost = np.zeros(start)
    for e in m.obj_terms.values():
        p = e.parts[SCALAR] if SCALAR in e.parts else e.one()
        for t in p.terms:
            _, c, v = t.triplets(p.R)
            cost += np.bincount(c + t.blk.start, v, minlength=start)
    cost *= m.sense
    for blk, w in m.tb:
        cost[blk.start:blk.start + blk.n] += w
    return cost


def start_masks(m, blocks, warm):
    c0 = None
    masks = {}
    if warm is not None:
        objective_vector(m)                        # assigns block starts
    for blk, spec in blocks.items():
        a = np.zeros(blk.n, bool)
        if warm is not None:
            wc = warm['cols']
            a[wc[(wc >= blk.start) & (wc < blk.start + blk.n)] - blk.start] = True
        else:
            score = spec.get('score')
            if score is None:
                c0 = objective_vector(m) if c0 is None else c0
                score = c0[blk.start:blk.start + blk.n]
            a[np.argsort(score, kind='stable')[:spec.get('k0', 300)]] = True
            if spec.get('always') is not None:
                a |= np.asarray(spec['always'], bool)
        masks[blk] = a
    return masks


def price_round(lp, blocks, masks, cost, y, tol):
    picks = []
    for blk, a in masks.items():
        d = reduced_costs(lp, blk, cost, y)
        d[a] = 0.0
        neg = np.nonzero(d < -tol)[0]
        if len(neg):
            addn = blocks[blk].get('add') or max(blocks[blk].get('k0', 300) // 2, 50)
            pk = np.sort(neg[np.argsort(d[neg], kind='stable')[:addn]])
            a[pk] = True
            picks.append((blk, pk))
    return picks


def column_generation(m, blocks, *, options=None, max_rounds=30, tol=1e-9, time_limit=60.0,
                      basis=None, timings=None, warm=None, carry=None):
    """Exact LP by pricing.  ``blocks``: {Block: dict(k0, score, always, add)}.
    ``carry``: callable(masks) adding an earlier decision's active columns (by identity) and
    returning callable(lp, cols) -> starting basis (Session).
    Returns (LP, HighsResult over all columns, info)."""
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
    masks = start_masks(m, blocks, warm)
    basis_fn = carry(masks) if carry is not None else None
    lp = compile_model(m, active=masks)
    T['compile'] = time.perf_counter() - t0
    t1 = time.perf_counter()
    cost = lp.cost + lp.tb
    keep = np.ones(lp.ncol, bool)
    for blk, a in masks.items():
        keep[blk.start:blk.start + blk.n] = a
    cols = np.nonzero(keep)[0]
    if warm is not None:
        if lp.ncol != warm['ncol'] or lp.nrow != warm['nrow']:
            raise ValueError('warm start from a model of another shape')
        cols, basis = warm['cols'], warm['basis']
    elif basis_fn is not None:
        basis = basis_fn(lp, cols)
    r = highs_run(cost[cols], lp.col_lb[cols], lp.col_ub[cols], lp.row_lo, lp.row_hi,
                  select_cols(lp, cols), options=options, keep=True, time_limit=time_limit,
                  basis=basis)
    h = r.highs
    rounds = [(len(cols), r.status, r.iters['simplex'], r.time)]
    t_price = 0.0
    while r.status == 'Optimal' and len(rounds) < max_rounds:
        tp = time.perf_counter()
        picks = price_round(lp, blocks, masks, cost, np.asarray(h.getSolution().row_dual), tol)
        for blk, pk in picks:
            ip, ix, dv = columns(lp, blk, pk)
            g = blk.start + pk
            h.addCols(len(pk), clip(cost[g]), clip(lp.col_lb[g]), clip(lp.col_ub[g]),
                      int(ip[-1]), ip[:-1].astype(np.int32), ix, dv)
            cols = np.concatenate([cols, g])
        t_price += time.perf_counter() - tp
        if not picks:
            break
        t2 = time.perf_counter()
        h.run()
        r.status = h.modelStatusToString(h.getModelStatus())
        rounds.append((len(cols), r.status, h.getInfo().simplex_iteration_count,
                       time.perf_counter() - t2))
    out = _expand(h, lp, cols, rounds)
    T['solve'] = time.perf_counter() - t1
    return lp, out, dict(rounds=len(rounds), active=int(len(cols)), price_time=t_price,
                         detail=rounds, warm=dict(cols=cols, basis=h.getBasis(),
                                                  ncol=lp.ncol, nrow=lp.nrow))


def _expand(h, lp, cols, rounds):
    sol = h.getSolution()
    out = HighsResult()
    out.status = rounds[-1][1]
    out.x = np.zeros(lp.ncol)
    out.x[cols] = np.asarray(sol.col_value)
    out.col_dual = np.zeros(lp.ncol)
    out.col_dual[cols] = np.asarray(sol.col_dual)
    out.row_act = np.asarray(sol.row_value)
    out.row_dual = np.asarray(sol.row_dual)
    out.obj = h.getInfo().objective_function_value
    out.time = sum(z[3] for z in rounds)
    out.iters = dict(simplex=sum(z[2] for z in rounds), ipm=0)
    out.highs = h
    out.basis = None
    out.cols = cols                          # the HiGHS columns' indices in the full LP
    return out
