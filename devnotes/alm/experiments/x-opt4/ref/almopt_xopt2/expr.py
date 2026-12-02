"""almopt.expr -- algebra over labelled blocks of decision variables (PuLP-style, vectorised).

A user writes a mandate as linear algebra over named variable *blocks*; nothing is one Python
object per variable.  The pieces:

* ``Index(name, n, attrs=..., key=..., cols=..., names=...)`` -- a labelled index set: rows
  with attribute columns (``ccy``, ``issuer``, ``kr`` [n x k], ...).  Every row carries a label
  in a *space*: by default the space is the index's own name and the label its position; with
  ``key='ccy'`` the rows are labelled by their ``ccy`` codes in space ``'ccy'``.
* ``m.var(name, index, lb, ub)`` -- a block of ``index.n`` variables (arrays underneath).
* ``m.const(index_or_space, values)`` -- data in the same algebra (e.g. holdings).
* Expressions: ``+ - *`` by numbers, arrays and attributes (``A.inv * x``), ``A.kr @ x``
  (exposure: sum over rows of kr[row, :] x[row]), ``x.sum()``, ``x.sum(by='issuer')``,
  ``x.sum(by={'ccy': 'from'})``, ``x.sel(keys)``, ``x.drop(keys)``, ``x.expand(index, key,
  weight)``.  Adding expressions over the *same* space aligns rows by label (union); adding
  expressions over *different* spaces stacks them (a held book plus a candidate pool), and
  attribute operations then act on each part with its own attributes.
* ``m.subject_to(name, lhs <= rhs, soft=penalty, band=tol)``; ``m.minimize(**named_terms)``;
  ``m.tiebreak(var, weights)``; ``m.declare(var, lot=, min_ticket=, max_names=)``.
* ``m.compile()`` -> ``LP`` (CSC arrays, every row and column named); ``m.solve()`` ->
  ``Solution`` (values per block, binding rows and duals by name, soft-constraint use,
  relaxation by named row when infeasible); ``m.check(values)`` evaluates any plan (e.g. a
  rule's) against the same named rows.

Labels are int64 codes; a space keyed by several attributes packs them in RADIX-sized fields.
Negative codes mean "in no group" (dropped by grouped sums), e.g. issuer -1 of a swap.
"""
import numpy as np
import scipy.sparse as sp

INF = np.inf
RADIX = 1 << 20
SCALAR = ''                    # the space of a single row (sums, the objective)


# ============================================================================ index sets

class Index:
    """A labelled index set: ``n`` rows, attribute arrays, a label space and decoders."""
    __slots__ = ('name', 'n', 'attrs', 'cols', 'names', 'key', 'space', 'codes', '_sorted',
                 'label', '_groups')

    def __init__(self, name, n=None, *, attrs=None, key=None, cols=None, names=None,
                 label=None):
        self.name = name
        self.attrs = {} if attrs is None else dict(attrs)
        if n is None:
            n = len(next(iter(self.attrs.values())))
        self.n = int(n)
        self.cols = {} if cols is None else dict(cols)          # attr -> Index of its columns
        self.names = {} if names is None else dict(names)       # attr -> decoder
        self.label = label                                      # row label (name spaces)
        if key is None:
            self.key, self.space = None, name
            self.codes = np.arange(self.n, dtype=np.int64)
        else:
            key = (key,) if isinstance(key, str) else tuple(key)
            self.key, self.space = key, ','.join(key)
            self.codes = pack([self.attrs[k] for k in key])
            if len(np.unique(self.codes)) != self.n:
                raise ValueError(f'index {name!r}: key {key} is not unique')
        self._sorted = None
        self._groups = {}

    def __getitem__(self, attr):
        return self.attrs[attr]

    def __len__(self):
        return self.n

    def __repr__(self):
        return f'Index({self.name!r}, n={self.n}, space={self.space!r}, attrs={sorted(self.attrs)})'

    def positions(self, codes):
        """Positions of the rows labelled ``codes`` (-1 where absent)."""
        if self.key is None:
            codes = np.asarray(codes, np.int64)
            return np.where((codes >= 0) & (codes < self.n), codes, -1)
        if self._sorted is None:
            o = np.argsort(self.codes, kind='stable')
            self._sorted = (o, self.codes[o])
        o, sc = self._sorted
        i = np.searchsorted(sc, codes)
        i = np.minimum(i, len(sc) - 1)
        ok = sc[i] == codes
        return np.where(ok, o[i], -1)


def pack(fields):
    """Combine several non-negative integer label fields into one int64 code (negative in any
    field -> -1)."""
    fields = [np.asarray(f).astype(np.int64) for f in fields]
    if len(fields) == 1:
        return fields[0].copy()
    out = np.zeros(len(fields[0]), np.int64)
    neg = np.zeros(len(fields[0]), bool)
    for f in fields:
        if np.any(f >= RADIX):
            raise ValueError('label field out of range')
        out = out * RADIX + np.maximum(f, 0)
        neg |= f < 0
    out[neg] = -1
    return out


def unpack(code, nfields):
    out = []
    for _ in range(nfields):
        out.append(code % RADIX)
        code //= RADIX
    return out[::-1]


# ============================================================================ attributes

class Attr:
    """Placeholder for a per-row attribute, resolved on each part of an expression from that
    part's own index: ``A.inv * x``, ``A.kr @ x``, ``abs(A.inv)``."""
    __slots__ = ('name', 'fn')
    __array_ufunc__ = None

    def __init__(self, name, fn=None):
        self.name, self.fn = name, fn

    def resolve(self, part, m):
        arr = part_attr(part, self.name, m)
        return arr if self.fn is None else self.fn(arr)

    def _map(self, f):
        g = self.fn
        return Attr(self.name, f if g is None else (lambda a: f(g(a))))

    def __abs__(self):
        return self._map(np.abs)

    def __neg__(self):
        return self._map(np.negative)

    def __mul__(self, k):
        if isinstance(k, (int, float, np.floating, np.integer)):
            return self._map(lambda a: a * k)
        return NotImplemented

    __rmul__ = __mul__

    def __matmul__(self, other):
        if isinstance(other, Expr):
            return other._dot(self)
        return NotImplemented

    def __repr__(self):
        return f'A.{self.name}'


class _AttrNS:
    def __getattr__(self, name):
        return Attr(name)

    def __getitem__(self, name):
        return Attr(name)


A = _AttrNS()


def part_attr(part, name, m):
    ix, pos = part.ix, part.pos
    if ix is None:
        ix = m.spaces.get(part.space) if m is not None else None
        if ix is None or name not in ix.attrs:
            raise KeyError(f'rows of space {part.space!r} have no attribute {name!r}')
        pos = ix.positions(part.codes)
        if np.any(pos < 0):
            raise KeyError(f'some rows of space {part.space!r} are not in index {ix.name!r}')
        part.ix, part.pos = ix, pos
    if name not in ix.attrs:
        raise KeyError(f'index {ix.name!r} has no attribute {name!r}')
    arr = np.asarray(ix.attrs[name])
    return arr if pos is None else arr[pos]


# ============================================================================ blocks and terms

class Block:
    """A block of decision variables over an Index (its columns in the LP)."""
    __slots__ = ('name', 'ix', 'n', 'lb', 'ub', 'start', 'integer', 'expr')

    def __init__(self, name, ix, lb, ub, integer=False):
        self.name, self.ix, self.n = name, ix, ix.n
        self.lb, self.ub, self.integer = lb, ub, integer
        self.start = None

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

    # ---------------------------------------------------------------- linear maps
    def scale(self, w):
        """Multiply row r by w[r] (w array of the part's length) or by a number."""
        if np.isscalar(w):
            if self.kind == 'map':
                return Term(self.blk, 'map', self.a, self.b * w)
            if self.kind == 'coo':
                return Term(self.blk, 'coo', self.a, self.b, self.c * w)
            return Term(self.blk, 'dense', self.a * w)
        if self.kind == 'map':
            return Term(self.blk, 'map', self.a, self.b * w)
        if self.kind == 'coo':
            return Term(self.blk, 'coo', self.a, self.b, self.c * w[self.a])
        return Term(self.blk, 'dense', self.a * w[:, None])

    def triplets(self, R):
        if self.kind == 'map':
            col = np.arange(R, dtype=np.int64) if self.a is None else self.a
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
        if self.kind == 'dense':
            ok = rm >= 0
            D = np.zeros((G, n))
            np.add.at(D, rm[ok], self.a[ok])
            return Term(self.blk, 'dense', D)
        if self.kind == 'map':
            col = np.arange(R, dtype=np.int64) if self.a is None else self.a
            ok = (rm >= 0) & (self.b != 0.0)
            if self.a is not None:
                ok &= col >= 0
            r, c, v = rm[ok], col[ok], self.b[ok]
        else:
            r = rm[self.a]
            ok = r >= 0
            r, c, v = r[ok], self.b[ok], self.c[ok]
        if G * n <= 2 * len(v) + 64:                 # small: aggregate densely now
            D = np.bincount(r * n + c, v, minlength=G * n).reshape(G, n)
            return Term(self.blk, 'dense', D)
        return Term(self.blk, 'coo', r, c, v)

    def dot(self, X, R):
        """Rows -> k rows: new[j] = sum_r X[r, j] row[r]."""
        n = self.blk.n
        k = X.shape[1]
        if self.kind == 'dense':
            return Term(self.blk, 'dense', X.T @ self.a)
        if self.kind == 'map' and self.a is None:
            return Term(self.blk, 'dense', (X * self.b[:, None]).T)      # a view: no copy
        if self.kind == 'map':
            ok = self.a >= 0
            r, c, v = np.nonzero(ok)[0], self.a[ok], self.b[ok]
        else:
            r, c, v = self.a, self.b, self.c
        # one bincount over (key, column): O(R k), no sparse matrix construction
        idx = (np.arange(k, dtype=np.int64)[None, :] * n + c[:, None]).ravel()
        D = np.bincount(idx, (X[r] * v[:, None]).ravel(), minlength=k * n).reshape(k, n)
        return Term(self.blk, 'dense', D)

    def take(self, s, T, w=None):
        """New rows t = old rows s[t] (s < 0: empty), optionally scaled by w[t]."""
        ok = s >= 0
        if self.kind == 'map':
            col = (np.where(ok, s, -1) if self.a is None else
                   np.where(ok, self.a[np.maximum(s, 0)], -1))
            coef = np.where(ok, self.b[np.maximum(s, 0)], 0.0)
            if w is not None:
                coef = coef * w
            return Term(self.blk, 'map', col.astype(np.int64), coef)
        if self.kind == 'dense':
            D = np.where(ok[:, None], self.a[np.maximum(s, 0)], 0.0)
            return Term(self.blk, 'dense', D if w is None else D * w[:, None])
        # coo: replicate each source row's triplets for every target row that takes it
        R = int(self.a.max()) + 1 if len(self.a) else 0
        order = np.argsort(self.a, kind='stable')
        cnt = np.bincount(self.a, minlength=R)
        st = np.concatenate([[0], np.cumsum(cnt)])
        tt = np.nonzero(ok & (s < R))[0]
        k = cnt[s[tt]]
        rows = np.repeat(tt, k)
        off = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
        src = order[np.repeat(st[s[tt]], k) + off]
        v = self.c[src] * (1.0 if w is None else w[rows])
        return Term(self.blk, 'coo', rows, self.b[src], v)

    def reindex(self, rmap, Rn, R):
        """Rows r -> rmap[r] (injective) in a part of Rn rows."""
        if self.kind == 'dense':
            D = np.zeros((Rn, self.blk.n))
            D[rmap] = self.a
            return Term(self.blk, 'dense', D)
        if self.kind == 'map':
            col = np.arange(R, dtype=np.int64) if self.a is None else self.a
            ok = col >= 0
            return Term(self.blk, 'coo', rmap[ok], col[ok], self.b[ok])
        return Term(self.blk, 'coo', rmap[self.a], self.b, self.c)


class Part:
    """The rows of an expression in one label space."""
    __slots__ = ('space', 'codes', 'ix', 'pos', 'terms', 'const')

    def __init__(self, space, codes, ix, pos, terms, const):
        self.space, self.codes, self.ix, self.pos = space, codes, ix, pos
        self.terms, self.const = terms, const

    @property
    def R(self):
        return len(self.codes)

    def scale(self, w):
        return Part(self.space, self.codes, self.ix, self.pos,
                    [t.scale(w) for t in self.terms], self.const * w)

    def total(self):
        """All rows summed into one (fast path of a grouped sum to the scalar space)."""
        terms = []
        for t in self.terms:
            n = t.blk.n
            if t.kind == 'map':
                if t.a is None:
                    D = t.b[None, :]
                else:
                    ok = t.a >= 0
                    D = np.bincount(t.a[ok], t.b[ok], minlength=n)[None, :]
            elif t.kind == 'coo':
                D = np.bincount(t.b, t.c, minlength=n)[None, :]
            else:
                D = t.a.sum(0)[None, :]
            terms.append(Term(t.blk, 'dense', D))
        return Part(SCALAR, np.zeros(1, np.int64), None, None, terms,
                    np.array([self.const.sum()]))

    def regroup(self, codes, space, m, cache=None):
        R = self.R
        ok = codes >= 0
        cv = codes[ok]
        hit = cache.get(space) if cache is not None else None
        if hit is not None:
            u, rm = hit
        elif space == SCALAR:
            u = np.zeros(1, np.int64)
            rm = np.where(ok, 0, -1)
        elif len(cv) and cv.max() < 8 * R + 4096:
            pres = np.bincount(cv, minlength=int(cv.max()) + 1) > 0
            u = np.nonzero(pres)[0].astype(np.int64)
            rank = np.cumsum(pres) - 1
            rm = np.full(R, -1, np.int64)
            rm[ok] = rank[cv]
        else:
            u, inv = np.unique(cv, return_inverse=True)
            rm = np.full(R, -1, np.int64)
            rm[ok] = inv
        if cache is not None and hit is None:
            cache[space] = (u, rm)
        ok = rm >= 0
        G = len(u)
        terms = [t.regroup(rm, G, R) for t in self.terms]
        const = np.bincount(rm[ok], self.const[ok], minlength=G)
        return Part(space, u, None, None, terms, const)


def _align(p, q):
    """Two parts of the same space -> one part (row labels: union)."""
    if p.codes is q.codes or (p.R == q.R and np.array_equal(p.codes, q.codes)):
        same_ix = p.ix is q.ix and ((p.pos is None and q.pos is None) or
                                    (p.pos is not None and q.pos is not None and
                                     np.array_equal(p.pos, q.pos)))
        return Part(p.space, p.codes, p.ix if same_ix else None, p.pos if same_ix else None,
                    p.terms + q.terms, p.const + q.const)
    if p.space == SCALAR:
        raise AssertionError
    u = np.union1d(p.codes, q.codes)
    out_terms, const = [], np.zeros(len(u))
    for z in (p, q):
        rmap = np.searchsorted(u, z.codes)
        out_terms += [t.reindex(rmap, len(u), z.R) for t in z.terms]
        const[rmap] += z.const
    return Part(p.space, u, None, None, out_terms, const)


def _broadcast(scalar, target):
    """A one-row (scalar) part repeated over the rows of ``target``."""
    s = np.zeros(target.R, np.int64)
    return Part(target.space, target.codes, target.ix, target.pos,
                [t.take(s, target.R) for t in scalar.terms],
                np.full(target.R, scalar.const[0]))


# ============================================================================ expressions

def _num(x):
    return isinstance(x, (int, float, np.integer, np.floating))


class Expr:
    """A vector of linear expressions, possibly over several label spaces (parts)."""
    __slots__ = ('m', 'parts')
    __array_ufunc__ = None                      # let ndarray @ Expr reach __rmatmul__

    def __init__(self, m, parts):
        self.m, self.parts = m, parts             # dict space -> Part

    # ---------------------------------------------------------------- introspection
    def __repr__(self):
        s = ', '.join(f'{k or "scalar"}[{p.R}]: {len(p.terms)} terms' for k, p in self.parts.items())
        return f'Expr({s})'

    def _one(self, what='operation'):
        if len(self.parts) != 1:
            raise ValueError(f'{what} needs an expression over one row set; this one stacks '
                             f'{sorted(self.parts)} -- sum or group first')
        return next(iter(self.parts.values()))

    @property
    def is_const(self):
        return all(not p.terms for p in self.parts.values())

    # ---------------------------------------------------------------- addition
    def _coerce(self, other):
        if isinstance(other, Expr):
            return other
        if _num(other):
            return Expr(self.m, {SCALAR: Part(SCALAR, np.zeros(1, np.int64), None, None, [],
                                              np.array([float(other)]))})
        arr = np.asarray(other, float)
        p = self._one('adding an array')
        if arr.shape != (p.R,):
            raise ValueError(f'array of shape {arr.shape} added to {p.R} rows')
        return Expr(self.m, {p.space: Part(p.space, p.codes, p.ix, p.pos, [], arr)})

    def __add__(self, other):
        other = self._coerce(other)
        a, b = self.parts, other.parts
        # a lone scalar on one side is broadcast over the rows of a single-space other side
        if set(a) == {SCALAR} and len(b) == 1 and SCALAR not in b:
            q = next(iter(b.values()))
            return Expr(self.m, {q.space: _align(_broadcast(a[SCALAR], q), q)})
        if set(b) == {SCALAR} and len(a) == 1 and SCALAR not in a:
            p = next(iter(a.values()))
            return Expr(self.m, {p.space: _align(p, _broadcast(b[SCALAR], p))})
        out = dict(a)
        for k, q in b.items():
            out[k] = _align(out[k], q) if k in out else q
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
            out = {}
            for k, p in self.parts.items():
                arr = np.asarray(w.resolve(p, self.m), float)
                if arr.ndim != 1:
                    raise ValueError(f'{w!r} is not a vector attribute; use {w!r} @ expr')
                out[k] = p.scale(arr)
            return Expr(self.m, out)
        if isinstance(w, Expr):
            if w.is_const:
                w = w._one().const if len(w._one().const) > 1 else float(w._one().const[0])
                return self * w
            if self.is_const:
                return w * self
            raise TypeError('product of two expressions with variables is not linear')
        arr = np.asarray(w, float)
        p = self._one('elementwise scaling by an array')
        if arr.shape != (p.R,):
            raise ValueError(f'array of shape {arr.shape} scales {p.R} rows')
        return Expr(self.m, {p.space: p.scale(arr)})

    __rmul__ = __mul__

    def __truediv__(self, k):
        return self * (1.0 / k)

    # ---------------------------------------------------------------- products
    def _dot(self, X):
        """X @ self with X an Attr ([rows x k] per part) or an array [k x rows]."""
        out = None
        for p in self.parts.values():
            if isinstance(X, Attr):
                M = np.asarray(X.resolve(p, self.m), float)
                cix = (p.ix.cols.get(X.name) if p.ix is not None else None)
                if cix is None and self.m is not None and self.m.spaces.get(p.space) is not None:
                    cix = self.m.spaces[p.space].cols.get(X.name)
                M = M.reshape(M.shape[0], -1)
            else:
                M = np.asarray(X, float).T
                cix = None
            k = M.shape[1]
            if cix is not None and cix.n != k:
                raise ValueError(f'column index {cix.name!r} has {cix.n} rows, attribute {k} cols')
            if cix is None:
                space, codes, ix = f'#{getattr(X, "name", "M")}', np.arange(k, dtype=np.int64), None
            else:
                space, codes, ix = cix.space, cix.codes, cix
            q = Part(space, codes, ix, None, [t.dot(M, p.R) for t in p.terms], M.T @ p.const)
            e = Expr(self.m, {space: q})
            out = e if out is None else out + e
        return out

    def __rmatmul__(self, X):
        return self._dot(X)

    def sum(self, by=None):
        """Sum of all rows (one row), or grouped by label: ``by='issuer'``, ``by=('ccy',
        'rating')``, ``by={'ccy': 'from'}`` (group on attribute 'from', label space 'ccy'), or
        an int array of codes (single-part expressions; space '#by')."""
        out = None
        for p in self.parts.values():
            if by is None:
                q = p.total()
            else:
                if isinstance(by, (str, tuple, dict)):
                    spec = {by: by} if isinstance(by, str) else (
                        dict(by) if isinstance(by, dict) else {b: b for b in by})
                    space = ','.join(spec)
                    cache = None
                    if p.ix is not None and p.pos is None:   # rows = the index: reuse groups
                        cache = p.ix._groups.setdefault(tuple(spec.values()), {})
                        hit = cache.get(space)
                    else:
                        hit = None
                    codes = None if hit is not None else \
                        pack([part_attr(p, a, self.m) for a in spec.values()])
                    if self.m is not None:
                        for sname, a in spec.items():
                            ix = p.ix
                            if ix is not None and a in ix.names and sname not in self.m.names:
                                self.m.names[sname] = ix.names[a]
                else:
                    codes = np.asarray(by, np.int64)
                    space, cache = '#by', None
                if codes is None:
                    codes = np.zeros(0, np.int64)
                q = p.regroup(codes, space, self.m, cache)
            e = Expr(self.m, {q.space: q})
            out = e if out is None else out + e
        return out

    def _filter(self, keys, keep):
        p = self._one('sel/drop')
        k = np.asarray([pack([np.atleast_1d(v) for v in kk])[0] if isinstance(kk, tuple)
                        else kk for kk in keys], np.int64)
        mask = np.isin(p.codes, k)
        if not keep:
            mask = ~mask
        idx = np.nonzero(mask)[0]
        rm = np.full(p.R, -1, np.int64)
        rm[idx] = np.arange(len(idx))
        terms = []
        for t in p.terms:
            if t.kind == 'dense':
                terms.append(Term(t.blk, 'dense', t.a[idx]))
            elif t.kind == 'map':
                col = idx if t.a is None else t.a[idx]
                terms.append(Term(t.blk, 'map', col.astype(np.int64), t.b[idx]))
            else:
                r = rm[t.a]
                ok = r >= 0
                terms.append(Term(t.blk, 'coo', r[ok], t.b[ok], t.c[ok]))
        return Expr(self.m, {p.space: Part(p.space, p.codes[idx], p.ix,
                                           (idx if p.pos is None else p.pos[idx]) if p.ix is not None else None,
                                           terms, p.const[idx])})

    def sel(self, keys):
        """Only the rows labelled ``keys``."""
        return self._filter(keys, True)

    def drop(self, keys):
        """All rows except those labelled ``keys``."""
        return self._filter(keys, False)

    def expand(self, ix, key=None, weight=None):
        """Lift into the rows of Index ``ix``: row t takes the row of this expression labelled
        ``ix[key][t]`` (e.g. a pro-rata sell group onto its held units, a currency's cash onto
        its ladder buckets), times ``weight[t]``.  ``key=None``: the space key of this
        expression's labels must be an attribute of ``ix`` with the same name."""
        p = self._one('expand')
        if key is None:
            key = p.space
        codes = pack([ix.attrs[k] for k in key.split(',')]) if isinstance(key, str) else \
            np.asarray(key, np.int64)
        if p.space == SCALAR:
            s = np.zeros(ix.n, np.int64)
        else:
            o = np.argsort(p.codes, kind='stable')
            sc = p.codes[o]
            i = np.minimum(np.searchsorted(sc, codes), max(len(sc) - 1, 0))
            s = np.where((len(sc) > 0) & (sc[i] == codes) & (codes >= 0), o[i], -1)
        w = None if weight is None else (np.asarray(weight.resolve(
            Part(ix.space, ix.codes, ix, None, [], np.zeros(ix.n)), self.m), float)
            if isinstance(weight, Attr) else np.broadcast_to(np.asarray(weight, float), (ix.n,)))
        ok = s >= 0
        const = np.where(ok, p.const[np.maximum(s, 0)], 0.0)
        if w is not None:
            const = const * w
        q = Part(ix.space, ix.codes, ix, None, [t.take(s, ix.n, w) for t in p.terms], const)
        if self.m is not None:
            self.m.register(ix)
        return Expr(self.m, {ix.space: q})

    # ---------------------------------------------------------------- comparisons
    def __le__(self, other):
        return Constraint(self - other, '<=')

    def __ge__(self, other):
        return Constraint(self - other, '>=')

    def __eq__(self, other):
        return Constraint(self - other, '==')

    __hash__ = None


class Constraint:
    __slots__ = ('expr', 'sense')

    def __init__(self, expr, sense):
        self.expr, self.sense = expr, sense

    def __repr__(self):
        return f'Constraint({self.expr!r} {self.sense} 0)'


# ============================================================================ the model

class ConGroup:
    """A named group of rows: lo <= sum(terms) <= hi (constants already moved)."""
    __slots__ = ('name', 'part', 'lo', 'hi', 'soft', 'band', 'relax', 'start', 'slack')

    def __init__(self, name, part, lo, hi, soft, band, relax):
        self.name, self.part, self.lo, self.hi = name, part, lo, hi
        self.soft, self.band, self.relax = soft, band, relax
        self.start = None
        self.slack = None                    # (under Block | None, over Block | None)

    @property
    def R(self):
        return self.part.R


class Model:
    """A mandate under construction: blocks, named constraint groups, a named objective."""

    def __init__(self, name='mandate'):
        self.name = name
        self.blocks = {}
        self.cons = {}
        self.obj_terms = {}                     # name -> scalar Expr
        self.sense = 1.0
        self.tb = []                            # (block, weights)
        self.decl = {}                          # block name -> dict(lot, min_ticket, max_names)
        self.spaces = {}                        # space -> Index (attribute lookups, labels)
        self.names = {}                         # label field -> decoder
        self._lp = None

    # ---------------------------------------------------------------- declarations
    def register(self, ix):
        if ix.space not in self.spaces:
            self.spaces[ix.space] = ix
        for k, v in ix.names.items():
            self.names.setdefault(k, v)
        for c in ix.cols.values():
            self.register(c)
        return ix

    def var(self, name, ix, lb=0.0, ub=INF, integer=False):
        """A block of ``ix.n`` variables named ``name[label]``; bounds are numbers, arrays or
        attributes of ``ix`` (``ub=A.free``)."""
        if name in self.blocks:
            raise ValueError(f'block {name!r} exists')
        self.register(ix)
        b = Block(name, ix, lb, ub, integer)
        self.blocks[name] = b
        e = Expr(self, {ix.space: Part(ix.space, ix.codes, ix, None,
                                       [Term(b, 'map', None, np.ones(ix.n))], np.zeros(ix.n))})
        b.expr = e
        self._lp = None
        return e

    def block(self, e):
        """The Block of a variable expression returned by ``var``."""
        p = e._one()
        if len(p.terms) != 1:
            raise ValueError('not a variable block')
        return p.terms[0].blk

    def const(self, where, values=0.0, codes=None):
        """Data in the algebra: over an Index (``values`` per row or a number), or over a label
        space by name with ``codes`` or a dict {label code: value}."""
        if isinstance(where, Index):
            self.register(where)
            v = np.broadcast_to(np.asarray(values, float), (where.n,)).copy()
            return Expr(self, {where.space: Part(where.space, where.codes, where, None, [], v)})
        if isinstance(values, dict):
            codes = np.array([pack([np.atleast_1d(x) for x in k])[0] if isinstance(k, tuple)
                              else k for k in values], np.int64)
            v = np.array(list(values.values()), float)
        else:
            codes = np.asarray(codes, np.int64)
            v = np.broadcast_to(np.asarray(values, float), codes.shape).copy()
        o = np.argsort(codes, kind='stable')
        return Expr(self, {where: Part(where, codes[o], None, None, [], v[o])})

    def subject_to(self, name, con, *, lo=None, hi=None, soft=None, band=None, relax=1.0):
        """Named constraint group.  ``con`` is ``lhs <= / >= / == rhs`` or, with ``lo``/``hi``,
        an expression kept in [lo, hi].  ``soft=penalty``: violations allowed at this cost per
        unit (slack blocks ``name.under`` / ``name.over``, bounded by ``band`` if given -- a
        hard band with a penalty inside).  ``relax``: weight of this group in the elastic
        relaxation that explains infeasibility."""
        if name in self.cons:
            raise ValueError(f'constraint group {name!r} exists')
        if isinstance(con, Constraint):
            p = con.expr._one(f'constraint {name!r}')
            c = -p.const
            if con.sense == '<=':
                lo_, hi_ = np.full(p.R, -INF), c
            elif con.sense == '>=':
                lo_, hi_ = c, np.full(p.R, INF)
            else:
                lo_, hi_ = c, c.copy()
        else:
            p = con._one(f'constraint {name!r}')
            c = -p.const

            def side(x, d):
                if x is None:
                    return np.full(p.R, d)
                if isinstance(x, Expr):
                    q = x._one()
                    if q.terms:
                        raise ValueError('bounds must be constants')
                    pos = np.searchsorted(q.codes, p.codes) if q.R > 1 else np.zeros(p.R, int)
                    return q.const[np.minimum(pos, q.R - 1)] + c
                return np.broadcast_to(np.asarray(x, float), (p.R,)) + c
            lo_, hi_ = side(lo, -INF), side(hi, INF)
        part = Part(p.space, p.codes, p.ix, p.pos, p.terms, np.zeros(p.R))
        g = ConGroup(name, part, lo_, hi_, soft, band, relax)
        self.cons[name] = g
        self._lp = None
        return g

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
            p = e._one(f'objective term {k!r}')
            if p.R != 1:
                raise ValueError(f'objective term {k!r} has {p.R} rows; sum it')
        self.obj_terms, self.sense = terms, sense
        self._lp = None

    def tiebreak(self, var, weights):
        """Add ``weights`` (per row of the block, small) to the objective of block ``var``;
        excluded from the reported objective."""
        self.tb.append((self.block(var), np.asarray(weights, float)))
        self._lp = None

    def declare(self, var, *, lot=None, min_ticket=None, max_names=None, weight=None):
        """Integrality for round-and-repair: lot sizes, minimum tickets, at most K non-zero
        (the K largest by ``weight`` x value are kept)."""
        b = self.block(var)
        self.decl[b.name] = dict(lot=lot, min_ticket=min_ticket, max_names=max_names,
                                 weight=weight)

    # ---------------------------------------------------------------- compile
    def compile(self):
        if self._lp is None:
            from .lp import compile_model
            self._lp = compile_model(self)
        return self._lp

    def solve(self, **kw):
        from .lp import solve_model
        return solve_model(self, **kw)

    def check(self, values, **kw):
        from .lp import check_plan
        return check_plan(self, values, **kw)

    # ---------------------------------------------------------------- labels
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
                dec = ix.label
            if dec is None:
                out.append(str(v))
            elif callable(dec):
                out.append(str(dec(v)))
            else:
                out.append(str(dec[v]) if 0 <= v < len(dec) else str(v))
        return ','.join(out)
