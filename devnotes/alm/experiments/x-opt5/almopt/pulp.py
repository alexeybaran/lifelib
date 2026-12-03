"""almopt.pulp -- PuLP's modelling vocabulary on almopt's engine.

    from almopt.pulp import *                      # where a PuLP model says: from pulp import *
    prob = LpProblem('key rates', LpMaximize)
    buy  = LpVariable.dicts('buy', bonds, lowBound=0)            # one array underneath
    sell = LpVariable.dicts('sell', bonds, lowBound=0, upBound=bonds.q)
    post = bonds.q + buy - sell                                   # a dict of expressions
    prob += lpDot(bonds.carry, post)                              # objective
    prob += lpDot(bonds.price, buy + sell) <= 0.5 * total, 'turnover'
    prob += lpDot(bonds.price, post, by=bonds.issuer) <= cap, 'issuer'   # one row per issuer
    prob.solve()
    LpStatus[prob.status], value(prob.objective), buy[3].varValue, prob.constraints['turnover'].pi

Everything PuLP has a word for is spelled as in PuLP (classic 2.x/3.x API, which PuLP 3.3
still has; PuLP 4's ``prob.add_variable*`` names are accepted too): ``LpProblem``,
``LpVariable`` (``.dicts``, ``.dict``, ``.matrix``), ``LpAffineExpression``, ``LpConstraint``,
``lpSum``, ``lpDot``, ``value``, ``prob += ...``, ``prob.solve()``, ``LpStatus``,
``varValue``, ``dj``, ``pi``, ``slack``, ``writeLP``, ``writeMPS``, ``variables()``,
``constraints``, ``makeElasticSubProblem`` / ``extend``.  Element-by-element PuLP code
(``lpSum(price[i] * buy[i] for i in I)``, one ``prob +=`` per row) runs unchanged; it is as
slow as Python loops are.  The fast forms are a few extensions, documented in MANDATE-API.md:

* a variable dict made over an ``Table`` (a table of data columns) is one block of columns;
  ``lpSum``/``lpDot`` take a whole dict and a data column, ``by=`` groups them;
* a comparison of dicts is a family of named rows (``prob += e <= cap, 'issuer'``);
* ``e[mask]``, ``e[held.grp]``, ``e.sel/drop``, ``e.between``, ``e.shift``, ``abs(e)``,
  ``e.max()``, ``lpPiecewise``;
* ``prob.addConstraint(c, name, penalty=, band=, tier=, relax=)``,
  ``prob.setObjective(cost=..., carry=...)``, ``prob.tieBreak``, ``prob.discrete``,
  ``prob.solve(method=, pricing=)``, ``prob.check(plan)``, ``prob.solution`` (report, duals by
  label, soft rows in use, the relaxation of an infeasible mandate).
"""
import numbers
import warnings
import weakref
from collections.abc import Mapping
from enum import IntEnum

import numpy as np

from .errors import MandateError, LabelError, ShapeError, NonLinearError
from .expr import Expr, Part, Term, Block, Constraint, INF, SCALAR, ONE, ROWS, KEYED, _num
from .index import Table, Column, StackedColumn, TableUnion
from .model import Model, ConGroup, maximum as _maximum, pwl as _pwl

# ============================================================================ constants (PuLP's)

LpMinimize, LpMaximize = 1, -1
LpSenses = {LpMinimize: 'Minimize', LpMaximize: 'Maximize'}
LpContinuous, LpInteger, LpBinary = 'Continuous', 'Integer', 'Binary'
LpCategories = {LpContinuous: 'Continuous', LpInteger: 'Integer', LpBinary: 'Binary'}
LpConstraintLE, LpConstraintEQ, LpConstraintGE = -1, 0, 1
LpConstraintSenses = {LpConstraintEQ: '=', LpConstraintLE: '<=', LpConstraintGE: '>='}
LpStatusNotSolved, LpStatusOptimal, LpStatusInfeasible = 0, 1, -1
LpStatusUnbounded, LpStatusUndefined = -2, -3
LpStatus = {LpStatusNotSolved: 'Not Solved', LpStatusOptimal: 'Optimal',
            LpStatusInfeasible: 'Infeasible', LpStatusUnbounded: 'Unbounded',
            LpStatusUndefined: 'Undefined'}
LpSolutionNoSolutionFound, LpSolutionOptimal, LpSolutionIntegerFeasible = 0, 1, 2
LpSolutionInfeasible, LpSolutionUnbounded = -1, -2
LpSolution = {LpSolutionNoSolutionFound: 'No Solution Found',
              LpSolutionOptimal: 'Optimal Solution Found',
              LpSolutionIntegerFeasible: 'Solution Found',
              LpSolutionInfeasible: 'No Solution Exists',
              LpSolutionUnbounded: 'Solution is Unbounded'}
EPS = 1e-7
_SENSE = {LpConstraintLE: '<=', LpConstraintGE: '>=', LpConstraintEQ: '=='}


class LpSolveStatus(IntEnum):
    """PuLP 4's status enum (same codes as LpStatus)."""
    NotSolved = 0
    Optimal = 1
    Infeasible = -1
    Unbounded = -2
    Undefined = -3


class PulpError(MandateError):
    pass


class PulpSolverError(PulpError):
    pass


# ============================================================================ solvers (HiGHS only)

class LpSolver:
    """Accepted where PuLP takes a solver object; almopt always solves with HiGHS (highspy).
    ``timeLimit`` and solver parameters (HiGHS option names) are passed on; ``msg`` is
    accepted and ignored (HiGHS output is off)."""

    def __init__(self, mip=True, msg=True, timeLimit=None, gapRel=None, gapAbs=None,
                 threads=None, **solverParams):
        self.mip, self.msg, self.timeLimit = mip, msg, timeLimit
        self.options = dict(solverParams)
        if gapRel is not None:
            self.options['mip_rel_gap'] = gapRel
        if gapAbs is not None:
            self.options['mip_abs_gap'] = gapAbs
        if threads is not None:
            self.options['threads'] = threads

    def available(self):
        return True


class HiGHS(LpSolver):
    pass


HiGHS_CMD = PULP_CBC_CMD = COIN_CMD = HiGHS     # other solvers: the engine's HiGHS
LpSolverDefault = HiGHS(msg=False)


def listSolvers(onlyAvailable=False):
    return ['HiGHS']


def getSolver(solver, *args, **kwargs):
    return HiGHS(*args, **kwargs)


# ============================================================================ scalar algebra

_FAST_NUM = (float, int, np.float64)
_NUMS = (int, float, np.integer, np.floating)


def _isnum(x):
    t = type(x)
    return t in _FAST_NUM or (t is not bool and (isinstance(x, _NUMS) or
                                                 isinstance(x, numbers.Number)))


class LpVariable:
    """A decision variable.  ``LpVariable(name, lowBound=None, upBound=None, cat=LpContinuous)``
    makes one (free by default, as in PuLP); ``LpVariable.dicts(name, indices, ...)`` makes a
    dict of them that is one block of columns underneath (``LpVarDict``).  Each element of a
    dict is a view of one column: same object every time, hashable, with PuLP's attributes
    (``name``, ``lowBound``, ``upBound``, ``cat``, ``varValue``, ``dj``, ``value()``)."""
    __slots__ = ('blk', 'j')

    def __init__(self, name, lowBound=None, upBound=None, cat=LpContinuous, e=None):
        if e is not None:
            raise NotImplementedError('LpVariable(e=...) (column-wise modelling) is not '
                                      'supported')
        ix = Table(name, 1, label=[''])
        blk = _new_block(name, ix, lowBound, upBound, cat)
        blk.keys = [None]
        blk.views = {0: self}
        blk.expr = Expr(None, {ix.space: Part(ix.space, ROWS, ix.codes, ix, None,
                                              [Term(blk, 'map', None, np.ones(1))],
                                              np.zeros(1))}, var=blk)
        self.blk, self.j = blk, 0

    @staticmethod
    def _view(blk, j):
        v = blk.views.get(j) if blk.views is not None else None
        if v is None:
            v = object.__new__(LpVariable)
            v.blk, v.j = blk, j
            if blk.views is None:
                blk.views = {}
            blk.views[j] = v
        return v

    # ------------------------------------------------------------------ dicts
    @classmethod
    def dicts(cls, name, indices=None, lowBound=None, upBound=None, cat=LpContinuous,
              indexStart=None):
        """A dict of variables keyed by ``indices``: an ``Table`` (one variable per row; the
        fast form), a list of keys, or a tuple of key lists (nested dicts ``x[i][j]``, as
        PuLP).  Bounds: numbers as in PuLP, or per key (a column of the Table, an array in
        its order, a dict)."""
        return _var_dict(name, indices, lowBound, upBound, cat, nested=True)

    @classmethod
    def dict(cls, name, indices=None, lowBound=None, upBound=None, cat=LpContinuous):
        """As ``dicts``; several index lists give one dict keyed by tuples (PuLP)."""
        return _var_dict(name, indices, lowBound, upBound, cat, nested=False)

    @classmethod
    def matrix(cls, name, indices=None, lowBound=None, upBound=None, cat=LpContinuous,
               indexStart=None):
        """Nested lists of variables (PuLP)."""
        d = _var_dict(name, indices, lowBound, upBound, cat, nested=True)

        def lists(x):
            return [lists(v) for v in x.values()] if isinstance(x, (dict, LpVarDict)) \
                else x
        return lists(d)

    # ------------------------------------------------------------------ attributes
    @property
    def name(self):
        k = self.blk.keys[self.j] if self.blk.keys is not None else _key_of(self.blk, self.j)
        if self.blk.n == 1 and k is None:
            return self.blk.name
        k = '_'.join(map(str, k)) if isinstance(k, tuple) else str(k)
        return f'{self.blk.name}_{k}'

    def _bound(self, which):
        from .lp import resolve_bound
        v = float(resolve_bound(getattr(self.blk, which), self.blk.ix, self.blk.n)[self.j])
        return None if np.isinf(v) else v

    def _set_bound(self, which, v):
        b = self.blk
        if which in b.own:                       # the block's own array: set in place
            arr = getattr(b, which)
        else:                                    # first set: copy whatever was given
            from .lp import resolve_bound
            arr = np.array(resolve_bound(getattr(b, which), b.ix, b.n), float)
            setattr(b, which, arr)
            b.own = b.own + (which,)
        arr[self.j] = (-INF if which == 'lb' else INF) if v is None else float(v)

    lowBound = property(lambda s: s._bound('lb'), lambda s, v: s._set_bound('lb', v))
    upBound = property(lambda s: s._bound('ub'), lambda s, v: s._set_bound('ub', v))

    @property
    def cat(self):
        return LpInteger if self.blk.integer else LpContinuous

    @cat.setter
    def cat(self, c):
        if self.blk.n > 1 and bool(self.blk.integer) != (c != LpContinuous):
            raise PulpError('the category is set for the whole dict (one block)')
        self.blk.integer = c != LpContinuous

    def bounds(self, low, up):
        self.lowBound, self.upBound = low, up

    def positive(self):
        self.lowBound = 0

    @property
    def varValue(self):
        x = self.blk.x
        return None if x is None else float(x[self.j])

    @varValue.setter
    def varValue(self, v):
        if self.blk.x is None:
            self.blk.x = np.full(self.blk.n, np.nan)
        self.blk.x = np.array(self.blk.x, float)
        self.blk.x[self.j] = np.nan if v is None else v

    setInitialValue = lambda self, val, check=True: setattr(self, 'varValue', val)

    @property
    def dj(self):
        d = self.blk.dj
        return None if d is None else float(d[self.j])

    def value(self):
        return self.varValue

    def valueOrDefault(self):
        v = self.varValue
        if v is not None:
            return v
        lo, up = self.lowBound, self.upBound
        return lo if lo is not None and lo > 0 else up if up is not None and up < 0 else 0.0

    def roundedValue(self, eps=1e-5):
        v = self.varValue
        return round(v) if self.cat == LpInteger and v is not None and \
            abs(v - round(v)) <= eps else v

    def fixValue(self):
        v = self.varValue
        if v is not None:
            self.lowBound = self.upBound = v

    def isInteger(self):
        return self.cat == LpInteger

    def isBinary(self):
        return self.cat == LpInteger and self.lowBound == 0 and self.upBound == 1

    def isFree(self):
        return self.lowBound is None and self.upBound is None

    def isConstant(self):
        return self.lowBound is not None and self.lowBound == self.upBound

    def isPositive(self):
        return self.lowBound == 0 and self.upBound is None

    # ------------------------------------------------------------------ algebra
    def _to_expr(self):
        return LpAffineExpression(self)._to_expr()

    def _aff(self, k=1.0):
        e = LpAffineExpression()
        dict.__setitem__(e, self, float(k))
        return e

    def __add__(self, o):
        return self._aff() + o

    __radd__ = __add__

    def __sub__(self, o):
        return self._aff() - o

    def __rsub__(self, o):
        return o + self._aff(-1.0)

    def __mul__(self, o):
        if _isnum(o):
            return self._aff(o)
        return self._aff() * o

    __rmul__ = __mul__

    def __truediv__(self, o):
        return self._aff() / o

    def __neg__(self):
        return self._aff(-1.0)

    def __pos__(self):
        return self

    def __le__(self, o):
        return self._aff() <= o

    def __ge__(self, o):
        return self._aff() >= o

    def __eq__(self, o):
        return self._aff() == o

    __hash__ = object.__hash__

    def __repr__(self):
        return self.name

    __str__ = __repr__


def _key_of(blk, j):
    ix = blk.ix
    if ix.label is not None and not callable(ix.label):
        return ix.label[j]
    if ix.keyed:
        from .model import Model
        r = Model('names')
        r.register(ix)
        return r.decode(ix.space, ix.codes[j])
    return j


def _new_block(name, ix, lowBound, upBound, cat):
    if cat not in (LpContinuous, LpInteger, LpBinary):
        raise PulpError(f'unknown category {cat!r}')
    lb = -INF if lowBound is None else lowBound
    ub = INF if upBound is None else upBound
    if cat == LpBinary:
        lb = 0.0 if lowBound is None else lowBound
        ub = 1.0 if upBound is None else upBound
    for v, w in ((lb, 'lowBound'), (ub, 'upBound')):
        if isinstance(v, Column) and v.index is not None and v.index is not ix:
            raise LabelError(f'{w} of {name!r}: a column of {v.index.name!r}, but the '
                             f'variables are over {ix.name!r}')
    return Block(name, ix, lb, ub, integer=cat != LpContinuous)


def _var_dict(name, indices, lowBound, upBound, cat, nested=True, m=None):
    keys, dims = None, 1
    if isinstance(indices, Table):
        ix = indices
    else:
        if indices is None:
            raise PulpError('LpVariable.dicts: give the indices')
        tup = isinstance(indices, tuple) and len(indices) and \
            all(not isinstance(x, (str, bytes)) and hasattr(x, '__iter__') for x in indices)
        if tup and len(indices) > 1:
            import itertools
            keys = list(itertools.product(*[list(x) for x in indices]))
            dims = len(indices) if nested else 1
        else:
            keys = list(indices[0] if tup else indices)
        ix = Table(name, len(keys), label=keys)
    blk = _new_block(name, ix, lowBound, upBound, cat)
    blk.keys, blk.dims = keys, dims
    e = LpVarDict(m, {ix.space: Part(ix.space, KEYED if ix.keyed else ROWS, ix.codes, ix, None,
                                     [Term(blk, 'map', None, np.ones(ix.n))],
                                     np.zeros(ix.n))}, var=blk)
    blk.expr = e
    return e


class LpAffineExpression(dict):
    """A linear expression {LpVariable: coefficient} + constant, as PuLP's.  Combined with a
    dict of expressions (an almopt ``Expr``) it becomes one."""
    __slots__ = ('constant', 'name')

    def __init__(self, e=None, constant=0.0, name=None):
        dict.__init__(self)
        self.constant, self.name = constant, name
        if e is None:
            return
        if isinstance(e, LpAffineExpression):
            dict.update(self, e)
            self.constant = e.constant + constant
        elif isinstance(e, LpVariable):
            dict.__setitem__(self, e, 1.0)
        elif isinstance(e, dict):
            for v, c in e.items():
                dict.__setitem__(self, v, float(c))
        elif _isnum(e):
            self.constant = e + constant
        else:
            for v, c in e:
                dict.__setitem__(self, v, float(c))

    # ------------------------------------------------------------------ building
    def addterm(self, key, value):
        dict.__setitem__(self, key, self.get(key, 0.0) + value)

    def addInPlace(self, other, sign=1):
        if other is None or (isinstance(other, int) and other == 0):
            return self
        if isinstance(other, LpVariable):
            dict.__setitem__(self, other, self.get(other, 0.0) + sign)
        elif isinstance(other, LpAffineExpression):
            self.constant += other.constant * sign
            get = self.get
            for v, x in other.items():
                dict.__setitem__(self, v, get(v, 0.0) + x * sign)
        elif isinstance(other, Expr):
            raise TypeError('in-place addition of a dict of expressions to a scalar one: use '
                            'e = e + other')
        elif isinstance(other, dict):
            for e in other.values():
                self.addInPlace(e, sign)
        elif _isnum(other):
            self.constant += other * sign
        elif hasattr(other, '__iter__'):
            for e in other:
                self.addInPlace(e, sign)
        else:
            raise TypeError(f'cannot add {type(other).__name__} to an expression')
        return self

    def subInPlace(self, other):
        return self.addInPlace(other, -1)

    def copy(self):
        return LpAffineExpression(self, name=self.name)

    def emptyCopy(self):
        return LpAffineExpression()

    def isAtomic(self):
        return len(self) == 1 and self.constant == 0 and next(iter(self.values())) == 1

    def isNumericalConstant(self):
        return len(self) == 0

    def atom(self):
        return next(iter(self))

    # ------------------------------------------------------------------ values
    def value(self):
        s = self.constant
        for v, x in self.items():
            if v.varValue is None:
                return None
            s += v.varValue * x
        return s

    def valueOrDefault(self):
        return self.constant + sum(v.valueOrDefault() * x for v, x in self.items())

    # ------------------------------------------------------------------ engine
    def _to_expr(self):
        by = {}
        for v, x in self.items():
            if x != 0.0:
                c = by.get(v.blk)
                if c is None:
                    c = by[v.blk] = ([], [])
                c[0].append(v.j)
                c[1].append(x)
        terms = [Term(b, 'coo', np.zeros(len(cols), np.int64), np.asarray(cols, np.int64),
                      np.asarray(vals, float)) for b, (cols, vals) in by.items()]
        owners = {b.owner for b in by}           # all made by one problem: it owns the result
        m = owners.pop() if len(owners) == 1 else None
        return Expr(m, {SCALAR: Part(SCALAR, ONE, np.zeros(1, np.int64), None, None, terms,
                                        np.array([float(self.constant)]))})

    @classmethod
    def _from_row(cls, p, r):
        out = cls(constant=float(p.const[r]))
        for t in p.terms:
            if t.kind == 'map':
                c = int(t.cols(p.R)[r])
                cols, vals = ([c], [t.b[r]]) if c >= 0 else ([], [])
            elif t.kind == 'coo':
                sel = t.a == r
                cols, vals = t.b[sel], t.c[sel]
            else:
                cols = np.nonzero(t.a[r])[0]
                vals = t.a[r, cols]
            for c, x in zip(cols, vals):
                if x != 0.0:
                    out.addterm(LpVariable._view(t.blk, int(c)), float(x))
        return out

    # ------------------------------------------------------------------ algebra
    def __add__(self, o):
        if isinstance(o, Expr):
            return self._to_expr() + o
        if isinstance(o, (Column, StackedColumn)) or isinstance(o, np.ndarray):
            return self._to_expr() + o
        return self.copy().addInPlace(o)

    __radd__ = __add__

    def __iadd__(self, o):
        if isinstance(o, (Expr, Column, StackedColumn, np.ndarray)):
            return self._to_expr() + o
        return self.addInPlace(o)

    def __sub__(self, o):
        if isinstance(o, (Expr, Column, StackedColumn, np.ndarray)):
            return self._to_expr() - o
        return self.copy().addInPlace(o, -1)

    def __isub__(self, o):
        if isinstance(o, (Expr, Column, StackedColumn, np.ndarray)):
            return self._to_expr() - o
        return self.addInPlace(o, -1)

    def __rsub__(self, o):
        return (-self) + o

    def __neg__(self):
        out = LpAffineExpression(constant=-self.constant)
        for v, x in self.items():
            dict.__setitem__(out, v, -x)
        return out

    def __pos__(self):
        return self

    def __mul__(self, o):
        if _isnum(o):
            out = LpAffineExpression(constant=self.constant * o)
            for v, x in self.items():
                dict.__setitem__(out, v, x * o)
            return out
        if isinstance(o, LpVariable):
            o = LpAffineExpression(o)
        if isinstance(o, LpAffineExpression):
            if len(self) and len(o):
                raise NonLinearError('product of two expressions with variables is not linear')
            return self * o.constant if len(self) else o * self.constant
        if isinstance(o, (Expr, Column, StackedColumn, np.ndarray)):
            return self._to_expr() * o
        return NotImplemented

    __rmul__ = __mul__

    def __truediv__(self, o):
        if isinstance(o, LpAffineExpression) and not len(o):
            o = o.constant
        if not _isnum(o):
            raise NonLinearError('division by an expression with variables is not linear')
        return self * (1.0 / o)

    def _cmp(self, o, sense):
        if isinstance(o, (Expr, Column, StackedColumn, np.ndarray)):
            e = self._to_expr()
            return e <= o if sense < 0 else e >= o if sense > 0 else e == o
        if _isnum(o):                            # the common case: no copy of a copy
            c = LpConstraint(sense=sense)
            dict.update(c, self)
            c.constant = self.constant - o
            return c
        return LpConstraint(self - o, sense)

    def __le__(self, o):
        return self._cmp(o, LpConstraintLE)

    def __ge__(self, o):
        return self._cmp(o, LpConstraintGE)

    def __eq__(self, o):
        return self._cmp(o, LpConstraintEQ)

    __hash__ = None

    def between(self, lo=None, hi=None):
        return self._to_expr().between(lo, hi)

    def __bool__(self):
        return bool(len(self)) or self.constant != 0

    def __repr__(self):
        terms = ' + '.join(f'{x:g}*{v.name}' for v, x in self.items()) or '0'
        return f'{terms} + {self.constant:g}' if self.constant else terms

    __str__ = __repr__


class LpConstraint(LpAffineExpression):
    """``expression (<=|>=|==) rhs`` as PuLP's: the expression with the constant moved,
    ``sense`` (LpConstraintLE/GE/EQ), ``name``; after a solve ``pi`` (the dual: change of
    the objective per unit of right-hand side, in the problem's own sense) and ``slack``."""
    __slots__ = ('sense', '_g')

    def __init__(self, e=None, sense=LpConstraintEQ, name=None, rhs=None):
        LpAffineExpression.__init__(self, e, name=name)
        if rhs is not None:
            self.constant -= rhs
        self.sense, self._g = sense, None

    def _engine(self):
        return Constraint(LpAffineExpression._to_expr(self), _SENSE[self.sense])

    def getLb(self):
        return None if self.sense == LpConstraintLE else -self.constant

    def getUb(self):
        return None if self.sense == LpConstraintGE else -self.constant

    def changeRHS(self, RHS):
        self.constant = -RHS

    @property
    def pi(self):
        return None if self._g is None else _group_pi(self._g, scalar=True)

    @property
    def slack(self):
        return None if self._g is None else _group_slack(self._g, scalar=True)

    def valid(self, eps=0):
        v = self.value()
        if self.sense == LpConstraintEQ:
            return abs(v) <= eps
        return v * self.sense >= -eps

    def makeElasticSubProblem(self, *args, **kwargs):
        return FixedElasticSubProblem(self, *args, **kwargs)

    def __repr__(self):
        rhs = -self.constant
        lhs = ' + '.join(f'{x:g}*{v.name}' for v, x in self.items()) or '0'
        return f'{lhs} {LpConstraintSenses[self.sense]} {rhs:g}'

    __str__ = __repr__


# ============================================================================ dicts of variables

class LpVarDict(Expr):
    """A dict of variables (``LpVariable.dicts``) that is one block of columns: indexable by
    key like PuLP's (``buy[17]``, ``cash['EUR']``, ``x[i][j]``), iterable over its keys, and an
    expression over its rows for the fast forms (``lpSum(buy)``, ``lpDot(bonds.price, buy)``,
    ``buy - sell``)."""
    __slots__ = ()

    @property
    def _blk(self):
        return self.var

    def keys(self):
        b = self.var
        if b.keys is not None and b.dims > 1:
            return list(dict.fromkeys(k[0] for k in b.keys))
        if b.keys is not None:
            return list(b.keys)
        return [_key_of(b, j) for j in range(b.n)]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        b = self.var
        return len(self.keys()) if b.dims > 1 else b.n

    def values(self):
        return [self[k] for k in self.keys()]

    def items(self):
        return [(k, self[k]) for k in self.keys()]

    def __contains__(self, k):
        try:
            self._col(k)
            return True
        except (KeyError, LabelError):
            return False

    def get(self, k, default=None):
        try:
            return self[k]
        except (KeyError, LabelError):
            return default

    def _col(self, k):
        b = self.var
        ix = b.ix
        if b.keys is not None or (ix.label is not None and not callable(ix.label)):
            return int(ix.key_positions([k])[0])
        if ix.keyed:
            return self._row_pos(self.one(), k)
        if isinstance(k, (int, np.integer)) and 0 <= k < ix.n:
            return int(k)
        raise KeyError(k)

    def __getitem__(self, k):
        b = self.var
        lk = b.views                               # fast path: a key seen before
        if lk is not None:
            try:
                v = lk[('k', k)]
                return v
            except (KeyError, TypeError):
                pass
        if isinstance(k, (Column, StackedColumn, list, np.ndarray)):
            return Expr.__getitem__(self, k)
        if b.dims == 1 and (lk is None or ('all',) not in lk):
            self._key_table()                     # first access by key: all keys at once
            try:
                return b.views[('k', k)]
            except (KeyError, TypeError):
                pass
        if b.dims > 1 and not (isinstance(k, tuple) and len(k) == b.dims):
            sub = [(kk[1:] if len(kk) > 2 else kk[1], j) for j, kk in enumerate(b.keys)
                   if kk[0] == k]
            if not sub:
                raise KeyError(k)
            out = {}
            for kk, j in sub:
                if isinstance(kk, tuple):
                    out.setdefault(kk[0], {})[kk[1:] if len(kk) > 2 else kk[1]] = \
                        LpVariable._view(b, j)
                else:
                    out[kk] = LpVariable._view(b, j)
            return out
        v = LpVariable._view(b, self._col(k))
        if b.views is None:
            b.views = {}
        b.views[('k', k)] = v
        return v

    def _key_table(self):
        b = self.var
        if b.views is None:
            b.views = {}
        lk = b.views
        view = LpVariable._view
        for j, k in enumerate(self.keys()):
            lk[('k', k)] = view(b, j)
        lk[('all',)] = True

    def __repr__(self):
        return f'LpVarDict({self.var.name!r}, {self.var.n} variables over {self.var.ix.name!r})'


# ============================================================================ sums and products

def lpSum(vector, by=None):
    """The sum of the elements of ``vector`` (PuLP): a list or generator of variables,
    expressions and numbers, a dict (its values) -- or, the fast form, a whole dict of
    expressions (``lpSum(buy)``).  ``by=``: one total per label of a column of the rows
    (``by=bonds.issuer``, ``by=(bonds.sector, bonds.rating)``): a dict of expressions."""
    if isinstance(vector, Expr):
        return vector.sum(by)
    if by is not None:
        raise TypeError('lpSum(..., by=) groups a dict of expressions (made from an Table), '
                        'not a list')
    if isinstance(vector, LpAffineExpression):
        return vector.copy()
    acc = LpAffineExpression()
    vec = None
    items = vector.values() if isinstance(vector, dict) else \
        (vector,) if isinstance(vector, LpVariable) or _isnum(vector) else vector
    get = acc.get
    setitem = dict.__setitem__
    for e in items:
        t = type(e)
        if t is LpAffineExpression:
            acc.constant += e.constant
            for v, x in e.items():
                setitem(acc, v, get(v, 0.0) + x)
        elif t is LpVariable:
            setitem(acc, e, get(e, 0.0) + 1.0)
        elif isinstance(e, Expr):
            vec = e if vec is None else vec + e
        else:
            acc.addInPlace(e)
    if vec is not None:
        return vec if not len(acc) and acc.constant == 0 else vec + acc
    return acc


def _vector_like(x):
    return isinstance(x, (list, tuple, np.ndarray)) or (hasattr(x, '__iter__') and
                                                        not isinstance(x, (str, dict)))


def lpDot(v1, v2, by=None):
    """The dot product of two vectors (PuLP).  Fast form: a dict of expressions and data for
    its rows -- a column (``lpDot(bonds.price, buy)``), an array in the index's order, a dict
    {key: value} -- matched by label; a matrix column gives one total per column
    (``lpDot(bonds.kr, post)``: one row per key rate).  ``by=``: totals per label."""
    if isinstance(v2, Expr) and not isinstance(v1, Expr):
        v1, v2 = v2, v1
    if isinstance(v1, Expr):
        if isinstance(v2, Expr):
            out = v1 * v2
        elif isinstance(v2, (Column, StackedColumn)) and \
                (v2.cols[0] if isinstance(v2, StackedColumn) else v2).ndim == 2:
            if by is not None:
                raise TypeError('lpDot(matrix column, e) already gives one row per column')
            return v1._dot(v2)
        else:
            out = v1 * v2
        return out.sum(by)
    if by is not None:
        raise TypeError('lpDot(..., by=) needs a dict of expressions made from an Table')
    if not _vector_like(v1) and not _vector_like(v2):
        return v1 * v2
    if not _vector_like(v1):
        return lpDot([v1] * len(v2), v2)
    if not _vector_like(v2):
        return lpDot(v1, [v2] * len(v1))
    return lpSum([lpDot(e1, e2) for e1, e2 in zip(v1, v2)])


def lpMax(*exprs, name=None):
    """Row-by-row maximum of expressions over the same rows (a convex helper: may only be
    minimised or bounded above)."""
    exprs = [e._to_expr() if hasattr(e, '_to_expr') else e for e in exprs]
    return _maximum(None, *exprs, name=name)


def lpPiecewise(e, x, y=None, *, slopes=None, at0=0.0, name=None):
    """A convex piecewise-linear function of each row of ``e``: through the points (x, y), or
    with breakpoints ``x`` and one slope per segment (``slopes``, numbers or columns)."""
    if hasattr(e, '_to_expr'):
        e = e._to_expr()
    return _pwl(None, e, x, y, slopes=slopes, at0=at0, name=name)


def value(x):
    """The value of a variable, expression, constraint or number after a solve (PuLP); a dict
    of expressions gives an array in its row order."""
    if x is None or _isnum(x):
        return x
    if isinstance(x, Expr):
        return expr_value(x)
    if hasattr(x, 'value'):
        return x.value()
    return x


def valueOrDefault(x):
    if _isnum(x):
        return x
    return x.valueOrDefault()


def expr_value(e):
    out = {}
    for k, p in e.parts.items():
        v = p.const.astype(float).copy()
        for t in p.terms:
            if t.blk.x is None:
                return None
            v += t.values(t.blk.x, p.R)
        out[k] = v
    if len(out) == 1:
        v = next(iter(out.values()))
        return float(v[0]) if SCALAR in out else v
    return out


# ============================================================================ constraint views

def _rows(g):
    sol = None if g.sol is None else g.sol()
    if sol is None or g.start is None:
        return None
    return sol, g.start, g.start + g.R


def _group_pi(g, scalar=False):
    r = _rows(g)
    if r is None:
        return None
    sol, s, e = r
    d = sol.m.sense * sol.res.row_dual[s:e]
    return float(d[0]) if scalar else d


def _group_slack(g, scalar=False):
    r = _rows(g)
    if r is None:
        return None
    sol, s, e = r
    act, lo, hi = sol.res.row_act[s:e], sol.lp.row_lo[s:e], sol.lp.row_hi[s:e]
    if g.sense == '<=':
        v = hi - act
    elif g.sense in ('>=', '=='):
        v = act - lo
    else:
        with np.errstate(invalid='ignore'):
            v = np.minimum(hi - act, act - lo)
    return float(v[0]) if scalar else v


class LpConstraintGroup:
    """A named family of rows added in one statement (``prob += e <= cap, 'issuer'``): ``pi``
    and ``slack`` are arrays in row order (floats for a single scalar row), ``labels`` the
    row labels; ``group['EUR']`` one row."""

    def __init__(self, prob, g):
        self.prob, self.g = prob, g

    name = property(lambda s: s.g.name)

    @property
    def scalar(self):
        return self.g.part.space == SCALAR and self.g.R == 1

    @property
    def pi(self):
        return _group_pi(self.g, self.scalar)

    @property
    def slack(self):
        return _group_slack(self.g, self.scalar)

    @property
    def labels(self):
        return [self.prob.decode(self.g.part.space, c) for c in self.g.part.codes]

    def value(self):
        r = _rows(self.g)
        if r is None:
            return None
        sol, s, e = r
        v = sol.res.row_act[s:e]
        return float(v[0]) if self.scalar else v

    def __len__(self):
        return self.g.R

    def __getitem__(self, label):
        """One row, by its label as shown (``'EUR,10y'``, ``'74'``) or as codes/names."""
        labels = self.labels
        if isinstance(label, str) and label in labels:
            return _RowView(self, labels.index(label))
        codes = self.prob.encode(self.g.part.space, [label])
        hit = np.nonzero(self.g.part.codes == codes[0])[0]
        if not len(hit):
            raise KeyError(label)
        return _RowView(self, int(hit[0]))

    def __repr__(self):
        return f'LpConstraintGroup({self.name!r}, {self.g.R} row(s))'


class _RowView:
    def __init__(self, grp, r):
        self.grp, self.r = grp, r

    @property
    def name(self):
        return f'{self.grp.name}[{self.grp.labels[self.r]}]'

    @property
    def pi(self):
        v = _group_pi(self.grp.g)
        return None if v is None else float(v[self.r])

    @property
    def slack(self):
        v = _group_slack(self.grp.g)
        return None if v is None else float(v[self.r])


class _Constraints(Mapping):
    """``prob.constraints``: name -> constraint (PuLP 3's dict); calling it gives the list
    (PuLP 4's ``prob.constraints()``)."""

    def __init__(self, prob):
        self.prob = prob

    def __getitem__(self, name):
        p = self.prob
        if name in p._scalar:
            return p._scalar[name]
        return LpConstraintGroup(p, p.cons[name])

    def __iter__(self):
        return (k for k, g in self.prob.cons.items() if g.epi is None)

    def __len__(self):
        return sum(1 for _ in self)

    def __call__(self):
        return list(self.values())


class _Objective:
    """``prob.objective``: ``value(prob.objective)`` is the optimal objective (soft-row
    penalties included); ``.parts`` the value of each named term."""

    def __init__(self, prob):
        self.prob = prob

    name = property(lambda s: s.prob._obj_name)

    def value(self):
        sol = self.prob.solution
        return None if sol is None else sol.objective

    valueOrDefault = value

    @property
    def parts(self):
        sol = self.prob.solution
        return None if sol is None else dict(sol.parts)

    def __repr__(self):
        return f'objective {list(self.prob.obj_terms)}'


class _SolveResult(int):
    """``prob.solve()`` returns the status code (PuLP 3); ``.status`` / ``.objective`` give
    PuLP 4's view of the same result."""

    def __new__(cls, code, prob):
        obj = int.__new__(cls, code)
        obj._prob = prob
        return obj

    @property
    def status(self):
        return LpSolveStatus(int(self))

    @property
    def objective(self):
        return self._prob.objective.value()

    status_str = property(lambda s: LpStatus[int(s)])


# ============================================================================ the problem

def _as_expr(x):
    if isinstance(x, Expr):
        return x
    if hasattr(x, '_to_expr'):
        return x._to_expr()
    if _isnum(x):
        return Expr(None, {SCALAR: Part(SCALAR, ONE, np.zeros(1, np.int64), None, None, [],
                                        np.array([float(x)]))})
    raise TypeError(f'not an expression: {type(x).__name__}')


class LpProblem(Model):
    """A mandate as a PuLP problem.  ``prob += expression`` sets the objective,
    ``prob += constraint, 'name'`` adds a named constraint (a family of rows if the
    constraint compares dicts of expressions), ``prob.solve()`` returns the status."""

    def __init__(self, name='NoName', sense=LpMinimize):
        super().__init__(name)
        if sense not in (LpMinimize, LpMaximize):
            raise PulpError(f'sense must be LpMinimize or LpMaximize, not {sense!r}')
        self.sense = float(sense)
        self.status, self.sol_status = LpStatusNotSolved, LpSolutionNoSolutionFound
        self._solution = None
        self.solver = None
        self._scalar = {}
        self._extra = {}                     # objective terms from elastic sub-problems
        self._main = {}                      # the user's objective terms
        self._obj_name = None
        self._cnum = 0

    # ------------------------------------------------------------------ PuLP's statements
    def __iadd__(self, other):
        name = None
        if isinstance(other, tuple):
            other, name = other
        if other is True:
            return self
        if other is False:
            raise TypeError('A False object cannot be passed as a constraint')
        if isinstance(other, (Constraint, LpConstraint)):
            self.addConstraint(other, name)
        elif isinstance(other, FixedElasticSubProblem):
            self.extend(other)
        elif isinstance(other, (Expr, LpAffineExpression, LpVariable)) or _isnum(other):
            if self._main:
                warnings.warn('Overwriting previously set objective.')
            self.setObjective(other, name=name)
        else:
            raise TypeError('Can only add LpConstraint, LpAffineExpression or True objects')
        return self

    def unusedConstraintName(self):
        while True:
            self._cnum += 1
            nm = f'_C{self._cnum}'
            if nm not in self.cons:
                return nm

    def addConstraint(self, constraint, name=None, *, penalty=None, band=None, tier=None,
                      relax=1.0):
        """Add a constraint (PuLP) -- or a family of named rows when it compares dicts of
        expressions.  Extensions (PuLP has no word for them): ``penalty=`` a soft row, violated
        at this cost per unit (the elastic constraint of PuLP, written in place), at most
        ``band`` (number, column or dict per label); ``tier=k`` a goal of priority k (tier 1's
        violations are minimised first, then tier 2's, ..., then the objective); ``relax=`` the
        row's weight when an infeasible mandate is explained."""
        if constraint is True:
            return None
        scal = constraint if isinstance(constraint, LpConstraint) else None
        if scal is not None and penalty is None and band is None and tier is None:
            name = name or scal.name or self.unusedConstraintName()
            if name in self.cons:
                raise PulpError(f'overlapping constraint names: {name}')
            scal.name, scal._g = name, self._add_row(name, scal, relax)
            self._scalar[name] = scal
            return scal
        if scal is not None:
            name = name or scal.name
            con = scal._engine()
        elif isinstance(constraint, Constraint):
            con = constraint
        else:
            raise TypeError('Can only add LpConstraint objects (or comparisons of '
                            'expressions)')
        name = name or self.unusedConstraintName()
        if name in self.cons:
            raise PulpError(f'overlapping constraint names: {name}')
        g = self.subject_to(name, con, soft=penalty, band=band, tier=tier, relax=relax)
        if scal is not None:
            scal.name, scal._g = name, g
            self._scalar[name] = scal
            return scal
        return LpConstraintGroup(self, g)

    add = addConstraint                       # PuLP 4

    def _add_row(self, name, scal, relax):
        """One scalar row straight into a group (PuLP's one-``prob +=``-per-row idiom): the
        same group ``subject_to`` makes, without the vector machinery."""
        by = {}
        for v, x in scal.items():
            if x != 0.0:
                c = by.get(v.blk)
                if c is None:
                    c = by[v.blk] = ([], [])
                c[0].append(v.j)
                c[1].append(x)
        for b in by:
            cur = self.blocks.get(b.name)
            if cur is not b:
                if cur is not None:
                    raise MandateError(f'two different variable blocks are named {b.name!r}')
                self._adopt_block(b)
                self._lp = None
        rhs = -float(scal.constant)
        lo = -INF if scal.sense == LpConstraintLE else rhs
        hi = INF if scal.sense == LpConstraintGE else rhs
        if not by:                                # no variables: holds, or cannot hold
            if lo > 1e-9 or hi < -1e-9:
                raise MandateError(f'constraint {name!r}: rows [{name!r}] have no variables '
                                   f'and cannot hold (0 must lie in [{lo:.6g}, {hi:.6g}])')
            self.notes.append(f'{name}: 1 row(s) without variables were dropped')
            return None
        terms = [Term(b, 'coo', np.zeros(len(cols), np.int64), np.asarray(cols, np.int64),
                      np.asarray(vals, float)) for b, (cols, vals) in by.items()]
        part = Part(SCALAR, ONE, np.zeros(1, np.int64), None, None, terms, np.zeros(1))
        g = ConGroup(name, part, np.array([lo]), np.array([hi]), None, None, relax, None)
        g.sense = _SENSE[scal.sense]
        self.cons[name] = g
        self._lp = None
        return g

    def setObjective(self, obj=None, *, name=None, **terms):
        """Set the objective (PuLP).  Extension: named terms, each reported separately
        (``prob.setObjective(cost=..., carry=...)``); ``value(prob.objective)`` is their sum."""
        if obj is not None:
            if terms:
                raise TypeError('give the objective or named terms, not both')
            terms = {name or getattr(obj, 'name', None) or 'objective': obj}
        self._obj_name = name or (getattr(obj, 'name', None) if obj is not None else None)
        self._main = {k: _as_expr(v) for k, v in terms.items()}
        self._set_terms()

    def _set_terms(self):
        terms = dict(self._main)
        for k, v in self._extra.items():
            if k in terms:
                raise PulpError(f'objective term {k!r} given twice')
            terms[k] = v
        self._objective(None, terms, self.sense)

    @property
    def objective(self):
        return _Objective(self)

    @objective.setter
    def objective(self, obj):
        self.setObjective(obj)

    def extend(self, other, use_objective=True):
        """Add an elastic sub-problem (``c.makeElasticSubProblem(...)``), a dict
        {name: constraint} or a list of constraints (PuLP)."""
        if isinstance(other, FixedElasticSubProblem):
            nm = other.name
            other.alterName(nm)
            self.addConstraint(other.constraint, nm + '_Constraint')
            if use_objective and other.objective_term is not None:
                self._extra[nm] = other.objective_term
                self._set_terms()
            return
        items = other.items() if isinstance(other, dict) else \
            ((c[0], c[1]) if isinstance(c, tuple) else (None, c) for c in other)
        for nm, c in items:
            self.addConstraint(c, nm)

    # ------------------------------------------------------------------ variables
    def add_variable(self, name, lowBound=None, upBound=None, cat=LpContinuous):
        """PuLP 4: a variable of this problem."""
        v = LpVariable(name, lowBound, upBound, cat)
        self.adopt(v.blk.expr)
        v.blk.owner = self
        return v

    def add_variable_dicts(self, name, indices=None, lowBound=None, upBound=None,
                           cat=LpContinuous, indexStart=None):
        """PuLP 4: ``LpVariable.dicts`` of this problem."""
        d = _var_dict(name, indices, lowBound, upBound, cat, nested=True, m=self)
        self._own(d)
        return d

    def add_variable_dict(self, name, indices=None, lowBound=None, upBound=None,
                          cat=LpContinuous):
        d = _var_dict(name, indices, lowBound, upBound, cat, nested=False, m=self)
        self._own(d)
        return d

    def _own(self, d):
        b = d.var
        cur = self.blocks.get(b.name)
        if cur is not None:
            raise MandateError(f'two different variable blocks are named {b.name!r}')
        self._adopt_block(b)
        b.owner = self
        self._lp = None

    def add_variable_matrix(self, name, indices=None, lowBound=None, upBound=None,
                            cat=LpContinuous, indexStart=None):
        """PuLP 4: variables of this problem in (nested) lists, indexed by position."""
        d = _var_dict(name, indices, lowBound, upBound, cat, nested=True, m=self)
        self._own(d)

        def lists(x):
            return [lists(v) for v in x.values()] if isinstance(x, (dict, LpVarDict)) else x
        return lists(d)

    def variables(self):
        """All variables, in column order (PuLP sorts by name)."""
        return [LpVariable._view(b, j) for b in self.blocks.values() for j in range(b.n)]

    def variablesDict(self):
        return {v.name: v for v in self.variables()}

    def numVariables(self):
        return sum(b.n for b in self.blocks.values())

    def numConstraints(self):
        return sum(g.R for g in self.cons.values())

    @property
    def constraints(self):
        return _Constraints(self)

    def get_constraint_by_name(self, name):
        return self.constraints.get(name)

    def isMIP(self):
        return any(b.integer for b in self.blocks.values())

    def checkDuplicateVars(self):
        return None

    # ------------------------------------------------------------------ extensions
    def tieBreak(self, var, weights):
        """Add ``weights`` (small, per variable of the dict) to the objective: an order-free
        perturbation that makes the optimum unique; left out of the reported objective."""
        return self.tiebreak(var, weights)

    def discrete(self, var, *, lot=None, minTicket=None, maxNames=None, weight=None):
        """Lots, minimum tickets and at most ``maxNames`` non-zero (the largest by
        ``weight`` x value) for a dict of variables, applied by round-and-repair when solved
        with ``method='round'``."""
        b = self.block(var)
        self.decl[b.name] = dict(lot=lot, min_ticket=minTicket, max_names=maxNames,
                                 weight=weight)

    # ------------------------------------------------------------------ solving
    def solve(self, solver=None, *, method='lp', pricing=None, options=None, time_limit=None,
              explain=True, timings=None, warm=None, **kwargs):
        """Solve with HiGHS and return the status (PuLP).  Extensions: ``method='round'``
        (round-and-repair of ``discrete`` declarations), ``pricing={'buy': dict(k0=300)}``
        (exact column pricing), ``options`` (HiGHS options).  If the mandate cannot hold, the
        status is LpStatusInfeasible and ``prob.solution.relaxation`` lists the smallest
        weighted relaxation by named row; the variables hold that relaxed plan."""
        from .solve import solve_model
        solver = solver or self.solver
        opts = dict(options or {})
        tl = time_limit
        if solver is not None:
            opts.update(getattr(solver, 'options', None) or {})
            tl = tl if tl is not None else getattr(solver, 'timeLimit', None)
        sol = solve_model(self, method=method, pricing=pricing, options=opts or None,
                          time_limit=60.0 if tl is None else float(tl), explain=explain,
                          timings=timings, warm=warm)
        return self._take(sol)

    resolve = solve

    @property
    def solution(self):
        """The Solution of the last solve (report, duals by label, soft rows, relaxation)."""
        s = self._solution
        return s() if isinstance(s, weakref.ref) else s

    def _take(self, sol, strong=True):
        """Write a Solution into the problem's variables and constraints (PuLP's side
        effects of ``solve``).  ``strong=False`` (sessions, decisions): the problem refers to
        its solution weakly, so that the pair is freed as soon as the caller drops it."""
        self._solution = sol if strong else weakref.ref(sol)
        st = sol.status
        if st == 'optimal':
            code, sc = LpStatusOptimal, (LpSolutionIntegerFeasible if self.isMIP()
                                         else LpSolutionOptimal)
        elif st == 'relaxed' or 'Infeasible' in st:
            code, sc = LpStatusInfeasible, LpSolutionInfeasible
        elif st == 'unbounded' or 'Unbounded' in st:
            code, sc = LpStatusUnbounded, LpSolutionUnbounded
        else:
            code, sc = LpStatusUndefined, LpSolutionNoSolutionFound
        self.status, self.sol_status = code, sc
        x, cd = sol.x, sol.res.col_dual
        for b in sol.lp.blocks:
            b.x = x[b.start:b.start + b.n]
            b.dj = self.sense * cd[b.start:b.start + b.n]
        ref = weakref.ref(sol)
        for g in self.cons.values():
            g.sol = ref
        return _SolveResult(code, self)

    def valid(self, eps=0):
        return self.status == LpStatusOptimal

    # ------------------------------------------------------------------ files
    def writeLP(self, filename, writeSOS=1, mip=1, max_length=100):
        """The model in CPLEX LP format (names sanitised)."""
        with open(filename, 'w') as f:
            f.write(self.to_lp())
        return self.variables()

    def writeMPS(self, filename, mpsSense=0, rename=0, mip=1, with_objsense=False):
        """The model in MPS format (written by HiGHS)."""
        from .lp import new_highs, pass_model
        lp = self.compile()
        h = new_highs()
        pass_model(h, lp.cost + lp.tb, lp.col_lb, lp.col_ub, lp.row_lo, lp.row_hi,
                   lp.A_indptr, lp.A_indices, lp.A_data, lp.integrality)
        h.writeModel(str(filename))
        return self.variables()

    def __repr__(self):
        return (f'LpProblem({self.name!r}, {LpSenses[int(self.sense)]}, '
                f'{self.numVariables()} variables, {self.numConstraints()} rows)')


# ============================================================================ elastic constraints

class FixedElasticSubProblem:
    """PuLP's elastic constraint: ``c.makeElasticSubProblem(penalty=, proportionFreeBound=,
    proportionFreeBoundList=)`` then ``prob.extend(sub)``.  The constraint gets three new
    variables per row: a free one, penalty-free within ``proportionFreeBound`` x |rhs|, and an
    upward and a downward one priced at ``penalty`` (PuLP's sign convention: the objective term
    ``penalty * up - penalty * low`` is added to the objective in the problem's own sense, so a
    maximisation needs a negative penalty).  Works on scalar constraints and on families."""

    def __init__(self, constraint, penalty=None, proportionFreeBound=None,
                 proportionFreeBoundList=None):
        if isinstance(constraint, LpConstraint):
            nm = constraint.name or 'elastic'
            con = constraint._engine()
        elif isinstance(constraint, Constraint):
            nm, con = 'elastic', constraint
        else:
            raise TypeError('makeElasticSubProblem needs a constraint')
        if con.sense == 'range':
            raise PulpError('a ranged constraint (between) cannot be made elastic')
        self.name = f'{nm}_elastic_SubProblem'
        p = con.expr.one('elastic constraint')
        rhs_const = p.const.copy()                         # = -RHS per row
        if proportionFreeBound:
            proportionFreeBoundList = (proportionFreeBound, proportionFreeBound)
        z = np.zeros(p.R)
        free_lb, free_ub = z, z
        if proportionFreeBoundList:
            free_ub = np.abs(rhs_const * proportionFreeBoundList[0])
            free_lb = -np.abs(rhs_const * proportionFreeBoundList[1])
        on = penalty is not None
        self._vars = {}
        add = None
        for key, lb, ub in (('free', free_lb, free_ub), ('up', z, np.full(p.R, INF) if on else z),
                            ('low', np.full(p.R, -INF) if on else z, z)):
            ix = Table(f'{self.name}_{key}', p.R)
            ix.space, ix.codes, ix.key = p.space, p.codes, ()
            b = Block(ix.name, ix, lb, ub, origin='elastic')
            e = Expr(None, {p.space: Part(p.space, p.kind, p.codes, None, None,
                                          [Term(b, 'map', None, np.ones(p.R))], np.zeros(p.R))},
                     var=b)
            b.expr = e
            self._vars[key] = e
            add = e if add is None else add + e
        self.constraint = Constraint(con.expr + add, con.sense)
        self.RHS = -rhs_const
        self.objective_term = (penalty * self._vars['up'].sum()
                               - penalty * self._vars['low'].sum()) if on else None

    def alterName(self, name):
        pass

    def _val(self, key):
        v = expr_value(self._vars[key])
        return 0.0 if v is None else v

    def findLHSValue(self):
        """The left-hand side without the elastic variables."""
        return expr_value(self.constraint.expr) + self.RHS - self._val('free') \
            - self._val('up') - self._val('low') if self.RHS.size > 1 else \
            float(expr_value(self.constraint.expr) + self.RHS[0] - self._val('free')
                  - self._val('up') - self._val('low'))

    def findDifferenceFromRHS(self):
        return self.findLHSValue() - (self.RHS if self.RHS.size > 1 else float(self.RHS[0]))

    def isViolated(self):
        v = np.abs(np.asarray(self._val('up')) + np.asarray(self._val('low'))) >= EPS
        return bool(np.any(v))


__all__ = [n for n in dir() if n.startswith(('Lp', 'lp')) or n in (
    'value', 'valueOrDefault', 'HiGHS', 'HiGHS_CMD', 'PULP_CBC_CMD', 'COIN_CMD', 'LpSolver',
    'LpSolverDefault', 'PulpError', 'PulpSolverError', 'FixedElasticSubProblem', 'listSolvers',
    'getSolver', 'EPS', 'Table', 'TableUnion', 'Column', 'LpVarDict')]
