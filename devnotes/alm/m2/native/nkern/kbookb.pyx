# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""W6: form K's book under numerical contract (b), as native entries for modelx Cells compiled
with ``native_kernels: ['nkern.kbookb']``.

Contract (b) (stated in full in the plain reference ``m2/w6ref.py``): every sum over
instruments is one accumulator, starting at 0.0, adding its terms in **instrument index order**:
the opening book's rows in row order, then the new issues in purchase order (decision month
ascending, rating class ascending within a decision); an instrument's legs in package-entry
order.  Sums over classes, currencies and netting sets are sequential in index order from 0.0.
No BLAS, no pairwise sums, no set-order emulation.  The per-element arithmetic is Milestone I's
(the same expressions as ``kbook.pyx``), so that this contract differs from Milestone I's
(contract (a)) only in the order of summation.

The book: cohort 0 the opening rows; cohort 1 + j the new issues of decision j, one row per class
bought, in class order.  Cohorts are visited in ascending order (= birth order), so a cohort walk
is the instrument index order.  The per-path table is ``nkern.kbook.PathTab`` (N2), shared with
form C; the opening rows a run can hold after each month (``oal``) are the same arrays form C
reads.

Month contract as ``kbook``: ``k_pre(t)`` (after ``k_close(t - 1)`` or ``k_open``), then
``k_decide`` or ``k_fund`` or neither, then ``k_close(t)``; each writes only month t's slots.
Guards as N2: a book belongs to the item whose key made it; every entry checks the owner,
``None`` and the month.
"""
from libc.stdlib cimport malloc, calloc, free
from libc.string cimport memset, memcpy
from cpython.list cimport PyList_GET_ITEM
from nkern.nstep cimport NBook
from nkern.kbook cimport PathTab, Slot, t_pv as kb_t_pv, t_pvc as kb_t_pvc, t_pvd as kb_t_pvd
from nkern.kbook cimport t_lv as kb_t_lv, t_R as kb_t_R

cdef extern from *:
    """
    #ifndef W6_TIMING
    #define W6_TIMING 0
    #endif
    #include <time.h>
    static double w6_clock_ns(void) {
        struct timespec ts;
        clock_gettime(CLOCK_MONOTONIC, &ts);
        return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
    }
    """
    int W6_TIMING
    double w6_clock_ns() nogil

cdef double DPM = 365.25 / 12
cdef double TOL = 1e-9
TIMING = bool(W6_TIMING)


cpdef double clock_ns() noexcept:
    """Monotonic clock in nanoseconds (the timing build's counters; also for compiled Cells)."""
    return w6_clock_ns()


cdef inline double _ab(double x) noexcept nogil:
    """|x| written as the formulas write it (``x if x >= 0 else -x``)."""
    return x if x >= 0.0 else -x


cdef inline NBook _nb(PathTab tb, int b):
    return <NBook><object>PyList_GET_ITEM(tb.books, b)


cdef inline double _val(PathTab tb, int b, int row, int s, int t, int which) noexcept:
    """Per-unit value (0 pv, 1 pvc, 2 pvd) of row ``row`` of book b (table slot s) at month t:
    read from the table, valued there first if missing (kbook's t_* entries)."""
    cdef int ti = t + 1
    cdef long long k
    cdef Slot *sl
    if b == 0:
        k = ti * tb.nopen + row
        if tb.o_full[ti] or tb.o_has[k]:
            if which == 0:
                return tb.o_pv[k]
            if which == 1:
                return tb.o_pvc[k]
            return tb.o_pvd[k]
    else:
        sl = &tb.slots[s - tb.nopen]
        if sl.has[ti]:
            if which == 0:
                return sl.pv[ti]
            if which == 1:
                return sl.pvc[ti]
            return sl.pvd[ti]
    if which == 0:
        return kb_t_pv(tb, b, row, t)
    if which == 1:
        return kb_t_pvc(tb, b, row, t)
    return kb_t_pvd(tb, b, row, t)


cdef inline double _lvb(PathTab tb, int b, int s, long long l, int k, int t) noexcept:
    """Value at month t of leg l (the k-th leg of the row); the row is valued at t already."""
    if b == 0:
        return tb.o_lv[(t + 1) * tb.nleg0 + l]
    return tb.slots[s - tb.nopen].lv[k * (tb.T + 1) + t + 1]


cdef inline double _Rb(PathTab tb, NBook nb, int b, int s, long long l, int k, int t) noexcept:
    """Receipts per unit of leg l (k-th leg of the row) in month t."""
    if b == 0:
        if t < 0 or t >= nb.T:
            return 0.0
        return nb.R[l, t]
    if t < 0 or t >= tb.T:
        return 0.0
    return tb.slots[s - tb.nopen].R[k * tb.T + t]


# ---- per-instrument reads of the path's table (form C, form K+): book b, row p, month t.
# The same access as the kernel book's (_val): an inline table read, the row valued on first use.

cdef inline int _slot(PathTab tb, int b, long long p) noexcept:
    if b == 0:
        return <int>p
    return <int>tb.slot_of[tb.roff[b] + p]


cdef inline bint _tbad(PathTab tb, int b, long long p, int t) noexcept:
    return tb is None or <unsigned int>(t + 1) > <unsigned int>tb.T \
        or <unsigned int>b >= <unsigned int>tb.nbooks \
        or <unsigned long long>p >= <unsigned long long>(tb.roff[b + 1] - tb.roff[b])


cdef int _tchk(PathTab tb, int b, long long p, int t) except -1:
    """Guard of the per-instrument reads: a path table, a book, a row and a month in range."""
    if tb is None:
        raise ValueError('kbookb: the PathTab Reference is None: an exported or compiled model '
                         'needs the path table attached first (w6alm.attach)')
    if b < 0 or b >= tb.nbooks or p < 0 or p >= tb.roff[b + 1] - tb.roff[b] \
            or t < -1 or t >= tb.T:
        raise IndexError(f'kbookb: no row {p} of book {b} at month {t}')
    return 0


cpdef double t_pv(PathTab tb, int b, long long p, int t) except? -1:
    if _tbad(tb, b, p, t):
        _tchk(tb, b, p, t)
    cdef int s = _slot(tb, b, p)
    if s < 0:
        return kb_t_pv(tb, b, p, t)
    return _val(tb, b, <int>p, s, t, 0)


cpdef double t_pvc(PathTab tb, int b, long long p, int t) except? -1:
    if _tbad(tb, b, p, t):
        _tchk(tb, b, p, t)
    cdef int s = _slot(tb, b, p)
    if s < 0:
        return kb_t_pvc(tb, b, p, t)
    return _val(tb, b, <int>p, s, t, 1)


cpdef double t_pvd(PathTab tb, int b, long long p, int t) except? -1:
    if _tbad(tb, b, p, t):
        _tchk(tb, b, p, t)
    cdef int s = _slot(tb, b, p)
    if s < 0:
        return kb_t_pvd(tb, b, p, t)
    return _val(tb, b, <int>p, s, t, 2)


cpdef double t_lv(PathTab tb, int b, long long p, int k, int t) except? -1:
    """Value at month t of the k-th leg of row p of book b."""
    if _tbad(tb, b, p, t):
        _tchk(tb, b, p, t)
    cdef int s = _slot(tb, b, p)
    cdef NBook nb
    if s < 0 or (b == 0 and not (tb.o_full[t + 1] or tb.o_has[(t + 1) * tb.nopen + p])) \
            or (b != 0 and not tb.slots[s - tb.nopen].has[t + 1]):
        return kb_t_lv(tb, b, p, k, t)
    nb = _nb(tb, b)
    return _lvb(tb, b, s, nb.pk_leg[nb.pk_lo[p] + k], k, t)


cpdef double t_R(PathTab tb, int b, long long p, int k, int t) except? -1:
    """Receipts per unit of the k-th leg of row p of book b in month t."""
    if _tbad(tb, b, p, t):
        _tchk(tb, b, p, t)
    cdef int s = _slot(tb, b, p)
    cdef NBook nb
    if s < 0:
        return kb_t_R(tb, b, p, k, t)
    nb = _nb(tb, b)
    return _Rb(tb, nb, b, s, nb.pk_leg[nb.pk_lo[p] + k], k, t)


# ---- part counters for a timing build of a compiled model (its Cells call clock_ns and
# cnt_add natively)

cdef double CNT[32]


cpdef int cnt_add(int part, double ns) noexcept:
    if 0 <= part < 32:
        CNT[part] += ns
    return 0


def cnt_get():
    return [CNT[i] for i in range(32)]


def cnt_reset():
    cdef int i
    for i in range(32):
        CNT[i] = 0.0


cdef class KBookB:
    def __cinit__(self, PathTab tb, double key=0.0, oal_lo=None, oal=None):
        cdef int ci, n, T, j
        if tb is None:
            raise ValueError('KBookB: the PathTab Reference is None: an exported or compiled '
                             'model needs the path table attached before an item is made '
                             '(w6alm.attach)')
        if oal_lo is None or oal is None:
            raise ValueError('KBookB: the opening rows held by month (oal_lo, oal) are needed')
        T = tb.T
        self.tb = tb
        self.owner = key
        self.opened = 0
        self.oal_lo = oal_lo
        self.oal = oal
        if self.oal_lo.shape[0] != T + 2:
            raise ValueError('KBookB: oal_lo must have T + 2 entries')
        self.T, self.C, self.NS, self.G, self.ND = tb.T, tb.C, tb.NS, tb.G, tb.ND
        self.nopen = tb.nopen
        self.MC = tb.ND + 1
        MC = self.MC
        self.c_n = <int *>calloc(MC, sizeof(int))
        self.c_born = <int *>calloc(MC, sizeof(int))
        self.c_rows = <int **>calloc(MC, sizeof(int *))
        self.c_cls = <int **>calloc(MC, sizeof(int *))
        self.c_slots = <int **>calloc(MC, sizeof(int *))
        self.c_u = <double **>calloc(MC, sizeof(double *))
        self.c_dq = <double ***>calloc(MC, sizeof(double **))
        self.c_new = <double **>calloc(MC, sizeof(double *))
        self.c_row = <double ***>calloc(MC, sizeof(double **))
        for ci in range(MC):
            n = tb.nopen if ci == 0 else tb.G
            self.c_rows[ci] = <int *>calloc(n, sizeof(int))
            self.c_cls[ci] = <int *>calloc(n, sizeof(int))
            self.c_slots[ci] = <int *>calloc(n, sizeof(int))
            self.c_u[ci] = <double *>calloc((T + 1) * n, sizeof(double))
            self.c_row[ci] = <double **>calloc(T + 1, sizeof(double *))
            self.c_dq[ci] = <double **>calloc(T, sizeof(double *))
            self.c_new[ci] = <double *>calloc(n, sizeof(double))
            if ci == 0:
                self.c_n[0] = n
                self.c_born[0] = -1
                for j in range(n):
                    self.c_rows[0][j] = j
                    self.c_slots[0][j] = j
                    self.c_cls[0][j] = <int>tb.cls[j]
            else:
                self.c_born[ci] = -2
        self.ordv = <int *>calloc((T + 1) * MC, sizeof(int))
        self.ordn = <int *>calloc(T + 1, sizeof(int))
        self.rec = <double *>calloc(T * tb.C, sizeof(double))
        self.mtm_pre = <double *>calloc(T * tb.NS, sizeof(double))
        self.mtm_post = <double *>calloc(T * tb.NS, sizeof(double))
        self.tcs = <double *>calloc(T * tb.C, sizeof(double))
        self.mv = <double *>calloc(T, sizeof(double))
        self.vs = <double *>calloc(T, sizeof(double))
        self.fs = <double *>calloc(T, sizeof(double))
        self.cost = <double *>calloc(T, sizeof(double))
        self.xg = <double *>calloc(T * tb.G, sizeof(double))
        self.fg = <double *>calloc(T * tb.G, sizeof(double))
        self.kind = <int *>calloc(T, sizeof(int))
        self.moved = <int *>calloc(T, sizeof(int))
        self.mtm0 = <double *>calloc(tb.NS, sizeof(double))
        self.w_month = -1

    def __dealloc__(self):
        cdef int ci, t
        if self.c_u == NULL:
            return
        for ci in range(self.MC):
            free(self.c_rows[ci])
            free(self.c_cls[ci])
            free(self.c_slots[ci])
            free(self.c_u[ci])
            free(self.c_row[ci])
            for t in range(self.T):
                free(self.c_dq[ci][t])
            free(self.c_dq[ci])
            free(self.c_new[ci])
        free(self.c_n); free(self.c_born); free(self.c_rows); free(self.c_cls)
        free(self.c_slots); free(self.c_u); free(self.c_dq); free(self.c_new); free(self.c_row)
        free(self.ordv); free(self.ordn); free(self.rec); free(self.mtm_pre); free(self.mtm_post)
        free(self.tcs); free(self.mv); free(self.vs); free(self.fs); free(self.cost)
        free(self.xg); free(self.fg); free(self.kind); free(self.moved); free(self.mtm0)

    def nbytes(self):
        n = (self.T + 1) * self.nopen * 8 + self.ND * ((self.T + 1) * self.G * 8)
        n += (self.T + 1) * self.MC * 4 + self.T * (self.C * 2 + self.NS * 2 + 4 + 2 * self.G) * 8
        for ci in range(self.MC):
            for t in range(self.T):
                if self.c_dq[ci][t] != NULL:
                    n += 8 * (self.nopen if ci == 0 else self.G)
        return n

    def timers(self):
        return dict(pre=self.ns_pre, dec=self.ns_dec, dec_tc=self.ns_dec_tc, fund=self.ns_fund,
                    fund_tc=self.ns_fund_tc, close_units=self.ns_close_units,
                    close_sums=self.ns_close_sums)

    def __reduce__(self):
        raise TypeError('KBookB is one run\'s kernel state: a new item makes a new book; '
                        'it is not pickled')


cdef inline int _stride(KBookB bk, int ci) noexcept:
    return bk.nopen if ci == 0 else bk.G


cdef inline double *_U(KBookB bk, int ci, int t) noexcept:
    return bk.c_row[ci][t + 1]


cdef inline double *_Uw(KBookB bk, int ci, int t) noexcept:
    bk.c_row[ci][t + 1] = bk.c_u[ci] + (t + 1) * _stride(bk, ci)
    return bk.c_row[ci][t + 1]


cdef inline double *_dq(KBookB bk, int ci, int t) noexcept:
    if bk.c_dq[ci][t] == NULL:
        bk.c_dq[ci][t] = <double *>calloc(_stride(bk, ci), sizeof(double))
    return bk.c_dq[ci][t]


cdef int _owned(KBookB bk, double key) except -1:
    if bk is None:
        raise ValueError('kbookb: no kernel book (the Space is not an item, or its book '
                         'Reference is None)')
    if bk.owner != key:
        raise RuntimeError(f'kbookb: this kernel book belongs to the item {bk.owner!r}, not to '
                           f'{key!r}: two items cannot share one book (a copied or reassigned '
                           'book Reference); each item makes its own')
    return 0


cdef inline int _chk(KBookB bk, double key, int t) except -1:
    if bk is None or bk.owner != key:
        return _owned(bk, key)
    if <unsigned int>t >= <unsigned int>bk.T:
        raise IndexError(f'kbookb: month {t} outside [0, {bk.T})')
    return 0


cpdef int k_open(KBookB bk, double key, double target, double cash0) except -1:
    """Opening: wpv = sum of w * pv(-1) over the opening rows; units w * ((target - cash) / wpv);
    derivative MTM per netting set (rows in order).  Resets the run."""
    _owned(bk, key)
    cdef PathTab tb = bk.tb
    cdef int n = tb.nopen, p, j, t
    cdef long long nn
    cdef NBook nb = _nb(tb, 0)
    cdef double *u = _Uw(bk, 0, -1)
    cdef double scale, s = 0.0
    bk.opened = 1
    for p in range(n):
        s += tb.wopen[p] * _val(tb, 0, p, p, -1, 0)
    bk.wpv = s
    scale = (target - cash0) / s
    bk.open_scale = scale
    for p in range(n):
        u[p] = tb.wopen[p] * scale
    for j in range(bk.NS):
        bk.mtm0[j] = 0.0
    for p in range(n):
        nn = nb.netting[p]
        if nn >= 0:
            bk.mtm0[nn] += u[p] * _val(tb, 0, p, p, -1, 2)
    bk.ordn[0] = 1
    bk.ordv[0] = 0
    bk.w_month = -1
    for j in range(1, bk.MC):
        bk.c_born[j] = -2
        bk.c_n[j] = 0
    for t in range(bk.T):
        bk.kind[t] = 0
    return 0


cpdef double k_mtm_open(KBookB bk, double key, int n) except? -1:
    _chk(bk, key, 0)
    return bk.mtm0[n]


cpdef int k_pre(KBookB bk, double key, int t) except -1:
    """Month t before trades, on the units after t - 1, instruments in index order: receipts by
    currency (sum of (ratio * u) * R per leg), derivative MTM per netting set (u * pvd) and the
    value of the holdings (u * pv)."""
    _chk(bk, key, t)
    if not bk.opened:
        raise RuntimeError('kbookb: k_pre before k_open')
    cdef double t0 = 0.0
    if W6_TIMING:
        t0 = w6_clock_ns()
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, NS = bk.NS, j, ci, r, s, b, k
    cdef long long p, e, l, nn, q, m
    cdef double *U
    cdef double u, v = 0.0
    cdef double rc[16]
    cdef double mt[16]
    cdef NBook nb
    for k in range(C):
        rc[k] = 0.0
        bk.tcs[t * C + k] = 0.0
    for k in range(NS):
        mt[k] = 0.0
    bk.kind[t] = 0
    for j in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + j]
        b = 0 if ci == 0 else ci
        nb = _nb(tb, b)
        U = _U(bk, ci, t - 1)
        if ci == 0:
            # held rows in order (the path's list of rows that can be held after t - 1):
            # value, MTM; receipts from the path's nonzero receipts of month t (rows, then
            # entries ascending: a zero receipt adds nothing to a sum that is never -0.0)
            for m in range(bk.oal_lo[t], bk.oal_lo[t + 1]):
                r = <int>bk.oal[m]
                u = U[r]
                if u != 0.0:
                    v += u * _val(tb, 0, r, r, t, 0)
            for q in range(tb.n_dnet):
                r = tb.dnet_r[q]
                u = U[r]
                if u != 0.0:
                    mt[nb.netting[r]] += u * _val(tb, 0, r, r, t, 2)
            if 0 <= t < nb.T:
                for q in range(tb.rcp_lo[t], tb.rcp_lo[t + 1]):
                    u = U[tb.rcp_r[q]]
                    if u == 0.0:
                        continue
                    e = tb.rcp_e[q]
                    rc[nb.lccy[nb.pk_leg[e]]] += (nb.pk_ratio[e] * u) * tb.rcp_v[q]
            continue
        for r in range(bk.c_n[ci]):
            u = U[r]
            if u == 0.0:
                continue
            s = bk.c_slots[ci][r]
            p = bk.c_rows[ci][r]
            v += u * _val(tb, b, <int>p, s, t, 0)
            for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
                l = nb.pk_leg[e]
                rc[nb.lccy[l]] += (nb.pk_ratio[e] * u) * _Rb(tb, nb, b, s, l, <int>(e - nb.pk_lo[p]), t)
            nn = nb.netting[p]
            if nn >= 0:
                mt[nn] += u * _val(tb, b, <int>p, s, t, 2)
    # receipts of the opening rows come before those of later cohorts in index order: the
    # opening rows' terms were added first above (cohort 0 is visited first)
    for k in range(C):
        bk.rec[t * C + k] = rc[k]
    for k in range(NS):
        bk.mtm_pre[t * NS + k] = mt[k]
    bk.vs[t] = v
    if W6_TIMING:
        bk.ns_pre += w6_clock_ns() - t0
    return 0


cpdef double k_rec(KBookB bk, double key, int t, int k) except? -1:
    _chk(bk, key, t)
    return bk.rec[t * bk.C + k]


cpdef double k_mtm_pre(KBookB bk, double key, int t, int n) except? -1:
    _chk(bk, key, t)
    return bk.mtm_pre[t * bk.NS + n]


cpdef double k_vsum(KBookB bk, double key, int t) except? -1:
    """Value of the holdings before trades (sum of u * pv in index order)."""
    _chk(bk, key, t)
    return bk.vs[t]


cdef void _trade_cash(KBookB bk, int ci, const double *dq, int t, double *tc) noexcept:
    """Trade cash of cohort ci's trades, subtracted from ``tc`` instrument by instrument in index
    order, legs in entry order: a cash leg at value in its currency, (ratio * x) * lv; a
    derivative leg through its CSA currency d, ((x * ratio) * lv * fx_leg) / fx_d."""
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, r, s, b = 0 if ci == 0 else ci, d
    cdef long long p, e, l, lc, m, m0, m1
    cdef NBook nb = _nb(tb, b)
    cdef long long lo = tb.loff[b], ro = tb.roff[b]
    cdef double x
    if ci == 0:
        m0 = bk.oal_lo[t]
        m1 = bk.oal_lo[t + 1]
    else:
        m0 = 0
        m1 = bk.c_n[ci]
    for m in range(m0, m1):
        r = <int>bk.oal[m] if ci == 0 else <int>m
        x = dq[r]
        if x == 0.0:
            continue
        s = bk.c_slots[ci][r]
        p = bk.c_rows[ci][r]
        for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
            l = nb.pk_leg[e]
            if tb.lder[lo + l]:
                lc = nb.lccy[l]
                d = <int>tb.dc[ro + p]
                if d < 0:
                    d = <int>lc
                tc[d] -= x * nb.pk_ratio[e] * _lvb(tb, b, s, l, <int>(e - nb.pk_lo[p]), t) \
                    * tb.fxv[(t + 1) * C + lc] / tb.fxv[(t + 1) * C + d]
            else:
                tc[nb.lccy[l]] -= (nb.pk_ratio[e] * x) * _lvb(tb, b, s, l, <int>(e - nb.pk_lo[p]), t)


cdef inline int _tradable(PathTab tb, long long gr, double u, int date) noexcept:
    return tb.cashi[gr] and u > 0 and tb.lp[gr] > date


cpdef double k_decide(KBookB bk, double key, int t, double L, double F, double fxc) except? -1:
    """The decision of month t (fixed proportions, fixedprop2's rules) under contract (b):
    class sums over the tradable rows in index order, sums over classes in class order; class
    factors, new issues (one per class bought, class order), cost and trade cash."""
    _chk(bk, key, t)
    cdef double t0 = 0.0, t1 = 0.0
    if W6_TIMING:
        t0 = w6_clock_ns()
    cdef PathTab tb = bk.tb
    cdef int G = bk.G, C = bk.C, j = tb.dec_of[t], ci, r, s, b, g, k, it, i, nbn
    cdef int date = tb.date[t + 1], ncand, kk, cpool = 1 + j, any_
    cdef long long p, ro, q, m, m0, m1, rp = tb.roff[1 + j]
    cdef double *U
    cdef double *dq
    cdef double u, v, cost = 0.0, X, S, d, tol = 12.0, y
    cdef double H[16]
    cdef double hsv[16]
    cdef double hsbar[16]
    cdef double lvs[16]
    cdef double x[16]
    cdef double f[16]
    cdef double hsk[16]
    cdef double dmin[16]
    cdef int at[16]
    cdef int newc[16]
    cdef int buy[16]
    cdef double tc[16]
    for g in range(G):
        H[g] = 0.0
        hsv[g] = 0.0
        lvs[g] = 0.0
        at[g] = 0
        newc[g] = -1
    if bk.w_month < 0 or bk.w_month == t:          # the first decision: weights and tenors
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * bk.MC + i]
            b = 0 if ci == 0 else ci
            ro = tb.roff[b]
            U = _U(bk, ci, t - 1)
            m0 = bk.oal_lo[t] if ci == 0 else 0
            m1 = bk.oal_lo[t + 1] if ci == 0 else bk.c_n[ci]
            for m in range(m0, m1):
                r = <int>bk.oal[m] if ci == 0 else <int>m
                p = bk.c_rows[ci][r]
                u = U[r]
                if _tradable(tb, ro + p, u, date):
                    v = u * _val(tb, b, <int>p, bk.c_slots[ci][r], t, 1)
                    H[tb.cls[ro + p]] += v
                    lvs[tb.cls[ro + p]] += v * ((tb.lp[ro + p] - date) / DPM)
        S = 0.0
        for g in range(G):
            S += H[g]
        for g in range(G):
            bk.w[g] = H[g] / S
            bk.tau[g] = lvs[g] / H[g] if H[g] > 0 else 0.0
            H[g] = 0.0
        bk.w_month = t
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = 0 if ci == 0 else ci
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        m0 = bk.oal_lo[t] if ci == 0 else 0
        m1 = bk.oal_lo[t + 1] if ci == 0 else bk.c_n[ci]
        for m in range(m0, m1):
            r = <int>bk.oal[m] if ci == 0 else <int>m
            p = bk.c_rows[ci][r]
            u = U[r]
            if _tradable(tb, ro + p, u, date):
                g = <int>tb.cls[ro + p]
                v = u * _val(tb, b, <int>p, bk.c_slots[ci][r], t, 1)
                H[g] += v
                hsv[g] += v * tb.hs[ro + p]
                if _ab((tb.lp[ro + p] - date) / DPM - bk.tau[g]) <= tol and v > 0:
                    at[g] = 1
    for g in range(G):
        hsbar[g] = hsv[g] / H[g] if H[g] > 0 else 0.0
    ncand = <int>(tb.cand_lo[j + 1] - tb.cand_lo[j])
    for kk in range(ncand):
        q = tb.cand[tb.cand_lo[j] + kk]
        g = <int>tb.cls[rp + q]
        d = _ab((tb.lp[rp + q] - date) / DPM - bk.tau[g])
        if newc[g] < 0 or d < dmin[g]:
            newc[g] = kk
            dmin[g] = d
    S = 0.0
    for g in range(G):
        S += H[g]
    X = L - F
    for it in range(4):
        y = 0.0
        for g in range(G):
            x[g] = bk.w[g] * (S + X) - H[g]
            buy[g] = x[g] > 0 and not at[g] and newc[g] >= 0
            if buy[g]:
                hsk[g] = tb.hs[rp + tb.cand[tb.cand_lo[j] + newc[g]]]
            else:
                hsk[g] = hsbar[g]
            y += hsk[g] * _ab(x[g])
        X = L - F - y - fxc * _ab(X)
    for g in range(G):
        x[g] = bk.w[g] * (S + X) - H[g]
        if x[g] < -H[g]:
            x[g] = -H[g]
        buy[g] = x[g] > 0 and not at[g] and newc[g] >= 0
        f[g] = 1.0 + x[g] / H[g] if (H[g] > 0 and not buy[g]) else 1.0
        bk.xg[t * G + g] = x[g]
        bk.fg[t * G + g] = f[g]
    # unit changes of the rows held (index order) and their cost
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = 0 if ci == 0 else ci
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        dq = _dq(bk, ci, t)
        memset(dq, 0, _stride(bk, ci) * sizeof(double))
        m0 = bk.oal_lo[t] if ci == 0 else 0
        m1 = bk.oal_lo[t + 1] if ci == 0 else bk.c_n[ci]
        for m in range(m0, m1):
            r = <int>bk.oal[m] if ci == 0 else <int>m
            p = bk.c_rows[ci][r]
            u = U[r]
            if _tradable(tb, ro + p, u, date):
                g = <int>tb.cls[ro + p]
                dq[r] = u * (f[g] - 1.0)
                cost += _ab((u * _val(tb, b, <int>p, bk.c_slots[ci][r], t, 1)) * (f[g] - 1.0)) \
                    * tb.hs[ro + p]
    # new issues: one row per class bought, class order; units = purchase / price
    ci = cpool
    nbn = 0
    for g in range(G):
        if buy[g]:
            q = tb.cand[tb.cand_lo[j] + newc[g]]
            bk.c_rows[ci][nbn] = <int>q
            bk.c_cls[ci][nbn] = g
            v = kb_t_pvc(tb, cpool, q, t)                   # values the pool row (a slot)
            bk.c_slots[ci][nbn] = <int>tb.slot_of[rp + q]
            bk.c_new[ci][nbn] = x[g] / v
            cost += _ab(x[g]) * tb.hs[rp + q]
            nbn += 1
    bk.c_n[ci] = nbn
    bk.c_born[ci] = t if nbn else -2
    if W6_TIMING:
        t1 = w6_clock_ns()
        bk.ns_dec += t1 - t0
    for k in range(C):
        tc[k] = 0.0
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        _trade_cash(bk, ci, bk.c_dq[ci][t], t, tc)
    if nbn:
        _trade_cash(bk, cpool, bk.c_new[cpool], t, tc)
    tc[tb.REP] -= cost
    for k in range(C):
        bk.tcs[t * C + k] = tc[k]
    bk.kind[t] = 1
    bk.cost[t] = cost
    if W6_TIMING:
        bk.ns_dec_tc += w6_clock_ns() - t1
    return cost


cpdef double k_fund(KBookB bk, double key, int t, double need, double fx_cost) except? -1:
    """Pro-rata funding of month t: s = need (1 + fx_cost) / net, net = sum over the rows held
    long, not matured, priced above 0 of (u * pvc) * (1 - hs); each such row sells min(s, 1) of
    its units; cost sum of (ks * (u * pvc)) * hs; returns s."""
    _chk(bk, key, t)
    cdef double t0 = 0.0, t1 = 0.0
    if W6_TIMING:
        t0 = w6_clock_ns()
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, i, ci, r, b, k, date = tb.date[t + 1], sl
    cdef long long p, ro, m, m0, m1
    cdef double *U
    cdef double *dq
    cdef double net = 0.0, s, ks, cost = 0.0, u, pc
    cdef double tc[16]
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = 0 if ci == 0 else ci
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        m0 = bk.oal_lo[t] if ci == 0 else 0
        m1 = bk.oal_lo[t + 1] if ci == 0 else bk.c_n[ci]
        for m in range(m0, m1):
            r = <int>bk.oal[m] if ci == 0 else <int>m
            p = bk.c_rows[ci][r]
            u = U[r]
            if u > 0 and tb.lp[ro + p] > date:
                pc = _val(tb, b, <int>p, bk.c_slots[ci][r], t, 1)
                if pc > 0:
                    net += (u * pc) * (1.0 - tb.hs[ro + p])
    s = need * (1.0 + fx_cost) / net if net > 0 else 0.0
    if s > 0:
        ks = s if s <= 1.0 else 1.0
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * bk.MC + i]
            b = 0 if ci == 0 else ci
            ro = tb.roff[b]
            U = _U(bk, ci, t - 1)
            dq = _dq(bk, ci, t)
            memset(dq, 0, _stride(bk, ci) * sizeof(double))
            m0 = bk.oal_lo[t] if ci == 0 else 0
            m1 = bk.oal_lo[t + 1] if ci == 0 else bk.c_n[ci]
            for m in range(m0, m1):
                r = <int>bk.oal[m] if ci == 0 else <int>m
                p = bk.c_rows[ci][r]
                u = U[r]
                if u > 0 and tb.lp[ro + p] > date:
                    pc = _val(tb, b, <int>p, bk.c_slots[ci][r], t, 1)
                    if pc > 0:
                        dq[r] = -ks * u
                        cost += (ks * (u * pc)) * tb.hs[ro + p]
    if W6_TIMING:
        t1 = w6_clock_ns()
        bk.ns_fund += t1 - t0
    for k in range(C):
        tc[k] = 0.0
    if s > 0:
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * bk.MC + i]
            _trade_cash(bk, ci, bk.c_dq[ci][t], t, tc)
        tc[tb.REP] -= cost
    for k in range(C):
        bk.tcs[t * C + k] = tc[k]
    bk.kind[t] = 2 if s > 0 else 3
    bk.fs[t] = s
    bk.cost[t] = cost
    if W6_TIMING:
        bk.ns_fund_tc += w6_clock_ns() - t1
    return s


cpdef double k_tc(KBookB bk, double key, int t, int k) except? -1:
    _chk(bk, key, t)
    return bk.tcs[t * bk.C + k]


cpdef int k_close(KBookB bk, double key, int t) except -1:
    """Units after month t: before + trade, a sale of the whole holding within 1e-9 snapped to 0,
    matured rows 0, empty cohorts dropped; then the post-trade MTM per netting set and the value
    of the holdings (index order).  Without a trade or a maturity: the units and sums of t - 1's
    holdings (the same terms in the same order)."""
    _chk(bk, key, t)
    cdef double t0 = 0.0, t1 = 0.0
    if W6_TIMING:
        t0 = w6_clock_ns()
    cdef PathTab tb = bk.tb
    cdef int MC = bk.MC, NS = bk.NS, i, ci, r, n, b, k, date = tb.date[t + 1], knd = bk.kind[t]
    cdef int newci = -1, keep, traded
    cdef long long p, ro, q, m
    cdef double *U0
    cdef double *U1
    cdef double *x
    cdef double u, p0, xx, v
    cdef double mt[16]
    cdef NBook nb
    cdef bint mat = False
    if knd == 1 and bk.c_born[1 + tb.dec_of[t]] == t:
        newci = 1 + tb.dec_of[t]
    traded = knd == 1 or knd == 2
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * MC + i]
        ro = tb.roff[0 if ci == 0 else ci]
        U0 = _U(bk, ci, t - 1)
        if ci == 0:
            for q in range(tb.mat_lo[t], tb.mat_lo[t + 1]):
                if U0[tb.mat_r[q]] != 0.0:
                    mat = True
                    break
        else:
            for r in range(bk.c_n[ci]):
                if U0[r] != 0.0 and tb.lp[ro + bk.c_rows[ci][r]] <= date:
                    mat = True
                    break
        if mat:
            break
    if not traded and not mat:
        bk.moved[t] = 0
        bk.ordn[t + 1] = bk.ordn[t]
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * MC + i]
            bk.ordv[(t + 1) * MC + i] = ci
            bk.c_row[ci][t + 1] = bk.c_row[ci][t]
        for k in range(NS):
            bk.mtm_post[t * NS + k] = bk.mtm_pre[t * NS + k]
        bk.mv[t] = bk.vs[t]
        if W6_TIMING:
            bk.ns_close_units += w6_clock_ns() - t0
        return 0
    bk.moved[t] = 1
    n = 0
    for i in range(bk.ordn[t] + (1 if newci >= 0 else 0)):
        ci = bk.ordv[t * MC + i] if i < bk.ordn[t] else newci
        ro = tb.roff[0 if ci == 0 else ci]
        U1 = _Uw(bk, ci, t)
        keep = 0
        if ci == newci:
            x = bk.c_new[ci]
            for r in range(bk.c_n[ci]):
                u = x[r]
                if tb.lp[ro + bk.c_rows[ci][r]] <= date:
                    u = 0.0
                U1[r] = u
                if u != 0.0:
                    keep = 1
        else:
            U0 = _U(bk, ci, t - 1)
            x = bk.c_dq[ci][t] if traded else NULL
            for r in range(bk.c_n[ci]):
                u = U0[r]
                if x != NULL:
                    xx = x[r]
                    p0 = u
                    u = p0 + xx
                    if p0 != 0.0 and ((xx < 0 and p0 > 0) or (xx > 0 and p0 < 0)) \
                            and _ab(u) <= TOL * (_ab(p0) if _ab(p0) > 1.0 else 1.0):
                        u = 0.0
                if tb.lp[ro + bk.c_rows[ci][r]] <= date:
                    u = 0.0
                U1[r] = u
                if u != 0.0:
                    keep = 1
        if keep:
            bk.ordv[(t + 1) * MC + n] = ci
            n += 1
    bk.ordn[t + 1] = n
    if W6_TIMING:
        t1 = w6_clock_ns()
        bk.ns_close_units += t1 - t0
    for k in range(NS):
        mt[k] = 0.0
    v = 0.0
    for i in range(n):
        ci = bk.ordv[(t + 1) * MC + i]
        b = 0 if ci == 0 else ci
        nb = _nb(tb, b)
        U1 = _U(bk, ci, t)
        if ci == 0:
            for m in range(bk.oal_lo[t + 1], bk.oal_lo[t + 2]):
                r = <int>bk.oal[m]
                if U1[r] != 0.0:
                    v += U1[r] * _val(tb, 0, r, r, t, 0)
            for q in range(tb.n_dnet):
                r = tb.dnet_r[q]
                if U1[r] != 0.0:
                    mt[nb.netting[r]] += U1[r] * _val(tb, 0, r, r, t, 2)
        else:
            for r in range(bk.c_n[ci]):
                if U1[r] == 0.0:
                    continue
                p = bk.c_rows[ci][r]
                v += U1[r] * _val(tb, b, <int>p, bk.c_slots[ci][r], t, 0)
                if nb.netting[p] >= 0:
                    mt[nb.netting[p]] += U1[r] * _val(tb, b, <int>p, bk.c_slots[ci][r], t, 2)
    for k in range(NS):
        bk.mtm_post[t * NS + k] = mt[k]
    bk.mv[t] = v
    if W6_TIMING:
        bk.ns_close_sums += w6_clock_ns() - t1
    return 0


cpdef double k_mtm_post(KBookB bk, double key, int t, int n) except? -1:
    _chk(bk, key, t)
    return bk.mtm_post[t * bk.NS + n]


cpdef double k_mv(KBookB bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.mv[t]


cpdef int k_kind(KBookB bk, double key, int t) except -1:
    _chk(bk, key, t)
    return bk.kind[t]


cpdef double k_s(KBookB bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.fs[t] if bk.kind[t] >= 2 else 0.0


cpdef double k_cost(KBookB bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.cost[t] if bk.kind[t] else 0.0


cpdef double k_x(KBookB bk, double key, int t, int g) except? -1:
    _chk(bk, key, t)
    return bk.xg[t * bk.G + g] if bk.kind[t] == 1 else 0.0


cpdef double k_f(KBookB bk, double key, int t, int g) except? -1:
    _chk(bk, key, t)
    return bk.fg[t * bk.G + g] if bk.kind[t] == 1 else 1.0


cpdef int k_nbuy(KBookB bk, double key, int j) except -1:
    """New issues bought by decision j (its cohort's rows)."""
    _chk(bk, key, 0)
    if j < 0 or j >= bk.ND:
        raise IndexError(f'kbookb: decision {j} outside [0, {bk.ND})')
    return bk.c_n[1 + j] if bk.c_born[1 + j] >= 0 else 0


cpdef int k_qcls(KBookB bk, double key, int j, int r) except -1:
    """Class of decision j's r-th new issue."""
    _chk(bk, key, 0)
    if j < 0 or j >= bk.ND or r < 0 or r >= bk.c_n[1 + j]:
        raise IndexError('kbookb: no such new issue')
    return bk.c_cls[1 + j][r]


cpdef long long k_qrow(KBookB bk, double key, int j, int r) except -1:
    """Pool row (in decision j's pool) of decision j's r-th new issue."""
    _chk(bk, key, 0)
    if j < 0 or j >= bk.ND or r < 0 or r >= bk.c_n[1 + j]:
        raise IndexError('kbookb: no such new issue')
    return bk.c_rows[1 + j][r]


cdef int _locate(KBookB bk, long long i, int t, int *ci_out) noexcept:
    """Cohort and row of instrument i (opening rows, then new issues in purchase order) if its
    cohort is held after month t (t >= 0) and was born by then; -1 otherwise."""
    cdef int ci, r = -1, j
    cdef long long q
    if i < 0:
        return -1
    if i < bk.nopen:
        ci = 0
        r = <int>i
    else:
        q = i - bk.nopen
        ci = -1
        for j in range(1, bk.MC):
            if bk.c_born[j] < 0:
                continue
            if q < bk.c_n[j]:
                ci = j
                r = <int>q
                break
            q -= bk.c_n[j]
        if ci < 0 or bk.c_born[ci] > t:
            return -1
    for j in range(bk.ordn[t + 1]):
        if bk.ordv[(t + 1) * bk.MC + j] == ci:
            ci_out[0] = ci
            return r
    return -1


cpdef double k_units(KBookB bk, double key, long long i, int t) except? -1:
    _chk(bk, key, t)
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r]


cpdef double k_value_i(KBookB bk, double key, long long i, int t) except? -1:
    _chk(bk, key, t)
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r] * _val(bk.tb, 0 if ci == 0 else ci, bk.c_rows[ci][r],
                                   bk.c_slots[ci][r], t, 0)


cpdef double k_trade_i(KBookB bk, double key, long long i, int t) except? -1:
    """Units bought (+) or sold (-) of instrument i in month t."""
    _chk(bk, key, t)
    cdef int ci = 0, r, j
    cdef long long q
    if i < bk.nopen:
        ci = 0
        r = <int>i
    else:
        q = i - bk.nopen
        ci = -1
        r = -1
        for j in range(1, bk.MC):
            if bk.c_born[j] < 0:
                continue
            if q < bk.c_n[j]:
                ci = j
                r = <int>q
                break
            q -= bk.c_n[j]
        if ci < 0 or bk.c_born[ci] > t:
            return 0.0
        if bk.c_born[ci] == t:
            return bk.c_new[ci][r]
    if bk.kind[t] in (1, 2) and bk.c_dq[ci][t] != NULL:
        for j in range(bk.ordn[t]):
            if bk.ordv[t * bk.MC + j] == ci:
                return bk.c_dq[ci][t][r]
    return 0.0


cpdef double k_class_value(KBookB bk, double key, int g, int t) except? -1:
    """Value after month t of the rows of class g, index order."""
    _chk(bk, key, t)
    cdef PathTab tb = bk.tb
    cdef int i, ci, r, b
    cdef double v = 0.0
    cdef double *U
    for i in range(bk.ordn[t + 1]):
        ci = bk.ordv[(t + 1) * bk.MC + i]
        b = 0 if ci == 0 else ci
        U = _U(bk, ci, t)
        for r in range(bk.c_n[ci]):
            if U[r] != 0.0 and tb.cls[tb.roff[b] + bk.c_rows[ci][r]] == g:
                v += U[r] * _val(tb, b, bk.c_rows[ci][r], bk.c_slots[ci][r], t, 0)
    return v


cpdef double k_sold(KBookB bk, double key, int t) except? -1:
    """Value (pvc) sold in month t."""
    _chk(bk, key, t)
    cdef int i, ci, r, b
    cdef double v = 0.0
    cdef double *x
    if bk.kind[t] not in (1, 2):
        return 0.0
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = 0 if ci == 0 else ci
        x = bk.c_dq[ci][t]
        if x == NULL:
            continue
        for r in range(bk.c_n[ci]):
            if x[r] < 0:
                v -= x[r] * _val(bk.tb, b, bk.c_rows[ci][r], bk.c_slots[ci][r], t, 1)
    return v


cpdef int k_ncoh(KBookB bk, double key, int t) except -1:
    _chk(bk, key, t)
    return bk.ordn[t + 1]


def held_after(KBookB bk, int t):
    """(instrument index, units) held after month t, index order (checks)."""
    out_i, out_u = [], []
    cdef int i, ci, r
    cdef long long base
    cdef double *U
    for i in range(bk.ordn[t + 1]):
        ci = bk.ordv[(t + 1) * bk.MC + i]
        U = _U(bk, ci, t)
        if ci == 0:
            base = 0
        else:
            base = bk.nopen
            for r in range(1, ci):
                if bk.c_born[r] >= 0:
                    base += bk.c_n[r]
        for r in range(bk.c_n[ci]):
            if U[r] != 0.0:
                out_i.append(base + r)
                out_u.append(U[r])
    return out_i, out_u
