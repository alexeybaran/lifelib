"""almopt.lp -- compile a Model to arrays (every row and column named) and run HiGHS.

* ``compile_model(m, active=None, cache=None) -> LP``: column blocks in declaration order (plus
  slack blocks of soft groups), row groups in declaration order, one CSC matrix.  ``cache``
  (a ``Structure`` of an earlier compile with the same triplet pattern) turns the assembly into
  one ``bincount``.
* ``highs_run(...)`` / ``Solver``: one HiGHS instance, kept between solves in update mode.
"""
import time

import highspy
import numpy as np

from .errors import NonLinearError, ShapeError
from .expr import INF, SCALAR, Block, Part, Attr, ROWS, is_data, data_for
from .index import Table, Column

_HINF = highspy.kHighsInf
DEFAULT_OPTIONS = dict(solver='simplex', presolve='off', threads=1, random_seed=0)


def clip(a):
    a = np.array(a, float, copy=True)
    a[a == np.inf] = _HINF
    a[a == -np.inf] = -_HINF
    return a


_clip = clip


# ============================================================================ the LP

class LP:
    """The compiled model: arrays and name maps.  ``cost`` excludes the tie-break (``tb``)."""

    def __init__(self, m):
        self.m = m
        self.blocks = []          # Blocks in column order (user blocks, then slack blocks)
        self.groups = []          # ConGroups in row order
        self.ncol = self.nrow = 0

    @staticmethod
    def _find(items, i):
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
        lab = self.m.decode(g.part.space, g.part.codes[i - g.start])
        return f'{g.name}[{lab}]' if lab != '' else g.name

    def col_name(self, j):
        b = self._find(self.blocks, j)
        lab = label_of(self.m, b.ix, j - b.start)
        return f'{b.name}[{lab}]' if lab != '' else b.name

    def group_rows(self, name):
        g = self.m.cons[name]
        return g.start, g.start + g.R

    @property
    def nnz(self):
        return int(self.A_indptr[-1])


def label_of(m, ix, r):
    if ix.space == SCALAR:
        return ''
    if ix.key is None:
        return ix.row_text(r)
    return m.decode(ix.space, ix.codes[r])


def resolve_bound(v, ix, n, m=None):
    if is_data(v) and not (isinstance(v, Column) and v.index is None):
        v = data_for(v, Part(ix.space, ROWS, ix.codes, ix, None, [], None), m,
                     f'bound of {ix.name!r}')
    elif isinstance(v, dict):
        from .expr import Expr, KEYED
        p = Part(ix.space, KEYED if ix.keyed else ROWS, ix.codes, ix, None, [], np.zeros(n))
        q = Expr(m, {ix.space: p})._dict_data(v).one()
        if q.default is not None:
            q = q.with_labels(ix.codes)
        pos = np.searchsorted(q.codes, ix.codes)
        if len(q.codes) < n or not np.array_equal(q.codes[np.minimum(pos, len(q.codes) - 1)],
                                                  ix.codes):
            raise ShapeError(f'bound of {ix.name!r}: the dict has no value for some rows; '
                             f'give every key or use a defaultdict')
        v = q.const[pos]
    return np.broadcast_to(np.asarray(v, float), (n,))


def term_triplets(t, R, act):
    """Triplets of a term, restricted to the active columns of its block (``act`` = (mask,
    idx) or None for all)."""
    if act is None:
        return t.triplets(R)
    mask, idx = act
    if t.kind == 'map':
        col = t.cols(R)
        ok = (col >= 0) & (t.b != 0.0)
        ok[ok] = mask[col[ok]]
        r = np.nonzero(ok)[0]
        return r, col[r], t.b[r]
    if t.kind == 'coo':
        ok = mask[t.b]
        return t.a[ok], t.b[ok], t.c[ok]
    sub = t.a[:, idx]
    r, c = np.nonzero(sub)
    return r, idx[c], sub[r, c]


# ============================================================================ assembly

def column_major_order(rows, cols, nrow, ncol):
    """Stable permutation sorting triplets by (column, row): two counting sorts (O(E), C)."""
    E = len(rows)
    try:
        from scipy.sparse import _sparsetools as st
    except ImportError:                                      # pragma: no cover
        return np.argsort(cols * max(nrow, 1) + rows, kind='stable')
    idx = np.arange(E, dtype=np.float64)
    p1, j1, x1 = np.empty(nrow + 1, np.int64), np.empty(E, np.int64), np.empty(E)
    st.coo_tocsr(nrow, ncol, E, rows, cols, idx, p1, j1, x1)           # by row
    o1 = x1.astype(np.int64)
    p2, j2, x2 = np.empty(ncol + 1, np.int64), np.empty(E, np.int64), np.empty(E)
    st.coo_tocsr(ncol, nrow, E, cols[o1], rows[o1], x1, p2, j2, x2)    # then by column
    return x2.astype(np.int64)


class Structure:
    """The CSC pattern of a triplet list, reused when a later compile has the same triplets
    (same rows and columns in the same order): the values are then one bincount.  The
    permutation is computed lazily, on the first reuse, so a pattern seen once costs nothing."""
    __slots__ = ('rows', 'cols', 'shape', 'pos', 'indptr', 'indices')

    def __init__(self, rows, cols, shape):
        self.rows, self.cols, self.shape = rows, cols, shape
        self.pos = None

    def _ensure(self):
        nrow, ncol = self.shape
        order = column_major_order(self.rows, self.cols, nrow, ncol)
        r, c = self.rows[order], self.cols[order]
        first = np.ones(len(r), bool)
        first[1:] = (r[1:] != r[:-1]) | (c[1:] != c[:-1])
        pos = np.empty(len(r), np.int64)
        pos[order] = np.cumsum(first) - 1
        self.pos = pos
        self.indices = r[first].astype(np.int32)
        self.indptr = np.zeros(ncol + 1, np.int64)
        np.cumsum(np.bincount(c[first], minlength=ncol), out=self.indptr[1:])

    def matches(self, rows, cols, shape):
        return (shape == self.shape and len(rows) == len(self.rows)
                and np.array_equal(rows, self.rows) and np.array_equal(cols, self.cols))

    def values(self, vals):
        if self.pos is None:
            self._ensure()
        return np.bincount(self.pos, vals, minlength=len(self.indices))


def _columns(m, lp):
    start = 0
    for b in m.blocks.values():
        b.start = start
        start += b.n
        lp.blocks.append(b)
    for g in m.cons.values():
        g.slack = (None, None)
        if g.soft is None:
            continue
        ix = Table(g.name, g.R)
        ix.space, ix.codes, ix.key = g.part.space, g.part.codes, ()
        sb = []
        for side, bnd in (('under', g.lo), ('over', g.hi)):
            if not np.any(np.isfinite(bnd)):
                sb.append(None)
                continue
            band = INF if g.band is None else g.band
            blk = Block(f'{g.name}.{side}', ix, 0.0, np.where(np.isfinite(bnd), band, 0.0))
            blk.start, start = start, start + g.R
            lp.blocks.append(blk)
            sb.append(blk)
        g.slack = tuple(sb)
    lp.ncol = start
    lb, ub = np.empty(start), np.empty(start)
    for b in lp.blocks:
        lb[b.start:b.start + b.n] = resolve_bound(b.lb, b.ix, b.n, m)
        ub[b.start:b.start + b.n] = resolve_bound(b.ub, b.ix, b.n, m)
    lp.col_lb, lp.col_ub = lb, ub
    lp.integrality = None
    if any(b.integer for b in lp.blocks):
        it = np.zeros(start, np.int32)
        for b in lp.blocks:
            if b.integer:
                it[b.start:b.start + b.n] = 1
        lp.integrality = it


def _rows(m, lp, acts):
    R_, C_, V_, lo_l, hi_l = [], [], [], [], []
    rs = 0
    terms_of = {}
    for g in m.cons.values():
        g.start = rs
        R = g.R
        for t in g.part.terms:
            r, c, v = term_triplets(t, R, acts.get(t.blk.name))
            R_.append(r + rs)
            C_.append(c + t.blk.start)
            V_.append(v)
            terms_of.setdefault(t.blk.name, []).append((rs, R, t))
        for blk, sgn in zip(g.slack, (1.0, -1.0)):
            if blk is not None:
                R_.append(np.arange(rs, rs + R))
                C_.append(np.arange(blk.start, blk.start + R))
                V_.append(np.full(R, sgn))
        lo_l.append(g.lo)
        hi_l.append(g.hi)
        rs += R
        lp.groups.append(g)
    lp.nrow = rs
    lp.terms_of = terms_of
    lp.row_lo = np.concatenate(lo_l) if lo_l else np.zeros(0)
    lp.row_hi = np.concatenate(hi_l) if hi_l else np.zeros(0)
    cat = lambda L, dt: np.concatenate(L).astype(dt, copy=False) if L else np.zeros(0, dt)
    return cat(R_, np.int64), cat(C_, np.int64), cat(V_, float)


def _objective(m, lp):
    n = lp.ncol
    cost = np.zeros(n)
    lp.obj_const, lp.obj_vec = {}, {}
    for k, e in m.obj_terms.items():
        p = e.parts[SCALAR] if SCALAR in e.parts else e.one()
        ck = np.zeros(n)
        for t in p.terms:
            _, c, v = t.triplets(p.R)
            ck += np.bincount(c + t.blk.start, v, minlength=n)
        lp.obj_vec[k] = ck
        lp.obj_const[k] = float(p.const.sum())
        cost += ck
    cost *= m.sense
    for g in m.cons.values():
        for blk in g.slack:
            if blk is not None:
                cost[blk.start:blk.start + blk.n] += 0.0 if g.tier is not None else g.soft
    tb = np.zeros(n)
    for blk, w in m.tb:
        tb[blk.start:blk.start + blk.n] += w
    lp.cost, lp.tb = cost, tb


def compile_model(m, active=None, cache=None, keep_structure=False):
    """``active``: {Block: bool mask} -- only those columns of the block get coefficients
    (column pricing adds the others later from the terms).  ``cache``: an earlier
    ``Structure`` to reuse when the triplet pattern is unchanged; ``keep_structure``: build
    one for the next call (update mode).  Otherwise scipy's counting sort assembles the CSC
    (cheaper for a one-off compile)."""
    t0 = time.perf_counter()
    lp = LP(m)
    acts = {} if active is None else {b.name: (np.asarray(mk, bool), np.nonzero(mk)[0])
                                      for b, mk in active.items()}
    _columns(m, lp)
    rows, cols, vals = _rows(m, lp, acts)
    shape = (lp.nrow, lp.ncol)
    lp.reused = cache is not None and cache.matches(rows, cols, shape)
    if lp.reused:
        lp.structure = cache
        lp.A_data = cache.values(vals)
        lp.A_indptr, lp.A_indices = cache.indptr, cache.indices
    else:
        import scipy.sparse as sp
        A = sp.csc_matrix((vals, (rows, cols)), shape=shape)
        A.sum_duplicates()
        lp.structure = Structure(rows, cols, shape) if keep_structure else None
        lp.A_indptr, lp.A_indices, lp.A_data = A.indptr, A.indices.astype(np.int32), A.data
    lp.active = acts
    _objective(m, lp)
    check_epigraphs(m, lp)
    lp.compile_time = time.perf_counter() - t0
    return lp


def csc(lp):
    import scipy.sparse as sp
    return sp.csc_matrix((lp.A_data, lp.A_indices, lp.A_indptr), shape=(lp.nrow, lp.ncol))


def check_epigraphs(m, lp, tol=0.0):
    """Epigraph columns (max, abs, pwl) may only be pushed down: positive objective weight
    under minimisation, and outside their defining rows only on the <= side."""
    epi = [b for b in lp.blocks if b.push is not None]
    if not epi:
        return
    defining = np.zeros(lp.nrow, bool)
    for g in lp.groups:
        if g.epi is not None:
            defining[g.start:g.start + g.R] = True
    for b in epi:
        s, e = b.start, b.start + b.n
        if np.any(lp.cost[s:e] < -tol):
            raise NonLinearError(f'{b.origin} {b.name!r} is maximised (or minimised with a '
                                 f'negative weight): max/abs/pwl are convex and may only be '
                                 f'minimised or bounded above')
        r = lp.A_indices[lp.A_indptr[s]:lp.A_indptr[e]]
        v = lp.A_data[lp.A_indptr[s]:lp.A_indptr[e]]
        ok = defining[r] | ((v > 0) & np.isneginf(lp.row_lo[r])) | \
            ((v < 0) & np.isposinf(lp.row_hi[r])) | (v == 0)
        if not ok.all():
            i = int(r[np.argmin(ok)])
            raise NonLinearError(f'{b.origin} {b.name!r} appears in {lp.row_name(i)} where it '
                                 f'would have to be pushed up; |x| >= b, max(x) >= b or == '
                                 f'need integers')


# ============================================================================ HiGHS

class HighsResult:
    __slots__ = ('status', 'x', 'row_act', 'row_dual', 'col_dual', 'obj', 'iters', 'time',
                 'highs', 'basis', 'pass_time', 'fill_time')


def new_highs(options=None):
    h = highspy.Highs()
    h.setOptionValue('output_flag', False)
    opts = dict(DEFAULT_OPTIONS)
    opts.update(options or {})
    for k, v in opts.items():
        h.setOptionValue(k, v)
    return h


def pass_model(h, cost, lb, ub, rlo, rhi, indptr, indices, data, integrality=None):
    n = len(cost)
    st = h.passModel(int(n), int(len(rlo)), int(indptr[-1]), 1, 1, 0.0, clip(cost), clip(lb),
                     clip(ub), clip(rlo), clip(rhi), np.asarray(indptr[:-1], np.int32),
                     np.asarray(indices, np.int32), np.asarray(data, float),
                     np.zeros(n, np.int32) if integrality is None else integrality)
    if st == highspy.HighsStatus.kError:
        raise RuntimeError('HiGHS rejected the model')


def run(h, shape, keep=False):
    t0 = time.perf_counter()
    st = h.run()
    if st == highspy.HighsStatus.kError and h.getModelStatus() == highspy.HighsModelStatus.kNotset:
        # HiGHS fixes its thread scheduler per process at the first run; when another component
        # (e.g. real PuLP in the same process) started it with another thread count, threads=1
        # is refused.  0 uses the existing scheduler; the (serial) dual simplex is unchanged.
        h.setOptionValue('threads', 0)
        h.run()
    r = HighsResult()
    r.time = time.perf_counter() - t0
    r.status = h.modelStatusToString(h.getModelStatus())
    t1 = time.perf_counter()
    fill(r, h, shape)
    r.fill_time = time.perf_counter() - t1
    r.pass_time = 0.0
    r.highs = h if keep else None
    r.basis = h.getBasis() if keep else None
    return r


def highs_run(cost, lb, ub, rlo, rhi, A, *, options=None, keep=False, basis=None,
              time_limit=60.0, h=None, integrality=None):
    """One LP on a fresh (or given) HiGHS instance; ``A`` a scipy CSC or (indptr, indices,
    data)."""
    h = h or new_highs(options)
    h.setOptionValue('time_limit', float(time_limit))
    indptr, indices, data = (A.indptr, A.indices, A.data) if hasattr(A, 'indptr') else A
    t0 = time.perf_counter()
    pass_model(h, cost, lb, ub, rlo, rhi, indptr, indices, data, integrality)
    if basis is not None:
        h.setBasis(basis)
    t_pass = time.perf_counter() - t0
    r = run(h, (len(rlo), len(cost)), keep)
    r.pass_time = t_pass
    return r


def fill(r, h, shape):
    sol = h.getSolution()
    info = h.getInfo()
    mrow, n = shape
    r.x = np.asarray(sol.col_value) if sol.value_valid else np.zeros(n)
    r.row_act = np.asarray(sol.row_value) if sol.value_valid else np.zeros(mrow)
    r.row_dual = np.asarray(sol.row_dual) if sol.dual_valid else np.zeros(mrow)
    r.col_dual = np.asarray(sol.col_dual) if sol.dual_valid else np.zeros(n)
    r.obj = info.objective_function_value
    r.iters = dict(simplex=info.simplex_iteration_count, ipm=info.ipm_iteration_count)


def lp_run(lp, *, options=None, keep=False, basis=None, time_limit=60.0, lb=None, ub=None,
           cost=None, h=None):
    """Solve a compiled LP (optionally with other column bounds / costs)."""
    return highs_run(lp.cost + lp.tb if cost is None else cost,
                     lp.col_lb if lb is None else lb, lp.col_ub if ub is None else ub,
                     lp.row_lo, lp.row_hi, (lp.A_indptr, lp.A_indices, lp.A_data),
                     options=options, keep=keep, basis=basis, time_limit=time_limit, h=h,
                     integrality=getattr(lp, 'integrality', None))
