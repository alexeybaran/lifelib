"""Minimal fixed-rate bond batch kernel for X-COST task 3 (Cython pure-Python mode).

A book is a CSR table of flows per unit of notional: row_ptr[n+1], flow_month[nnz] (months after
the book's origin, ascending within a row) and flow_amt[nnz].  A curve is -ln P on a tenor grid
(years) with additive shocks on that grid; discount factors are log-linear in tenor (linear in
-ln P), extrapolated by a flat zero rate below the first node and linearly beyond the last.

Two evaluation strategies:
  values / risk          interpolate at every flow (works for exact-date flows: tau any double)
  values_tab / risk_tab  build a DF table per month offset once, then one lookup per flow
                         (valid only because flows fall on whole months)
risk(...) is one pass over the flows for all shocks: out[i, j] = value_j - value_base.
"""
import cython
import numpy as np
from cython.cimports.libc.math import exp


@cython.final
@cython.cclass
class FixedBook:
    def __init__(self, row_ptr, flow_month, flow_amt):
        self.row_ptr_a = np.ascontiguousarray(row_ptr, dtype=np.intp)
        self.flow_month_a = np.ascontiguousarray(flow_month, dtype=np.intc)
        self.flow_amt_a = np.ascontiguousarray(flow_amt, dtype=np.double)
        self.row_ptr = self.row_ptr_a
        self.flow_month = self.flow_month_a
        self.flow_amt = self.flow_amt_a
        self.n = self.row_ptr_a.shape[0] - 1
        self.nnz = self.flow_amt_a.shape[0]


@cython.final
@cython.cclass
class Curve:
    def __init__(self, grid, ld, dld):
        self.grid_a = np.ascontiguousarray(grid, dtype=np.double)
        self.ld_a = np.ascontiguousarray(ld, dtype=np.double)
        self.dld_a = np.ascontiguousarray(dld, dtype=np.double)
        self.grid = self.grid_a
        self.ld = self.ld_a
        self.dld = self.dld_a
        self.ng = self.grid_a.shape[0]
        self.nshock = self.dld_a.shape[0]


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _ld(c: Curve, k: cython.Py_ssize_t, tau: cython.double) -> cython.double:
    """-ln P(tau) for tau in node interval k (k = -1: below the first node)."""
    w: cython.double
    if k < 0:
        return c.ld[0] * tau / c.grid[0]
    w = (tau - c.grid[k]) / (c.grid[k + 1] - c.grid[k])
    return (1.0 - w) * c.ld[k] + w * c.ld[k + 1]


@cython.ccall
def values(book: FixedBook, c: Curve, as_of: cython.int, out: cython.double[::1]) -> cython.Py_ssize_t:
    i: cython.Py_ssize_t
    p: cython.Py_ssize_t
    k: cython.Py_ssize_t
    cnt: cython.Py_ssize_t = 0
    ng2: cython.Py_ssize_t = c.ng - 2
    tau: cython.double
    v: cython.double
    for i in range(book.n):
        v = 0.0
        k = -1
        for p in range(book.row_ptr[i], book.row_ptr[i + 1]):
            if book.flow_month[p] <= as_of:
                continue
            tau = (book.flow_month[p] - as_of) / 12.0
            while k < ng2 and tau >= c.grid[k + 1]:
                k += 1
            v += book.flow_amt[p] * exp(-_ld(c, k, tau))
            cnt += 1
        out[i] = v
    return cnt


@cython.ccall
def risk(book: FixedBook, c: Curve, as_of: cython.int, out: cython.double[:, ::1]) -> cython.Py_ssize_t:
    """out[i, j] = value under shock j - base value; one pass over the flows."""
    i: cython.Py_ssize_t
    p: cython.Py_ssize_t
    k: cython.Py_ssize_t
    j: cython.Py_ssize_t
    cnt: cython.Py_ssize_t = 0
    ns: cython.Py_ssize_t = c.nshock
    ng2: cython.Py_ssize_t = c.ng - 2
    tau: cython.double
    w: cython.double
    base: cython.double
    amt: cython.double
    v: cython.double
    for i in range(book.n):
        v = 0.0
        for j in range(ns):
            out[i, j] = 0.0
        k = -1
        for p in range(book.row_ptr[i], book.row_ptr[i + 1]):
            if book.flow_month[p] <= as_of:
                continue
            tau = (book.flow_month[p] - as_of) / 12.0
            while k < ng2 and tau >= c.grid[k + 1]:
                k += 1
            amt = book.flow_amt[p]
            if k < 0:
                w = tau / c.grid[0]
                base = w * c.ld[0]
                v += amt * exp(-base)
                for j in range(ns):
                    out[i, j] += amt * exp(-(base + w * c.dld[j, 0]))
            else:
                w = (tau - c.grid[k]) / (c.grid[k + 1] - c.grid[k])
                base = (1.0 - w) * c.ld[k] + w * c.ld[k + 1]
                v += amt * exp(-base)
                for j in range(ns):
                    out[i, j] += amt * exp(-(base + (1.0 - w) * c.dld[j, k] + w * c.dld[j, k + 1]))
            cnt += 1
        for j in range(ns):
            out[i, j] -= v
    return cnt


@cython.cfunc
def _table(c: Curve, as_of: cython.int, maxoff: cython.Py_ssize_t, nrow: cython.Py_ssize_t):
    """DF per month offset 0..maxoff; row 0 base, row j+1 shock j (nrow = 1 or 1 + nshock)."""
    t = np.empty((nrow, maxoff + 1))
    tv: cython.double[:, ::1] = t
    m: cython.Py_ssize_t
    j: cython.Py_ssize_t
    k: cython.Py_ssize_t = -1
    ng2: cython.Py_ssize_t = c.ng - 2
    tau: cython.double
    w: cython.double
    base: cython.double
    for m in range(maxoff + 1):
        tau = m / 12.0
        while k < ng2 and tau >= c.grid[k + 1]:
            k += 1
        if k < 0:
            w = tau / c.grid[0]
            base = w * c.ld[0]
            tv[0, m] = exp(-base)
            for j in range(1, nrow):
                tv[j, m] = exp(-(base + w * c.dld[j - 1, 0]))
        else:
            w = (tau - c.grid[k]) / (c.grid[k + 1] - c.grid[k])
            base = (1.0 - w) * c.ld[k] + w * c.ld[k + 1]
            tv[0, m] = exp(-base)
            for j in range(1, nrow):
                tv[j, m] = exp(-(base + (1.0 - w) * c.dld[j - 1, k] + w * c.dld[j - 1, k + 1]))
    return t


@cython.cfunc
def _maxoff(book: FixedBook, as_of: cython.int) -> cython.Py_ssize_t:
    p: cython.Py_ssize_t
    mx: cython.int = as_of
    for p in range(book.nnz):
        if book.flow_month[p] > mx:
            mx = book.flow_month[p]
    return mx - as_of


@cython.ccall
def values_tab(book: FixedBook, c: Curve, as_of: cython.int, out: cython.double[::1]) -> cython.Py_ssize_t:
    i: cython.Py_ssize_t
    p: cython.Py_ssize_t
    cnt: cython.Py_ssize_t = 0
    m: cython.int
    v: cython.double
    tv: cython.double[:, ::1] = _table(c, as_of, _maxoff(book, as_of), 1)
    for i in range(book.n):
        v = 0.0
        for p in range(book.row_ptr[i], book.row_ptr[i + 1]):
            m = book.flow_month[p] - as_of
            if m <= 0:
                continue
            v += book.flow_amt[p] * tv[0, m]
            cnt += 1
        out[i] = v
    return cnt


@cython.ccall
def risk_tab(book: FixedBook, c: Curve, as_of: cython.int, out: cython.double[:, ::1]) -> cython.Py_ssize_t:
    i: cython.Py_ssize_t
    p: cython.Py_ssize_t
    j: cython.Py_ssize_t
    cnt: cython.Py_ssize_t = 0
    ns: cython.Py_ssize_t = c.nshock
    m: cython.int
    amt: cython.double
    v: cython.double
    tv: cython.double[:, ::1] = _table(c, as_of, _maxoff(book, as_of), 1 + ns)
    for i in range(book.n):
        v = 0.0
        for j in range(ns):
            out[i, j] = 0.0
        for p in range(book.row_ptr[i], book.row_ptr[i + 1]):
            m = book.flow_month[p] - as_of
            if m <= 0:
                continue
            amt = book.flow_amt[p]
            v += amt * tv[0, m]
            for j in range(ns):
                out[i, j] += amt * tv[j + 1, m]
            cnt += 1
        for j in range(ns):
            out[i, j] -= v
    return cnt


# ---- portfolio-step kernels for the inner-trial probe (task 2 / H3) ----

@cython.ccall
def receipts_matrix(book: FixedBook, months: cython.Py_ssize_t):
    """R[m, i] = cash per unit of row i paid in month m (0 <= m < months), dense, month-major."""
    R = np.zeros((months, book.n))
    rv: cython.double[:, ::1] = R
    i: cython.Py_ssize_t
    p: cython.Py_ssize_t
    m: cython.Py_ssize_t
    for i in range(book.n):
        for p in range(book.row_ptr[i], book.row_ptr[i + 1]):
            m = book.flow_month[p]
            if 0 <= m < months:
                rv[m, i] += book.flow_amt[p]
    return R


@cython.ccall
def value_matrix(book: FixedBook, c: Curve, months: cython.Py_ssize_t):
    """V[m, i] = value per unit of row i after month m's flows, at every month (values_tab)."""
    V = np.zeros((months, book.n))
    m: cython.Py_ssize_t
    for m in range(months):
        values_tab(book, c, m, V[m])
    return V


@cython.ccall
def row_dot(q: cython.double[::1], M: cython.double[:, ::1], row: cython.Py_ssize_t) -> cython.double:
    """sum_i q[i] * M[row, i]"""
    i: cython.Py_ssize_t
    s: cython.double = 0.0
    for i in range(q.shape[0]):
        s += q[i] * M[row, i]
    return s


@cython.ccall
def scale_into(q: cython.double[::1], f: cython.double, out: cython.double[::1]) -> cython.int:
    """out = q * (1 - f): a pro-rata sale of fraction f."""
    i: cython.Py_ssize_t
    g: cython.double = 1.0 - f
    for i in range(q.shape[0]):
        out[i] = q[i] * g
    return 0


@cython.ccall
def trial_native(R: cython.double[:, ::1], V: cython.double[:, ::1], b: cython.double,
                 liab0: cython.double, months: cython.Py_ssize_t) -> cython.double:
    """The inner trial of Cells Inner.* written as one C loop: min over months of cash before sales."""
    n: cython.Py_ssize_t = R.shape[1]
    qa = np.full(n, b)
    qb = np.empty(n)
    q: cython.double[::1] = qa
    q2: cython.double[::1] = qb
    tmp: cython.double[::1]
    u: cython.Py_ssize_t
    cash: cython.double = 0.0
    pre: cython.double
    rec: cython.double
    mv: cython.double
    f: cython.double
    mn: cython.double = 0.0
    for u in range(months):
        rec = row_dot(q, R, u)
        mv = row_dot(q, V, u)
        pre = (cash * (1.0 + 0.03 / 12.0) if u > 0 else 0.0) + rec - liab0 * (1.0 + 0.001 * u)
        f = 0.0
        if pre < 0.0 and mv > 0.0:
            f = min(1.0, -pre / mv)
        scale_into(q, f, q2)
        cash = pre + f * mv
        mn = min(mn, pre)
        tmp = q; q = q2; q2 = tmp
    return mn


@cython.ccall
def trial_native_alloc(R: cython.double[:, ::1], V: cython.double[:, ::1], b: cython.double,
                       liab0: cython.double, months: cython.Py_ssize_t) -> cython.double:
    """trial_native, but with a fresh qty array every month, all retained (as the qty(u, b) Cells do)."""
    n: cython.Py_ssize_t = R.shape[1]
    keep = [np.full(n, b)]
    q: cython.double[::1] = keep[0]
    q2: cython.double[::1]
    u: cython.Py_ssize_t
    cash: cython.double = 0.0
    pre: cython.double
    rec: cython.double
    mv: cython.double
    f: cython.double
    mn: cython.double = 0.0
    for u in range(months):
        rec = row_dot(q, R, u)
        mv = row_dot(q, V, u)
        pre = (cash * (1.0 + 0.03 / 12.0) if u > 0 else 0.0) + rec - liab0 * (1.0 + 0.001 * u)
        f = 0.0
        if pre < 0.0 and mv > 0.0:
            f = min(1.0, -pre / mv)
        a = np.empty(n)
        keep.append(a)
        q2 = a
        scale_into(q, f, q2)
        cash = pre + f * mv
        mn = min(mn, pre)
        q = q2
    return mn


# ---- sample data (plain Python; used by the model, the benchmarks and the oracle) ----

GRID = [0.25, 0.5, 0.75] + [float(y) for y in range(1, 26)] + [27.0, 30.0]
KEYS = [1.0, 2.0, 3.0, 4.0, 5.0, 7.0, 10.0, 12.0, 15.0, 20.0, 25.0, 30.0]


def sample_book(n, seed=1):
    """n bullet bonds, all active at month 0: remaining term uniform 12..360 months, semi-annual
    coupons (2%-6% p.a.) paid back from maturity, notional 1 at maturity."""
    rng = np.random.default_rng(seed)
    term = rng.integers(12, 361, size=n)
    cpn = rng.uniform(0.02, 0.06, size=n)
    counts = (term + 5) // 6
    row_ptr = np.zeros(n + 1, dtype=np.intp)
    np.cumsum(counts, out=row_ptr[1:])
    month = np.empty(row_ptr[n], dtype=np.intc)
    amt = np.empty(row_ptr[n])
    for i in range(n):
        a, b = row_ptr[i], row_ptr[i + 1]
        month[a:b] = term[i] - 6 * np.arange(counts[i] - 1, -1, -1)
        amt[a:b] = cpn[i] / 2.0
        amt[b - 1] += 1.0
    return FixedBook(row_ptr, month, amt)


def sample_curve():
    """Zero rates 3%-4% on GRID; 14 shocks: 12 triangular 1bp key-rate bumps on KEYS,
    a parallel 1bp and a parallel 10bp spread."""
    g = np.array(GRID)
    z = 0.03 + 0.01 * (1.0 - np.exp(-g / 5.0))
    dz = np.zeros((14, g.size))
    for j, key in enumerate(KEYS):
        lo = KEYS[j - 1] if j else 0.0
        hi = KEYS[j + 1] if j + 1 < len(KEYS) else None
        for q, x in enumerate(g):
            if x <= key:
                dz[j, q] = 1.0 if (j == 0 or x >= key) else max(0.0, (x - lo) / (key - lo))
                if j == 0:
                    dz[j, q] = 1.0 if x <= key else 0.0
            elif hi is None:
                dz[j, q] = 1.0
            else:
                dz[j, q] = max(0.0, (hi - x) / (hi - key))
    dz[:12] *= 1e-4
    dz[12] = 1e-4
    dz[13] = 1e-3
    return Curve(g, z * g, dz * g)
