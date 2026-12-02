"""almopt.param -- the parametric fast path: compile once, then update only numbers.

    s = ParamSession(build, declare={'held': ('q', 'free'), 'ccys': ('cash0',), '': ('base',)})
    sol = s.solve(data)        # first call: record + full-rebuild check + cold solve
    sol = s.solve(data2)       # later: write the changed numbers into HiGHS, re-solve warm

On the first call (and whenever the structure changes) the model is built once in *recording*
mode: every declared input -- attributes of the data's Index objects (``'held': ('q',)``) and
numeric fields of the data object itself (``'': ('base',)``) -- enters the algebra as a value
that carries its sparse Jacobian (``almopt.lin``), so the compiled LP stores, for every matrix
coefficient, cost, column bound and row bound, exactly how it depends on the declared inputs.
A later call reads the declared inputs from the new data, forms ``LP = LP0 + J (theta - theta0)``
(a few sparse products), writes the numbers into the kept HiGHS instance and re-solves from
the previous basis -- no expression building, no compilation.

Guards (the stale-parameter hazard):

* first recording: the recorded LP is compared with a full ordinary build on the same data;
* every call: the structure (index sizes and labels) and every **undeclared** input (all other
  attributes of every Index in the data, all other numeric fields) are compared with the
  recording; on a difference the call is rebuilt and solved cold, and the model is recorded
  again only when the next call has the same structure and inputs (a structure that changes
  every call is never recorded); ``strict=True`` raises ``StructureChanged`` for an undeclared
  value change instead;
* raw access to a declared attribute in model code (``D.held['q']``) yields the tracked value,
  never a frozen copy;
* ``check_every=N``: every N-th call is also rebuilt in full and compared (debug setting).

A declared input that multiplies another declared input (bilinear) cannot be updated linearly:
the recording raises ``NonLinearError``, which names the operation; the session then rebuilds
every call (reported in ``stats['not_linear']``).
"""
import copy
import time

import numpy as np
import scipy.sparse as sp

from . import model as _model
from .errors import StructureChanged, NonLinearError
from .expr import Attr, Part, ROWS, SCALAR, INF
from .index import Index
from .lin import Params, Lin, rec, val, asf, bcast, segsum, concat
from .lp import LP, Structure, check_epigraphs, compile_model, new_highs, pass_model, run, clip
from .solve import Solution, outcome


# ============================================================================ data access

def _fields(data):
    return vars(data) if hasattr(data, '__dict__') else dict(data)


def _indexes(data):
    return {k: v for k, v in _fields(data).items() if isinstance(v, Index)}


def _numbers(data):
    out = {}
    for k, v in _fields(data).items():
        if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
            out[k] = np.asarray(float(v))
        elif isinstance(v, np.ndarray) and v.dtype.kind in 'biuf':
            out[k] = v
    return out


def declared_values(data, declare):
    vals = {}
    ixs, nums = _indexes(data), _numbers(data)
    for name, attrs in declare.items():
        for a in attrs:
            vals[(name, a)] = nums[a] if name == '' else ixs[name].attrs[a]
    return vals


class Snapshot:
    """Structure and undeclared inputs of the data at recording time."""

    def __init__(self, data, declare):
        self.struct = {k: (ix.n, ix.codes.copy()) for k, ix in _indexes(data).items()}
        self.fixed = {}
        for k, ix in _indexes(data).items():
            dec = set(declare.get(k, ()))
            for a, v in ix.attrs.items():
                if a not in dec:
                    self.fixed[(k, a)] = np.array(v, copy=True)
        dec = set(declare.get('', ()))
        for k, v in _numbers(data).items():
            if k not in dec:
                self.fixed[('', k)] = np.array(v, copy=True)

    def differs(self, data):
        """None, or ('structure' | 'undeclared', [names])."""
        ixs = _indexes(data)
        bad = [k for k, (n, codes) in self.struct.items()
               if k not in ixs or ixs[k].n != n or not np.array_equal(ixs[k].codes, codes)]
        if bad or set(ixs) != set(self.struct):
            return 'structure', bad or sorted(set(ixs) ^ set(self.struct))
        nums = _numbers(data)
        bad = []
        for (k, a), v in self.fixed.items():
            cur = nums.get(a) if k == '' else ixs[k].attrs.get(a)
            if cur is None or cur.shape != v.shape or not np.array_equal(cur, v):
                bad.append(f'{k}.{a}' if k else a)
        return ('undeclared', bad) if bad else None


# ============================================================================ recording compile

def _bound(v, ix, n, m):
    if isinstance(v, Attr):
        v = v.resolve(Part(ix.space, ROWS, ix.codes, ix, None, [], None), m)
    return bcast(asf(v), n)


def compile_record(m):
    """compile_model for a model built in recording mode: numbers at theta0 in an ordinary
    LP, plus ``lp.lin`` = their Lin forms (value + Jacobian)."""
    from .lp import _columns as _  # noqa: F401  (same block/slack layout as compile_model)
    from .expr import Block
    lp = LP(m)
    start, lbs, ubs = 0, [], []
    for b in m.blocks.values():
        b.start, start = start, start + b.n
        lp.blocks.append(b)
        lbs.append(_bound(b.lb, b.ix, b.n, m))
        ubs.append(_bound(b.ub, b.ix, b.n, m))
    for g in m.cons.values():
        g.slack = (None, None)
        if g.soft is None:
            continue
        ix = Index(g.name, g.R)
        ix.space, ix.codes, ix.key = g.part.space, g.part.codes, ()
        sb = []
        for side, bnd in (('under', g.lo), ('over', g.hi)):
            fin = np.isfinite(rec(bnd))
            if not fin.any():
                sb.append(None)
                continue
            band = INF if g.band is None else g.band
            ub = bcast(band, g.R) * fin.astype(float) if isinstance(band, Lin) else \
                np.where(fin, band, 0.0)
            blk = Block(f'{g.name}.{side}', ix, 0.0, ub)
            blk.start, start = start, start + g.R
            lp.blocks.append(blk)
            lbs.append(np.zeros(g.R))
            ubs.append(bcast(ub, g.R))
            sb.append(blk)
        g.slack = tuple(sb)
    lp.ncol = start
    R_, C_, V_, lo_l, hi_l = [], [], [], [], []
    rs = 0
    lp.terms_of = {}
    for g in m.cons.values():
        g.start = rs
        for t in g.part.terms:
            r, c, v = t.triplets(g.R)
            R_.append(r + rs)
            C_.append(c + t.blk.start)
            V_.append(v)
        for blk, sgn in zip(g.slack, (1.0, -1.0)):
            if blk is not None:
                R_.append(np.arange(rs, rs + g.R))
                C_.append(np.arange(blk.start, blk.start + g.R))
                V_.append(np.full(g.R, sgn))
        lo_l.append(bcast(g.lo, g.R))
        hi_l.append(bcast(g.hi, g.R))
        rs += g.R
        lp.groups.append(g)
    lp.nrow = rs
    rows = np.concatenate(R_).astype(np.int64) if R_ else np.zeros(0, np.int64)
    cols = np.concatenate(C_).astype(np.int64) if C_ else np.zeros(0, np.int64)
    vals = concat([asf(v).reshape(-1) if not isinstance(v, Lin) else v.reshape(-1)
                   for v in V_]) if V_ else np.zeros(0)
    st = Structure(rows, cols, (lp.nrow, lp.ncol))
    st._ensure()
    lin = dict(A=segsum(st.pos, vals, len(st.indices)), lb=concat(lbs), ub=concat(ubs),
               lo=concat(lo_l), hi=concat(hi_l))
    lp.A_indptr, lp.A_indices = st.indptr, st.indices
    n = lp.ncol
    cost = np.zeros(n)
    lin['obj_vec'], lin['obj_const'] = {}, {}
    for k, e in m.obj_terms.items():
        p = e.parts[SCALAR] if SCALAR in e.parts else e.one()
        ck = np.zeros(n)
        for t in p.terms:
            _, c, v = t.triplets(p.R)
            ck = ck + segsum(np.asarray(c) + t.blk.start, v, n)
        lin['obj_vec'][k] = ck
        lin['obj_const'][k] = p.const.sum() if isinstance(p.const, Lin) else float(p.const.sum())
        cost = cost + ck
    cost = cost * m.sense
    pen = np.zeros(n)
    for g in m.cons.values():
        for blk in g.slack:
            if blk is not None:
                pen[blk.start:blk.start + blk.n] += 0.0 if g.tier is not None else rec(g.soft)
    lin['cost'] = cost + pen
    tb = np.zeros(n)
    for blk, w in m.tb:
        tb[blk.start:blk.start + blk.n] += w
    lp.tb = tb
    lp.lin = lin
    lp.reused, lp.structure, lp.active = False, st, {}
    set_numbers(lp)
    check_epigraphs(m, lp)
    return lp


def set_numbers(lp):
    """The LP's arrays at the current inputs."""
    L = lp.lin
    lp.A_data = np.asarray(val(L['A']), float)
    lp.col_lb, lp.col_ub = np.asarray(val(L['lb']), float), np.asarray(val(L['ub']), float)
    lp.row_lo, lp.row_hi = np.asarray(val(L['lo']), float), np.asarray(val(L['hi']), float)
    lp.cost = np.asarray(val(L['cost']), float)
    lp.obj_vec = {k: np.asarray(val(v), float) for k, v in L['obj_vec'].items()}
    lp.obj_const = {k: float(np.asarray(val(v))) for k, v in L['obj_const'].items()}


def lp_difference(a, b, tol=1e-9):
    """Largest scaled difference between two compiled LPs of the same shape, and where."""
    if (a.nrow, a.ncol) != (b.nrow, b.ncol):
        return np.inf, f'shape {(a.nrow, a.ncol)} vs {(b.nrow, b.ncol)}'
    from .lp import csc
    D = (csc(a) - csc(b)).tocoo()
    worst, where = 0.0, ''
    if D.nnz:
        k = int(np.argmax(np.abs(D.data)))
        worst, where = float(abs(D.data[k])), f'matrix at {a.row_name(int(D.row[k]))}, ' \
                                                f'{a.col_name(int(D.col[k]))}'
    for name, x, y, rows in (('cost', a.cost + a.tb, b.cost + b.tb, False),
                             ('lower bound', a.col_lb, b.col_lb, False),
                             ('upper bound', a.col_ub, b.col_ub, False),
                             ('row lower bound', a.row_lo, b.row_lo, True),
                             ('row upper bound', a.row_hi, b.row_hi, True)):
        fin = np.isfinite(x) | np.isfinite(y)
        with np.errstate(invalid='ignore'):
            d = np.where(fin & (x != y), np.abs(np.nan_to_num(x - y, nan=np.inf)), 0.0) / \
                (1.0 + np.where(np.isfinite(y), np.abs(y), 0.0))
        if d.size and d.max() > worst:
            i = int(np.argmax(d))
            worst, where = float(d[i]), f'{name} of {a.row_name(i) if rows else a.col_name(i)}'
    return worst, where


# ============================================================================ the session

class ParamSession:
    """Repeated solves with the same structure; only declared inputs change (see module
    docstring).  ``build(data) -> Model``."""

    def __init__(self, build, declare, *, check_every=0, options=None, time_limit=60.0,
                 strict=False, explain=True, tol=1e-9):
        self.build, self.declare = build, {k: tuple(v) for k, v in declare.items()}
        self.check_every, self.options, self.time_limit = check_every, options, time_limit
        self.strict, self.explain, self.tol = strict, explain, tol
        self.m = self.lp = self.h = self.basis = self.ps = self.snap = self.pending = None
        self.calls = 0
        self.stats = dict(record=0, update=0, checked=0, rebuild_reasons=[], not_linear=0,
                          rebuild=0)
        self._linear = True

    # ------------------------------------------------------------------ recording
    def _record(self, data, T):
        t0 = time.perf_counter()
        ps = Params()
        for key, arr in declared_values(data, self.declare).items():
            ps.add(key, arr)
        ps.freeze()
        d = copy.copy(data)
        ixs = _indexes(data)
        for name, attrs in self.declare.items():
            if name == '':
                for a in attrs:
                    setattr(d, a, ps.leaf(('', a)))
            else:
                ixs[name]._rec = {a: ps.leaf((name, a)) for a in attrs}
        _model._RECORDING = True
        try:
            m = self.build(d)
            lp = compile_record(m)
        finally:
            _model._RECORDING = False
            for name in self.declare:
                if name:
                    ixs[name]._rec = None
        T['record'] = time.perf_counter() - t0
        diff, where = lp_difference(lp, self._full(data), self.tol)  # first-call guard
        if diff > self.tol:
            raise StructureChanged(f'the recorded model differs from a full build by {diff:.3g} '
                                   f'({where}): the parametric path cannot be used here')
        self.m, self.lp, self.ps = m, lp, ps
        self.snap = Snapshot(data, self.declare)
        self.h = self.basis = None
        self.stats['record'] += 1
        self.stats['checked'] += 1

    def _full(self, data):
        m = self.build(data)
        return compile_model(m)

    # ------------------------------------------------------------------ solve
    def solve(self, data, timings=None):
        T = timings if timings is not None else {}
        how = 'update'
        if not self._linear:
            return self._rebuild_solve(data, T)
        if self.lp is None and self.pending is None:
            how = 'record'
        elif self.lp is None or self.snap.differs(data) is not None:
            d = None if self.lp is None else self.snap.differs(data)
            if d is not None:
                if d[0] == 'undeclared' and self.strict:
                    raise StructureChanged(f'inputs changed that are not declared: {d[1][:8]}')
                self.stats['rebuild_reasons'].append(d)
            # record again only when the new structure is seen twice in a row: a structure
            # that changes every call is solved cold (recording costs several cold solves)
            if self.pending is not None and self.pending.differs(data) is None:
                how = 'record'
            else:
                self.pending = Snapshot(data, self.declare)
                self.lp = None
                return self._rebuild_solve(data, T)
        try:
            if how == 'record':
                self.pending = None
                self._record(data, T)
        except NonLinearError as e:
            self._linear = False
            self.stats['not_linear'] += 1
            self.stats['why_not_linear'] = str(e)
            return self._rebuild_solve(data, T)
        t1 = time.perf_counter()
        if how == 'update':
            self.ps.set(declared_values(data, self.declare))
            set_numbers(self.lp)
            self.stats['update'] += 1
        T['update'] = time.perf_counter() - t1
        self.calls += 1
        if how == 'update' and self.check_every and self.calls % self.check_every == 0:
            diff, where = lp_difference(self.lp, self._full(data), self.tol)
            self.stats['checked'] += 1
            if diff > self.tol:
                raise StructureChanged(f'parametric update differs from a full rebuild by '
                                       f'{diff:.3g} ({where}): an input it depends on is not '
                                       f'declared')
        t2 = time.perf_counter()
        res = self._run(how)
        T['solve'] = time.perf_counter() - t2
        T['how'] = how
        lp = self.lp
        diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz, iters=res.iters,
                    highs_time=res.time, update=how)
        status, res = outcome(self.m, lp, res, diag, self.options, self.explain)
        sol = Solution(self.m, lp, res, status, 'lp', diag)
        sol.timings = T
        return sol

    def _run(self, how):
        lp = self.lp
        cost = lp.cost + lp.tb
        if self.h is None:
            self.h = new_highs(self.options)
            self.h.setOptionValue('time_limit', float(self.time_limit))
        pass_model(self.h, cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A_indptr,
                   lp.A_indices, lp.A_data)
        if how == 'update' and self.basis is not None:
            self.h.setBasis(self.basis)
        r = run(self.h, (lp.nrow, lp.ncol), keep=True)
        self.basis = self.h.getBasis() if r.status == 'Optimal' else None
        return r

    def _rebuild_solve(self, data, T):
        from .solve import solve_model
        t0 = time.perf_counter()
        m = self.build(data)
        T['build'] = time.perf_counter() - t0
        self.stats['rebuild'] += 1
        sol = solve_model(m, options=self.options, time_limit=self.time_limit, timings=T)
        T['how'] = 'rebuild'
        return sol
