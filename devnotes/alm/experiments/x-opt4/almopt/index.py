"""almopt.index -- labelled index sets and label codes.

An ``Index`` is a table: ``n`` rows, named attribute columns (1-d arrays of n, or matrices
[n x k] whose columns are themselves the rows of another Index, ``cols=``).  Its rows carry
labels in a *label space*:

* no ``key``: the space is the index's own name and the label is the row position -- an
  *instrument space* (held units, candidates, FX pairs); a row can show a friendly text
  (``label=`` a sequence or a function of the position);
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


def unpack(code, nfields):
    out = []
    for _ in range(nfields):
        out.append(code % RADIX)
        code //= RADIX
    return out[::-1]


class Index:
    """A labelled index set: ``n`` rows, attribute arrays, a label space and decoders."""
    __slots__ = ('name', 'n', 'attrs', 'cols', 'names', 'key', 'space', 'codes', '_sorted',
                 'label', '_groups')

    def __init__(self, name, n=None, *, attrs=None, key=None, cols=None, names=None,
                 label=None):
        self.name = name
        self.attrs = {} if attrs is None else dict(attrs)
        if n is None:
            if not self.attrs:
                raise ShapeError(f'index {name!r}: give n or at least one attribute')
            n = len(next(iter(self.attrs.values())))
        self.n = int(n)
        for k, v in self.attrs.items():
            v = np.asarray(v)
            if v.ndim == 0 or v.shape[0] != self.n:
                raise ShapeError(f'attribute {k!r} of index {name!r} has shape {v.shape}; '
                                 f'the index has {self.n} rows')
            self.attrs[k] = v
        self.cols = {} if cols is None else dict(cols)          # attr -> Index of its columns
        for k, c in self.cols.items():
            if k in self.attrs and self.attrs[k].reshape(self.n, -1).shape[1] != c.n:
                raise ShapeError(f'attribute {k!r} of index {name!r} has '
                                 f'{self.attrs[k].reshape(self.n, -1).shape[1]} columns; its '
                                 f'column index {c.name!r} has {c.n} rows')
        self.names = {} if names is None else dict(names)       # attr -> decoder
        self.label = label                                      # row text (instrument spaces)
        if key is None:
            self.key, self.space = None, name
            self.codes = np.arange(self.n, dtype=np.int64)
        else:
            key = (key,) if isinstance(key, str) else tuple(key)
            missing = [k for k in key if k not in self.attrs]
            if missing:
                raise LabelError(f'index {name!r}: key attribute(s) {missing} not in its '
                                 f'attributes {sorted(self.attrs)}')
            self.key, self.space = key, ','.join(key)
            self.codes = pack([self.attrs[k] for k in key])
            if len(np.unique(self.codes)) != self.n:
                raise LabelError(f'index {name!r}: key {key} is not unique')
        self._sorted = None
        self._groups = {}

    def __getitem__(self, attr):
        try:
            return self.attrs[attr]
        except KeyError:
            raise LabelError(f'index {self.name!r} has no attribute {attr!r}; it has '
                             f'{sorted(self.attrs)}') from None

    def __contains__(self, attr):
        return attr in self.attrs

    def __len__(self):
        return self.n

    def __repr__(self):
        return (f'Index({self.name!r}, n={self.n}, space={self.space!r}, '
                f'attrs={sorted(self.attrs)})')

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

    def row_text(self, r):
        if self.label is None:
            return str(r)
        return str(self.label(r)) if callable(self.label) else str(self.label[r])
