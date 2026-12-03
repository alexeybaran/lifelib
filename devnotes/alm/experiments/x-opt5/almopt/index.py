"""almopt.index -- labelled index sets and label codes.

An ``Table`` is a table: ``n`` rows, named attribute columns (1-d arrays of n, or matrices
[n x k] whose columns are themselves the rows of another Table, ``cols=``).  Its rows carry
labels in a *label space*:

* no ``key``: the space is the index's own name and the label is the row position -- an
  *instrument space* (held units, candidates, FX pairs); a row can show a friendly text
  (``label=`` a sequence or a function of the position);
* ``id=('cohort', 'row')`` (instrument spaces): attributes that identify a row across
  decisions; only used to carry a solver basis from one decision to the next (Session);
* ``key='ccy'`` or ``key=('ccy', 'key')``: the rows are labelled by those attribute codes -- a
  *keyed space* shared by every expression grouped by those attributes (``sum(by='ccy')``).

Codes are non-negative int64; a keyed space on several attributes packs them into one int64
(``RADIX`` bits each).  A negative code means "in no group" (a swap's issuer -1).  ``names``
give the text of the codes of an attribute (``names=dict(ccy=('USD', 'EUR'))``): they are used
in every report and accepted wherever a label is written (``sel(['EUR'])``,
``m.const('rating', {'BBB': .25})``).
"""
import numpy as np

from .errors import LabelError, ShapeError

RADIX = 1 << 20
SCALAR = ''                    # the space of a single row (totals, the objective)


def pack(fields):
    """Several non-negative integer label fields -> one int64 code (negative in any -> -1)."""
    fields = [np.asarray(f).astype(np.int64, copy=False) for f in fields]
    if len(fields) == 1:
        return fields[0].copy()
    out = np.zeros(len(fields[0]), np.int64)
    neg = np.zeros(len(fields[0]), bool)
    for f in fields:
        if np.any(f >= RADIX):
            raise LabelError(f'label code {int(f.max())} is out of range (< {RADIX})')
        out = out * RADIX + np.maximum(f, 0)
        neg |= f < 0
    out[neg] = -1
    return out


def _unique(codes):
    s = np.sort(codes)
    return bool(np.all(s[1:] != s[:-1]))


def unpack(code, nfields):
    out = []
    for _ in range(nfields):
        out.append(code % RADIX)
        code //= RADIX
    return out[::-1]


class Table:
    """A labelled index set: ``n`` rows, attribute arrays, a label space and decoders."""
    __slots__ = ('name', 'n', 'columns', 'cols', 'names', 'key', 'space', 'codes', '_sorted',
                 'label', '_groups', '_id', '_ids', '_colcache')

    def __init__(self, name, n=None, *, columns=None, key=None, cols=None, names=None,
                 label=None, id=None):
        self.name = name
        self.columns = {} if columns is None else dict(columns)
        self.n = self._rows(n)
        self.cols = {} if cols is None else dict(cols)          # attr -> Table of its columns
        self._check_cols()
        self.names = {} if names is None else dict(names)       # attr -> decoder
        self.label = label                                      # row text (instrument spaces)
        self._set_key(key)
        self._sorted = None
        self._groups = {}
        self._id = None if id is None else ((id,) if isinstance(id, str) else tuple(id))
        missing = [k for k in (self._id or ()) if k not in self.columns]
        if missing:
            raise LabelError(f'index {name!r}: id attribute(s) {missing} not in its attributes '
                             f'{sorted(self.columns)}')
        self._ids = None
        self._colcache = {}

    @property
    def ids(self):
        """Stable row identity across decisions (``id=``), packed and checked for uniqueness on
        first use: only a Session carrying a basis needs it, so a one-off decision never pays."""
        if self._id is not None and self._ids is None:
            self._ids = self._codes_of(self._id, 'id')
        return self._ids

    def _rows(self, n):
        if n is None:
            if not self.columns:
                raise ShapeError(f'index {self.name!r}: give n or at least one attribute')
            n = len(next(iter(self.columns.values())))
        n = int(n)
        for k, v in self.columns.items():
            v = np.asarray(v)
            if v.ndim == 0 or v.shape[0] != n:
                raise ShapeError(f'attribute {k!r} of index {self.name!r} has shape {v.shape}; '
                                 f'the index has {n} rows')
            self.columns[k] = v
        return n

    def _check_cols(self):
        for k, c in self.cols.items():
            if k in self.columns:
                w = self.columns[k].reshape(self.n, -1).shape[1]
                if w != c.n:
                    raise ShapeError(f'attribute {k!r} of index {self.name!r} has {w} columns; '
                                     f'its column index {c.name!r} has {c.n} rows')

    def _codes_of(self, fields, what):
        fields = (fields,) if isinstance(fields, str) else tuple(fields)
        missing = [k for k in fields if k not in self.columns]
        if missing:
            raise LabelError(f'index {self.name!r}: {what} attribute(s) {missing} not in its '
                             f'attributes {sorted(self.columns)}')
        codes = pack([self.columns[k] for k in fields])
        if not _unique(codes):
            raise LabelError(f'index {self.name!r}: {what} {fields} is not unique')
        return codes

    def _set_key(self, key):
        if key is None:
            self.key, self.space = None, self.name
            self.codes = np.arange(self.n, dtype=np.int64)
        else:
            self.key = (key,) if isinstance(key, str) else tuple(key)
            self.space = ','.join(self.key)
            self.codes = self._codes_of(self.key, 'key')

    def __getitem__(self, attr):
        """The data column ``attr``: a NumPy array of the index's rows that also knows which
        rows it belongs to (``Column``), so an expression can match it by label."""
        try:
            arr = self.columns[attr]
        except KeyError:
            raise LabelError(f'index {self.name!r} has no attribute {attr!r}; it has '
                             f'{sorted(self.columns)}') from None
        # not cached on the index: a cache would make a cycle (index <-> column) that keeps
        # every decision's arrays alive until the cyclic GC runs
        return Column(arr, self, attr)

    def __getattr__(self, attr):
        # only reached for names that are not slots or methods: data columns (``bonds.price``)
        if attr.startswith('_'):
            raise AttributeError(attr)
        try:
            columns = object.__getattribute__(self, 'columns')
        except AttributeError:
            raise AttributeError(attr) from None
        if attr not in columns:
            raise AttributeError(f'index {self.name!r} has no attribute {attr!r}; it has '
                                 f'{sorted(columns)}')
        return self[attr]

    def __or__(self, other):
        """``held | cand``: the rows of both indexes as one set of instruments (a position
        stacked over held units and candidates); its columns are taken from each index."""
        return TableUnion((self, other))

    def __contains__(self, attr):
        return attr in self.columns

    def __len__(self):
        return self.n

    def __repr__(self):
        return (f'Table({self.name!r}, n={self.n}, space={self.space!r}, '
                f'columns={sorted(self.columns)})')

    @property
    def keyed(self):
        return self.key is not None

    def positions(self, codes):
        """Positions of the rows labelled ``codes`` (-1 where absent)."""
        codes = np.asarray(codes, np.int64)
        if self.key is None:
            return np.where((codes >= 0) & (codes < self.n), codes, -1)
        if self._sorted is None:
            o = np.argsort(self.codes, kind='stable')
            self._sorted = (o, self.codes[o])
        o, sc = self._sorted
        i = np.minimum(np.searchsorted(sc, codes), len(sc) - 1)
        ok = (sc[i] == codes) if len(sc) else np.zeros(len(codes), bool)
        return np.where(ok, o[i], -1)

    def key_positions(self, keys):
        """Positions of rows by their keys (an index made from a list of keys, ``label=``)."""
        kp = self._colcache.get(None)
        if kp is None:
            kp = self._colcache[None] = {k: i for i, k in enumerate(self.label)}
        out = np.empty(len(keys), np.int64)
        for i, k in enumerate(keys):
            try:
                out[i] = kp[k]
            except (KeyError, TypeError):
                if isinstance(k, (int, np.integer)) and not isinstance(k, bool) \
                        and 0 <= k < self.n:
                    out[i] = k                       # a position
                else:
                    raise LabelError(f'{k!r} is not a key of {self.name!r}') from None
        return out

    def row_text(self, r):
        if self.label is None:
            return str(r)
        return str(self.label(r)) if callable(self.label) else str(self.label[r])


# ============================================================================ data columns

def _plain(x):
    if isinstance(x, Column):
        return x.view(np.ndarray)
    if isinstance(x, tuple):
        return tuple(_plain(v) for v in x)
    if isinstance(x, list):
        return [_plain(v) for v in x]
    return x


class Column(np.ndarray):
    """A data column of an ``Table``: an ordinary NumPy array of the index's rows (all NumPy
    arithmetic works and gives the same numbers) that also carries ``index`` and ``attr``.

    * Element-wise arithmetic between columns of one index, or with numbers, keeps the label
      (``bonds.price - bonds.cost`` is still a column of ``bonds``); mixing columns of two
      indexes gives a plain array (no label, so the positional rules apply to it).  Indexing, slicing, reductions and other NumPy functions return
      plain arrays (a re-ordered column must not keep a label that no longer fits it).
    * ``bonds.rating == 'BBB'`` compares with the attribute's names; ``bonds.sector.isin(...)``.
    * An expression multiplied by a column, compared with it or bounded by it takes, for each
      of its rows, the value of the row with the same label.
    """

    def __new__(cls, arr, index=None, attr=None):
        obj = (arr if type(arr) is np.ndarray else np.asarray(arr)).view(cls)
        obj.index, obj.attr, obj._src = index, attr, arr
        return obj

    index = attr = _src = None             # a derived array (view, slice) carries no label

    def __reduce__(self):
        return self.view(np.ndarray).__reduce__()

    @property
    def values(self):
        return self.view(np.ndarray)

    def __getitem__(self, key):
        return self.view(np.ndarray)[_plain(key)]

    def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
        ix, mixed, args = None, False, []
        for x in inputs:
            if isinstance(x, Column):
                if x.index is not None:
                    if ix is None:
                        ix = x.index
                    elif x.index is not ix:
                        mixed = True
                x = x.view(np.ndarray)
            args.append(x)
        if 'out' in kwargs:
            kwargs['out'] = _plain(kwargs['out'])
        out = getattr(ufunc, method)(*args, **kwargs)
        if method == '__call__' and ix is not None and not mixed and type(out) is np.ndarray \
                and out.ndim and out.shape[0] == ix.n:
            c = out.view(Column)
            c.index, c._src = ix, out
            return c
        return out

    def __array_function__(self, func, types, args, kwargs):
        return func(*_plain(args), **_plain(kwargs))

    def _code(self, label):
        dec = None if self.index is None or self.attr is None else self.index.names.get(self.attr)
        if dec is None or callable(dec):
            raise LabelError(f'column {self.attr!r} has no names to look up {label!r}; use '
                             f'its code')
        try:
            return list(dec).index(label)
        except ValueError:
            raise LabelError(f'{label!r} is not a name of {self.attr!r}; names are '
                             f'{list(dec)}') from None

    def __eq__(self, other):
        if isinstance(other, str):
            other = self._code(other)
        return np.ndarray.__eq__(self, other)

    def __ne__(self, other):
        if isinstance(other, str):
            other = self._code(other)
        return np.ndarray.__ne__(self, other)

    __hash__ = None

    def isin(self, labels):
        """Rows whose code is one of ``labels`` (codes or names)."""
        codes = [self._code(x) if isinstance(x, str) else int(x) for x in labels]
        return Column(np.isin(self.values, codes), self.index)

    def __repr__(self):
        nm = '' if self.index is None else f'{self.index.name}.{self.attr or "<expr>"}: '
        return f'Column({nm}{np.array2string(self.values, threshold=8)})'


class TableUnion:
    """Several instrument indexes as one set of rows (``held | cand``).  ``units.inv`` is the
    attribute ``inv`` of every part (``StackedColumn``); a position over held units and
    candidates is multiplied by it part by part."""
    __slots__ = ('parts', '_cache')

    def __init__(self, parts):
        flat = []
        for p in parts:
            flat.extend(p.parts if isinstance(p, TableUnion) else (p,))
        spaces = [p.space for p in flat]
        if len(set(spaces)) != len(spaces):
            raise LabelError(f'an index union needs distinct row sets, got {spaces}')
        self.parts, self._cache = tuple(flat), {}

    def __or__(self, other):
        return TableUnion((self, other))

    def __getitem__(self, attr):
        hit = self._cache.get(attr)
        if hit is not None:
            for c, p in zip(hit.cols, self.parts):
                if c._src is not p.columns.get(attr):
                    hit = None
                    break
        if hit is None:
            missing = [p.name for p in self.parts if attr not in p.columns]
            if missing:
                raise LabelError(f'{attr!r} is not an attribute of {missing}: every index of '
                                 f'the union {[p.name for p in self.parts]} needs it')
            hit = self._cache[attr] = StackedColumn(tuple(p[attr] for p in self.parts), attr)
        return hit

    def __getattr__(self, attr):
        if attr.startswith('_'):
            raise AttributeError(attr)
        return self[attr]

    def __repr__(self):
        return f'TableUnion({[p.name for p in self.parts]})'


class StackedColumn:
    """An attribute of every index of a union, one ``Column`` per index; element-wise
    arithmetic and comparisons act part by part."""
    __slots__ = ('cols', 'attr')
    __array_ufunc__ = None
    __hash__ = None

    def __init__(self, cols, attr=None):
        self.cols, self.attr = tuple(cols), attr

    def column_for(self, ix, space):
        for c in self.cols:
            if c.index is ix:
                return c
        for c in self.cols:
            if c.index is not None and c.index.space == space:
                return c
        return None

    def _bin(self, other, f):
        if isinstance(other, StackedColumn):
            if [c.index for c in self.cols] != [c.index for c in other.cols]:
                raise LabelError('stacked columns of different unions')
            return StackedColumn(tuple(f(a, b) for a, b in zip(self.cols, other.cols)))
        if isinstance(other, (int, float, np.integer, np.floating, bool, str)):
            return StackedColumn(tuple(f(a, other) for a in self.cols))
        return NotImplemented

    def _rbin(self, other, f):
        if isinstance(other, (int, float, np.integer, np.floating, bool)):
            return StackedColumn(tuple(f(other, a) for a in self.cols))
        return NotImplemented

    __add__ = lambda s, o: s._bin(o, np.add)
    __radd__ = lambda s, o: s._rbin(o, np.add)
    __sub__ = lambda s, o: s._bin(o, np.subtract)
    __rsub__ = lambda s, o: s._rbin(o, np.subtract)
    __mul__ = lambda s, o: s._bin(o, np.multiply)
    __rmul__ = lambda s, o: s._rbin(o, np.multiply)
    __truediv__ = lambda s, o: s._bin(o, np.divide)
    __rtruediv__ = lambda s, o: s._rbin(o, np.divide)
    __and__ = lambda s, o: s._bin(o, np.logical_and)
    __or__ = lambda s, o: s._bin(o, np.logical_or)
    __lt__ = lambda s, o: s._bin(o, np.less)
    __le__ = lambda s, o: s._bin(o, np.less_equal)
    __gt__ = lambda s, o: s._bin(o, np.greater)
    __ge__ = lambda s, o: s._bin(o, np.greater_equal)
    __eq__ = lambda s, o: s._bin(o, lambda a, b: a == b)
    __ne__ = lambda s, o: s._bin(o, lambda a, b: a != b)
    __abs__ = lambda s: StackedColumn(tuple(abs(c) for c in s.cols))
    __neg__ = lambda s: StackedColumn(tuple(-c for c in s.cols))
    __invert__ = lambda s: StackedColumn(tuple(~c for c in s.cols))

    def isin(self, labels):
        return StackedColumn(tuple(c.isin(labels) for c in self.cols))

    def __bool__(self):
        raise TypeError('a stacked column is not a truth value')

    def __repr__(self):
        return f'StackedColumn({self.attr!r}, {[c.index.name for c in self.cols]})'
