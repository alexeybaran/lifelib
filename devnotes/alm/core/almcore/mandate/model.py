"""almopt.model -- a mandate under construction: blocks, named row groups, a named objective.

    m = Model('toy')
    buy = m.var('buy', cand)                                   # a block over an Index
    m.subject_to('issuer', (A.inv * buy).sum(by='issuer') <= 0.03 * total)
    m.minimize(cost=(A.cost * buy).sum())
    sol = m.solve()                                            # rows reported by name[label]
"""
import numpy as np

from .errors import LabelError, ShapeError, NonLinearError, MandateError
from .expr import Expr, Part, Term, Block, Attr, Constraint, INF, ROWS, KEYED, ONE, _num
from .index import Index, SCALAR, pack, unpack


class ConGroup:
    """A named group of rows: lo <= sum(terms) <= hi (constants already moved)."""
    __slots__ = ('name', 'part', 'lo', 'hi', 'soft', 'band', 'relax', 'tier', 'start', 'slack',
                 'epi')

    def __init__(self, name, part, lo, hi, soft=None, band=None, relax=1.0, tier=None,
                 epi=None):
        self.name, self.part, self.lo, self.hi = name, part, lo, hi
        self.soft, self.band, self.relax, self.tier = soft, band, relax, tier
        self.start = None
        self.slack = None                    # (under Block | None, over Block | None)
        self.epi = epi                       # the epigraph block this group defines

    @property
    def R(self):
        return self.part.R


def _rows_with_terms(p):
    has = np.zeros(p.R, bool)
    for t in p.terms:
        if t.kind == 'dense':
            has |= np.any(t.a != 0.0, axis=1)
        else:
            r, _, v = t.triplets(p.R)
            has[r[v != 0.0]] = True
    return has


class Model:
    """A mandate under construction."""

    def __init__(self, name='mandate'):
        self.name = name
        self.blocks = {}
        self.cons = {}
        self.obj_terms = {}                     # name -> scalar Expr
        self.sense = 1.0
        self.tb = []                            # (block, weights)
        self.lex = []                           # (block, keys): the optimal face's tie-break
        self.decl = {}                          # block name -> dict(lot, min_ticket, ...)
        self.spaces = {}                        # space -> Index (attribute lookups, labels)
        self.names = {}                         # label field -> decoder
        self.notes = []                         # dropped constant rows etc.
        self._auto = 0
        self._lp = None

    # ---------------------------------------------------------------- index sets, labels
    def register(self, ix):
        if self.spaces.get(ix.space) is ix:
            return ix
        if ix.space not in self.spaces:
            self.spaces[ix.space] = ix
        for k, v in ix.names.items():
            self._learn(k, v, ix.name)
        for c in ix.cols.values():
            self.register(c)
        return ix

    def _learn(self, field, dec, where):
        old = self.names.get(field)
        if old is None:
            self.names[field] = dec
        elif old is not dec and not callable(old) and not callable(dec) \
                and tuple(old) != tuple(dec):
            raise LabelError(f'names of {field!r} differ: {tuple(old)[:5]} (registered) vs '
                             f'{tuple(dec)[:5]} ({where}); one code must mean one thing')

    def learn_names(self, part, spec):
        if part.ix is None:
            return
        for sname, a in spec.items():
            if a in part.ix.names:
                self._learn(sname, part.ix.names[a], part.ix.name)

    def decode(self, space, code):
        if space == SCALAR:
            return ''
        if space.startswith('#'):
            return str(int(code))
        fields = space.split(',')
        vals = unpack(int(code), len(fields)) if len(fields) > 1 else [int(code)]
        out = []
        for f, v in zip(fields, vals):
            ix = self.spaces.get(f)
            dec = self.names.get(f)
            if dec is None and ix is not None and ix.key is None and ix.label is not None:
                out.append(ix.row_text(v))
            elif dec is None:
                out.append(str(v))
            elif callable(dec):
                out.append(str(dec(v)))
            else:
                out.append(str(dec[v]) if 0 <= v < len(dec) else str(v))
        return ','.join(out)

    def _encode_field(self, field, x):
        if isinstance(x, (str, np.str_)):
            dec = self.names.get(field)
            if dec is None or callable(dec):
                raise LabelError(f'label {x!r}: field {field!r} has no names; use its code')
            try:
                return list(dec).index(x)
            except ValueError:
                raise LabelError(f'{x!r} is not a label of {field!r}; labels are '
                                 f'{list(dec)}') from None
        x = int(x)
        dec = self.names.get(field)
        if dec is not None and not callable(dec) and not 0 <= x < len(dec):
            raise LabelError(f'code {x} is not a label of {field!r} (0..{len(dec) - 1})')
        return x

    def encode(self, space, labels):
        """Codes of ``labels`` (codes, names, or tuples of them for keyed spaces)."""
        fields = space.split(',')
        if isinstance(labels, (str, int, np.integer)) or (
                isinstance(labels, tuple) and len(fields) > 1 and len(labels) == len(fields)
                and not any(isinstance(x, (tuple, list)) for x in labels)):
            labels = [labels]
        out = []
        for lab in labels:
            parts = lab if isinstance(lab, tuple) else (lab,)
            if len(parts) != len(fields):
                raise LabelError(f'label {lab!r} has {len(parts)} field(s); space {space!r} '
                                 f'has {len(fields)}')
            codes = [self._encode_field(f, x) for f, x in zip(fields, parts)]
            out.append(int(pack([np.array([c]) for c in codes])[0]) if len(codes) > 1
                       else codes[0])
        ix = self.spaces.get(space)
        codes = np.asarray(out, np.int64)
        if ix is not None and len(codes):
            bad = codes[ix.positions(codes) < 0]
            if len(bad):
                raise LabelError(f'labels {bad.tolist()} are not rows of index {ix.name!r} '
                                 f'(space {space!r})')
        return codes

    # ---------------------------------------------------------------- variables, data
    def var(self, name, ix, lb=0.0, ub=INF):
        """A block of ``ix.n`` variables ``name[label]``; bounds are numbers, arrays of the
        index's rows or attributes of it (``ub=A.free``)."""
        if name in self.blocks:
            raise MandateError(f'block {name!r} exists')
        if not isinstance(ix, Index):
            raise TypeError(f'm.var({name!r}, ...): the second argument must be an Index')
        self.register(ix)
        b = Block(name, ix, lb, ub)
        self.blocks[name] = b
        e = Expr(self, {ix.space: Part(ix.space, KEYED if ix.keyed else ROWS, ix.codes, ix,
                                       None, [Term(b, 'map', None, np.ones(ix.n))],
                                       np.zeros(ix.n))}, var=b)
        b.expr = e
        self._lp = None
        return e

    def block(self, e):
        """The Block of a variable expression returned by ``var``."""
        if isinstance(e, Block):
            return e
        if isinstance(e, str):
            if e not in self.blocks:
                raise LabelError(f'no variable block {e!r}; blocks are {sorted(self.blocks)}')
            return self.blocks[e]
        if getattr(e, 'var', None) is not None:
            return e.var
        raise MandateError('not a variable block (use the expression returned by m.var)')

    def const(self, where, values=0.0, codes=None, default=None):
        """Data in the algebra.  ``where`` is an Index (``values``: a number, an array of its
        rows, an attribute ``A.q`` or its name ``'q'``) or a label space by name (``values``:
        a dict {label: value}, labels as codes or names; or arrays with ``codes``).
        ``default``: the value of every label not listed (written out, never implied)."""
        if isinstance(where, Index):
            self.register(where)
            if isinstance(values, str):
                values = where[values]
            elif isinstance(values, Attr):
                values = values.resolve(Part(where.space, ROWS, where.codes, where, None, [],
                                             None), self)
            v = np.asarray(values, float)
            if v.ndim and v.shape != (where.n,):
                raise ShapeError(f'm.const({where.name!r}, ...): values of shape {v.shape} for '
                                 f'{where.n} rows')
            v = np.broadcast_to(v, (where.n,)).copy()
            return Expr(self, {where.space: Part(where.space, KEYED if where.keyed else ROWS,
                                                 where.codes, where, None, [], v)})
        if isinstance(values, dict):
            codes = self.encode(where, list(values))
            v = np.array(list(values.values()), float)
        else:
            codes = np.asarray(codes, np.int64)
            v = np.broadcast_to(np.asarray(values, float), codes.shape).copy()
        if len(np.unique(codes)) != len(codes):
            raise LabelError(f'm.const({where!r}, ...): repeated labels')
        o = np.argsort(codes, kind='stable')
        return Expr(self, {where: Part(where, KEYED, codes[o], None, None, [], v[o],
                                       None if default is None else float(default))})

    # ---------------------------------------------------------------- constraints
    def _rowvals(self, x, p, what, default):
        """Per-row values of a bound / penalty / band for the rows of part ``p``."""
        if x is None:
            return np.full(p.R, default)
        if _num(x):
            return np.full(p.R, float(x))
        if isinstance(x, Attr):
            return np.broadcast_to(np.asarray(x.resolve(p, self), float), (p.R,)).copy()
        if isinstance(x, Expr):
            q = x.one(what)
            if q.terms:
                raise MandateError(f'{what} must be data, not an expression with variables')
            if q.space == SCALAR:
                return np.full(p.R, float(q.const[0]))
            if q.space != p.space:
                raise LabelError(f'{what}: data over space {q.space!r} for rows of {p.space!r}')
            if q.default is not None:
                q = q.with_labels(p.codes)
            pos = np.minimum(np.searchsorted(q.codes, p.codes), q.R - 1)
            miss = q.codes[pos] != p.codes
            if np.any(miss):
                raise LabelError(f'{what}: no value for '
                                 f'{[self.decode(p.space, c) for c in p.codes[miss][:6]]}')
            return q.const[pos].copy()
        arr = np.asarray(x, float)
        if arr.ndim == 0:
            return np.full(p.R, float(arr))
        if not p.ordered:
            raise LabelError(f'{what}: a plain array cannot be matched to the rows of space '
                             f'{p.space!r}; use labelled data (m.const) or an attribute (A.x)')
        if arr.shape != (p.R,):
            raise ShapeError(f'{what}: array of shape {arr.shape} for {p.R} rows')
        return arr.copy()

    def _normalise(self, name, con, lo, hi):
        """-> (part, lo, hi) with the constant moved to the bounds."""
        if isinstance(con, Constraint) and con.sense != 'range':
            p = con.expr.one(f'constraint {name!r}')
            c = -p.const
            if con.sense == '<=':
                return p, np.full(p.R, -INF), c
            if con.sense == '>=':
                return p, c, np.full(p.R, INF)
            return p, c, c.copy()
        if isinstance(con, Constraint):
            e, lo, hi = con.expr, con.lo, con.hi
        elif isinstance(con, Expr):
            e = con
        else:
            raise TypeError(f'constraint {name!r}: expected `lhs <= rhs`, `lhs == rhs`, '
                            f'`expr.between(lo, hi)`, got {type(con).__name__}')
        p = e.one(f'constraint {name!r}')
        c = -p.const
        return (p, self._rowvals(lo, p, f'lower bound of {name!r}', -INF) + c,
                self._rowvals(hi, p, f'upper bound of {name!r}', INF) + c)

    def subject_to(self, name, con, *, lo=None, hi=None, soft=None, band=None, relax=1.0,
                   tier=None):
        """A named group of rows.  ``con``: ``lhs <= rhs``, ``>=``, ``==``, or
        ``expr.between(lo, hi)``.  ``soft=penalty``: violations allowed at this cost per unit
        (slack blocks ``name.under`` / ``name.over``), at most ``band`` if given; ``tier=k``:
        soft rows of tier 1 are minimised first, then tier 2, ... then the objective
        (lexicographic goals).  ``relax``: this group's weight in the infeasibility
        explanation.  Penalties, bands and bounds take numbers, labelled data or attributes of
        the rows (``band=A.band``).  Rows without variables are checked now: dropped if they
        hold; if they cannot, kept for the relaxation to name (``relax`` finite) or an error
        (a hard group, ``relax=inf``; unless soft)."""
        if name in self.cons:
            raise MandateError(f'constraint group {name!r} exists')
        if tier is not None and soft is None:
            soft = 1.0
        p, lo_, hi_ = self._normalise(name, con, lo, hi)
        part = p.like(p.terms, np.zeros(p.R))
        soft_ = None if soft is None else self._rowvals(soft, p, f'penalty of {name!r}', 0.0)
        band_ = None if band is None else self._rowvals(band, p, f'band of {name!r}', INF)
        has = _rows_with_terms(p)
        if soft_ is None:                          # rows bounded on neither side
            has &= np.isfinite(lo_) | np.isfinite(hi_)
        if not has.all():
            part, lo_, hi_, soft_, band_ = self._constant_rows(name, part, has, lo_, hi_, soft_,
                                                              band_, relax)
        g = ConGroup(name, part, lo_, hi_, soft_, band_, relax, tier)
        self.cons[name] = g
        self._lp = None
        return g

    def _constant_rows(self, name, part, has, lo, hi, soft, band, relax=1.0, tol=1e-9):
        bad = ~has & ((lo > tol) | (hi < -tol)) & ~(np.isneginf(lo) & np.isposinf(hi))
        if np.any(bad) and soft is None and np.isfinite(relax):
            # fourth review m8: a relaxable group keeps the row (an over-limit issuer whose
            # units are all pledged): the LP is infeasible on it and the relaxation names it
            labs = [self.decode(part.space, c) for c in part.codes[bad][:5]]
            self.notes.append(f'{name}: rows {labs} have no variables and cannot hold: kept for '
                              f'the relaxation to report')
        elif np.any(bad) and soft is None:
            labs = [self.decode(part.space, c) for c in part.codes[bad][:5]]
            raise MandateError(f'constraint {name!r}: rows {labs} have no variables and cannot '
                               f'hold (0 must lie in [{lo[bad][0]:.6g}, {hi[bad][0]:.6g}]); '
                               f'a target or limit with nothing to meet it')
        keep = has | bad
        nd = int((~keep).sum())
        if nd:
            self.notes.append(f'{name}: {nd} row(s) without variables or bounds were dropped')
        idx = np.nonzero(keep)[0]
        sub = lambda a: None if a is None else a[idx]
        return part.rows(idx), lo[idx], hi[idx], sub(soft), sub(band)

    # ---------------------------------------------------------------- objective
    def minimize(self, expr=None, **named):
        """Objective = sum of named scalar terms (each reported separately)."""
        self._objective(expr, named, 1.0)

    def maximize(self, expr=None, **named):
        self._objective(expr, named, -1.0)

    def _objective(self, expr, named, sense):
        terms = dict(named)
        if expr is not None:
            terms['objective'] = expr
        for k, e in terms.items():
            if not isinstance(e, Expr):
                raise TypeError(f'objective term {k!r} is not an expression')
            p = e.one(f'objective term {k!r}')
            if p.R != 1:
                raise ShapeError(f'objective term {k!r} has {p.R} rows; sum it (.sum()) or '
                                 f'take its largest row (.max())')
        self.obj_terms, self.sense = terms, sense
        self._lp = None

    def tiebreak(self, var, weights):
        """Add ``weights`` (per row of the block, small) to the objective of block ``var``;
        excluded from the reported objective."""
        b = self.block(var)
        self.tb.append((b, np.broadcast_to(np.asarray(weights, float), (b.n,))))
        self._lp = None

    def lexkey(self, var, keys):
        """Stable keys (per row of the block, positive) of the lexicographic tie-break: after
        the optimum, the plan is the one minimising ``sum keys x`` over the optimal face
        (``solve.lex_pass``; CORE-1, sixth check)."""
        b = self.block(var)
        self.lex.append((b, np.broadcast_to(np.asarray(keys, float), (b.n,))))
        self._lp = None

    def discrete(self, var, *, lot=None, min_ticket=None, max_names=None, weight=None):
        """Integrality for ``solve(method='round')`` (round-and-repair): lot sizes, minimum
        tickets, at most ``max_names`` non-zero (the largest by ``weight`` x value)."""
        b = self.block(var)
        self.decl[b.name] = dict(lot=lot, min_ticket=min_ticket, max_names=max_names,
                                 weight=weight)

    declare = discrete                          # X-OPT2 name

    # ---------------------------------------------------------------- epigraph helpers
    def _auto_name(self, origin):
        self._auto += 1
        return f'{origin}{self._auto}'

    def maximum(self, *exprs, over_rows=False, name=None, origin='max'):
        """Elementwise maximum of expressions over the same rows (or, ``over_rows``, the
        largest row of one expression): a new variable t with t >= each argument.  Convex: t
        may only be pushed down (minimised, bounded above); the compiler checks it."""
        name = name or self._auto_name(origin)
        if over_rows:
            (e,) = exprs
            e.one(f'{name}: max over rows')
            t = self._aux(name, SCALAR, ONE, np.zeros(1, np.int64), origin)
            self._epi_rows(name, t - e, t)
            return t
        ps = [x.one(f'{name}: argument') for x in exprs]
        if any(q.space != ps[0].space for q in ps):
            raise LabelError(f'{name}: arguments over different label spaces '
                             f'{[q.space for q in ps]}')
        u = ps[0].codes
        for q in ps[1:]:
            u = np.union1d(u, q.codes)
        t = self._aux(name, ps[0].space, ps[0].kind, np.unique(u), origin)
        suffix = ('pos', 'neg') if origin == 'abs' and len(exprs) == 2 else \
            [str(i + 1) for i in range(len(exprs))]
        for s, x in zip(suffix, exprs):
            self._epi_rows(f'{name}.{s}', t - x, t)
        return t

    def _aux(self, name, space, kind, codes, origin):
        """A free auxiliary block over ``codes`` of ``space`` (epigraph variable)."""
        if name in self.blocks:
            raise MandateError(f'block {name!r} exists (give the helper another name=)')
        ix = Index(name, len(codes))
        ix.space, ix.codes, ix.key = space, codes, ()      # rows of space, looked up by code
        b = Block(name, ix, -INF, INF, push='down', origin=origin)
        self.blocks[name] = b
        e = Expr(self, {space: Part(space, kind, codes, None, None,
                                    [Term(b, 'map', None, np.ones(len(codes)))],
                                    np.zeros(len(codes)))}, var=b)
        b.expr = e
        self._lp = None
        return e

    def _epi_rows(self, gname, e, t):
        g = self.subject_to(gname, e >= 0.0)
        g.epi = t.var

    def pwl(self, e, x, y=None, *, slopes=None, at0=0.0, name=None):
        """A convex piecewise-linear function of each row of ``e``, as an epigraph variable
        (may only be minimised or bounded above).  Either through the points (x[i], y[i]),
        extended linearly beyond the ends, or with breakpoints ``x`` and one slope per segment
        (``slopes`` has len(x) + 1 entries, each a number or an array over the rows: a cost per
        bond), value ``at0`` at 0.  Slopes must not decrease (else NonLinearError)."""
        x = np.asarray(x, float)
        if slopes is None:
            y = np.asarray(y, float)
            if len(x) < 2 or len(x) != len(y) or np.any(np.diff(x) <= 0):
                raise ShapeError('pwl: x must increase and have the length of y (>= 2 points)')
            s = list(np.diff(y) / np.diff(x))
            c = [float(y[i] - s[i] * x[i]) for i in range(len(s))]
        else:
            if len(slopes) != len(x) + 1 or np.any(np.diff(x) <= 0):
                raise ShapeError('pwl: give len(breakpoints) + 1 slopes; breakpoints increase')
            s = [np.asarray(v, float) for v in slopes]
            c = [np.asarray(at0, float)]
            for k in range(1, len(s)):
                c.append(c[-1] + (s[k - 1] - s[k]) * x[k - 1])
        for k in range(1, len(s)):
            if np.any(np.asarray(s[k]) < np.asarray(s[k - 1]) - 1e-12):
                raise NonLinearError(f'pwl: slopes decrease from segment {k} to {k + 1} -- the '
                                     f'function is not convex, so minimising it needs integers')
        pieces = [e * sk + ck for sk, ck in zip(s, c)]
        return self.maximum(*pieces, name=name or self._auto_name('pwl'), origin='pwl')

    # ---------------------------------------------------------------- compile, solve
    def compile(self):
        if self._lp is None:
            from .lp import compile_model
            self._lp = compile_model(self)
        return self._lp

    def solve(self, **kw):
        from .solve import solve_model
        return solve_model(self, **kw)

    def check(self, values, **kw):
        from .solve import check_plan
        return check_plan(self, values, **kw)

    def show(self, name=None, rows=8, terms=8):
        """Human-readable text of one constraint group (or the whole model): rows with their
        labels, coefficients by named column, bounds."""
        from .text import show
        return show(self, name, rows=rows, terms=terms)

    def to_lp(self):
        """The whole model in CPLEX LP format (names sanitised), for debugging elsewhere."""
        from .text import to_lp
        return to_lp(self)
