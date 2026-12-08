"""m2opt.pulp -- PuLP's vocabulary (``almopt.pulp``, unchanged) plus one quadratic word, solved
through the back-end protocol.

    from m2opt.pulp import *
    prob = LpProblem('track', LpMaximize)
    ...
    prob += lpDot(bonds.carry, post) - 50 * lpSumSquares(weight - target), 'objective'
    stats = prob.solve()                      # backend='auto': HiGHS for LP/QP/MILP, SCIP for MIQP
    stats = prob.solve(backend='clarabel')    # or 'highs', 'scip', 'osqp', 'cvxpy', 'subprocess'

The one new word, ``lpSumSquares(e, weights=1)``, is the sum over the rows of ``e`` (a family
of linear expressions: one per label) of ``weights * e**2``.  It can be added to and subtracted
from linear expressions and scaled by numbers, and used only in the objective: minimised with a
positive or maximised with a negative coefficient (convex), else ``NonConvexError``.  A
covariance penalty x'(FF' + D)x is ``lpSumSquares(lpDot(F, x)) + lpSumSquares(x, weights=d)``.
PuLP itself has no quadratic terms; this is the project's extension (PLAN §6 D, "Known limits").

How it is built: each ``lpSumSquares`` adds a named family of rows ``e == 0`` whose deviation
columns (under, over >= 0, the layer's existing soft-row machinery with penalty 0) carry the
quadratic weight: Q is diagonal, PSD by construction, and the rows' duals are the marginal
values of the tracked quantities.  At the optimum at most one of under/over is non-zero, so
under**2 + over**2 = e**2.
"""
from . import _XOPT5  # noqa: F401  (path to almopt)
import time
import warnings

import numpy as np
import scipy.sparse as sp

from almopt import pulp as _p
from almopt.pulp import *  # noqa: F401,F403
from almopt.pulp import (LpMaximize, LpMinimize, LpAffineExpression, LpVariable,  # noqa: F401
                         _as_expr, _isnum, PulpError)
from almopt import Table, INF  # noqa: F401
from almopt.expr import Expr
from almopt.solve import Solution

from .protocol import (StandardForm, NonConvexError, route, WarmStart, Backend)

__all__ = list(getattr(_p, '__all__', [])) + ['lpSumSquares', 'QuadExpr',
                                                          'LpProblem', 'Table', 'INF',
                                                          'NonConvexError', 'WarmStart']


class QuadExpr:
    """linear + sum_k coef_k * sum(weights_k * e_k**2)."""
    __array_ufunc__ = None

    def __init__(self, lin=0.0, squares=()):
        self.lin = lin
        self.squares = list(squares)          # [(coef, e, weights)]

    @staticmethod
    def _q(o):
        return o if isinstance(o, QuadExpr) else QuadExpr(o)

    def __add__(self, o):
        o = self._q(o)
        return QuadExpr(_add(self.lin, o.lin), self.squares + o.squares)

    __radd__ = __add__

    def __sub__(self, o):
        return self + (-1.0) * self._q(o)

    def __rsub__(self, o):
        return self._q(o) - self

    def __mul__(self, k):
        if not _isnum(k):
            raise NonConvexError('a quadratic term can only be scaled by a number')
        k = float(k)
        lin = 0.0 if _isnum(self.lin) and self.lin == 0 else k * self.lin
        return QuadExpr(lin, [(k * c, e, w) for c, e, w in self.squares])

    __rmul__ = __mul__

    def __neg__(self):
        return self * -1.0

    def __truediv__(self, k):
        return self * (1.0 / float(k))

    def __le__(self, o):
        raise NonConvexError('quadratic constraints are not supported; use lpSumSquares in the '
                             'objective')

    __ge__ = __le__

    def __repr__(self):
        return f'QuadExpr({len(self.squares)} square term(s))'


def _add(a, b):
    if _isnum(a) and a == 0:
        return b
    if _isnum(b) and b == 0:
        return a
    return a + b


def _defer(fn):
    def f(self, o):
        if isinstance(o, QuadExpr):
            return NotImplemented
        return fn(self, o)
    f.__name__ = fn.__name__
    return f


# The linear classes coerce any right operand to data; for ``linear - lpSumSquares(...)`` they
# must hand over to QuadExpr.  In the core this is one line in each operator (an isinstance
# test); here the operators are wrapped so the X-OPT5 files stay unchanged.
for _cls in (Expr, LpAffineExpression, LpVariable):
    for _op in ('__add__', '__sub__', '__radd__', '__rsub__'):
        if _op in _cls.__dict__:
            setattr(_cls, _op, _defer(_cls.__dict__[_op]))


def lpSumSquares(e, weights=1.0):
    """sum over the rows of ``e`` of ``weights * e**2`` (an objective term; see module doc)."""
    return QuadExpr(0.0, [(1.0, e, weights)])


class LpProblem(_p.LpProblem):
    """almopt.pulp's LpProblem; objectives may contain ``lpSumSquares``; ``solve`` goes through
    the back-end protocol (``backend=``) and keeps the warm state for the next decision."""

    def __init__(self, name='NoName', sense=LpMinimize):
        super().__init__(name, sense)
        self._quad = []              # [(term name, row name, Q weight per row (min sense))]
        self.result = None           # the protocol's SolverResult of the last solve
        self.warm = None             # WarmStart from the last solve (pass to the next decision)

    def __iadd__(self, other):
        obj, name = (other if isinstance(other, tuple) else (other, None))
        if isinstance(obj, QuadExpr):
            if self._main:
                warnings.warn('Overwriting previously set objective.')
            self.setObjective(obj, name=name)
            return self
        return super().__iadd__(other)

    def setObjective(self, obj=None, *, name=None, **terms):
        if obj is not None:
            if terms:
                raise TypeError('give the objective or named terms, not both')
            terms = {name or getattr(obj, 'name', None) or 'objective': obj}
        for _, row, _ in self._quad:                      # a new objective replaces old squares
            self.cons.pop(row, None)
        self._quad = []
        lin_terms = {}
        for k, v in terms.items():
            if isinstance(v, QuadExpr):
                for i, (coef, e, w) in enumerate(v.squares):
                    self._add_square(k if len(v.squares) == 1 else f'{k}.{i}', coef, e, w)
                v = v.lin
            lin_terms[k] = v
        self._lp = None
        if obj is not None:
            (k, v), = lin_terms.items()
            super().setObjective(v, name=k)
        else:
            super().setObjective(**lin_terms)

    def _add_square(self, term, coef, e, w):
        qmin = 2.0 * coef * self.sense                    # Q weight in minimisation form
        if qmin < 0:
            raise NonConvexError(
                f'objective term {term!r}: a sum of squares is '
                f'{"maximised" if self.sense < 0 else "minimised"} with coefficient {coef:g}; '
                'only convex objectives are supported (minimise +, maximise -)')
        if not (_isnum(w) and float(w) == 1.0):
            e = e * (np.sqrt(w) if not _isnum(w) else float(np.sqrt(w)))
        row = f'{term}.sq'
        if row in self.cons:
            raise PulpError(f'overlapping constraint names: {row}')
        ee = e if isinstance(e, (Expr, LpAffineExpression)) else _as_expr(e)
        self.addConstraint(ee == 0, row, penalty=0.0)
        self._quad.append((term, row, qmin))

    # ------------------------------------------------------------------ standard form
    def to_standard_form(self):
        lp = self.compile()
        n = lp.ncol
        c = lp.cost + lp.tb
        Q = None
        if self._quad:
            d = np.zeros(n)
            for _, row, q in self._quad:
                g = self.cons[row]
                for blk in g.slack:
                    if blk is not None:
                        d[blk.start:blk.start + blk.n] = q
            Q = sp.diags(d, format='csc')
            Q.eliminate_zeros()
            Q = Q if Q.nnz else None
        sf = StandardForm(
            c=c, A=_csc(lp), row_lo=lp.row_lo, row_hi=lp.row_hi, col_lo=lp.col_lb,
            col_hi=lp.col_ub, c0=0.0, Q=Q, integrality=getattr(lp, 'integrality', None),
            row_name=lp.row_name, col_name=lp.col_name,
            row_groups={g.name: (g.start, g.start + g.R) for g in lp.groups},
            col_blocks={b.name: (b.start, b.start + b.n) for b in lp.blocks},
            sense=self.sense)
        return sf

    # ------------------------------------------------------------------ solving
    def solve(self, solver=None, *, backend=None, warm='auto', time_limit=60.0, explain=True,
              timings=None, **kwargs):
        """Solve through the protocol.  ``backend``: a name, a ``Backend`` instance or 'auto'
        (``solver``, a PuLP solver object or name, is accepted as PuLP does and mapped);
        ``warm``: a ``WarmStart``, None (cold) or 'auto' (the warm state of this problem's
        previous solve, if any)."""
        T = timings if timings is not None else {}
        t0 = time.perf_counter()
        sf = self.to_standard_form()
        T['build'] = time.perf_counter() - t0
        be = backend if backend is not None else _solver_name(solver)
        t1 = time.perf_counter()
        b = route(sf, be)
        w = self.warm if warm == 'auto' else warm
        r = b.solve(sf, w, time_limit=time_limit, explain=explain)
        T['solve_call'] = time.perf_counter() - t1
        T['solver'] = r.seconds
        self.result, self.warm = r, (r.warm if r.ok else self.warm)
        t2 = time.perf_counter()
        sol = _solution(self, sf, r)
        out = self._take(sol)
        T['read_back'] = time.perf_counter() - t2
        return out

    resolve = solve

    def explain(self, top=20):
        """Names of the rows (and column bounds) that conflict, from the back end's IIS or,
        failing that, from its infeasibility certificate (Farkas ray)."""
        return explain(self.result, self.to_standard_form(), top)


def _csc(lp):
    return sp.csc_matrix((lp.A_data, lp.A_indices, lp.A_indptr), shape=(lp.nrow, lp.ncol))


_PULP_SOLVER = {'HIGHS': 'highs', 'HIGHS_CMD': 'highs', 'PULP_CBC_CMD': 'highs',
                'SCIP_PY': 'scip', 'SCIP_CMD': 'scip', 'SCIP': 'scip', 'CLARABEL': 'clarabel',
                'OSQP': 'osqp', 'CVXPY': 'cvxpy'}


def _solver_name(solver):
    if solver is None:
        return 'auto'
    if isinstance(solver, (Backend, str)):
        return _PULP_SOLVER.get(solver.upper(), solver) if isinstance(solver, str) else solver
    nm = getattr(solver, 'name', type(solver).__name__)
    return _PULP_SOLVER.get(str(nm).upper(), 'highs')


class _Res:
    """What almopt's Solution reads from a result."""
    __slots__ = ('status', 'x', 'row_act', 'row_dual', 'col_dual', 'obj', 'iters', 'time')


class QSolution(Solution):
    """almopt's Solution, with the quadratic terms in the objective's parts."""

    def __init__(self, prob, lp, res, status, diag):
        super().__init__(prob, lp, res, status, 'lp', diag)
        for term, row, q in prob._quad:
            g = prob.cons[row]
            v = 0.0
            for blk in g.slack:
                if blk is not None:
                    xs = self.x[blk.start:blk.start + blk.n]
                    v += 0.5 * q * float(xs @ xs)
            self.parts[term] = self.parts.get(term, 0.0) + prob.sense * v
            self.objective += prob.sense * v


def _solution(prob, sf, r):
    lp = prob.compile()
    m, n = sf.shape
    res = _Res()
    res.status = r.status
    res.x = r.x if r.x is not None else np.zeros(n)
    res.row_act = r.row_activity if r.row_activity is not None else np.zeros(m)
    res.row_dual = r.row_dual if r.row_dual is not None else np.zeros(m)
    res.col_dual = r.col_dual if r.col_dual is not None else np.zeros(n)
    res.obj, res.iters, res.time = r.obj, r.iterations, r.seconds
    diag = {k: v for k, v in r.diagnosis.items() if k not in ('farkas', 'farkas_cols')}
    diag.update(rows=m, cols=n, backend=r.solver, solver_seconds=r.seconds, wall=r.wall,
                pclass=sf.pclass)
    status = {'optimal': 'optimal', 'infeasible': 'Infeasible', 'unbounded': 'unbounded',
              'infeasible_or_unbounded': 'Infeasible'}.get(r.status, 'failed:' + r.status)
    if r.status in ('infeasible', 'infeasible_or_unbounded'):
        diag['conflict'] = explain(r, sf)
    return QSolution(prob, lp, res, status, diag)


def explain(r, sf, top=20):
    """[(name, how)] of the conflicting rows of an infeasible decision.

    Order (X16): (1) an IIS the back end gave (SCIP; HiGHS with ``iis=True``); (2) a dual ray
    from HiGHS's simplex: from the back end's own run when it is HiGHS on an LP, otherwise
    from HiGHS on the same rows and bounds (quadratic part and integrality dropped: they do
    not change whether the rows can hold; a feasible relaxation is said).  The rows with
    non-zero multipliers form a conflicting set; X16 found it minimal in both test cases (2
    and 3 rows); (3) only if HiGHS gives nothing, the back end's own certificate (interior-
    point rays are dense: X16 E2, Clarabel put the tracking rows first)."""
    if r is None:
        return []
    d = r.diagnosis
    iis = d.get('iis') or {}
    if iis.get('rows') or iis.get('cols'):
        out = [(sf.row_name(int(i)), _bound_txt(b)) for i, b in zip(iis['rows'], iis['row_bound'])]
        cols = list(iis.get('cols', []))
        if cols:
            ex = ', '.join(sf.col_name(int(j)) for j in cols[:3])
            out.append((f'({len(cols)} column bounds, e.g. {ex})', 'bounds'))
        return out
    if iis.get('row_names'):
        def nm(s):        # SCIP reads the model as HiGHS wrote it: rows r0, r1, ...
            return sf.row_name(int(s[1:])) if s[:1] == 'r' and s[1:].isdigit() else s
        return [(nm(s), 'in IIS') for s in iis['row_names']]
    if 'farkas' in d and (r.solver == 'highs' and sf.pclass == 'lp' or d.get('_feas_check')):
        return _ray_names(d['farkas'], sf, top)
    if r.status in ('infeasible', 'infeasible_or_unbounded') and not d.get('_feas_check'):
        import dataclasses as dc
        from .backends.highs import HighsBackend
        feas = dc.replace(sf, Q=None, integrality=None)
        rf = HighsBackend().solve(feas, explain=True, want_warm=False, verify=False)
        rf.diagnosis['_feas_check'] = True
        if rf.status in ('optimal', 'unbounded'):
            return [('(the continuous relaxation is feasible: no integer point satisfies the '
                     'rows)', 'integrality')]
        out = explain(rf, sf, top)
        if out:
            return out
    if 'farkas' in d:
        return _ray_names(d['farkas'], sf, top)
    return []


def _ray_names(y, sf, top):
    y = np.asarray(y)
    idx = np.argsort(-np.abs(y), kind='stable')
    tol = 1e-7 * max(1.0, float(np.abs(y).max(initial=0)))
    return [(sf.row_name(int(i)), f'multiplier {y[i]:+.3g}') for i in idx[:top]
            if abs(y[i]) > tol]


def _bound_txt(b):
    return {-1: 'lower', 1: 'upper', 0: 'free', 2: 'boxed', 3: 'boxed', 4: 'fixed'}.get(int(b), str(b))
