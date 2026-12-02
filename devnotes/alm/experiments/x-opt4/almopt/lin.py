"""almopt.lin -- values that remember how they depend on declared inputs (parametric path).

A ``Lin`` is an array ``v`` (the value at the recorded inputs theta0) with a sparse Jacobian
``J`` [v.size x P] with respect to the flattened declared inputs: the value at other inputs
theta is ``v + J @ (theta - theta0)``.  The expression engine carries Lin wherever a declared
input enters (an attribute of an Index, a declared number of the data); every operation the
engine applies is linear in the term values, so the Jacobian follows exactly.  A product of
two declared inputs (or abs, division by one) is not linear: ``NonLinearError`` says so, and
the caller falls back to rebuilding.

``Params`` holds theta0 and the current theta; ``val(x)`` gives the current value of a Lin
(or x itself)."""
import numpy as np
import scipy.sparse as sp

from .errors import NonLinearError


class Params:
    """The declared inputs: their flattened values at recording (theta0) and now (theta)."""

    def __init__(self):
        self.slots = {}           # key -> (offset, shape)
        self.chunks = []
        self.P = 0
        self.theta0 = self.theta = None

    def add(self, key, arr):
        """Declare an input (before freeze)."""
        arr = np.asarray(arr, float)
        self.slots[key] = (self.P, arr.shape)
        self.chunks.append(arr.ravel().copy())
        self.P += arr.size

    def freeze(self):
        self.theta0 = np.concatenate(self.chunks) if self.chunks else np.zeros(0)
        self.theta = self.theta0
        self.dtheta = None
        self.chunks = None

    def leaf(self, key):
        """The declared input as a Lin (J = the identity on its slot)."""
        off, shape = self.slots[key]
        n = int(np.prod(shape))
        return Lin(self.theta0[off:off + n].reshape(shape), RowMat.eye_slice(n, off, self.P), self)

    def set(self, values):
        """values: {key: array} for every declared key."""
        th = np.empty(self.P)
        for key, (off, shape) in self.slots.items():
            a = np.asarray(values[key], float)
            if a.shape != shape:
                raise ValueError(f'declared input {key} changed shape {shape} -> {a.shape}')
            th[off:off + a.size] = a.ravel()
        self.theta = th
        self.dtheta = th - self.theta0                 # once per call, shared by every Lin
        return th


class RowMat:
    """A sparse matrix as rows of (column, value) entries; a column may repeat within a row
    (summed when multiplied).  Just the operations the engine needs, in plain numpy."""
    __slots__ = ('indptr', 'indices', 'data', 'ncol', '_sp')

    def __init__(self, indptr, indices, data, ncol):
        self.indptr, self.indices, self.data, self.ncol = indptr, indices, data, ncol
        self._sp = None

    @property
    def nrow(self):
        return len(self.indptr) - 1

    @property
    def nnz(self):
        return int(self.indptr[-1])

    @classmethod
    def eye_slice(cls, n, off, P):
        return cls(np.arange(n + 1, dtype=np.int64), off + np.arange(n, dtype=np.int64),
                   np.ones(n), P)

    @classmethod
    def zeros(cls, n, P):
        return cls(np.zeros(n + 1, np.int64), np.zeros(0, np.int64), np.zeros(0), P)

    @classmethod
    def from_sp(cls, M):
        M = M.tocsr()
        return cls(M.indptr.astype(np.int64), M.indices.astype(np.int64), M.data, M.shape[1])

    def tosp(self):
        if self._sp is None:
            self._sp = sp.csr_matrix((self.data, self.indices, self.indptr),
                                     shape=(self.nrow, self.ncol))
        return self._sp

    def take(self, idx):
        idx = np.asarray(idx, np.int64).ravel()
        ln = self.indptr[idx + 1] - self.indptr[idx]
        ip = np.zeros(len(idx) + 1, np.int64)
        np.cumsum(ln, out=ip[1:])
        src = np.repeat(self.indptr[idx] - ip[:-1], ln) + np.arange(ip[-1])
        return RowMat(ip, self.indices[src], self.data[src], self.ncol)

    def scale(self, w):
        w = np.asarray(w, float).ravel()
        w = np.where(np.isfinite(w), w, 0.0)
        return RowMat(self.indptr, self.indices,
                      self.data * np.repeat(w, np.diff(self.indptr)), self.ncol)

    def neg(self):
        return RowMat(self.indptr, self.indices, -self.data, self.ncol)

    def add(self, o):
        """Row-wise union of entries (same number of rows)."""
        la, lb = np.diff(self.indptr), np.diff(o.indptr)
        ip = np.zeros(len(la) + 1, np.int64)
        np.cumsum(la + lb, out=ip[1:])
        ra = np.repeat(np.arange(len(la)), la)
        rb = np.repeat(np.arange(len(lb)), lb)
        da = ip[ra] + (np.arange(len(ra)) - self.indptr[ra])
        db = ip[rb] + la[rb] + (np.arange(len(rb)) - o.indptr[rb])
        ind = np.empty(ip[-1], np.int64)
        dat = np.empty(ip[-1])
        ind[da], dat[da] = self.indices, self.data
        ind[db], dat[db] = o.indices, o.data
        return RowMat(ip, ind, dat, self.ncol)

    def group(self, idx, n):
        """Row i of the result = sum of the rows r with idx[r] == i (S @ J)."""
        idx = np.asarray(idx, np.int64)
        order = np.argsort(idx, kind='stable')
        t = self.take(order)
        ln = np.diff(t.indptr)
        ip = np.zeros(n + 1, np.int64)
        np.cumsum(np.bincount(idx[order], ln, minlength=n).astype(np.int64), out=ip[1:])
        return RowMat(ip, t.indices, t.data, self.ncol)

    def total(self):
        return RowMat(np.array([0, self.nnz], np.int64), self.indices, self.data, self.ncol)

    def __matmul__(self, x):
        return self.tosp() @ x

    @staticmethod
    def vstack(ms):
        ip = [np.zeros(1, np.int64)]
        off = 0
        for m in ms:
            ip.append(m.indptr[1:] + off)
            off += m.nnz
        return RowMat(np.concatenate(ip), np.concatenate([m.indices for m in ms]),
                      np.concatenate([m.data for m in ms]), ms[0].ncol)


def _csr(J, n, P):
    return J if J is not None else RowMat.zeros(n, P)


def _rows(J, idx):
    return None if J is None else J.take(idx)


def _scale_rows(J, w):
    """diag(w) J; an infinite factor (an absent bound) carries no sensitivity."""
    return None if J is None else J.scale(w)


def _flat_index(shape):
    return np.arange(int(np.prod(shape)), dtype=np.int64).reshape(shape)


class Lin:
    """An array with a sparse Jacobian with respect to the declared inputs."""
    __slots__ = ('v', 'J', 'ps')
    __hash__ = None

    def __init__(self, v, J, ps):
        self.v, self.J, self.ps = np.asarray(v, float), J, ps

    # ---------------------------------------------------------------- array protocol
    shape = property(lambda s: s.v.shape)
    ndim = property(lambda s: s.v.ndim)
    size = property(lambda s: s.v.size)
    dtype = property(lambda s: s.v.dtype)

    def __len__(self):
        return len(self.v)

    def _J(self):
        return _csr(self.J, self.v.size, self.ps.P)

    def now(self):
        """The value at the current inputs."""
        if self.J is None or self.ps.theta is self.ps.theta0:
            return self.v
        return self.v + (self.J @ self.ps.dtheta).reshape(self.v.shape)

    def __getitem__(self, idx):
        fi = _flat_index(self.v.shape)[idx]
        return Lin(self.v[idx], _rows(self.J, fi), self.ps)

    def reshape(self, *shape):
        return Lin(self.v.reshape(*shape), self.J, self.ps)

    def ravel(self):
        return Lin(self.v.ravel(), self.J, self.ps)

    @property
    def T(self):
        fi = _flat_index(self.v.shape).T
        return Lin(self.v.T, _rows(self.J, fi), self.ps)

    def copy(self):
        return self

    def astype(self, *a, **k):
        return self

    def any(self):
        return bool(np.any(self.v))

    def sum(self, axis=None):
        if axis is None:
            return Lin(np.array(self.v.sum()), None if self.J is None else self.J.total(), self.ps)
        fi = _flat_index(self.v.shape)
        out = fi.sum(axis=axis)                     # shape only
        tgt = np.broadcast_to(np.expand_dims(_flat_index(out.shape), axis), self.v.shape)
        S = sp.csr_matrix((np.ones(self.v.size), (tgt.ravel(), fi.ravel())),
                          shape=(out.size, self.v.size))
        return Lin(self.v.sum(axis=axis),
                   None if self.J is None else RowMat.from_sp(S @ self.J.tosp()), self.ps)

    # ---------------------------------------------------------------- arithmetic
    def _bcast(self, o):
        """(J of self, J of o, value of o) broadcast to the common shape."""
        ov = o.v if isinstance(o, Lin) else np.asarray(o, float)
        shape = np.broadcast_shapes(self.v.shape, ov.shape)
        i = np.broadcast_to(_flat_index(self.v.shape), shape).ravel()
        Ja = _rows(self.J, i)
        Jb = None
        if isinstance(o, Lin):
            j = np.broadcast_to(_flat_index(o.v.shape), shape).ravel()
            Jb = _rows(o.J, j)
        return shape, Ja, Jb, np.broadcast_to(ov, shape), np.broadcast_to(self.v, shape)

    def __add__(self, o):
        shape, Ja, Jb, ov, sv = self._bcast(o)
        J = Ja if Jb is None else (Jb if Ja is None else Ja.add(Jb))
        return Lin(sv + ov, J, self.ps)

    __radd__ = __add__

    def __neg__(self):
        return Lin(-self.v, None if self.J is None else self.J.neg(), self.ps)

    def __sub__(self, o):
        return self + (-o)

    def __rsub__(self, o):
        return (-self) + o

    def __mul__(self, o):
        if isinstance(o, Lin) and o.J is not None and self.J is not None:
            raise NonLinearError('a product of two declared inputs is not linear in them')
        shape, Ja, Jb, ov, sv = self._bcast(o)
        J = _scale_rows(Ja, ov) if Ja is not None else _scale_rows(Jb, sv)
        return Lin(sv * ov, J, self.ps)

    __rmul__ = __mul__

    def __truediv__(self, o):
        if isinstance(o, Lin):
            raise NonLinearError('division by a declared input is not linear')
        return self * (1.0 / np.asarray(o, float))

    def __rtruediv__(self, o):
        raise NonLinearError('division by a declared input is not linear')

    def __abs__(self):
        raise NonLinearError('abs() of a declared input is not linear; declare the absolute '
                             'value as its own input')

    def __float__(self):
        if self.J is not None:
            raise NonLinearError('a declared input used as a plain Python number (float(...))')
        return float(self.v)

    # comparisons look at the recorded values (structure decisions)
    __lt__ = lambda s, o: s.v < (o.v if isinstance(o, Lin) else o)
    __le__ = lambda s, o: s.v <= (o.v if isinstance(o, Lin) else o)
    __gt__ = lambda s, o: s.v > (o.v if isinstance(o, Lin) else o)
    __ge__ = lambda s, o: s.v >= (o.v if isinstance(o, Lin) else o)
    __ne__ = lambda s, o: s.v != (o.v if isinstance(o, Lin) else o)
    __eq__ = lambda s, o: s.v == (o.v if isinstance(o, Lin) else o)

    _UF = {'add': lambda a, b: a + b, 'subtract': lambda a, b: a - b,
           'multiply': lambda a, b: a * b, 'true_divide': lambda a, b: a / b,
           'negative': lambda a: -a, 'absolute': abs}

    def __array_ufunc__(self, ufunc, method, *inputs, **kw):
        f = self._UF.get(ufunc.__name__)
        if method != '__call__' or f is None or kw:
            if ufunc.__name__ in ('less', 'less_equal', 'greater', 'greater_equal', 'equal',
                                  'not_equal', 'logical_and', 'logical_or', 'logical_not',
                                  'isinf', 'isfinite', 'isnan', 'signbit'):
                return ufunc(*[x.v if isinstance(x, Lin) else x for x in inputs], **kw)
            raise NonLinearError(f'np.{ufunc.__name__} of a declared input is not supported on '
                                 f'the parametric path')
        if len(inputs) == 1:
            return f(inputs[0])
        a, b = inputs
        if isinstance(a, Lin):
            return f(a, b)
        if ufunc.__name__ == 'subtract':
            return (-b) + a
        if ufunc.__name__ == 'true_divide':
            return b.__rtruediv__(a)
        return f(b, a)

    def __repr__(self):
        return f'Lin(shape={self.v.shape}, nnz(J)={0 if self.J is None else self.J.nnz})'


# ============================================================================ helpers

def is_lin(x):
    return isinstance(x, Lin)


def val(x):
    """Current value (a Lin evaluated at the current inputs, anything else as is)."""
    return x.now() if isinstance(x, Lin) else x


def rec(x):
    """Recorded value (theta0)."""
    return x.v if isinstance(x, Lin) else x


def asf(x):
    """np.asarray(x, float) that keeps a Lin."""
    return x if isinstance(x, Lin) else np.asarray(x, float)


def bcast(x, n):
    """Broadcast to (n,), as a new array (or Lin)."""
    if isinstance(x, Lin):
        if x.size == n:
            return x.reshape(-1)
        return x.reshape(-1)[np.zeros(n, np.int64)]
    return np.broadcast_to(np.asarray(x, float), (n,)).copy()


def segsum(idx, v, n):
    """bincount(idx, v, minlength=n)."""
    if not isinstance(v, Lin):
        return np.bincount(idx, v, minlength=n)
    return Lin(np.bincount(idx, v.v, minlength=n),
               None if v.J is None else v.J.group(idx, n), v.ps)


def gather0(v, s):
    """v[s] with 0 where s < 0."""
    ok = s >= 0
    s0 = np.maximum(s, 0)
    if not isinstance(v, Lin):
        return np.where(ok, v[s0], 0.0)
    return v[s0] * ok.astype(float)


def scatter(n, idx, v):
    """A new vector of n with v placed at (distinct) idx, zero elsewhere."""
    if not isinstance(v, Lin):
        out = np.zeros(n)
        out[idx] += v
        return out
    return segsum(np.asarray(idx), v, n)


def matT(M, c):
    """M.T @ c (M [R x k], c [R]); either may be a Lin, not both with a Jacobian."""
    if not isinstance(M, Lin) and not isinstance(c, Lin):
        return M.T @ c
    if isinstance(c, Lin) and not isinstance(M, Lin):
        Mt = sp.csr_matrix(np.asarray(M).T)
        return Lin(Mt @ c.v, None if c.J is None else RowMat.from_sp(Mt @ c.J.tosp()), c.ps)
    if isinstance(c, Lin) and c.J is not None and M.J is not None:
        raise NonLinearError('a declared matrix attribute applied to a declared constant')
    cv = rec(c)
    R, k = M.v.shape
    fi = _flat_index((R, k))                       # out[j] = sum_r M[r, j] c[r]
    S = sp.csr_matrix((np.repeat(cv, k), (np.tile(np.arange(k), R), fi.ravel())), shape=(k, R * k))
    return Lin(M.v.T @ cv, None if M.J is None else RowMat.from_sp(S @ M.J.tosp()), M.ps)


def concat(xs):
    if not any(isinstance(x, Lin) for x in xs):
        return np.concatenate(xs) if xs else np.zeros(0)
    ps = next(x.ps for x in xs if isinstance(x, Lin))
    vs = [rec(x).ravel() for x in xs]
    Js = [_csr(x.J if isinstance(x, Lin) else None, rec(x).size, ps.P) for x in xs]
    return Lin(np.concatenate(vs), RowMat.vstack(Js), ps)
