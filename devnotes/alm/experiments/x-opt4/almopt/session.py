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
        for k, v in ix.attrs.items():
            out[f'{ix.name}.{k}'] = v
    return out


def _diff(old, new):
    keys = set(old) | set(new)
    return sorted(k for k in keys if k not in old or k not in new or old[k].shape !=
                  new[k].shape or not np.array_equal(old[k], new[k]))


def _labels_of(lp):
    """(row keys, column keys) as (name, code) arrays, for carrying a basis by label."""
    rows = [(g.name, g.part.codes) for g in lp.groups]
    cols = [(b.name, b.ix.codes) for b in lp.blocks]
    return rows, cols


def _map_status(old_keys, old_status, new_keys, default):
    """Status of each new row/column from the old one with the same (name, label)."""
    oldmap = {}
    i = 0
    for name, codes in old_keys:
        oldmap[name] = (codes, old_status[i:i + len(codes)])
        i += len(codes)
    out = []
    for name, codes in new_keys:
        st = np.full(len(codes), default, np.int64)
        if name in oldmap:
            oc, os_ = oldmap[name]
            o = np.argsort(oc, kind='stable')
            pos = np.minimum(np.searchsorted(oc[o], codes), max(len(oc) - 1, 0))
            hit = (len(oc) > 0) & (oc[o][pos] == codes)
            st[hit] = os_[o[pos[hit]]]
        out.append(st)
    return np.concatenate(out) if out else np.zeros(0, np.int64)


def basis_by_label(old_lp, old_basis, lp):
    """An (alien) HiGHS basis for ``lp`` from the basis of an earlier LP: rows and columns
    with the same group/block name and label keep their status, new ones start at their
    lower bound (columns) or basic (rows, i.e. slack basic).  HiGHS repairs the count."""
    ro, co = _labels_of(old_lp)
    rn, cn = _labels_of(lp)
    rs = np.fromiter((int(s) for s in old_basis.row_status), np.int64, len(old_basis.row_status))
    cs = np.fromiter((int(s) for s in old_basis.col_status), np.int64, len(old_basis.col_status))
    b = highspy.HighsBasis()
    b.col_status = [_ST_BY_INT[int(v)] for v in _map_status(co, cs, cn, 0)]
    b.row_status = [_ST_BY_INT[int(v)] for v in _map_status(ro, rs, rn, 1)]
    b.valid = True
    return b


class Session:
    """Repeated solves of a mandate on changing data (see the module docstring)."""

    def __init__(self, build, *, mode='warm', options=None, time_limit=60.0, explain=True):
        if mode not in ('cold', 'reuse', 'warm'):
            raise ValueError(f'mode must be cold, reuse or warm, not {mode!r}')
        self.build, self.mode, self.options = build, mode, options
        self.time_limit, self.explain = time_limit, explain
        self.lp = self.h = self.basis = self._snap = None
        self.calls = 0
        self.stats = dict(cold=0, same_pattern=0, hot=0, warm=0, by_label=0)

    def solve(self, data, *, changing=None, expect=None, timings=None):
        T = timings if timings is not None else {}
        t0 = time.perf_counter()
        m = self.build(data)
        t1 = time.perf_counter()
        T['build'] = t1 - t0
        if changing is not None:
            self._check_inputs(m, changing)
        prev = self.lp
        cache = prev.structure if (prev is not None and self.mode != 'cold') else None
        lp = compile_model(m, cache=cache)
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
        return sol

    # ------------------------------------------------------------------ internals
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
        if self.mode != 'warm' or prev is None or self.h is None:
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
