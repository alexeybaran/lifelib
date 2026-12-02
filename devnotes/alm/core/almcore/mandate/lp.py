"""Compile a Model to arrays, solve on HiGHS, report in the model's names.

* ``compile_model(m) -> LP``: column blocks in declaration order (plus slack blocks of soft
  constraints), row groups in declaration order, one CSC matrix built from the terms'
  triplets (duplicates summed), cost vector from the named objective terms, tie-break kept
  separately so the reported objective excludes it.
* ``solve_model(m, method='lp'|'round', pricing=None, **highs_options) -> Solution``.
* ``check_plan(m, values) -> Check``: any plan (e.g. a rule's) against the same named rows.
"""
import time

import highspy
import numpy as np
import scipy.sparse as sp

from .expr import INF, SCALAR, Block, Index

_HINF = highspy.kHighsInf


def _clip(a):
    a = np.array(a, float, copy=True)
    a[a == np.inf] = _HINF
    a[a == -np.inf] = -_HINF
    return a


# ============================================================================ compile

class LP:
    """The compiled model: arrays + name maps.  ``cost`` excludes the tie-break (``tb``)."""

    def __init__(self, m):
        self.m = m
        self.blocks = []          # Blocks in column order (user blocks, then slack blocks)
        self.groups = []          # ConGroups in row order
        self.ncol = self.nrow = 0

    # ------------------------------------------------------------------ names
    def _find(self, items, i):
        lo, hi = 0, len(items)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if items[mid].start <= i:
                lo = mid
            else:
                hi = mid
        return items[lo]

    def row_group(self, i):
        return self._find(self.groups, i)

    def row_name(self, i):
        g = self._find(self.groups, i)
        r = i - g.start
        lab = self.m.decode(g.part.space, g.part.codes[r])
        return f'{g.name}[{lab}]' if lab != '' else g.name

    def col_name(self, j):
        b = self._find(self.blocks, j)
        return f'{b.name}[{label_of(self.m, b.ix, j - b.start)}]'

    def group_rows(self, name):
        g = self.m.cons[name]
        return g.start, g.start + g.R


def label_of(m, ix, r):
    if ix.key is not None:
        return m.decode(ix.space, ix.codes[r])
    if ix.label is None:
        return str(r)
    return str(ix.label(r)) if callable(ix.label) else str(ix.label[r])


def _bound(v, ix, n):
    from .expr import Attr, Part
    if isinstance(v, Attr):
        v = v.resolve(Part(ix.space, ix.codes, ix, None, [], np.zeros(n)), None)
    return np.broadcast_to(np.asarray(v, float), (n,))


def _term_triplets(t, R, act):
    """Triplets of a term, restricted to the active columns of its block (``act`` = (mask,
    idx) or None for all)."""
    if act is None:
        return t.triplets(R)
    mask, idx = act
    if t.kind == 'map':
        if t.a is None:
            ok = mask[:R] & (t.b != 0.0)
            r = np.nonzero(ok)[0]
            return r, r, t.b[r]
        ok = (t.a >= 0) & (t.b != 0.0)
        ok[ok] = mask[t.a[ok]]
        r = np.nonzero(ok)[0]
        return r, t.a[r], t.b[r]
    if t.kind == 'coo':
        ok = mask[t.b]
        return t.a[ok], t.b[ok], t.c[ok]
    sub = t.a[:, idx]
    r, c = np.nonzero(sub)
    return r, idx[c], sub[r, c]


def compile_model(m, active=None):
    """``active``: {Block: bool mask} -- only those columns of the block get coefficients
    (column pricing adds the others later from the terms; nothing is built for them)."""
    t0 = time.perf_counter()
    lp = LP(m)
    acts = {} if active is None else {b.name: (np.asarray(mk, bool), np.nonzero(mk)[0])
                                      for b, mk in active.items()}
    # ------------------------------------------------------------------ columns
    start = 0
    for b in m.blocks.values():
        b.start = start
        start += b.n
        lp.blocks.append(b)
    for g in m.cons.values():
        g.slack = (None, None)
        if g.soft is None:
            continue
        ix = Index(f'{g.name}', g.R, label=(lambda g: lambda r: m.decode(g.part.space,
                                                                          g.part.codes[r]))(g))
        sb = []
        for side, bnd in (('under', g.lo), ('over', g.hi)):
            if np.any(np.isfinite(bnd)):
                ub = np.where(np.isfinite(bnd), INF if g.band is None else g.band, 0.0)
                blk = Block(f'{g.name}.{side}', ix, 0.0, np.broadcast_to(ub, (g.R,)))
                blk.start = start
                start += g.R
                lp.blocks.append(blk)
                sb.append(blk)
            else:
                sb.append(None)
        g.slack = tuple(sb)
    lp.ncol = start
    n = start
    lb = np.empty(n)
    ub = np.empty(n)
    integ = np.zeros(n, np.int32)
    for b in lp.blocks:
        lb[b.start:b.start + b.n] = _bound(b.lb, b.ix, b.n)
        ub[b.start:b.start + b.n] = _bound(b.ub, b.ix, b.n)
        if b.integer:
            integ[b.start:b.start + b.n] = 1
    # ------------------------------------------------------------------ rows
    R_, C_, V_ = [], [], []
    rs = 0
    lo_l, hi_l = [], []
    for g in m.cons.values():
        g.start = rs
        R = g.R
        for t in g.part.terms:
            r, c, v = _term_triplets(t, R, acts.get(t.blk.name))
            R_.append(r + rs)
            C_.append(c + t.blk.start)
            V_.append(v)
        under, over = g.slack
        for blk, sgn in ((under, 1.0), (over, -1.0)):
            if blk is not None:
                R_.append(np.arange(rs, rs + R))
                C_.append(np.arange(blk.start, blk.start + R))
                V_.append(np.full(R, sgn))
        lo_l.append(g.lo)
        hi_l.append(g.hi)
        rs += R
        lp.groups.append(g)
    lp.nrow = rs
    rows = np.concatenate(R_) if R_ else np.zeros(0, np.int64)
    cols = np.concatenate(C_) if C_ else np.zeros(0, np.int64)
    vals = np.concatenate(V_) if V_ else np.zeros(0)
    A = sp.csc_matrix((vals, (rows, cols)), shape=(rs, n))
    A.sum_duplicates()
    lp.terms_of = {}
    for g in m.cons.values():
        for t in g.part.terms:
            lp.terms_of.setdefault(t.blk.name, []).append((g.start, g.R, t))
    lp.active = acts
    # ------------------------------------------------------------------ objective
    cost = np.zeros(n)
    lp.obj_const = {}
    lp.obj_vec = {}
    for k, e in m.obj_terms.items():
        p = e.parts[SCALAR] if SCALAR in e.parts else e._one()
        ck = np.zeros(n)
        for t in p.terms:
            r, c, v = t.triplets(p.R)
            ck += np.bincount(c + t.blk.start, v, minlength=n)
        lp.obj_vec[k] = ck
        lp.obj_const[k] = float(p.const.sum())
        cost += ck
    cost *= m.sense
    for g in m.cons.values():
        under, over = g.slack
        for blk in (under, over):
            if blk is not None:
                cost[blk.start:blk.start + blk.n] += np.broadcast_to(np.asarray(g.soft, float),
                                                                     (blk.n,))
    tb = np.zeros(n)
    for blk, w in m.tb:
        tb[blk.start:blk.start + blk.n] += w
    lp.A, lp.cost, lp.tb = A, cost, tb
    lp.col_lb, lp.col_ub, lp.integrality = lb, ub, integ
    lp.row_lo = np.concatenate(lo_l) if lo_l else np.zeros(0)
    lp.row_hi = np.concatenate(hi_l) if hi_l else np.zeros(0)
    lp.compile_time = time.perf_counter() - t0
    return lp


# ============================================================================ HiGHS

class HighsResult:
    __slots__ = ('status', 'x', 'row_act', 'row_dual', 'col_dual', 'obj', 'iters', 'time',
                 'highs', 'basis')


DEFAULT_OPTIONS = dict(solver='simplex', presolve='off', threads=1, random_seed=0)


def highs_run(cost, lb, ub, rlo, rhi, A, *, options=None, keep=False, basis=None,
              integrality=None, start=None, time_limit=60.0):
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    opts = dict(DEFAULT_OPTIONS)
    opts.update(options or {})
    if integrality is not None and np.any(integrality):
        opts.pop('solver', None)
    for k, v in opts.items():
        h.setOptionValue(k, v)
    h.setOptionValue('time_limit', float(time_limit))
    integ = (np.asarray(integrality, np.int32) if integrality is not None and np.any(integrality)
             else np.zeros(A.shape[1], np.int32))
    st = h.passModel(int(A.shape[1]), int(A.shape[0]), int(A.nnz), 1, 1, 0.0,
                     _clip(cost), _clip(lb), _clip(ub), _clip(rlo), _clip(rhi),
                     A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32),
                     A.data.astype(float), integ)
    if st == highspy.HighsStatus.kError:
        raise RuntimeError('HiGHS rejected the model')
    if basis is not None:
        h.setBasis(basis)
    if start is not None:
        sol = highspy.HighsSolution()
        sol.col_value = list(map(float, start))
        sol.value_valid = True
        h.setSolution(sol)
    t0 = time.perf_counter()
    h.run()
    r = HighsResult()
    r.time = time.perf_counter() - t0
    r.status = h.modelStatusToString(h.getModelStatus())
    _fill(r, h, A.shape)
    r.highs = h if keep else None
    r.basis = h.getBasis() if keep else None
    return r


def _fill(r, h, shape):
    sol = h.getSolution()
    info = h.getInfo()
    m, n = shape
    r.x = np.asarray(sol.col_value) if sol.value_valid else np.zeros(n)
    r.row_act = np.asarray(sol.row_value) if sol.value_valid else np.zeros(m)
    r.row_dual = np.asarray(sol.row_dual) if sol.dual_valid else np.zeros(m)
    r.col_dual = np.asarray(sol.col_dual) if sol.dual_valid else np.zeros(n)
    r.obj = info.objective_function_value
    r.iters = dict(simplex=info.simplex_iteration_count, ipm=info.ipm_iteration_count,
                   mip_nodes=int(info.mip_node_count))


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
    """CSC [nrow x len(idx)] of the block's columns ``idx`` (absolute rows), from the terms."""
    mask = np.zeros(blk.n, bool)
    mask[idx] = True
    pos = np.full(blk.n, -1, np.int64)
    pos[idx] = np.arange(len(idx))
    R_, C_, V_ = [], [], []
    for start, R, t in lp.terms_of.get(blk.name, ()):
        r, c, v = _term_triplets(t, R, (mask, idx))
        R_.append(r + start); C_.append(pos[c]); V_.append(v)
    rows = np.concatenate(R_) if R_ else np.zeros(0, np.int64)
    A = sp.csc_matrix((np.concatenate(V_) if V_ else np.zeros(0),
                       (rows, np.concatenate(C_) if C_ else np.zeros(0, np.int64))),
                      shape=(lp.nrow, len(idx)))
    A.sum_duplicates()
    return A


def objective_vector(m):
    """Objective coefficients of the user blocks (block starts as compile_model assigns them)."""
    start = 0
    for b in m.blocks.values():
        b.start = start
        start += b.n
    cost = np.zeros(start)
    for e in m.obj_terms.values():
        p = e.parts[SCALAR] if SCALAR in e.parts else e._one()
        for t in p.terms:
            r, c, v = t.triplets(p.R)
            cost += np.bincount(c + t.blk.start, v, minlength=start)
    cost *= m.sense
    for blk, w in m.tb:
        cost[blk.start:blk.start + blk.n] += w
    return cost


def column_generation(m, blocks, *, options=None, max_rounds=30, tol=1e-9, time_limit=60.0,
                      basis=None, timings=None, warm=None):
    """Exact LP by pricing.  Compile only the starting columns of each priced block (the k0
    best by ``score``, default the objective coefficient, plus ``always``); solve; price every
    other column of the block from the expression terms (d = c - A^T y); add the most negative
    (at most ``add`` per round, default k0 / 2) to the same HiGHS instance (hot start); repeat
    until none prices in.  Columns never added are never assembled.
    ``blocks``: {Block: dict(k0, score, always, add)}.  ``warm``: the ``info['warm']`` of an
    earlier decision with the same columns (same pool and book, another scenario): start from
    its final column set and basis.  Returns (LP, HighsResult, info)."""
    T = timings if timings is not None else {}
    t0 = time.perf_counter()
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
    r = highs_run(cost[cols], lp.col_lb[cols], lp.col_ub[cols], lp.row_lo, lp.row_hi,
                  lp.A[:, cols], options=options, keep=True, time_limit=time_limit, basis=basis)
    h = r.highs
    rounds = [(len(cols), r.status, r.iters['simplex'], r.time)]
    t_price = 0.0
    while r.status == 'Optimal':
        tp = time.perf_counter()
        y = np.asarray(h.getSolution().row_dual)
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
        if not picks or len(rounds) >= max_rounds:
            t_price += time.perf_counter() - tp
            break
        for blk, pk in picks:
            Ap = columns(lp, blk, pk)
            g = blk.start + pk
            h.addCols(len(pk), _clip(cost[g]), _clip(lp.col_lb[g]), _clip(lp.col_ub[g]),
                      int(Ap.nnz), Ap.indptr[:-1].astype(np.int32), Ap.indices.astype(np.int32),
                      Ap.data.astype(float))
            cols = np.concatenate([cols, g])
        t_price += time.perf_counter() - tp
        t2 = time.perf_counter()
        h.run()
        info = h.getInfo()
        r.status = h.modelStatusToString(h.getModelStatus())
        rounds.append((len(cols), r.status, info.simplex_iteration_count,
                       time.perf_counter() - t2))
    sol = h.getSolution()
    out = HighsResult()
    out.status = r.status
    out.x = np.zeros(lp.ncol)
    out.x[cols] = np.asarray(sol.col_value)
    out.col_dual = np.zeros(lp.ncol)
    out.col_dual[cols] = np.asarray(sol.col_dual)
    out.row_act = np.asarray(sol.row_value)
    out.row_dual = np.asarray(sol.row_dual)
    out.obj = h.getInfo().objective_function_value
    out.time = sum(z[3] for z in rounds)
    out.iters = dict(simplex=sum(z[2] for z in rounds), ipm=0, mip_nodes=0)
    out.highs = h
    out.basis = None
    T['solve'] = time.perf_counter() - t1
    return lp, out, dict(rounds=len(rounds), active=int(len(cols)), price_time=t_price,
                         detail=rounds, warm=dict(cols=cols, basis=h.getBasis(),
                                                  ncol=lp.ncol, nrow=lp.nrow))


# ============================================================================ solution

class Solution:
    """Values by block, objective by named term, binding rows and duals by name."""

    def __init__(self, m, lp, res, status, method, diagnostics):
        self.m, self.lp, self.res = m, lp, res
        self.status, self.method = status, method
        self.x = res.x
        self.diagnostics = diagnostics
        x = self.x
        self.parts = {k: float(v @ x + lp.obj_const[k]) for k, v in lp.obj_vec.items()}
        soft = 0.0
        for g in m.cons.values():
            for blk in g.slack or ():
                if blk is not None:
                    soft += float(np.broadcast_to(np.asarray(g.soft, float), (blk.n,)) @
                                  x[blk.start:blk.start + blk.n])
        if soft:
            self.parts['soft penalties'] = soft
        terms = sum(v for k, v in self.parts.items() if k != 'soft penalties')
        self.objective = terms + m.sense * soft      # in the user's sense (min or max)

    def __getitem__(self, var):
        b = var if isinstance(var, Block) else (self.m.blocks[var] if isinstance(var, str)
                                                else self.m.block(var))
        return self.x[b.start:b.start + b.n]

    def eval(self, expr):
        """Value of an expression at the solution (array; dict by space if stacked)."""
        out = {}
        for k, p in expr.parts.items():
            v = p.const.astype(float).copy()
            for t in p.terms:
                xb = self.x[t.blk.start:t.blk.start + t.blk.n]
                if t.kind == 'map':
                    if t.a is None:
                        v += t.b * xb
                    else:
                        ok = t.a >= 0
                        v[ok] += t.b[ok] * xb[t.a[ok]]
                elif t.kind == 'coo':
                    v += np.bincount(t.a, t.c * xb[t.b], minlength=p.R)
                else:
                    v += t.a @ xb
            out[k] = v
        return next(iter(out.values())) if len(out) == 1 else out

    def row(self, name):
        """Rows of a named group: labels, activity, lo, hi, dual (d objective / d bound)."""
        s, e = self.lp.group_rows(name)
        g = self.m.cons[name]
        return dict(labels=[self.m.decode(g.part.space, c) for c in g.part.codes],
                    activity=self.res.row_act[s:e], lo=self.lp.row_lo[s:e],
                    hi=self.lp.row_hi[s:e], dual=self.m.sense * self.res.row_dual[s:e])

    def binding(self, top=12, tol=1e-9):
        d = self.res.row_dual
        idx = np.argsort(-np.abs(d), kind='stable')[:top]
        out = []
        for i in idx:
            if abs(d[i]) <= tol:
                break
            out.append((self.lp.row_name(int(i)), float(self.m.sense * d[i]),
                        float(self.res.row_act[i]), float(self.lp.row_lo[i]),
                        float(self.lp.row_hi[i])))
        return out

    @property
    def n_binding(self):
        return int(np.sum(np.abs(self.res.row_dual) > 1e-9))

    def soft_use(self, tol=1e-9):
        """[(name[label], side, amount, penalty x amount)] of soft constraints in use."""
        out = []
        for g in self.m.cons.values():
            for side, blk in zip(('under', 'over'), g.slack or ()):
                if blk is None:
                    continue
                v = self.x[blk.start:blk.start + blk.n]
                pen = np.broadcast_to(np.asarray(g.soft, float), (blk.n,))
                for r in np.nonzero(v > tol)[0]:
                    lab = self.m.decode(g.part.space, g.part.codes[r])
                    out.append((f'{g.name}[{lab}]', side, float(v[r]), float(pen[r] * v[r])))
        return out


def solve_model(m, *, method='lp', pricing=None, options=None, time_limit=60.0, explain=True,
                timings=None, basis=None, keep=False, warm=None):
    T = timings if timings is not None else {}
    if pricing and method == 'lp':
        spec = {m.blocks[k] if isinstance(k, str) else m.block(k): v for k, v in pricing.items()}
        lp, res, cg = column_generation(m, spec, options=options, time_limit=time_limit,
                                        basis=basis, timings=T, warm=warm)
        if res.status == 'Optimal':
            diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=int(lp.A.nnz), pricing=cg,
                        iters=res.iters, highs_time=res.time)
            sol = Solution(m, lp, res, 'optimal', method, diag)
            sol.timings = T
            return sol
        # the restricted start was not optimal (e.g. infeasible without columns it lacks;
        # Farkas pricing is not built): solve the full LP instead
        T['pricing_fallback'] = res.status
    t0 = time.perf_counter()
    lp = m.compile()
    T['compile'] = time.perf_counter() - t0
    if method == 'round':
        from .repair import round_and_repair
        return round_and_repair(m, lp, options=options, time_limit=time_limit, timings=T,
                                pricing=pricing)
    cost = lp.cost + lp.tb
    t1 = time.perf_counter()
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=int(lp.A.nnz))
    res = highs_run(cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A, options=options,
                    time_limit=time_limit, basis=basis, keep=keep)
    if res.status not in ('Optimal', 'Infeasible'):
        # CORE-1: dual simplex without presolve can end 'Unknown' (infeasible or unbounded
        # undecided); presolve settles it, and an infeasible model is then relaxed by name
        res = highs_run(cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A,
                        options={**(options or {}), 'presolve': 'on'}, time_limit=time_limit,
                        keep=keep)
        diag['presolve_retry'] = res.status
        if res.status not in ('Optimal', 'Infeasible'):
            res.status = 'Infeasible'        # still undecided: explain it by relaxation
    T['solve'] = time.perf_counter() - t1
    diag.update(iters=res.iters, highs_time=res.time)
    status = 'optimal' if res.status == 'Optimal' else res.status
    if res.status == 'Infeasible' and explain:
        rr, viol = relax(m, lp, options=options)
        diag['relaxation'] = viol
        res = rr
        status = 'relaxed'
    elif res.status != 'Optimal':
        status = 'failed:' + res.status
    sol = Solution(m, lp, res, status, method, diag)
    sol.timings = T
    return sol


# ============================================================================ relaxation, checks

def _elastic(m, lp, fix=None, weight_obj=0.0, options=None):
    """Elastic LP: one non-negative slack per finite row bound, penalty = the group's
    ``relax`` weight x a large factor; ``fix`` = {Block: values} fixes those columns.
    Returns (HighsResult restricted to the model's columns, violations by named row)."""
    A = lp.A
    mrow, n = A.shape
    pen = np.empty(mrow)
    for g in lp.groups:
        pen[g.start:g.start + g.R] = g.relax
    lo, hi = lp.row_lo, lp.row_hi
    rl = np.nonzero(np.isfinite(lo))[0]
    rh = np.nonzero(np.isfinite(hi))[0]
    E = sp.hstack([A, sp.csc_matrix((np.ones(len(rl)), (rl, np.arange(len(rl)))),
                                    shape=(mrow, len(rl))),
                   sp.csc_matrix((-np.ones(len(rh)), (rh, np.arange(len(rh)))),
                                 shape=(mrow, len(rh)))], format='csc')
    big = 1e3 * max(1.0, float(np.abs(lp.cost).max(initial=0.0)))
    lb, ub = lp.col_lb.copy(), lp.col_ub.copy()
    for blk, v in (fix or {}).items():
        lb[blk.start:blk.start + blk.n] = v
        ub[blk.start:blk.start + blk.n] = v
    c = np.concatenate([weight_obj * (lp.cost + lp.tb), big * pen[rl], big * pen[rh]])
    r = highs_run(c, np.concatenate([lb, np.zeros(len(rl) + len(rh))]),
                  np.concatenate([ub, np.full(len(rl) + len(rh), INF)]), lo, hi, E,
                  options=options)
    sl, sh = r.x[n:n + len(rl)], r.x[n + len(rl):]
    viol = [(lp.row_name(int(i)), 'lower', float(v)) for i, v in zip(rl, sl) if v > 1e-9]
    viol += [(lp.row_name(int(i)), 'upper', float(v)) for i, v in zip(rh, sh) if v > 1e-9]
    viol.sort(key=lambda t: -t[2])
    r.x, r.col_dual = r.x[:n], r.col_dual[:n]
    return r, viol


def relax(m, lp, options=None):
    return _elastic(m, lp, weight_obj=1.0, options=options)


class Check:
    """A plan evaluated against the mandate's named rows."""

    def __init__(self, sol, violations, status):
        self.sol, self.violations, self.status = sol, violations, status

    @property
    def objective(self):
        return self.sol.objective

    @property
    def parts(self):
        return self.sol.parts

    def by_group(self):
        out = {}
        for name, side, v in self.violations:
            g = name.split('[')[0]
            out[g] = out.get(g, 0) + 1
        return out

    def __repr__(self):
        return (f'Check(objective={self.objective:.6g}, violated={len(self.violations)} rows '
                f'{self.by_group()})')


def check_plan(m, values, *, options=None):
    """Evaluate a plan: fix the blocks in ``values`` ({name or var: array}), complete the
    other blocks (cash, buffers, slacks) at their most favourable feasible values, and report
    the rows that still cannot hold, by name and amount, with the objective by term."""
    lp = m.compile()
    fix = {}
    for k, v in values.items():
        b = m.blocks[k] if isinstance(k, str) else m.block(k)
        fix[b] = np.broadcast_to(np.asarray(v, float), (b.n,))
    r, viol = _elastic(m, lp, fix=fix, weight_obj=1.0, options=options)
    sol = Solution(m, lp, r, 'checked', 'check', {})
    return Check(sol, viol, r.status)
