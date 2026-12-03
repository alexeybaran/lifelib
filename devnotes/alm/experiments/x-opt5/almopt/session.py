"""almopt.session -- repeated decisions with the same mandate: update in place.

    s = Session(build, mode='warm')          # build(data) -> Model (the mandate's algebra)
    for data in decisions:
        sol = s.solve(data)                 # first call: cold; then updated in place

What is kept between calls, and what is not:

* **Never kept: data.**  Every call runs ``build`` on the new data, so every coefficient,
  bound and right-hand side comes from the new arrays -- there is no parameter that can be
  left stale (the hazard of CVXPY's parametrised form).
* **Kept: structure.**  The CSC pattern (when the new triplets have the same rows and columns
  the assembly is one ``bincount``), the HiGHS instance, the last basis, and the active column
  set of column pricing.  A changed structure (another pool, more held units, a new issuer) is
  detected by comparing the triplet pattern; the basis is then carried over **by label**
  (rows by group and label, columns by block and row label) and HiGHS repairs it.

Modes (``Session(mode=...)``) and what they reproduce:

==========  ==============================================================  ================
mode        per call                                                        plans
==========  ==============================================================  ================
``cold``    build, compile, fresh HiGHS, no basis                           bit-equal to
                                                                            ``m.solve()``
``reuse``   build, compile on the cached pattern, fresh HiGHS, no basis     bit-equal to
                                                                            ``cold``
``warm``    build, cached pattern, same HiGHS instance, previous basis;     equal to ~1e-9;
            only costs/bounds changed: hot (factorisation kept)             bit-equal run to
                                                                            run for a fixed
                                                                            sequence
==========  ==============================================================  ================

``changing={'held.q', 'krk.target', ...}`` (optional) asserts which index attributes may
differ from the previous call; any other attribute that changed raises ``StructureChanged``
naming it (a cheap guard on the caller's data flow, not needed for correctness).
``expect='same'`` raises when the structure changed.
"""
import time

import highspy
import numpy as np

from .errors import StructureChanged
from .lp import compile_model, new_highs, pass_model, run, clip
from .solve import Solution, outcome

_ST = list(highspy.HighsBasisStatus.__members__.values())
_ST_BY_INT = {int(s): s for s in _ST}


def _snapshot(m):
    out = {}
    seen = set()
    for ix in list(m.spaces.values()) + [b.ix for b in m.blocks.values()]:
        if id(ix) in seen:
            continue
        seen.add(id(ix))
        for k, v in ix.columns.items():
            out[f'{ix.name}.{k}'] = v
    return out


def _diff(old, new):
    keys = set(old) | set(new)
    return sorted(k for k in keys if k not in old or k not in new or old[k].shape !=
                  new[k].shape or not np.array_equal(old[k], new[k]))


def _block_ids(b):
    """Stable identities of a block's columns, or None (not carried)."""
    ix = b.ix
    if ix.ids is not None:
        return ix.ids
    if ix.key is not None:                     # keyed spaces (and views of them): the labels
        return ix.codes
    return None


def _group_ids(m, g):
    p = g.part
    if p.kind != 'rows':
        return p.codes
    ix = m.spaces.get(p.space)
    return None if ix is None or ix.ids is None else ix.ids[p.codes]


def keys(lp, cols=None):
    """[(name, ids or None, positions)] for the rows and for the columns ``cols`` (default
    all) of a compiled LP, in LP order."""
    rows = []
    for g in lp.groups:
        rows.append((g.name, _group_ids(lp.m, g) if hasattr(g, 'part') else None,
                     np.arange(g.start, g.start + g.R)))
    cols = np.arange(lp.ncol) if cols is None else np.asarray(cols)
    starts = np.array([b.start for b in lp.blocks])
    bi = np.searchsorted(starts, cols, side='right') - 1
    out = []
    for k, b in enumerate(lp.blocks):
        pos = np.nonzero(bi == k)[0]
        if len(pos):
            ids = _block_ids(b)
            out.append((b.name, None if ids is None else ids[cols[pos] - b.start], pos))
    return rows, out


def carry(old, old_status, new, n, default):
    """Statuses for ``n`` new entries from the old ones with the same (name, id)."""
    st = np.full(n, default, np.int64)
    oldmap = {name: (ids, old_status[pos]) for name, ids, pos in old if ids is not None}
    for name, ids, pos in new:
        if ids is None or name not in oldmap:
            continue
        oi, os_ = oldmap[name]
        if not len(oi):
            continue
        o = np.argsort(oi, kind='stable')
        j = np.minimum(np.searchsorted(oi[o], ids), len(oi) - 1)
        hit = oi[o][j] == ids
        st[pos[hit]] = os_[o[j[hit]]]
    return st


def to_basis(col_status, row_status):
    b = highspy.HighsBasis()
    b.col_status = [_ST_BY_INT[int(v)] for v in col_status]
    b.row_status = [_ST_BY_INT[int(v)] for v in row_status]
    b.valid = True
    return b


def statuses(basis):
    f = lambda L: np.fromiter((int(s) for s in L), np.int64, len(L))
    return f(basis.col_status), f(basis.row_status)


def basis_by_label(old_lp, old_basis, lp, old_cols=None, cols=None):
    """An (alien) HiGHS basis for ``lp`` (restricted to ``cols``) from the basis of an earlier
    LP: rows and columns with the same name and identity (keyed labels, ``Table(id=)``) keep
    their status; others start nonbasic at their lower bound (columns) or basic (rows, the
    slack).  HiGHS repairs the basic count."""
    ro, co = keys(old_lp, old_cols)
    rn, cn = keys(lp, cols)
    cs, rs = statuses(old_basis)
    ncol = lp.ncol if cols is None else len(cols)
    return to_basis(carry(co, cs, cn, ncol, 0), carry(ro, rs, rn, lp.nrow, 1))


class Session:
    """Repeated solves of a mandate on changing data (see the module docstring)."""

    def __init__(self, build, *, mode='warm', options=None, time_limit=60.0, explain=True,
                 carry='same'):
        """``carry``: 'same' -- a full LP reuses the basis only when its structure is
        unchanged (measured: carrying it by label across a new pool costs more iterations
        than it saves); 'label' -- also carry it by label when the structure changed."""
        if mode not in ('cold', 'reuse', 'warm'):
            raise ValueError(f'mode must be cold, reuse or warm, not {mode!r}')
        if carry not in ('same', 'label'):
            raise ValueError(f'carry must be same or label, not {carry!r}')
        self.build, self.mode, self.options, self.carry = build, mode, options, carry
        self.time_limit, self.explain = time_limit, explain
        self.lp = self.h = self.basis = self._snap = self._cg = None
        self.calls = 0
        self.stats = dict(cold=0, same_pattern=0, hot=0, warm=0, by_label=0)

    def solve(self, data, *, pricing=None, changing=None, expect=None, timings=None):
        """Build the model on ``data`` and solve it, reusing what the mode allows.
        ``pricing``: column pricing spec {block or name: dict(k0, score, always)} (a callable
        of the model returning it is accepted); in warm mode the earlier active columns
        (by identity) and basis start the next decision."""
        T = timings if timings is not None else {}
        t0 = time.perf_counter()
        m = self.build(data)
        t1 = time.perf_counter()
        T['build'] = t1 - t0
        if changing is not None:
            self._check_inputs(m, changing)
        if pricing:
            return self._priced(m, pricing(m) if callable(pricing) else pricing, T, t1)
        prev = self.lp
        cache = prev.structure if (prev is not None and self.mode != 'cold') else None
        lp = compile_model(m, cache=cache, keep_structure=self.mode != 'cold')
        m._lp = lp
        t2 = time.perf_counter()
        T['compile'] = t2 - t1
        if expect == 'same' and prev is not None and not lp.reused:
            raise StructureChanged('the model structure changed (rows, columns or pattern) '
                                   'although expect="same"')
        res, how = self._run(lp, prev)
        T['solve'] = time.perf_counter() - t2
        T['how'] = how
        self.stats[how] += 1
        diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz, iters=res.iters,
                    highs_time=res.time, update=how, pattern_reused=bool(lp.reused))
        status, res = outcome(m, lp, res, diag, self.options, self.explain)
        sol = Solution(m, lp, res, status, 'lp', diag)
        sol.timings = T
        self.lp = lp
        self.calls += 1
        if hasattr(m, '_take'):                      # an LpProblem: varValue, pi, status
            m._take(sol, strong=False)
        return sol

    # ------------------------------------------------------------------ internals
    def _priced(self, m, spec, T, t1):
        from .pricing import column_generation
        spec = {m.block(k): v for k, v in spec.items()}
        prev = self._cg if self.mode == 'warm' else None

        def carry_fn(masks):
            if prev is None:
                return None
            plp, pcols, pbasis = prev
            for blk, a in masks.items():           # earlier active columns, by identity
                ob = next((b for b in plp.blocks if b.name == blk.name), None)
                ids, oids = _block_ids(blk), None if ob is None else _block_ids(ob)
                if ids is None or oids is None:
                    continue
                act = pcols[(pcols >= ob.start) & (pcols < ob.start + ob.n)] - ob.start
                a |= np.isin(ids, oids[act])
            return lambda lp, cols: basis_by_label(plp, pbasis, lp, pcols, cols)

        lp, res, cg = column_generation(m, spec, options=self.options,
                                        time_limit=self.time_limit, timings=T,
                                        carry=carry_fn)
        how = 'cold' if prev is None else 'by_label'
        self.stats[how] += 1
        T['how'] = how
        diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz, pricing=cg, iters=res.iters,
                    highs_time=res.time, update=how)
        if res.status != 'Optimal':                  # fall back to the full LP, cold
            self._cg = None
            T['pricing_fallback'] = res.status
            lp = compile_model(m)
            res, _ = self._run(lp, None)
        else:
            w = cg['warm']
            self._cg = (lp, w['cols'], w['basis']) if self.mode == 'warm' else None
        status, res = outcome(m, lp, res, diag, self.options, self.explain)
        sol = Solution(m, lp, res, status, 'lp', diag)
        T['solve'] = time.perf_counter() - t1 - T.get('compile', 0.0)
        sol.timings = T
        self.calls += 1
        if hasattr(m, '_take'):
            m._take(sol, strong=False)
        return sol

    def _check_inputs(self, m, changing):
        snap = _snapshot(m)
        if self._snap is not None:
            allowed = set(changing)
            bad = [k for k in _diff(self._snap, snap)
                   if k not in allowed and k.split('.')[0] not in allowed]
            if bad:
                raise StructureChanged(f'inputs changed that are not declared changing: '
                                       f'{bad[:8]}{" ..." if len(bad) > 8 else ""}')
        self._snap = {k: v.copy() for k, v in snap.items()}

    def _run(self, lp, prev):
        shape = (lp.nrow, lp.ncol)
        cost = lp.cost + lp.tb
        if self.mode != 'warm' or prev is None or self.h is None or (
                not lp.reused and self.carry == 'same'):
            h = new_highs(self.options)
            h.setOptionValue('time_limit', float(self.time_limit))
            pass_model(h, cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A_indptr,
                       lp.A_indices, lp.A_data)
            r = run(h, shape, keep=self.mode == 'warm')
            self._keep(h, r)
            return r, 'same_pattern' if self.mode == 'reuse' and lp.reused else 'cold'
        h = self.h
        if lp.reused and np.array_equal(lp.A_data, prev.A_data):
            self._hot(h, lp, prev, cost)
            how = 'hot'
        else:
            basis = self.basis if lp.reused else basis_by_label(prev, self.basis, lp)
            pass_model(h, cost, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A_indptr,
                       lp.A_indices, lp.A_data)
            if basis is not None:
                h.setBasis(basis)
            how = 'warm' if lp.reused else 'by_label'
        r = run(h, shape, keep=True)
        self._keep(h, r)
        return r, how

    def _keep(self, h, r):
        self.h = h if self.mode == 'warm' else None
        self.basis = h.getBasis() if self.mode == 'warm' and r.status == 'Optimal' else None

    @staticmethod
    def _hot(h, lp, prev, cost):
        """Only costs and bounds changed: change them in place (factorisation kept)."""
        pc = prev.cost + prev.tb
        j = np.nonzero(cost != pc)[0].astype(np.int32)
        if len(j):
            h.changeColsCost(len(j), j, clip(cost[j]))
        j = np.nonzero((lp.col_lb != prev.col_lb) | (lp.col_ub != prev.col_ub))[0]
        if len(j):
            h.changeColsBounds(len(j), j.astype(np.int32), clip(lp.col_lb[j]),
                               clip(lp.col_ub[j]))
        i = np.nonzero((lp.row_lo != prev.row_lo) | (lp.row_hi != prev.row_hi))[0]
        if len(i):
            h.changeRowsBounds(len(i), i.astype(np.int32), clip(lp.row_lo[i]),
                               clip(lp.row_hi[i]))
