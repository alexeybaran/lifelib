"""LPBuilder: sparse rows from arrays, every row and column named by (group, label).

No modelling layer: coefficients are appended as COO triplets into preallocated arrays that
grow by doubling; ``to_csc`` turns them into HiGHS's column-wise arrays (duplicates summed).
Groups keep a label function so names are produced only when a report asks for them.
"""
import numpy as np
import scipy.sparse as sp

INF = np.inf


class Group:
    __slots__ = ('name', 'start', 'n', 'labels', 'kind')

    def __init__(self, name, start, n, labels, kind):
        self.name, self.start, self.n, self.labels, self.kind = name, start, n, labels, kind

    def label(self, i):
        lb = self.labels
        if lb is None:
            return str(i)
        if callable(lb):
            return lb(i)
        return str(lb[i])

    @property
    def stop(self):
        return self.start + self.n


class LPBuilder:
    def __init__(self, nnz_hint=1 << 16):
        self._r = np.empty(nnz_hint, np.int64)
        self._c = np.empty(nnz_hint, np.int64)
        self._v = np.empty(nnz_hint, np.float64)
        self.nnz = 0
        self.ncol = 0
        self.nrow = 0
        self.cols = []        # Groups
        self.rows = []
        self._col_lb, self._col_ub, self._cost, self._int = [], [], [], []
        self._row_lo, self._row_hi = [], []
        self.col_group = {}
        self.row_group = {}
        self.offset = 0.0

    # ------------------------------------------------------------------ declarations
    def add_vars(self, name, n, lb=0.0, ub=INF, cost=0.0, labels=None, integer=False):
        g = Group(name, self.ncol, n, labels, 'col')
        self.cols.append(g)
        self.col_group[name] = g
        self._col_lb.append(np.broadcast_to(np.asarray(lb, float), (n,)))
        self._col_ub.append(np.broadcast_to(np.asarray(ub, float), (n,)))
        self._cost.append(np.broadcast_to(np.asarray(cost, float), (n,)))
        self._int.append(np.full(n, 1 if integer else 0, np.int32))
        self.ncol += n
        return g

    def add_rows(self, name, n, lo=-INF, hi=INF, labels=None):
        g = Group(name, self.nrow, n, labels, 'row')
        self.rows.append(g)
        self.row_group[name] = g
        self._row_lo.append(np.broadcast_to(np.asarray(lo, float), (n,)))
        self._row_hi.append(np.broadcast_to(np.asarray(hi, float), (n,)))
        self.nrow += n
        return g

    # ------------------------------------------------------------------ coefficients
    def _reserve(self, k):
        need = self.nnz + k
        if need > len(self._r):
            cap = max(need, 2 * len(self._r))
            for a in ('_r', '_c', '_v'):
                old = getattr(self, a)
                new = np.empty(cap, old.dtype)
                new[:self.nnz] = old[:self.nnz]
                setattr(self, a, new)

    def coo(self, rows, cols, vals):
        """Append triplets (absolute row and column indices); zeros are dropped."""
        rows, cols, vals = np.broadcast_arrays(np.asarray(rows, np.int64),
                                               np.asarray(cols, np.int64),
                                               np.asarray(vals, float))
        rows, cols, vals = rows.ravel(), cols.ravel(), vals.ravel()
        nz = vals != 0.0
        if not nz.all():
            rows, cols, vals = rows[nz], cols[nz], vals[nz]
        k = len(vals)
        self._reserve(k)
        s = self.nnz
        self._r[s:s + k] = rows
        self._c[s:s + k] = cols
        self._v[s:s + k] = vals
        self.nnz += k

    def dense(self, rowg, colg, M, row_idx=None, col_idx=None, scale=1.0):
        """Coefficients M[i, j] (dense [rows x cols]) for rows of group ``rowg`` (offsets
        row_idx, default all) and columns of ``colg`` (offsets col_idx, default all)."""
        M = np.asarray(M, float)
        ri = np.arange(M.shape[0]) if row_idx is None else np.asarray(row_idx)
        ci = np.arange(M.shape[1]) if col_idx is None else np.asarray(col_idx)
        r, c = np.nonzero(M)
        self.coo(rowg.start + ri[r], colg.start + ci[c], M[r, c] * scale)

    def diag(self, rowg, colg, vals, row_idx=None, col_idx=None):
        vals = np.broadcast_to(np.asarray(vals, float), (len(row_idx) if row_idx is not None
                                                          else rowg.n,))
        ri = np.arange(len(vals)) if row_idx is None else np.asarray(row_idx)
        ci = np.arange(len(vals)) if col_idx is None else np.asarray(col_idx)
        self.coo(rowg.start + ri, colg.start + ci, vals)

    # ------------------------------------------------------------------ outputs
    def arrays(self):
        cat = lambda xs, dt=float: (np.concatenate(xs).astype(dt) if xs else np.zeros(0, dt))
        return dict(col_lb=cat(self._col_lb), col_ub=cat(self._col_ub), cost=cat(self._cost),
                    integrality=cat(self._int, np.int32), row_lo=cat(self._row_lo),
                    row_hi=cat(self._row_hi))

    def matrix(self):
        """CSC [nrow x ncol], duplicates summed, indices sorted."""
        A = sp.csc_matrix((self._v[:self.nnz], (self._r[:self.nnz], self._c[:self.nnz])),
                          shape=(self.nrow, self.ncol))
        A.sum_duplicates()
        return A

    # ------------------------------------------------------------------ names
    @staticmethod
    def _find(groups, i):
        lo, hi = 0, len(groups)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if groups[mid].start <= i:
                lo = mid
            else:
                hi = mid
        return groups[lo]

    def row_name(self, i):
        g = self._find(self.rows, i)
        return f'{g.name}[{g.label(i - g.start)}]'

    def col_name(self, j):
        g = self._find(self.cols, j)
        return f'{g.name}[{g.label(j - g.start)}]'

    def row_group_of(self, i):
        return self._find(self.rows, i).name
