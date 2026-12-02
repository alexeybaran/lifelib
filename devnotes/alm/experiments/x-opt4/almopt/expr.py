"""almopt.expr -- linear expressions over labelled blocks of decision variables (vectorised).

An expression is a vector of linear forms.  Its rows live in one or more *parts*; each part is
a label space (``Index`` rows, a keyed space such as ``'ccy,key'``, or the one-row scalar
space) with ``R`` row labels, a list of ``Term`` (coefficients of one variable block) and a
constant per row.  Nothing is one Python object per variable or per row.

Label rules (never positional, never a silent zero for data):

1. Rows are matched **by label**.  Two expressions with variables in the same space combine as
   sparse vectors: a label missing on one side counts as zero (a sum of exposures by issuer).
2. **Data must give a value for every row it meets**: data (a constant expression) combined
   with an expression that has variables must cover all of its labels, else ``LabelError``
   names the missing labels.  Two data operands must carry the same labels.
3. A **plain array** (no labels) is accepted only by an expression whose rows are an Index in
   its own order; a grouped sum's rows depend on the data, so it needs labelled data
   (``m.const``, a dict, an attribute of the row index).
4. Different **instrument spaces** (held units, candidates) stack: ``hold - sold + buy`` is one
   position over both; attribute operations act on each part with its own attributes.  Keyed
   spaces never stack (``issuer`` + ``sector`` is an error).
"""
import numpy as np
import scipy.sparse as sp

from .errors import LabelError, ShapeError, NonLinearError, MandateError
from .index import SCALAR, pack
from .lin import Lin, asf, segsum, gather0, scatter, matT, val, concat

INF = np.inf


# ============================================================================ attributes

class Attr:
    """An attribute of the rows it is applied to, resolved per part from that part's own
    index: ``A.inv * x``, ``A.kr @ x``, ``abs(A.inv)``, ``A.price - A.cost``,
    ``(A.rating >= 3) & ~A.deriv`` (a row predicate for ``where``)."""
    __slots__ = ('name', 'fn', 'desc')
    __array_ufunc__ = None
    __hash__ = None

    def __init__(self, name, fn=None, desc=None):
        self.name, self.fn = name, fn
        self.desc = desc or f'A.{name}'

    def resolve(self, part, m):
        if self.fn is None:
            return part_attr(part, self.name, m)
        return self.fn(part, m)

    def _un(self, f, desc):
        return Attr(self.name, lambda p, m, s=self: f(s.resolve(p, m)), desc)

    def _bin(self, other, f, sym, reverse=False):
        if isinstance(other, Attr):
            g = (lambda p, m, s=self, o=other: f(o.resolve(p, m), s.resolve(p, m))) if reverse \
                else (lambda p, m, s=self, o=other: f(s.resolve(p, m), o.resolve(p, m)))
            od = other.desc
        elif isinstance(other, (int, float, np.integer, np.floating, str, bool, Lin)):
            if isinstance(other, str):
                return self._cmp_name(other, f, sym)
            g = (lambda p, m, s=self: f(other, s.resolve(p, m))) if reverse \
                else (lambda p, m, s=self: f(s.resolve(p, m), other))
            od = repr(other)
        else:
            return NotImplemented
        desc = f'({od} {sym} {self.desc})' if reverse else f'({self.desc} {sym} {od})'
        return Attr(self.name, g, desc)

    def _cmp_name(self, label, f, sym):
        def g(p, m, s=self):
            code = encode_field(p, s.name, label, m)
            return f(s.resolve(p, m), code)
        return Attr(self.name, g, f'({self.desc} {sym} {label!r})')

    __abs__ = lambda s: s._un(np.abs, f'abs({s.desc})')
    __neg__ = lambda s: s._un(np.negative, f'-{s.desc}')
    __invert__ = lambda s: s._un(np.logical_not, f'~{s.desc}')
    __add__ = lambda s, o: s._bin(o, np.add, '+')
    __radd__ = lambda s, o: s._bin(o, np.add, '+', True)
    __sub__ = lambda s, o: s._bin(o, np.subtract, '-')
    __rsub__ = lambda s, o: s._bin(o, np.subtract, '-', True)
    __truediv__ = lambda s, o: s._bin(o, np.divide, '/')
    __rtruediv__ = lambda s, o: s._bin(o, np.divide, '/', True)
    __and__ = lambda s, o: s._bin(o, np.logical_and, '&')
    __or__ = lambda s, o: s._bin(o, np.logical_or, '|')
    __lt__ = lambda s, o: s._bin(o, np.less, '<')
    __le__ = lambda s, o: s._bin(o, np.less_equal, '<=')
    __gt__ = lambda s, o: s._bin(o, np.greater, '>')
    __ge__ = lambda s, o: s._bin(o, np.greater_equal, '>=')
    __eq__ = lambda s, o: s._bin(o, np.equal, '==')
    __ne__ = lambda s, o: s._bin(o, np.not_equal, '!=')

    def isin(self, labels):
        """Row predicate: the attribute's code is one of ``labels`` (codes or names)."""
        def g(p, m, s=self):
            codes = [encode_field(p, s.name, x, m) if isinstance(x, str) else int(x)
                     for x in labels]
            return np.isin(s.resolve(p, m), codes)
        return Attr(self.name, g, f'{self.desc}.isin({list(labels)!r})')

    def __mul__(self, k):
        if isinstance(k, Expr):
            return k.__rmul__(self)
        return self._bin(k, np.multiply, '*')

    def __rmul__(self, k):
        return self._bin(k, np.multiply, '*', True)

    def __matmul__(self, other):
        if isinstance(other, Expr):
            return other._dot(self)
        return NotImplemented

    def __bool__(self):
        raise TypeError(f'{self.desc} is a per-row attribute, not a truth value; use it in '
                        f'expr.where(...) or as a coefficient')

    def __repr__(self):
        return self.desc


class _AttrNS:
    """``A.<name>``: the attribute ``name`` of whatever rows it multiplies."""

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return Attr(name)

    def __getitem__(self, name):
        return Attr(name)


A = _AttrNS()


def part_index(part, m):
    """The Index that resolves attributes of a part's rows (and the rows' positions in it)."""
    if part.ix is not None:
        return part.ix, part.pos
    ix = m.spaces.get(part.space) if m is not None else None
    if ix is None:
        raise LabelError(f'rows of space {part.space!r} have no index to take attributes from '
                         f'(register an Index keyed by it: m.register(index))')
    pos = ix.positions(part.codes)
    if np.any(pos < 0):
        bad = part.codes[pos < 0][:5]
        raise LabelError(f'labels {[decode(m, part.space, c) for c in bad]} of space '
                         f'{part.space!r} are not rows of index {ix.name!r}')
    part.ix, part.pos = ix, pos
    return ix, pos


def part_attr(part, name, m):
    ix, pos = part_index(part, m)
    if name not in ix.attrs:
        raise LabelError(f'A.{name}: index {ix.name!r} has no attribute {name!r} (it has '
                         f'{sorted(ix.attrs)}); every part of the expression needs it')
    arr = ix[name] if ix._rec is not None else ix.attrs[name]      # Lin when declared
    return arr if pos is None else arr[pos]


def encode_field(part, field, label, m):
    """Code of a text label of attribute ``field`` (from the index's or model's names)."""
    dec = None
    if part.ix is not None:
        dec = part.ix.names.get(field)
    if dec is None and m is not None:
        dec = m.names.get(field)
    if dec is None or callable(dec):
        raise LabelError(f'attribute {field!r} has no names to look up {label!r}; use its code')
    try:
        return list(dec).index(label)
    except ValueError:
        raise LabelError(f'{label!r} is not a name of {field!r}; names are {list(dec)}') from None


def decode(m, space, code):
    return m.decode(space, code) if m is not None else str(int(code))


# ============================================================================ blocks and terms

class Block:
    """A block of decision variables over an Index (its columns in the LP)."""
    __slots__ = ('name', 'ix', 'n', 'lb', 'ub', 'start', 'integer', 'expr', 'push', 'origin')

    def __init__(self, name, ix, lb, ub, integer=False, push=None, origin=None):
        self.name, self.ix, self.n = name, ix, ix.n
        self.lb, self.ub, self.integer = lb, ub, integer
        self.start = None
        self.push = push              # epigraph columns: 'down' (max, abs, pwl) | 'up' (min)
        self.origin = origin          # what created an auxiliary block (for messages)

    def __repr__(self):
        return f'Block({self.name!r}, n={self.n})'


class Term:
    """Coefficients of one block in the rows of a part.
    kind 'map'  : row r -> column a[r] (None: column r; -1: none) with coefficient b[r]
    kind 'coo'  : triplets (a=row, b=col, c=val), duplicates summed at compile time
    kind 'dense': a = [R x block.n]"""
    __slots__ = ('blk', 'kind', 'a', 'b', 'c')

    def __init__(self, blk, kind, a, b=None, c=None):
        self.blk, self.kind, self.a, self.b, self.c = blk, kind, a, b, c

    def cols(self, R):
        return np.arange(R, dtype=np.int64) if self.a is None else self.a

    def scale(self, w):
        """Row r times w[r] (an array of the part's rows) or times a number."""
        if self.kind == 'lin':
            return Term(self.blk, 'lin', self.a, self.b,
                        self.c * (w if np.ndim(w) == 0 else w[self.a]))
        scalar = np.ndim(w) == 0
        if self.kind == 'map':
            return Term(self.blk, 'map', self.a, self.b * w)
        if self.kind == 'coo':
            return Term(self.blk, 'coo', self.a, self.b, self.c * (w if scalar else w[self.a]))
        return Term(self.blk, 'dense', self.a * (w if scalar else w[:, None]))

    def triplets(self, R):
        if self.kind == 'lin':
            return self.a, self.b, self.c
        if self.kind == 'map':
            col = self.cols(R)
            ok = self.b != 0.0
            if self.a is not None:
                ok &= col >= 0
            r = np.nonzero(ok)[0]
            return r, col[r], self.b[r]
        if self.kind == 'coo':
            return self.a, self.b, self.c
        r, c = np.nonzero(self.a)
        return r, c, self.a[r, c]

    def regroup(self, rm, G, R):
        """Rows r -> rm[r] (-1 dropped) among G new rows."""
        n = self.blk.n
        if self.kind == 'lin':
            r = rm[self.a]
            ok = np.nonzero(r >= 0)[0]
            return Term(self.blk, 'lin', r[ok], self.b[ok], self.c[ok])
        if self.kind == 'dense':
            ok = rm >= 0
            D = np.zeros((G, n))
            np.add.at(D, rm[ok], self.a[ok])
            return Term(self.blk, 'dense', D)
        r, c, v = self.triplets(R)
        r = rm[r]
        ok = r >= 0
        r, c, v = r[ok], c[ok], v[ok]
        if G * n <= 2 * len(v) + 64:                 # small: aggregate densely now
            return Term(self.blk, 'dense',
                        np.bincount(r * n + c, v, minlength=G * n).reshape(G, n))
        return Term(self.blk, 'coo', r, c, v)

    def total(self, R):
        n = self.blk.n
        if self.kind == 'lin':
            return Term(self.blk, 'lin', np.zeros(len(self.a), np.int64), self.b, self.c)
        if self.kind == 'dense':
            return Term(self.blk, 'dense', self.a.sum(0)[None, :])
        if self.kind == 'map' and self.a is None:
            return Term(self.blk, 'dense', self.b[None, :].copy())
        _, c, v = self.triplets(R)
        return Term(self.blk, 'dense', np.bincount(c, v, minlength=n)[None, :])

    def dot(self, X, R):
        """Rows -> k rows: new[j] = sum_r X[r, j] row[r]."""
        n = self.blk.n
        k = X.shape[1]
        if self.kind == 'lin':
            E = len(self.a)
            e = np.repeat(np.arange(E), k)
            j = np.tile(np.arange(k, dtype=np.int64), E)
            return Term(self.blk, 'lin', j, self.b[e], self.c[e] * X[self.a[e], j])
        if self.kind == 'dense':
            return Term(self.blk, 'dense', X.T @ self.a)
        if self.kind == 'map' and self.a is None:
            return Term(self.blk, 'dense', (X * self.b[:, None]).T)
        r, c, v = self.triplets(R)
        W = sp.csr_matrix((v, (r, c)), shape=(R, n))        # duplicates summed
        D = np.asarray((W.T @ X).T)                          # [k x n], C speed
        return Term(self.blk, 'dense', np.ascontiguousarray(D))

    def take(self, s, T, w=None):
        """New rows t = old rows s[t] (s < 0: empty), optionally scaled by w[t]."""
        ok = s >= 0
        if self.kind == 'lin':
            return self._take_coo(s, ok, w, kind='lin')
        s0 = np.maximum(s, 0)
        if self.kind == 'map':
            col = np.where(ok, s if self.a is None else self.a[s0], -1).astype(np.int64)
            coef = np.where(ok, self.b[s0], 0.0)
            return Term(self.blk, 'map', col, coef if w is None else coef * w)
        if self.kind == 'dense':
            D = np.where(ok[:, None], self.a[s0], 0.0)
            return Term(self.blk, 'dense', D if w is None else D * w[:, None])
        return self._take_coo(s, ok, w)

    def _take_coo(self, s, ok, w, kind='coo'):
        R = int(self.a.max()) + 1 if len(self.a) else 0
        order = np.argsort(self.a, kind='stable')
        cnt = np.bincount(self.a, minlength=R)
        st = np.concatenate([[0], np.cumsum(cnt)])
        tt = np.nonzero(ok & (s < R))[0]
        k = cnt[s[tt]]
        rows = np.repeat(tt, k)
        off = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
        src = order[np.repeat(st[s[tt]], k) + off]
        v = self.c[src] if w is None else self.c[src] * w[rows]
        return Term(self.blk, kind, rows, self.b[src], v)

    def reindex(self, rmap, Rn, R):
        """Rows r -> rmap[r] (injective) in a part of Rn rows."""
        if self.kind == 'lin':
            return Term(self.blk, 'lin', rmap[self.a], self.b, self.c)
        if self.kind == 'dense':
            D = np.zeros((Rn, self.blk.n))
            D[rmap] = self.a
            return Term(self.blk, 'dense', D)
        if self.kind == 'map':
            col = self.cols(R)
            ok = col >= 0
            return Term(self.blk, 'coo', rmap[ok], col[ok], self.b[ok])
        return Term(self.blk, 'coo', rmap[self.a], self.b, self.c)

    def rows(self, idx, R):
        """Keep rows ``idx`` (in that order)."""
        if self.kind == 'lin':
            rm = np.full(R, -1, np.int64)
            rm[idx] = np.arange(len(idx))
            r = rm[self.a]
            ok = np.nonzero(r >= 0)[0]
            return Term(self.blk, 'lin', r[ok], self.b[ok], self.c[ok])
        if self.kind == 'dense':
            return Term(self.blk, 'dense', self.a[idx])
        if self.kind == 'map':
            return Term(self.blk, 'map', self.cols(R)[idx].astype(np.int64), self.b[idx])
        rm = np.full(R, -1, np.int64)
        rm[idx] = np.arange(len(idx))
        r = rm[self.a]
        ok = r >= 0
        return Term(self.blk, 'coo', r[ok], self.b[ok], self.c[ok])

    def values(self, x, R):
        """Row values at column values ``x`` of the block."""
        if self.kind == 'map':
            if self.a is None:
                return self.b * x
            ok = self.a >= 0
            v = np.zeros(R)
            v[ok] = self.b[ok] * x[self.a[ok]]
            return v
        if self.kind in ('coo', 'lin'):
            return np.bincount(self.a, val(self.c) * x[self.b], minlength=R)
        return self.a @ x


# ============================================================================ parts

ROWS, KEYED, ONE, ANON = 'rows', 'keyed', 'scalar', 'anon'


class Part:
    """The rows of an expression in one label space."""
    __slots__ = ('space', 'kind', 'codes', 'ix', 'pos', 'terms', 'const', 'default')

    def __init__(self, space, kind, codes, ix, pos, terms, const, default=None):
        self.space, self.kind, self.codes = space, kind, codes
        self.ix, self.pos = ix, pos
        self.terms, self.const = terms, const
        self.default = default          # data only: the value of any label not listed

    @property
    def R(self):
        return len(self.codes)

    @property
    def ordered(self):
        """Rows are exactly an Index's rows in its own order (plain arrays are accepted)."""
        return self.ix is not None and self.pos is None

    def like(self, terms, const):
        return Part(self.space, self.kind, self.codes, self.ix, self.pos, terms, const)

    def scale(self, w):
        out = self.like([t.scale(w) for t in self.terms], self.const * w)
        if self.default is not None and np.ndim(w) == 0:
            out.default = self.default * w
        return out

    def with_labels(self, codes):
        """Data with a default, extended to cover ``codes`` (the default fills them)."""
        u = np.union1d(self.codes, codes)
        pos = np.searchsorted(u, self.codes)
        if isinstance(self.default, Lin) or isinstance(self.const, Lin):
            idx = np.full(len(u), len(self.const), np.int64)      # the default's slot
            idx[pos] = np.arange(len(self.const))
            d = self.default.reshape(1) if isinstance(self.default, Lin) else \
                np.array([self.default], float)
            v = concat([self.const, d])[idx]
        else:
            v = np.full(len(u), self.default)
            v[pos] = self.const
        return Part(self.space, self.kind, u, None, None, [], v, self.default)

    def total(self):
        return Part(SCALAR, ONE, np.zeros(1, np.int64), None, None,
                    [t.total(self.R) for t in self.terms], self.const.sum().reshape(1)
                    if isinstance(self.const, Lin) else np.array([self.const.sum()]))

    def rows(self, idx):
        pos = None
        if self.ix is not None:
            pos = idx if self.pos is None else self.pos[idx]
        return Part(self.space, self.kind, self.codes[idx], self.ix, pos,
                    [t.rows(idx, self.R) for t in self.terms], self.const[idx])

    def regroup(self, codes, space, kind, cache=None):
        rm, u = group_map(codes, self.R, cache, space)
        ok = rm >= 0
        G = len(u)
        terms = [t.regroup(rm, G, self.R) for t in self.terms]
        return Part(space, kind, u, None, None, terms,
                    segsum(rm[ok], self.const[ok], G))

    def broadcast_to(self, target):
        """A one-row part repeated over the rows of ``target``."""
        s = np.zeros(target.R, np.int64)
        return target.like([t.take(s, target.R) for t in self.terms],
                           self.const[np.zeros(target.R, np.int64)])

    def values(self, x):
        v = np.array(val(self.const), float)
        for t in self.terms:
            v += t.values(x[t.blk.start:t.blk.start + t.blk.n], self.R)
        return v


def group_map(codes, R, cache, space):
    """Row -> group position (-1: in no group) and the sorted group codes."""
    hit = cache.get(space) if cache is not None else None
    if hit is not None:
        return hit
    ok = codes >= 0
    cv = codes[ok]
    rm = np.full(R, -1, np.int64)
    if space == SCALAR:
        u = np.zeros(1, np.int64)
        rm[ok] = 0
    elif len(cv) and cv.max() < 8 * R + 4096:
        pres = np.bincount(cv, minlength=int(cv.max()) + 1) > 0
        u = np.nonzero(pres)[0].astype(np.int64)
        rm[ok] = (np.cumsum(pres) - 1)[cv]
    else:
        u, inv = np.unique(cv, return_inverse=True)
        rm[ok] = inv
    if cache is not None:
        cache[space] = (rm, u)
    return rm, u


def _labels(m, p, codes, k=6):
    s = [decode(m, p.space, c) for c in codes[:k]]
    return s + ['...'] if len(codes) > k else s


def _same_rows(p, q):
    return p.codes is q.codes or (p.R == q.R and np.array_equal(p.codes, q.codes))


def _concat(p, q):
    """Two parts with the same labels in the same order."""
    same_ix = p.ix is q.ix and ((p.pos is None and q.pos is None) or
                                (p.pos is not None and q.pos is not None and
                                 np.array_equal(p.pos, q.pos)))
    return Part(p.space, p.kind, p.codes, p.ix if same_ix else None,
                p.pos if same_ix else None, p.terms + q.terms, p.const + q.const)


def _check_cover(p, q, m):
    """Rule 2: data must cover the labels of the expression with variables it meets."""
    if not p.terms and not q.terms:
        raise LabelError(f'data with different labels in space {p.space!r}: '
                         f'{_labels(m, p, np.setdiff1d(p.codes, q.codes))} only on the left, '
                         f'{_labels(m, q, np.setdiff1d(q.codes, p.codes))} only on the right; '
                         f'a missing value is not a zero -- select the labels you mean')
    for d, v in ((p, q), (q, p)):
        miss = np.setdiff1d(v.codes, d.codes) if not d.terms and v.terms else ()
        if len(miss):
            raise LabelError(f'data in space {p.space!r} has no value for '
                             f'{_labels(m, v, miss)}, which the expression has; give a value '
                             f'for every label or select the rows (.sel / .where) first')


def _union(p, q):
    u = np.union1d(p.codes, q.codes)
    out_terms, const = [], 0.0
    for z in (p, q):
        rmap = np.searchsorted(u, z.codes)
        out_terms += [t.reindex(rmap, len(u), z.R) for t in z.terms]
        const = const + scatter(len(u), rmap, z.const)
    return Part(p.space, p.kind, u, None, None, out_terms, const)


def combine(p, q, m):
    """Two parts of the same space -> one (rules 1 and 2 of the module docstring)."""
    if _same_rows(p, q):
        return _concat(p, q)
    if not p.terms and p.default is not None:
        p = p.with_labels(q.codes)
    if not q.terms and q.default is not None:
        q = q.with_labels(p.codes)
    if _same_rows(p, q):
        return _concat(p, q)
    _check_cover(p, q, m)
    return _union(p, q)


# ============================================================================ expressions

def _num(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool)


class Expr:
    """A vector of linear expressions, possibly over several instrument spaces (parts)."""
    __slots__ = ('m', 'parts', 'var', '_memo')
    __array_ufunc__ = None                      # let ndarray @ Expr reach __rmatmul__
    __hash__ = object.__hash__                  # by identity (a block as a dict key)

    def __init__(self, m, parts, var=None):
        self.m, self.parts, self.var = m, parts, var    # parts: dict space -> Part
        self._memo = None                       # results of attribute products and sums

    def _cached(self, key, fn):
        """Expressions are immutable and an index's attributes do not change while a model
        is built, so ``A.inv * post`` written in four rules is computed once."""
        if self._memo is None:
            self._memo = {}
        hit = self._memo.get(key)
        if hit is None:
            hit = self._memo[key] = fn()
        return hit

    # ---------------------------------------------------------------- introspection
    def __repr__(self):
        s = ', '.join(f'{k or "scalar"}[{p.R}]{"" if p.terms else " data"}'
                      for k, p in self.parts.items())
        return f'Expr({s})'

    def one(self, what='this operation'):
        """The single part (error if the expression stacks several row sets)."""
        if len(self.parts) != 1:
            raise ShapeError(f'{what} needs an expression over one row set; this one stacks '
                             f'{sorted(self.parts)} -- sum or group it first '
                             f'(.sum(), .sum(by=...), A.x @ ...)')
        return next(iter(self.parts.values()))

    _one = one                                  # X-OPT2 name

    @property
    def is_const(self):
        return all(not p.terms for p in self.parts.values())

    @property
    def labels(self):
        """Row labels as text (single-part expressions)."""
        p = self.one('labels')
        return [decode(self.m, p.space, c) for c in p.codes]

    def __len__(self):
        return sum(p.R for p in self.parts.values())

    def __bool__(self):
        raise TypeError('an expression is not a truth value (did you write a <= x <= b? use '
                        'x.between(a, b))')

    # ---------------------------------------------------------------- coercion
    def _scalar(self, v):
        c = v.reshape(1) if isinstance(v, Lin) else np.array([float(v)])
        return Expr(self.m, {SCALAR: Part(SCALAR, ONE, np.zeros(1, np.int64), None, None, [], c)})

    def _array(self, arr, what):
        p = self.one(what)
        if not p.ordered:
            raise LabelError(f'{what}: a plain array cannot be matched to the rows of space '
                             f'{p.space!r} (their set and order depend on the data); use '
                             f'labelled data: m.const(space, {{label: value}}) or an attribute')
        if arr.shape[0] != p.R:
            raise ShapeError(f'{what}: array of shape {arr.shape} for {p.R} rows of '
                             f'index {p.ix.name!r}')
        return p

    def _coerce(self, other):
        if isinstance(other, Expr):
            return other
        if _num(other) or (isinstance(other, Lin) and other.size == 1):
            return self._scalar(other)
        if isinstance(other, Lin):
            p = self._array(other.v, 'adding a declared array')
            return Expr(self.m, {p.space: p.like([], other)})
        if isinstance(other, Attr):
            raise TypeError(f'{other!r} on its own is not an expression: multiply an expression '
                            f'by it, or use m.const(index, {other!r}) for the data')
        arr = np.asarray(other, float)
        if arr.ndim == 0:
            return self._scalar(float(arr))
        p = self._array(arr, 'adding an array')
        return Expr(self.m, {p.space: p.like([], arr.astype(float))})

    # ---------------------------------------------------------------- addition
    def __add__(self, other):
        other = self._coerce(other)
        if other.m is not self.m and other.m is not None and self.m is not None:
            raise MandateError(f'adding expressions of two models ({self.m.name!r}, '
                               f'{other.m.name!r})')
        a, b = self.parts, other.parts
        if set(a) == {SCALAR} and SCALAR not in b:          # a number or a total: broadcast
            return Expr(self.m, {k: combine(a[SCALAR].broadcast_to(q), q, self.m)
                                 for k, q in b.items()})
        if set(b) == {SCALAR} and SCALAR not in a:
            return Expr(self.m, {k: combine(p, b[SCALAR].broadcast_to(p), self.m)
                                 for k, p in a.items()})
        out = dict(a)
        for k, q in b.items():
            out[k] = combine(out[k], q, self.m) if k in out else q
        if len(out) > 1:
            bad = [k for k, p in out.items() if p.kind != ROWS]
            if bad:
                raise LabelError(f'cannot add expressions over different label spaces '
                                 f'{sorted(out)}: only instrument rows stack (held + '
                                 f'candidates); keyed spaces such as {bad} must match')
        return Expr(self.m, out)

    __radd__ = __add__

    def __neg__(self):
        return self * -1.0

    def __sub__(self, other):
        return self + (-1.0) * self._coerce(other)

    def __rsub__(self, other):
        return self._coerce(other) + (-1.0) * self

    # ---------------------------------------------------------------- scaling
    def __mul__(self, w):
        if _num(w):
            return Expr(self.m, {k: p.scale(float(w)) for k, p in self.parts.items()})
        if isinstance(w, Attr):
            return self._cached(('*', w.desc), lambda: Expr(
                self.m, {k: p.scale(self._attr_vec(w, p)) for k, p in self.parts.items()}))
        if isinstance(w, Expr):
            return self._mul_expr(w)
        if isinstance(w, Lin):
            if w.size == 1:
                return Expr(self.m, {k: p.scale(w.reshape(())) for k, p in self.parts.items()})
            p = self._array(w.v, 'scaling by a declared array')
            return Expr(self.m, {p.space: p.scale(w)})
        arr = np.asarray(w, float)
        if arr.ndim == 0:
            return self * float(arr)
        p = self._array(arr, 'scaling by an array')
        return Expr(self.m, {p.space: p.scale(arr)})

    def _attr_vec(self, w, p):
        arr = asf(w.resolve(p, self.m))
        if arr.ndim != 1:
            raise ShapeError(f'{w!r} is a matrix attribute ({arr.shape}); use {w!r} @ expr')
        return arr

    def _mul_expr(self, w):
        if not w.is_const and not self.is_const:
            raise NonLinearError(f'product of two expressions with variables is not linear: '
                                 f'{self!r} * {w!r}')
        if not w.is_const:
            return w._mul_expr(self)
        q = w.one('a data factor')
        if q.space == SCALAR:
            return self * (q.const[0] if isinstance(q.const, Lin) else float(q.const[0]))
        out = {}
        for k, p in self.parts.items():
            if k != q.space:
                raise LabelError(f'scaling rows of space {k!r} by data over {q.space!r}')
            qq = q.with_labels(p.codes) if q.default is not None else q
            pos = np.minimum(np.searchsorted(qq.codes, p.codes), qq.R - 1)
            q = qq
            miss = q.codes[pos] != p.codes
            if np.any(miss):
                raise LabelError(f'data factor has no value for {_labels(self.m, p, p.codes[miss])}')
            out[k] = p.scale(q.const[pos])
        return Expr(self.m, out)

    __rmul__ = __mul__

    def __truediv__(self, k):
        if isinstance(k, Attr):
            return self * (1.0 / k)
        return self * (1.0 / np.asarray(k, float))

    # ---------------------------------------------------------------- products
    def _dot(self, X):
        """X @ self with X an Attr ([rows x k] per part) or an array [k x rows]."""
        if isinstance(X, Attr):
            return self._cached(('@', X.desc), lambda: self._dot1(X))
        return self._dot1(X)

    def _dot1(self, X):
        out = None
        for p in self.parts.values():
            if isinstance(X, Attr):
                M = asf(X.resolve(p, self.m))
                M = M.reshape(M.shape[0], -1)
                cix = p.ix.cols.get(X.name) if p.ix is not None else None
                name = X.name
            else:
                self._array(np.asarray(X).T, 'matrix @ expression')
                M, cix, name = np.asarray(X, float).T, None, 'M'
            k = M.shape[1]
            if cix is None:
                space, codes, kind = f'#{name}', np.arange(k, dtype=np.int64), ANON
            else:
                space, codes, kind = cix.space, cix.codes, (KEYED if cix.keyed else ROWS)
                if self.m is not None:
                    self.m.register(cix)
            q = Part(space, kind, codes, cix, None, [t.dot(M, p.R) for t in p.terms],
                     matT(M, p.const))
            e = Expr(self.m, {space: q})
            out = e if out is None else out + e
        return out

    def __rmatmul__(self, X):
        return self._dot(X)

    def sum(self, by=None):
        """Total of all rows (one row), or grouped by label: ``by='issuer'``,
        ``by=('ccy', 'rating')``, ``by={'ccy': 'from'}`` (group on attribute 'from' into the
        label space 'ccy').  Rows whose code is negative are in no group."""
        key = ('sum', by if not isinstance(by, dict) else tuple(sorted(by.items())))
        return self._cached(key, lambda: self._sum(by))

    def _sum(self, by):
        out = None
        for p in self.parts.values():
            q = p.total() if by is None else self._group(p, by)
            e = Expr(self.m, {q.space: q})
            out = e if out is None else out + e
        return out

    def _group(self, p, by):
        if isinstance(by, str):
            spec = {by: by}
        elif isinstance(by, dict):
            spec = dict(by)
        elif isinstance(by, tuple):
            spec = {b: b for b in by}
        else:
            raise TypeError(f'sum(by=...) takes an attribute name, a tuple of names or a dict '
                            f'{{space field: attribute}}, not {type(by).__name__}')
        space = ','.join(spec)
        cache = hit = None
        if p.ordered:                               # rows = the index: reuse its groupings
            cache = p.ix._groups.setdefault(tuple(spec.values()), {})
            hit = cache.get(space)
        codes = None if hit is not None else \
            pack([part_attr(p, a, self.m) for a in spec.values()])
        if self.m is not None:
            self.m.learn_names(p, spec)
        return p.regroup(codes, space, KEYED, cache)

    def _filter_mask(self, keep_fn, what):
        out = {}
        for k, p in self.parts.items():
            idx = np.nonzero(keep_fn(p))[0]
            out[k] = p.rows(idx)
        return Expr(self.m, out)

    def sel(self, labels):
        """Only the rows labelled ``labels`` (codes, names, or tuples for keyed spaces).
        A label of the space that has no row here (an issuer nobody holds) is skipped; a label
        that is not of the space at all raises."""
        p = self.one('sel')
        k = self.m.encode(p.space, labels) if self.m is not None else np.asarray(labels)
        return self._filter_mask(lambda q: np.isin(q.codes, k), 'sel')

    def drop(self, labels):
        """All rows except those labelled ``labels``."""
        p = self.one('drop')
        k = self.m.encode(p.space, labels) if self.m is not None else np.asarray(labels)
        return self._filter_mask(lambda q: ~np.isin(q.codes, k), 'drop')

    def where(self, cond):
        """Only the rows where ``cond`` holds: an attribute predicate (``A.rating >= 3``,
        ``A.ccy == 'EUR'``, ``A.deriv``) resolved per part, or a boolean array (ordered rows)."""
        if isinstance(cond, Attr):
            def keep(p):
                v = np.asarray(cond.resolve(p, self.m))
                if v.dtype != bool:
                    raise TypeError(f'where({cond!r}): the attribute is not boolean ({v.dtype})')
                return v
            return self._filter_mask(keep, 'where')
        arr = np.asarray(cond, bool)
        self._array(arr, 'where(array)')
        return self._filter_mask(lambda q: arr, 'where')

    def expand(self, ix, key=None, weight=None):
        """Lift into the rows of Index ``ix``: row t takes the row of this expression labelled
        ``ix[key][t]`` (a pro-rata sell group onto its held units, a currency's cash onto its
        ladder buckets), times ``weight[t]`` (number, array or attribute of ``ix``).
        ``key=None``: the attribute of ``ix`` named like this expression's label space."""
        p = self.one('expand')
        if key is None:
            key = p.space
        codes = pack([ix[k] for k in key.split(',')])
        s = np.zeros(ix.n, np.int64)
        if p.space != SCALAR:
            o = np.argsort(p.codes, kind='stable')
            sc = p.codes[o]
            i = np.minimum(np.searchsorted(sc, codes), max(len(sc) - 1, 0))
            s = np.where((len(sc) > 0) & (sc[i] == codes) & (codes >= 0), o[i], -1)
        w = None
        if weight is not None:
            if isinstance(weight, Attr):
                w = asf(weight.resolve(Part(ix.space, ROWS, ix.codes, ix, None, [], None),
                                       self.m))
            else:
                w = np.broadcast_to(np.asarray(weight, float), (ix.n,))
        ok = s >= 0
        const = gather0(p.const, s)
        if w is not None:
            const = const * w
        q = Part(ix.space, KEYED if ix.keyed else ROWS, ix.codes, ix, None,
                 [t.take(s, ix.n, w) for t in p.terms], const)
        if self.m is not None:
            self.m.register(ix)
        return Expr(self.m, {ix.space: q})

    def shift(self, k=1):
        """Row t takes row t - k (rows in an index's own order: years, buckets); the first k
        rows are 0.  A lag for multi-period ladders: cash kept in year t-1 arrives in year t."""
        p = self.one('shift')
        if not p.ordered:
            raise LabelError(f'shift: the rows of space {p.space!r} have no order of their own '
                             f'(a grouped sum); shift an expression over an Index')
        s = np.arange(p.R, dtype=np.int64) - int(k)
        s[(s < 0) | (s >= p.R)] = -1
        const = gather0(p.const, s)
        return Expr(self.m, {p.space: p.like([t.take(s, p.R) for t in p.terms], const)})

    # ---------------------------------------------------------------- non-linear helpers
    def max(self, name=None):
        """The largest row (a scalar): an epigraph variable t >= every row.  Convex: may only
        be minimised or bounded above."""
        return self.m.maximum(self, over_rows=True, name=name)

    def min(self, name=None):
        """The smallest row: -max(-self).  May only be maximised or bounded below."""
        return -((-self).max(name=name))

    def __abs__(self):
        return self.m.maximum(self, -self, name=None, origin='abs')

    # ---------------------------------------------------------------- comparisons
    def __le__(self, other):
        return Constraint(self - other, '<=')

    def __ge__(self, other):
        return Constraint(self - other, '>=')

    def __eq__(self, other):
        return Constraint(self - other, '==')

    def between(self, lo=None, hi=None):
        """``lo <= self <= hi`` as one ranged group; bounds are numbers, labelled data,
        attributes of the rows (``A.lo``) or arrays (ordered rows only)."""
        return Constraint(self, 'range', lo, hi)


class Constraint:
    __slots__ = ('expr', 'sense', 'lo', 'hi')
    __hash__ = None

    def __init__(self, expr, sense, lo=None, hi=None):
        self.expr, self.sense, self.lo, self.hi = expr, sense, lo, hi

    def __bool__(self):
        raise TypeError('a constraint is not a truth value: a <= x <= b is not supported, '
                        'write x.between(a, b)')

    def __repr__(self):
        return f'Constraint({self.expr!r} {self.sense} 0)'
