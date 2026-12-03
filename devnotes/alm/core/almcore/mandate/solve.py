"""almopt.solve -- solving a Model and reading the answer in the model's names.

``solve_model(m, method='lp'|'round', pricing=None, options=None, warm=None)`` returns a
``Solution``: values by block, objective by named term, binding rows with duals, soft rows in
use, the goal tiers that bind, and -- when the mandate cannot hold -- the smallest weighted
relaxation by named row (``status='relaxed'``) or, when the objective is unbounded, the
columns that run away (``status='unbounded'``).  ``check_plan(m, values)`` evaluates any plan
against the same rows.
"""
import time

import numpy as np

from .errors import MandateError
from .expr import INF, SCALAR
from .index import Index
from .lp import (lp_run, highs_run, new_highs, pass_model, run, clip, compile_model,
                 HighsResult, fill)


# ============================================================================ solution

class Solution:
    """Values by block, objective by named term, binding rows and duals by name."""

    def __init__(self, m, lp, res, status, method, diagnostics):
        self.m, self.lp, self.res = m, lp, res
        self.status, self.method = status, method
        self.x = res.x
        self.diagnostics = diagnostics
        self.timings = {}
        x = self.x
        self.parts = {k: float(v @ x + lp.obj_const[k]) for k, v in lp.obj_vec.items()}
        soft = 0.0
        for g in lp.groups:
            for blk in g.slack or ():
                if blk is not None:
                    soft += float(np.asarray(g.soft) @ x[blk.start:blk.start + blk.n])
        if soft:
            self.parts['soft penalties'] = soft
        terms = sum(v for k, v in self.parts.items() if k != 'soft penalties')
        self.objective = terms + m.sense * soft      # in the user's sense (min or max)

    @property
    def ok(self):
        return self.status == 'optimal'

    def __getitem__(self, var):
        b = self.m.block(var)
        return self.x[b.start:b.start + b.n]

    def eval(self, expr, labels=False):
        """Value of an expression at the solution: an array (a dict by space if stacked);
        ``labels=True``: {label: value}."""
        out = {k: p.values(self.x) for k, p in expr.parts.items()}
        if labels:
            return {f'{self.m.decode(p.space, c)}' if len(out) == 1 else
                    f'{k}:{self.m.decode(p.space, c)}': float(v)
                    for k, p in expr.parts.items() for c, v in zip(p.codes, out[k])}
        return next(iter(out.values())) if len(out) == 1 else out

    value = eval

    def row(self, name):
        """Rows of a named group: labels, activity, lo, hi, dual (d objective / d bound)."""
        s, e = self.lp.group_rows(name)
        g = self.m.cons[name]
        return dict(labels=[self.m.decode(g.part.space, c) for c in g.part.codes],
                    activity=self.res.row_act[s:e], lo=self.lp.row_lo[s:e],
                    hi=self.lp.row_hi[s:e], dual=self.m.sense * self.res.row_dual[s:e])

    def binding(self, top=12, tol=1e-9, helpers=False):
        """[(name[label], dual, activity, lo, hi)] by |dual|, largest first.  The rows that
        define abs/max/pwl helpers are left out unless ``helpers=True``."""
        d = self.res.row_dual.copy()
        if not helpers:
            for g in self.lp.groups:
                if getattr(g, 'epi', None) is not None:
                    d[g.start:g.start + g.R] = 0.0
        idx = np.argsort(-np.abs(d), kind='stable')[:top]
        return [(self.lp.row_name(int(i)), float(self.m.sense * d[i]),
                 float(self.res.row_act[i]), float(self.lp.row_lo[i]),
                 float(self.lp.row_hi[i])) for i in idx if abs(d[i]) > tol]

    @property
    def n_binding(self):
        return int(np.sum(np.abs(self.res.row_dual) > 1e-9))

    def soft_use(self, tol=1e-9):
        """[(name[label], side, amount, penalty x amount)] of soft rows in use."""
        out = []
        for g in self.lp.groups:
            for side, blk in zip(('under', 'over'), g.slack or ()):
                if blk is None:
                    continue
                v = self.x[blk.start:blk.start + blk.n]
                pen = np.broadcast_to(np.asarray(g.soft, float), (blk.n,))
                for r in np.nonzero(v > tol)[0]:
                    lab = self.m.decode(g.part.space, g.part.codes[r])
                    out.append((f'{g.name}[{lab}]' if lab else g.name, side, float(v[r]),
                                float(pen[r] * v[r])))
        return out

    @property
    def relaxation(self):
        """When the mandate could not hold: [(name[label], 'lower'|'upper', amount)]."""
        return self.diagnostics.get('relaxation', [])

    @property
    def tiers(self):
        return self.diagnostics.get('tiers', [])

    def report(self, top=10):
        from .text import report
        return report(self, top=top)

    def __repr__(self):
        return f'Solution({self.status}, objective={self.objective:.6g})'


# ============================================================================ solve

def solve_model(m, *, method='lp', pricing=None, options=None, time_limit=60.0, explain=True,
                timings=None, basis=None, keep=False, warm=None):
    T = timings if timings is not None else {}
    tiers = sorted({g.tier for g in m.cons.values() if g.tier is not None})
    if pricing and method == 'lp' and not tiers:
        from .pricing import column_generation
        spec = {m.block(k): v for k, v in pricing.items()}
        lp, res, cg = column_generation(m, spec, options=options, time_limit=time_limit,
                                        basis=basis, timings=T, warm=warm)
        if res.status == 'Optimal':
            diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz, pricing=cg, iters=res.iters,
                        highs_time=res.time)
            sol = Solution(m, lp, res, 'optimal', method, diag)
            sol.timings = T
            return sol
        T['pricing_fallback'] = res.status     # the restricted start was not optimal
    t0 = time.perf_counter()
    lp = m.compile()
    T['compile'] = time.perf_counter() - t0
    if method == 'round':
        from .repair import round_and_repair
        return round_and_repair(m, lp, options=options, time_limit=time_limit, timings=T)
    t1 = time.perf_counter()
    diag = dict(rows=lp.nrow, cols=lp.ncol, nnz=lp.nnz)
    if tiers:
        res = solve_tiers(m, lp, tiers, options, time_limit, diag)
    else:
        res = lp_run(lp, options=options, time_limit=time_limit, basis=basis, keep=keep)
    T['solve'] = time.perf_counter() - t1
    diag.update(iters=res.iters, highs_time=res.time,
                pass_time=getattr(res, 'pass_time', 0.0) or 0.0,
                fill_time=getattr(res, 'fill_time', 0.0) or 0.0)
    status, res = outcome(m, lp, res, diag, options, explain)
    sol = Solution(m, lp, res, status, method, diag)
    sol.timings = T
    return sol


def outcome(m, lp, res, diag, options, explain):
    """(status, result): 'optimal', or the explanation of an infeasible model (the least
    weighted relaxation, by named row) or of an unbounded one (the columns that run away)."""
    if res.status == 'Optimal':
        return 'optimal', res
    if res.status not in ('Infeasible', 'Unbounded', 'Primal infeasible or unbounded'):
        # CORE-1: dual simplex without presolve can end 'Unknown' (infeasible or unbounded
        # undecided); presolve settles it, and a model still undecided is explained as an
        # infeasible one (by relaxation, rows named)
        res = lp_run(lp, options={**(options or {}), 'presolve': 'on'})
        diag['presolve_retry'] = res.status
        if res.status == 'Optimal':
            return 'optimal', res
        if res.status not in ('Infeasible', 'Unbounded', 'Primal infeasible or unbounded'):
            res.status = 'Infeasible'
    if res.status == 'Infeasible' and explain:
        rr, viol = relax(m, lp, options=options)
        diag['relaxation'] = viol
        return 'relaxed', rr
    if res.status in ('Unbounded', 'Primal infeasible or unbounded') and explain:
        rr, cols = unbounded_columns(lp, options)
        if rr is not None:
            diag['unbounded'] = cols
            return 'unbounded', rr
    return 'failed:' + res.status, res


def unbounded_columns(lp, options, big=1e9):
    """Re-solve inside a box |x| <= big: the columns that reach the box are those the
    objective drives without limit (named)."""
    lb = np.maximum(lp.col_lb, -big)
    ub = np.minimum(lp.col_ub, big)
    r = lp_run(lp, options=options, lb=lb, ub=ub)
    if r.status != 'Optimal':
        return None, []
    hit = np.nonzero(np.abs(r.x) >= 0.5 * big)[0]
    return r, [lp.col_name(int(j)) for j in hit[:20]]


# ============================================================================ tiers

class _TierRow:
    """A row added by the lexicographic solve: tier k's penalty may not exceed its optimum."""
    __slots__ = ('name', 'start', 'R', 'part', 'lo', 'hi', 'soft', 'slack', 'epi', 'tier',
                 'band', 'relax')

    def __init__(self, name, start, tier, hi):
        from .expr import Part, ONE
        self.name, self.start, self.R, self.tier = name, start, 1, tier
        self.part = Part(SCALAR, ONE, np.zeros(1, np.int64), None, None, [], np.zeros(1))
        self.lo, self.hi = np.array([-INF]), np.array([hi])
        self.soft = self.band = self.epi = None
        self.slack = (None, None)
        self.relax = 1.0


def solve_tiers(m, lp, tiers, options, time_limit, diag, rtol=1e-9):
    """Lexicographic goals: minimise tier 1's soft penalties, keep them at their optimum
    (+ rtol) as a row, then tier 2, ..., then the objective on the same HiGHS instance."""
    h = new_highs(options)
    h.setOptionValue('time_limit', float(time_limit))
    pen = {k: np.zeros(lp.ncol) for k in tiers}
    for g in lp.groups:
        if g.tier is None:
            continue
        for blk in g.slack:
            if blk is not None:
                pen[g.tier][blk.start:blk.start + blk.n] = g.soft
    shape = (lp.nrow, lp.ncol)
    pass_model(h, pen[tiers[0]], lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi, lp.A_indptr,
               lp.A_indices, lp.A_data)
    out = []
    for i, k in enumerate(tiers):
        if i:
            h.changeColsCost(lp.ncol, np.arange(lp.ncol, dtype=np.int32), clip(pen[k]))
        r = run(h, shape, keep=False)
        if r.status != 'Optimal':
            return r
        z = float(r.obj)
        hi = z + rtol * max(1.0, abs(z))
        nz = np.nonzero(pen[k])[0]
        h.addRow(-np.inf, hi, len(nz), nz.astype(np.int32), pen[k][nz])
        tr = _TierRow(f'tier {k}', lp.nrow, k, hi)
        lp.groups.append(tr)
        lp.row_lo = np.append(lp.row_lo, -INF)
        lp.row_hi = np.append(lp.row_hi, hi)
        lp.nrow += 1
        shape = (lp.nrow, lp.ncol)
        out.append([k, z])
    h.changeColsCost(lp.ncol, np.arange(lp.ncol, dtype=np.int32), clip(lp.cost + lp.tb))
    r = run(h, shape, keep=False)
    if r.status == 'Optimal':
        for (k, z), y in zip(out, r.row_dual[-len(out):]):
            diag.setdefault('tiers', []).append(dict(tier=k, penalty=z,
                                                     binds=bool(abs(y) > 1e-9),
                                                     dual=float(m.sense * y)))
    return r


# ============================================================================ relaxation, checks

def _elastic(m, lp, fix=None, weight_obj=0.0, options=None, rtol=1e-9, obj2=None):
    """Elastic LP: one non-negative slack per finite row bound, weighted by its group's
    ``relax`` (``relax=inf``: a hard group, no slack); ``fix`` = {Block: values} fixes those
    columns.  **Lexicographic** (CORE-1, fourth round): phase 1 minimises the weighted
    relaxation alone; with ``weight_obj`` > 0, phase 2 keeps it at its optimum (+ ``rtol``
    relative) as a row, keeps the rows phase 1 did not relax hard, and minimises the ordinary
    objective, so among equally relaxed plans
    the objective (bid-offer, carry, ...) still orders the choice.  (It was one LP with the
    slacks at 1e3 x the largest cost coefficient: the bid-offer terms were numerically
    ignored -- a relaxed decision bought the same plan at every ``bidoffer_mult``.)
    ``obj2`` (over the model's columns) replaces phase 2's objective (``relaxed_range``).
    Returns (result restricted to the model's columns, violations by named row)."""
    mrow, n = lp.nrow, lp.ncol
    pen = np.empty(mrow)
    for g in lp.groups:
        pen[g.start:g.start + g.R] = g.relax
    lo, hi = lp.row_lo, lp.row_hi
    # a group with relax = inf is hard: no slack (CORE-1, third review m6 -- an auxiliary
    # definition such as the purchase total must not be loosened)
    soft = np.isfinite(pen)
    rl = np.nonzero(np.isfinite(lo) & soft)[0]
    rh = np.nonzero(np.isfinite(hi) & soft)[0]
    ns = len(rl) + len(rh)
    w = np.concatenate([pen[rl], pen[rh]])
    lb, ub = lp.col_lb.copy(), lp.col_ub.copy()
    for blk, v in (fix or {}).items():
        lb[blk.start:blk.start + blk.n] = v
        ub[blk.start:blk.start + blk.n] = v
    lbx, ubx = np.concatenate([lb, np.zeros(ns)]), np.concatenate([ub, np.full(ns, INF)])
    # phase 1: elastic columns appended to the CSC, one entry each
    indptr = np.concatenate([lp.A_indptr, lp.A_indptr[-1] + np.arange(1, ns + 1)])
    indices = np.concatenate([lp.A_indices, rl, rh]).astype(np.int32)
    data = np.concatenate([lp.A_data, np.ones(len(rl)), -np.ones(len(rh))])
    r = highs_run(np.concatenate([np.zeros(n), w]), lbx, ubx, lo, hi, (indptr, indices, data),
                  options=options)
    if weight_obj and r.status == 'Optimal':
        z1 = float(w @ r.x[n:])
        # phase 2: one more row (index mrow), sum w * slack <= z1 (1 + rtol): two entries per
        # elastic column
        cnt = np.concatenate([np.diff(lp.A_indptr), np.full(ns, 2)])
        ip2 = np.concatenate([[0], np.cumsum(cnt)])
        sl_rows = np.stack([np.concatenate([rl, rh]), np.full(ns, mrow)], axis=1).ravel()
        sl_data = np.stack([np.concatenate([np.ones(len(rl)), -np.ones(len(rh))]), w],
                           axis=1).ravel()
        ix2 = np.concatenate([lp.A_indices, sl_rows]).astype(np.int32)
        da2 = np.concatenate([lp.A_data, sl_data])
        cap = z1 * (1.0 + rtol) + 1e-9
        # rows phase 1 left unrelaxed stay hard: the tolerance on a total dominated by heavy
        # rows must not let a light row absorb slack
        ub2 = ubx.copy()
        ub2[n:] = np.where(r.x[n:] > 1e-9, INF, 0.0)
        c2 = weight_obj * (lp.cost + lp.tb) if obj2 is None else np.asarray(obj2, float)
        r2 = highs_run(np.concatenate([c2, np.zeros(ns)]), lbx, ub2,
                       np.concatenate([lo, [-INF]]), np.concatenate([hi, [cap]]),
                       (ip2, ix2, da2), options=options)
        if r2.status == 'Optimal':
            r2.row_act, r2.row_dual = r2.row_act[:mrow], r2.row_dual[:mrow]
            r = r2
    sl, sh = r.x[n:n + len(rl)], r.x[n + len(rl):]
    viol = [(lp.row_name(int(i)), 'lower', float(v)) for i, v in zip(rl, sl) if v > 1e-9]
    viol += [(lp.row_name(int(i)), 'upper', float(v)) for i, v in zip(rh, sh) if v > 1e-9]
    viol.sort(key=lambda t: -t[2])
    r.x, r.col_dual = r.x[:n], r.col_dual[:n]
    return r, viol


def relax(m, lp, options=None):
    return _elastic(m, lp, weight_obj=1.0, options=options)


def relaxed_range(m, lp, vec, options=None):
    """(min, max) of ``vec . x`` over the plans phase 2 may choose from: the minimisers of
    the weighted relaxation (its optimum as a row, the rows phase 1 left unrelaxed hard).
    Fifth review F3c: a term whose range is a point (the bid-offer, say) cannot be moved by
    any weight phase 2 puts on it -- its multiplier can only break ties among plans of equal
    value."""
    vec = np.asarray(vec, float)
    lo, _ = _elastic(m, lp, weight_obj=1.0, options=options, obj2=vec)
    hi, _ = _elastic(m, lp, weight_obj=1.0, options=options, obj2=-vec)
    return float(vec @ lo.x), float(vec @ hi.x)


class Check:
    """A plan evaluated against the mandate's named rows."""

    def __init__(self, sol, violations, status):
        self.sol, self.violations, self.status = sol, violations, status

    @property
    def ok(self):
        return not self.violations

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
        b = m.block(k)
        fix[b] = np.broadcast_to(np.asarray(v, float), (b.n,))
    r, viol = _elastic(m, lp, fix=fix, weight_obj=1.0, options=options)
    sol = Solution(m, lp, r, 'checked', 'check', {})
    return Check(sol, viol, r.status)
