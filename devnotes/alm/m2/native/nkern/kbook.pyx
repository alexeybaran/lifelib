# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""N1: the simple policy's book (W1, fixed proportions at decisions, pro-rata funding) as native
entries for modelx Cells compiled with ``native_kernels: ['nkern.kbook']``.

Two objects:

* ``PathTab``: what every run on one path shares: the instruments (the opening book and, per
  decision, its struck pool as ``nstep.NBook``), the 601 market contexts, receipts tables, the
  rows' attributes (class, half-spread, last payment, cash instrument, CSA currency of the
  derivative legs) and the per-path value table (per-unit pv, pvc, pvd and leg values by row and
  month; a row is valued on first use and read afterwards).  ``t_*`` entries read it per
  instrument (form C).
* ``KBook``: one run's book (form K): cohorts (the opening cohort, and one per decision that buys
  new issues), units after every month (row t + 1 of a ``(T + 1, n)`` block per cohort), the
  cohort order after every month, the month's trades and results.  ``k_*`` entries.

Exactness against ``m2/step.py`` with ``fixedprop2`` and ``nhost.TableHost`` (f8's simple run):
the same arithmetic in the same order.  NumPy's reductions are reproduced as NumPy computes them:
``a @ b`` of float64 vectors calls the BLAS ``ddot`` that NumPy itself calls (the function of its
bundled OpenBLAS, found once at import), ``x.sum()`` is NumPy's pairwise sum, ``np.bincount``
a sequential sum in index order.  The order of cohorts is the order of the step's dicts: after
``portfoliolib.apply`` that is the iteration order of ``set(prev) | set(dq)``, reproduced by an
emulation of CPython 3.13's set table (``_union_order``; tested against CPython).

Contract of the month entries (the Cells call them in this order; each writes only month t's
slots, so a recompute of month t overwrites what it wrote):
``k_pre(t)`` (needs ``k_close(t - 1)`` or ``k_open``), ``k_vpre``, then ``k_decide`` or
``k_fund`` or neither, then ``k_close(t)``.
"""
from libc.stdlib cimport malloc, calloc, realloc, free
from libc.string cimport memset, memcpy
from libc.math cimport fabs
from cpython.list cimport PyList_GET_ITEM
from almcore.marketlib.context cimport MarketContext
from nkern.nlegkern cimport leg_value_from
from nkern.nstep cimport NBook
import numpy as np

cdef double DPM = 365.25 / 12
cdef double TOL = 1e-9


def _ddot_address():
    import ctypes, glob, os, numpy
    d = os.path.join(os.path.dirname(numpy.__file__), os.pardir, 'numpy.libs')
    libs = sorted(glob.glob(os.path.join(d, 'libscipy_openblas*.so')))
    if not libs:
        raise ImportError('NumPy\'s bundled OpenBLAS not found')
    lib = ctypes.CDLL(libs[0])
    for name in ('scipy_cblas_ddot64_', 'cblas_ddot64_', 'cblas_ddot'):
        if hasattr(lib, name):
            return ctypes.cast(getattr(lib, name), ctypes.c_void_p).value
    raise ImportError('no cblas ddot in NumPy\'s OpenBLAS')


cdef ddot_t DDOT = <ddot_t><size_t>_ddot_address()


cdef inline double _dot(long long n, const double *x, const double *y) noexcept:
    """``float(x @ y)`` as NumPy computes it (DOUBLE_dot: 0. + cblas_ddot)."""
    if n <= 0:
        return 0.0
    return 0.0 + DDOT(n, x, 1, y, 1)


cdef double _pw(const double *a, long long n) noexcept:
    """NumPy's pairwise sum (``x.sum()`` of a contiguous float64 vector)."""
    cdef double r[8]
    cdef double res
    cdef long long i, j, n2
    if n < 8:
        res = 0.0
        for i in range(n):
            res += a[i]
        return res
    if n <= 128:
        for j in range(8):
            r[j] = a[j]
        i = 8
        while i < n - (n % 8):
            for j in range(8):
                r[j] += a[i + j]
            i += 8
        res = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]))
        while i < n:
            res += a[i]
            i += 1
        return res
    n2 = n // 2
    n2 -= n2 % 8
    return _pw(a, n2) + _pw(a + n2, n - n2)


# ------------------------------------------------------------------ CPython set order (3.13)

DEF SETMAX = 2048
DEF LP = 9

cdef struct PSet:
    long long mask
    long long fill
    long long used
    long long tab[SETMAX]


cdef void _ps_init(PSet *s) noexcept:
    cdef long long i
    s.mask = 7
    s.fill = 0
    s.used = 0
    for i in range(8):
        s.tab[i] = -1


cdef void _ins_clean(PSet *s, long long key) noexcept:
    cdef unsigned long long perturb = <unsigned long long>key
    cdef long long mask = s.mask
    cdef long long i = key & mask
    cdef long long j
    while True:
        if s.tab[i] < 0:
            s.tab[i] = key
            return
        if i + LP <= mask:
            for j in range(1, LP + 1):
                if s.tab[i + j] < 0:
                    s.tab[i + j] = key
                    return
        perturb >>= 5
        i = (i * 5 + 1 + <long long>perturb) & mask


cdef void _ps_resize(PSet *s, long long minused) noexcept:
    cdef long long old[SETMAX]
    cdef long long newsize = 8, i, n = s.mask + 1
    while newsize <= minused:
        newsize <<= 1
    for i in range(n):
        old[i] = s.tab[i]
    s.mask = newsize - 1
    for i in range(newsize):
        s.tab[i] = -1
    for i in range(n):
        if old[i] >= 0:
            _ins_clean(s, old[i])
    s.fill = s.used


cdef void _ps_add(PSet *s, long long key) noexcept:
    cdef long long mask = s.mask
    cdef long long i = key & mask
    cdef unsigned long long perturb = <unsigned long long>key
    cdef long long probes, j, e
    while True:
        probes = LP if i + LP <= mask else 0
        j = i
        while True:
            e = s.tab[j]
            if e < 0:
                s.tab[j] = key
                s.fill += 1
                s.used += 1
                if s.fill * 5 < mask * 3:
                    return
                _ps_resize(s, s.used * 4 if s.used <= 50000 else s.used * 2)
                return
            if e == key:
                return
            j += 1
            if probes == 0:
                break
            probes -= 1
        perturb >>= 5
        i = (i * 5 + 1 + <long long>perturb) & mask


cdef void _ps_from(PSet *s, const long long *keys, long long n) noexcept:
    cdef long long i
    _ps_init(s)
    if (s.fill + n) * 5 >= s.mask * 3:
        _ps_resize(s, (s.used + n) * 2)
    for i in range(n):
        _ps_add(s, keys[i])


cdef void _ps_merge(PSet *so, PSet *other) noexcept:
    cdef long long i
    if other.used == 0:
        return
    if (so.fill + other.used) * 5 >= so.mask * 3:
        _ps_resize(so, (so.used + other.used) * 2)
    if so.fill == 0 and so.mask == other.mask and other.fill == other.used:
        for i in range(other.mask + 1):
            so.tab[i] = other.tab[i]
        so.fill = other.fill
        so.used = other.used
        return
    if so.fill == 0:
        so.fill = other.used
        so.used = other.used
        for i in range(other.mask + 1):
            if other.tab[i] >= 0:
                _ins_clean(so, other.tab[i])
        return
    for i in range(other.mask + 1):
        if other.tab[i] >= 0:
            _ps_add(so, other.tab[i])


cdef long long _union_order(const long long *a, long long na, const long long *b, long long nb,
                            long long *out) noexcept:
    """Keys of ``set(dict a) | set(dict b)`` in CPython's iteration order (non-negative ints)."""
    cdef PSet A, B, R
    cdef long long i, n = 0
    _ps_from(&A, a, na)
    _ps_from(&B, b, nb)
    _ps_init(&R)
    _ps_merge(&R, &A)
    _ps_merge(&R, &B)
    for i in range(R.mask + 1):
        if R.tab[i] >= 0:
            out[n] = R.tab[i]
            n += 1
    return n


def union_order(a, b):
    """Python test entry of the set-order emulation."""
    cdef long long x[1024]
    cdef long long y[1024]
    cdef long long o[2048]
    cdef long long i, n
    for i in range(len(a)):
        x[i] = a[i]
    for i in range(len(b)):
        y[i] = b[i]
    n = _union_order(x, len(a), y, len(b), o)
    return [o[i] for i in range(n)]


# ------------------------------------------------------------------ the per-path table

cdef class PathTab:
    def __init__(self, dict d):
        cdef int i
        self.T, self.C, self.NS, self.REP = d['T'], d['C'], d['NS'], d['REP']
        self.G, self.ND = d['G'], d['ND']
        self.fx_cost = d['fx_cost']
        self.books = list(d['books'])
        self.ctxs = list(d['ctxs'])
        self.nbooks = len(self.books)
        self.keep = d
        self.roff = d['roff']
        self.loff = d['loff']
        self.cls = d['cls']
        self.hs = d['hs']
        self.lp = d['lp']
        self.cashi = d['cashi']
        self.dc = d['dc']
        self.lder = d['lder']
        self.rs_lo = d['rs_lo']
        self.rs_m = d['rs_m']
        self.rs_v = d['rs_v']
        self.dmon = d['dmon']
        self.dec_of = d['dec_of']
        self.date = d['date']
        self.cand_lo = d['cand_lo']
        self.cand = d['cand']
        self.fxv = d['fxv']
        self.csa_ccy = d['csa_ccy']
        self.wopen = d['wopen']
        self.nopen = (<NBook>self.books[0]).npkg
        self.nleg0 = (<NBook>self.books[0]).nleg
        n = self.nopen
        self.o_pv = np.zeros((self.T + 1) * n)
        self.o_pvc = np.zeros((self.T + 1) * n)
        self.o_pvd = np.zeros((self.T + 1) * n)
        self.o_lv = np.zeros((self.T + 1) * self.nleg0)
        self.o_has = np.zeros((self.T + 1) * n, np.uint8)
        self.cur = d['cur0'].copy()
        self.curd = np.full(len(d['cur0']), -2147483647, np.int32)
        self.slot_of = np.full(self.roff[self.nbooks], -1, np.int64)
        self.cap = 64
        self.slots = <Slot *>calloc(self.cap, sizeof(Slot))
        self.nslots = 0
        self.n_valued = 0

    def __dealloc__(self):
        cdef int i
        if self.slots != NULL:
            for i in range(self.nslots):
                free(self.slots[i].pv)
                free(self.slots[i].pvc)
                free(self.slots[i].pvd)
                free(self.slots[i].has)
                free(self.slots[i].lv)
                free(self.slots[i].R)
            free(self.slots)

    def table_bytes(self):
        n = (self.T + 1) * (self.nopen * 25 + self.nleg0 * 8)
        for i in range(self.nslots):
            n += (self.T + 1) * (25 + 8 * self.slots[i].nleg) + self.T * 8 * self.slots[i].nleg
        return n

    def reset_table(self):
        """Forget every value (a first run on the path again)."""
        cdef int i
        self.o_has[:] = 0
        for i in range(self.nslots):
            memset(self.slots[i].has, 0, self.T + 1)
        self.n_valued = 0


cdef inline NBook _nb(PathTab tb, int b):
    return <NBook><object>PyList_GET_ITEM(tb.books, b)


cdef int _slot_for(PathTab tb, int b, long long p) noexcept:
    """The table slot of row p of book b (opening rows: the row; pool rows: on first use)."""
    cdef long long g, k, q, gl
    cdef int s, e0, l, T = tb.T
    cdef Slot *sl
    cdef NBook nb
    if b == 0:
        return <int>p
    g = tb.roff[b] + p
    if tb.slot_of[g] >= 0:
        return <int>tb.slot_of[g]
    if tb.nslots == tb.cap:
        tb.cap *= 2
        tb.slots = <Slot *>realloc(tb.slots, tb.cap * sizeof(Slot))
    nb = _nb(tb, b)
    sl = &tb.slots[tb.nslots]
    sl.book = b
    sl.row = <int>p
    e0 = <int>nb.pk_lo[p]
    sl.nleg = <int>(nb.pk_lo[p + 1] - e0)
    sl.pv = <double *>calloc(T + 1, sizeof(double))
    sl.pvc = <double *>calloc(T + 1, sizeof(double))
    sl.pvd = <double *>calloc(T + 1, sizeof(double))
    sl.has = <unsigned char *>calloc(T + 1, 1)
    sl.lv = <double *>calloc(sl.nleg * (T + 1), sizeof(double))
    sl.R = <double *>calloc(sl.nleg * T + 1, sizeof(double))
    for k in range(sl.nleg):
        l = <int>nb.pk_leg[e0 + k]
        gl = tb.loff[b] + l
        for q in range(tb.rs_lo[gl], tb.rs_lo[gl + 1]):
            sl.R[k * T + tb.rs_m[q]] = tb.rs_v[q]
    s = tb.nopen + tb.nslots
    tb.slot_of[g] = s
    tb.nslots += 1
    return s


cdef int _ensure(PathTab tb, int s, int t) noexcept:
    """Per-unit values of slot s at month t in the table (valued now if not there): the leg
    kernel per leg from its cursor (nlegkern.leg_value_from), then the package conversion of
    nstep._pkg, statement for statement."""
    cdef int ti = t + 1, b, nl, k, c, sd, date
    cdef long long p, e, e0, e1, l, gl, hi
    cdef Slot *sl = NULL
    cdef NBook nb
    cdef MarketContext mk
    cdef double lvl[16]
    cdef double v, Prep, x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2
    if s < tb.nopen:
        if tb.o_has[ti * tb.nopen + s]:
            return 0
        b = 0
        p = s
    else:
        sl = &tb.slots[s - tb.nopen]
        if sl.has[ti]:
            return 0
        b = sl.book
        p = sl.row
    nb = _nb(tb, b)
    mk = <MarketContext><object>PyList_GET_ITEM(tb.ctxs, ti)
    date = mk.date
    sd = mk.spot_day
    Prep = mk.df_day(mk.rep_curve, sd)
    nb.err = 0
    e0 = nb.pk_lo[p]
    e1 = nb.pk_lo[p + 1]
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        gl = tb.loff[b] + l
        if date < tb.curd[gl]:
            tb.cur[gl] = nb.cf_lo[l]
        tb.curd[gl] = date
        hi = nb.cf_lo[l + 1]
        while tb.cur[gl] < hi and nb.cf_date[tb.cur[gl]] <= date:
            tb.cur[gl] += 1
        lvl[e - e0] = leg_value_from(nb, mk, l, tb.cur[gl])
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        v = lvl[e - e0]
        if nb.lg_ccy[l] == mk.rep:
            x0 += nb.pk_ratio[e] * v
            x1 += nb.pk_cash_ratio[e] * v
            x2 += nb.pk_deriv_ratio[e] * v
            continue
        c = nb.lg_disc[l]
        w0 = nb.pk_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w1 = nb.pk_cash_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w2 = nb.pk_deriv_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        x0 += w0 * v
        x1 += w1 * v
        x2 += w2 * v
    if sl == NULL:
        k = ti * tb.nopen + <int>p
        tb.o_pv[k] = x0
        tb.o_pvc[k] = x1
        tb.o_pvd[k] = x2
        for e in range(e0, e1):
            tb.o_lv[ti * tb.nleg0 + nb.pk_leg[e]] = lvl[e - e0]
        tb.o_has[k] = 1
    else:
        sl.pv[ti] = x0
        sl.pvc[ti] = x1
        sl.pvd[ti] = x2
        for e in range(e0, e1):
            sl.lv[(e - e0) * (tb.T + 1) + ti] = lvl[e - e0]
        sl.has[ti] = 1
    tb.n_valued += 1
    return nb.err


cdef inline double _pv(PathTab tb, int s, int t, int which) noexcept:
    cdef int ti = t + 1
    cdef Slot *sl
    if s < tb.nopen:
        if which == 0:
            return tb.o_pv[ti * tb.nopen + s]
        if which == 1:
            return tb.o_pvc[ti * tb.nopen + s]
        return tb.o_pvd[ti * tb.nopen + s]
    sl = &tb.slots[s - tb.nopen]
    if which == 0:
        return sl.pv[ti]
    if which == 1:
        return sl.pvc[ti]
    return sl.pvd[ti]


cdef inline double _lv(PathTab tb, int s, int b, long long l, int k, int t) noexcept:
    """Value of leg l (k-th leg of the slot's row) at month t."""
    if s < tb.nopen:
        return tb.o_lv[(t + 1) * tb.nleg0 + l]
    return tb.slots[s - tb.nopen].lv[k * (tb.T + 1) + t + 1]


cdef inline double _R(PathTab tb, NBook nb, int s, long long l, int k, int t) noexcept:
    if s < tb.nopen:
        if t < 0 or t >= nb.T:
            return 0.0
        return nb.R[l, t]
    if t < 0 or t >= tb.T:
        return 0.0
    return tb.slots[s - tb.nopen].R[k * tb.T + t]


cpdef double t_pv(PathTab tb, int b, long long p, int t) noexcept:
    cdef int s = _slot_for(tb, b, p)
    _ensure(tb, s, t)
    return _pv(tb, s, t, 0)


cpdef double t_pvc(PathTab tb, int b, long long p, int t) noexcept:
    cdef int s = _slot_for(tb, b, p)
    _ensure(tb, s, t)
    return _pv(tb, s, t, 1)


cpdef double t_pvd(PathTab tb, int b, long long p, int t) noexcept:
    cdef int s = _slot_for(tb, b, p)
    _ensure(tb, s, t)
    return _pv(tb, s, t, 2)


cpdef double t_lv(PathTab tb, int b, long long p, int k, int t) noexcept:
    cdef int s = _slot_for(tb, b, p)
    cdef NBook nb = _nb(tb, b)
    _ensure(tb, s, t)
    return _lv(tb, s, b, nb.pk_leg[nb.pk_lo[p] + k], k, t)


cpdef double t_R(PathTab tb, int b, long long p, int k, int t) noexcept:
    cdef int s = _slot_for(tb, b, p)
    cdef NBook nb = _nb(tb, b)
    return _R(tb, nb, s, nb.pk_leg[nb.pk_lo[p] + k], k, t)


# ------------------------------------------------------------------ one run's book

cdef class KBook:
    def __cinit__(self, PathTab tb):
        cdef int ci, n, T = tb.T, j
        self.tb = tb
        self.T, self.C, self.NS, self.G, self.ND = tb.T, tb.C, tb.NS, tb.G, tb.ND
        self.MC = tb.ND + 1
        MC = self.MC
        self.ncoh = MC
        self.c_id = <int *>calloc(MC, sizeof(int))
        self.c_book = <int *>calloc(MC, sizeof(int))
        self.c_n = <int *>calloc(MC, sizeof(int))
        self.c_born = <int *>calloc(MC, sizeof(int))
        self.c_rows = <int **>calloc(MC, sizeof(int *))
        self.c_slots = <int **>calloc(MC, sizeof(int *))
        self.c_u = <double **>calloc(MC, sizeof(double *))
        self.c_dq = <double ***>calloc(MC, sizeof(double **))
        self.c_new = <double **>calloc(MC, sizeof(double *))
        for ci in range(MC):
            n = tb.nopen if ci == 0 else tb.G
            self.c_rows[ci] = <int *>calloc(n, sizeof(int))
            self.c_slots[ci] = <int *>calloc(n, sizeof(int))
            self.c_u[ci] = <double *>calloc((T + 1) * n, sizeof(double))
            self.c_dq[ci] = <double **>calloc(T, sizeof(double *))
            self.c_new[ci] = <double *>calloc(n, sizeof(double))
            if ci == 0:
                self.c_n[0] = n
                self.c_id[0] = 0
                self.c_book[0] = 0
                self.c_born[0] = -1
                for j in range(n):
                    self.c_rows[0][j] = j
                    self.c_slots[0][j] = j
            else:
                self.c_id[ci] = tb.dmon[ci - 1] + 1
                self.c_book[ci] = ci
                self.c_born[ci] = -2
        self.ordv = <int *>calloc((T + 1) * MC, sizeof(int))
        self.ordn = <int *>calloc(T + 1, sizeof(int))
        self.rec = <double *>calloc(T * tb.C, sizeof(double))
        self.mtm_pre = <double *>calloc(T * tb.NS, sizeof(double))
        self.mtm_post = <double *>calloc(T * tb.NS, sizeof(double))
        self.tcs = <double *>calloc(T * tb.C, sizeof(double))
        self.mv = <double *>calloc(T, sizeof(double))
        self.vpre = <double *>calloc(T, sizeof(double))
        self.fs = <double *>calloc(T, sizeof(double))
        self.cost = <double *>calloc(T, sizeof(double))
        self.xg = <double *>calloc(T * tb.G, sizeof(double))
        self.fg = <double *>calloc(T * tb.G, sizeof(double))
        self.wq = <double *>calloc(T, sizeof(double))
        self.kind = <int *>calloc(T, sizeof(int))
        self.ndq = <int *>calloc(T, sizeof(int))
        self.dqord = <int *>calloc(T * MC, sizeof(int))
        self.newg = <int *>calloc(T * tb.G, sizeof(int))
        self.moved = <int *>calloc(T, sizeof(int))
        self.mtm0 = <double *>calloc(tb.NS, sizeof(double))
        n = tb.nopen + tb.ND * tb.G + 4096
        self.s1 = <double *>calloc(n, sizeof(double))
        self.s2 = <double *>calloc(n, sizeof(double))
        self.s3 = <double *>calloc(n, sizeof(double))
        self.s4 = <double *>calloc(n, sizeof(double))
        self.si = <int *>calloc(n, sizeof(int))
        self.w_month = -1

    def __dealloc__(self):
        cdef int ci, t
        if self.c_u == NULL:
            return
        for ci in range(self.MC):
            free(self.c_rows[ci])
            free(self.c_slots[ci])
            free(self.c_u[ci])
            for t in range(self.T):
                free(self.c_dq[ci][t])
            free(self.c_dq[ci])
            free(self.c_new[ci])
        free(self.c_id); free(self.c_book); free(self.c_n); free(self.c_born)
        free(self.c_rows); free(self.c_slots); free(self.c_u); free(self.c_dq); free(self.c_new)
        free(self.ordv); free(self.ordn); free(self.rec); free(self.mtm_pre); free(self.mtm_post)
        free(self.tcs); free(self.mv); free(self.vpre); free(self.fs); free(self.cost)
        free(self.xg); free(self.fg); free(self.wq); free(self.kind); free(self.ndq)
        free(self.dqord); free(self.newg); free(self.moved); free(self.mtm0)
        free(self.s1); free(self.s2); free(self.s3); free(self.s4); free(self.si)

    def nbytes(self):
        n = (self.T + 1) * self.tb.nopen * 8 + (self.ND) * ((self.T + 1) * self.G * 8)
        n += (self.T + 1) * self.MC * 4 + self.T * (self.C * 3 + self.NS * 2 + 8 + 3 * self.G) * 8
        for ci in range(self.MC):
            for t in range(self.T):
                if self.c_dq[ci][t] != NULL:
                    n += 8 * (self.tb.nopen if ci == 0 else self.G)
        return n

    def order(self, int t):
        """Cohort ids after month t (dict order)."""
        return [self.c_id[self.ordv[(t + 1) * self.MC + j]] for j in range(self.ordn[t + 1])]

    def units_row(self, int ci, int t):
        n = self.c_n[ci]
        return np.array([self.c_u[ci][(t + 1) * (self.tb.nopen if ci == 0 else self.G) + r]
                         for r in range(n)])


cdef inline int _stride(KBook bk, int ci) noexcept:
    return bk.tb.nopen if ci == 0 else bk.G


cdef inline double *_U(KBook bk, int ci, int t) noexcept:
    """Units of cohort ci after month t (t = -1: opening)."""
    return bk.c_u[ci] + (t + 1) * _stride(bk, ci)


cdef double *_vals(KBook bk, int ci, int t, int which, double *scratch) noexcept:
    """Per-unit values (0 pv, 1 pvc, 2 pvd) of the cohort's rows at month t, contiguous."""
    cdef PathTab tb = bk.tb
    cdef int r
    if ci == 0:
        if which == 0:
            return &tb.o_pv[(t + 1) * tb.nopen]
        if which == 1:
            return &tb.o_pvc[(t + 1) * tb.nopen]
        return &tb.o_pvd[(t + 1) * tb.nopen]
    for r in range(bk.c_n[ci]):
        scratch[r] = _pv(tb, bk.c_slots[ci][r], t, which)
    return scratch


cpdef double dot2(double a0, double a1, double b0, double b1) noexcept:
    """``float(a @ b)`` of two 2-vectors as NumPy computes it (BLAS ddot)."""
    cdef double a[2]
    cdef double b[2]
    a[0] = a0
    a[1] = a1
    b[0] = b0
    b[1] = b1
    return 0.0 + DDOT(2, a, 1, b, 1)


cpdef int k_open(KBook bk, double target, double cash0) noexcept:
    """The opening carry (step.opening_carry, Scaled): every opening row valued at month -1,
    units w * ((target - cash) / (w @ pv)); derivative MTM per netting set.  Resets the run."""
    cdef PathTab tb = bk.tb
    cdef int n = tb.nopen, p, err = 0, j, t
    cdef long long nn
    cdef NBook nb = _nb(tb, 0)
    cdef double *u = _U(bk, 0, -1)
    cdef double scale
    for p in range(n):
        err |= _ensure(tb, p, -1)
    scale = (target - cash0) / _dot(n, &tb.wopen[0], &tb.o_pv[0])
    bk.open_scale = scale
    for p in range(n):
        u[p] = tb.wopen[p] * scale
    for j in range(bk.NS):
        bk.mtm0[j] = 0.0
    for p in range(n):
        nn = nb.netting[p]
        if nn >= 0:
            bk.mtm0[nn] += u[p] * tb.o_pvd[p]
    bk.ordn[0] = 1
    bk.ordv[0] = 0
    bk.w_month = -1
    for j in range(1, bk.MC):
        bk.c_born[j] = -2
        bk.c_n[j] = 0
    for t in range(bk.T):
        bk.kind[t] = 0
        bk.ndq[t] = 0
    return err


cpdef double k_mtm_open(KBook bk, int n) noexcept:
    return bk.mtm0[n]


cpdef int k_pre(KBook bk, int t) noexcept:
    """Month t before trades, on the units after t - 1 (nhost.TableHost.month): per cohort in
    order, the rows held valued (table), receipts by currency (nstep.receipts_add) and
    derivative MTM per netting set (nstep.margin_add), added to the month's sums."""
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, NS = bk.NS, j, ci, r, s, b, k, err = 0
    cdef long long p, e, l, nn
    cdef double *U
    cdef double u, lu
    cdef double rc[16]
    cdef double mt[16]
    cdef NBook nb
    bk.kind[t] = 0
    bk.ndq[t] = 0
    for k in range(C):
        bk.rec[t * C + k] = 0.0
        bk.tcs[t * C + k] = 0.0
    for k in range(NS):
        bk.mtm_pre[t * NS + k] = 0.0
    for j in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + j]
        b = bk.c_book[ci]
        nb = _nb(tb, b)
        U = _U(bk, ci, t - 1)
        for k in range(C):
            rc[k] = 0.0
        for k in range(NS):
            mt[k] = 0.0
        for r in range(bk.c_n[ci]):
            u = U[r]
            if u == 0.0:
                continue
            s = bk.c_slots[ci][r]
            p = bk.c_rows[ci][r]
            err |= _ensure(tb, s, t)
            for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
                l = nb.pk_leg[e]
                lu = 0.0 + nb.pk_ratio[e] * u
                rc[nb.lccy[l]] += lu * _R(tb, nb, s, l, <int>(e - nb.pk_lo[p]), t)
            nn = nb.netting[p]
            if nn >= 0:
                mt[nn] += u * _pv(tb, s, t, 2)
        for k in range(C):
            bk.rec[t * C + k] = bk.rec[t * C + k] + rc[k]
        for k in range(NS):
            bk.mtm_pre[t * NS + k] = bk.mtm_pre[t * NS + k] + mt[k]
    return err


cpdef double k_rec(KBook bk, int t, int k) noexcept:
    return bk.rec[t * bk.C + k]


cpdef double k_mtm_pre(KBook bk, int t, int n) noexcept:
    return bk.mtm_pre[t * bk.NS + n]


cpdef double k_vpre(KBook bk, int t, double start) noexcept:
    """value_pre: ``start`` (cash and collateral) plus each cohort's ``u @ pv`` in order."""
    cdef int j, ci
    cdef double vp = start
    for j in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + j]
        vp += _dot(bk.c_n[ci], _U(bk, ci, t - 1), _vals(bk, ci, t, 0, bk.s4))
    bk.vpre[t] = vp
    return vp


cdef double *_dq(KBook bk, int ci, int t) noexcept:
    if bk.c_dq[ci][t] == NULL:
        bk.c_dq[ci][t] = <double *>calloc(_stride(bk, ci), sizeof(double))
    return bk.c_dq[ci][t]


cdef void _trade_cash(KBook bk, int ci, const double *dq, int t, double *out) noexcept:
    """portfoliolib.trade_cash (deriv_ccy, fx; no haircut) of cohort ci, added to ``out`` as
    ``tc = tc + a``: cash legs at value by currency (bincount), then each derivative leg's value
    through its CSA currency (subtract.at, entry order)."""
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, r, s, b = bk.c_book[ci], k, d
    cdef long long p, e, l, lc
    cdef double lu, x, vrep
    cdef double sm[16]
    cdef NBook nb = _nb(tb, b)
    cdef long long lo = tb.loff[b], ro = tb.roff[b]
    for k in range(C):
        sm[k] = 0.0
    for r in range(bk.c_n[ci]):
        x = dq[r]
        if x == 0.0:
            continue
        s = bk.c_slots[ci][r]
        p = bk.c_rows[ci][r]
        for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
            l = nb.pk_leg[e]
            if tb.lder[lo + l]:
                continue
            lu = 0.0 + nb.pk_ratio[e] * x
            sm[nb.lccy[l]] += lu * _lv(tb, s, b, l, <int>(e - nb.pk_lo[p]), t)
    for k in range(C):
        sm[k] = -sm[k]
    for r in range(bk.c_n[ci]):
        x = dq[r]
        if x == 0.0:
            continue
        s = bk.c_slots[ci][r]
        p = bk.c_rows[ci][r]
        for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
            l = nb.pk_leg[e]
            if not tb.lder[lo + l]:
                continue
            lc = nb.lccy[l]
            vrep = x * nb.pk_ratio[e] * _lv(tb, s, b, l, <int>(e - nb.pk_lo[p]), t) \
                * tb.fxv[(t + 1) * C + lc]
            d = <int>tb.dc[ro + p]
            if d < 0:
                d = <int>lc
            sm[d] = sm[d] - vrep / tb.fxv[(t + 1) * C + d]
    for k in range(C):
        out[k] = out[k] + sm[k]


cpdef double k_decide(KBook bk, int t, double L, double F, double fxc) noexcept:
    """The decision of month t (fixedprop2.FixedProportions2.plan + rebalance +
    apply_array_plan): class factors on the rows held, new issues from the pool, their cost and
    the trade cash.  Returns the plan's cost; the trades stay in the book."""
    cdef PathTab tb = bk.tb
    cdef int G = bk.G, C = bk.C, j = tb.dec_of[t], ci, r, s, b, g, m = 0, k, it, nc, i, a2
    cdef int date = tb.date[t + 1], ncand, kk
    cdef long long p, ro, q
    cdef double *U
    cdef double *pvc
    cdef double *dq
    cdef double u, v, life, cost = 0.0, X, S, d, tol = 12.0
    cdef double H[16]
    cdef double hsv[16]
    cdef double hsbar[16]
    cdef double lvs[16]
    cdef double fr[16]
    cdef double x[16]
    cdef double f[16]
    cdef double hsk[16]
    cdef double ax[16]
    cdef double dmin[16]
    cdef int at[16]
    cdef int newc[16]
    cdef int buy[16]
    cdef int sel[16]
    cdef long long srow[16]
    cdef double tc[16]
    cdef int nb_new, cpool = 1 + j
    cdef long long rp = tb.roff[1 + j]
    for g in range(G):
        H[g] = 0.0
        hsv[g] = 0.0
        lvs[g] = 0.0
        fr[g] = 0.0
        at[g] = 0
        newc[g] = -1
    # gather: rows that can trade, in cohort order
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = bk.c_book[ci]
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        pvc = _vals(bk, ci, t, 1, bk.s4)
        for r in range(bk.c_n[ci]):
            p = bk.c_rows[ci][r]
            u = U[r]
            if tb.cashi[ro + p] and u > 0 and tb.lp[ro + p] > date:
                bk.si[m] = <int>tb.cls[ro + p]
                bk.s1[m] = u * pvc[r]
                bk.s2[m] = (tb.lp[ro + p] - date) / DPM
                bk.s3[m] = tb.hs[ro + p]
                m += 1
    if bk.w_month < 0 or bk.w_month == t:
        for k in range(m):
            H[bk.si[k]] += bk.s1[k]
        S = _pw(H, G)
        for g in range(G):
            bk.w[g] = H[g] / S
        for k in range(m):
            lvs[bk.si[k]] += bk.s1[k] * bk.s2[k]
        for g in range(G):
            bk.tau[g] = lvs[g] / H[g] if H[g] > 0 else 0.0
            H[g] = 0.0
        bk.w_month = t
    # rebalance (fixedprop2.rebalance)
    for k in range(m):
        g = bk.si[k]
        H[g] += bk.s1[k]
        hsv[g] += bk.s1[k] * bk.s3[k]
        if fabs(bk.s2[k] - bk.tau[g]) <= tol and bk.s1[k] > 0:
            at[g] = 1
        fr[g] += bk.s1[k]
    for g in range(G):
        hsbar[g] = hsv[g] / H[g] if H[g] > 0 else 0.0
    ro = tb.roff[cpool]
    ncand = <int>(tb.cand_lo[j + 1] - tb.cand_lo[j])
    for kk in range(ncand):
        q = tb.cand[tb.cand_lo[j] + kk]
        g = <int>tb.cls[ro + q]
        d = fabs((tb.lp[ro + q] - date) / DPM - bk.tau[g])
        if newc[g] < 0 or d < dmin[g]:
            newc[g] = kk
            dmin[g] = d
    X = L - F
    for it in range(4):
        S = _pw(H, G)
        for g in range(G):
            x[g] = bk.w[g] * (S + X) - H[g]
            buy[g] = x[g] > 0 and not at[g] and newc[g] >= 0
            if buy[g]:
                hsk[g] = tb.hs[ro + tb.cand[tb.cand_lo[j] + newc[g]]] if ncand else 0.0
            else:
                hsk[g] = hsbar[g]
            ax[g] = fabs(x[g])
        X = L - F - _dot(G, hsk, ax) - fxc * fabs(X)
    S = _pw(H, G)
    for g in range(G):
        x[g] = bk.w[g] * (S + X) - H[g]
        if x[g] < -fr[g]:
            x[g] = -fr[g]
        buy[g] = x[g] > 0 and not at[g] and newc[g] >= 0
        f[g] = 1.0 + x[g] / H[g] if (H[g] > 0 and not buy[g]) else 1.0
        bk.xg[t * G + g] = x[g]
        bk.fg[t * G + g] = f[g]
        bk.newg[t * G + g] = newc[g] if buy[g] else -1
    # per cohort unit changes and costs
    nc = 0
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = bk.c_book[ci]
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        pvc = _vals(bk, ci, t, 1, bk.s4)
        a2 = 0
        for r in range(bk.c_n[ci]):
            p = bk.c_rows[ci][r]
            u = U[r]
            if tb.cashi[ro + p] and u > 0 and tb.lp[ro + p] > date:
                bk.s1[r] = f[tb.cls[ro + p]] - 1.0
            else:
                bk.s1[r] = 0.0
            if bk.s1[r] != 0.0:
                a2 = 1
        if not a2:
            if bk.c_dq[ci][t] != NULL:
                memset(bk.c_dq[ci][t], 0, _stride(bk, ci) * sizeof(double))
            continue
        dq = _dq(bk, ci, t)
        for r in range(bk.c_n[ci]):
            p = bk.c_rows[ci][r]
            dq[r] = U[r] * bk.s1[r]
            bk.s2[r] = fabs((U[r] * pvc[r]) * bk.s1[r])
            bk.s3[r] = tb.hs[ro + p]
        cost += _dot(bk.c_n[ci], bk.s2, bk.s3)
        bk.dqord[t * bk.MC + nc] = ci
        nc += 1
    bk.ndq[t] = nc
    # new issues (rows of the pool in order), units = purchase / price
    ci = 1 + j
    nb_new = 0
    for g in range(G):
        if buy[g]:
            sel[nb_new] = g
            srow[nb_new] = tb.cand[tb.cand_lo[j] + newc[g]]
            nb_new += 1
    for i in range(1, nb_new):           # insertion sort by pool row (rows are distinct)
        k = i
        while k > 0 and srow[k - 1] > srow[k]:
            srow[k - 1], srow[k] = srow[k], srow[k - 1]
            sel[k - 1], sel[k] = sel[k], sel[k - 1]
            k -= 1
    if nb_new:
        bk.c_born[ci] = t
        bk.c_n[ci] = nb_new
        for i in range(nb_new):
            s = _slot_for(tb, cpool, srow[i])
            bk.c_rows[ci][i] = <int>srow[i]
            bk.c_slots[ci][i] = s
            _ensure(tb, s, t)
            bk.c_new[ci][i] = x[sel[i]] / _pv(tb, s, t, 1)
            bk.s1[i] = fabs(x[sel[i]])
            bk.s2[i] = tb.hs[rp + srow[i]]
        cost += _dot(nb_new, bk.s1, bk.s2)
    else:
        bk.c_born[ci] = -2
        bk.c_n[ci] = 0
    # trade cash (fixedprop2.apply_array_plan)
    for k in range(C):
        tc[k] = 0.0
    for i in range(nc):
        ci = bk.dqord[t * bk.MC + i]
        _trade_cash(bk, ci, bk.c_dq[ci][t], t, tc)
    if nb_new:
        _trade_cash(bk, 1 + j, bk.c_new[1 + j], t, tc)
    for k in range(C):
        bk.tcs[t * C + k] = tc[k] - (cost if k == tb.REP else 0.0)
    bk.kind[t] = 1
    bk.cost[t] = cost
    return cost


cpdef double k_fund(KBook bk, int t, double need, double fx_cost) noexcept:
    """Pro-rata funding of month t (fixedprop2.prorata_funding + apply_array_plan): one factor
    s on every package with cash legs held long; returns s."""
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, i, ci, r, m, b, k, nc = 0, date = tb.date[t + 1]
    cdef long long p, ro
    cdef double *U
    cdef double *pvc
    cdef double *dq
    cdef double net = 0.0, s, ks, kr, cost = 0.0, u
    cdef double tc[16]
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * bk.MC + i]
        b = bk.c_book[ci]
        ro = tb.roff[b]
        U = _U(bk, ci, t - 1)
        pvc = _vals(bk, ci, t, 1, bk.s4)
        m = 0
        for r in range(bk.c_n[ci]):
            p = bk.c_rows[ci][r]
            u = U[r]
            if u > 0 and tb.lp[ro + p] > date and pvc[r] > 0:
                bk.s1[m] = u * pvc[r]
                bk.s2[m] = 1.0 - tb.hs[ro + p]
                m += 1
        net += _dot(m, bk.s1, bk.s2) - 0.0
    s = need * (1.0 + fx_cost) / net if net > 0 else 0.0
    if s > 0:
        ks = s if s <= 1.0 else 1.0
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * bk.MC + i]
            b = bk.c_book[ci]
            ro = tb.roff[b]
            U = _U(bk, ci, t - 1)
            pvc = _vals(bk, ci, t, 1, bk.s4)
            dq = _dq(bk, ci, t)
            for r in range(bk.c_n[ci]):
                p = bk.c_rows[ci][r]
                u = U[r]
                kr = ks if (u > 0 and tb.lp[ro + p] > date and pvc[r] > 0) else 0.0
                dq[r] = -kr * u
                bk.s1[r] = kr * (u * pvc[r])
                bk.s2[r] = tb.hs[ro + p]
            cost += _dot(bk.c_n[ci], bk.s1, bk.s2)
            bk.dqord[t * bk.MC + nc] = ci
            nc += 1
    bk.ndq[t] = nc
    for k in range(C):
        tc[k] = 0.0
    for i in range(nc):
        ci = bk.dqord[t * bk.MC + i]
        _trade_cash(bk, ci, bk.c_dq[ci][t], t, tc)
    for k in range(C):
        bk.tcs[t * C + k] = tc[k] - (cost if k == tb.REP else 0.0)
    bk.kind[t] = 2
    bk.fs[t] = s
    bk.cost[t] = cost
    return s


cpdef double k_tc(KBook bk, int t, int k) noexcept:
    return bk.tcs[t * bk.C + k]


cpdef int k_close(KBook bk, int t) noexcept:
    """Units after month t (portfoliolib.apply: trades added, a sale of the whole holding
    within the checks' tolerance snapped to 0, matured rows zeroed, empty cohorts dropped, the
    cohorts in set order), the post-trade MTM (nstep.margin_units_add) and the closing value
    of the holdings (``mv``).  Without a trade or a maturity the units are those of t - 1."""
    cdef PathTab tb = bk.tb
    cdef int MC = bk.MC, NS = bk.NS, i, ci, r, n, b, k, nn, j, date = tb.date[t + 1]
    cdef int knd = bk.kind[t], ndq = bk.ndq[t] if bk.kind[t] else 0, newci = -1, inp, ind, keep
    cdef long long p, ro, m
    cdef long long a[256]
    cdef long long dk[256]
    cdef long long o[512]
    cdef double *U0
    cdef double *U1
    cdef double *x
    cdef double u, p0, xx, mv
    cdef double mt[16]
    cdef NBook nb
    cdef bint mat = False
    if knd == 1 and bk.c_born[1 + tb.dec_of[t]] == t:
        newci = 1 + tb.dec_of[t]
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * MC + i]
        ro = tb.roff[bk.c_book[ci]]
        U0 = _U(bk, ci, t - 1)
        for r in range(bk.c_n[ci]):
            if U0[r] != 0.0 and tb.lp[ro + bk.c_rows[ci][r]] <= date:
                mat = True
                break
        if mat:
            break
    if ndq == 0 and newci < 0 and not mat:
        bk.moved[t] = 0
        bk.ordn[t + 1] = bk.ordn[t]
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * MC + i]
            bk.ordv[(t + 1) * MC + i] = ci
            memcpy(_U(bk, ci, t), _U(bk, ci, t - 1), bk.c_n[ci] * sizeof(double))
        for k in range(NS):
            bk.mtm_post[t * NS + k] = bk.mtm_pre[t * NS + k]
    else:
        bk.moved[t] = 1
        for i in range(bk.ordn[t]):
            a[i] = bk.c_id[bk.ordv[t * MC + i]]
        for i in range(ndq):
            dk[i] = bk.c_id[bk.dqord[t * MC + i]]
        nn = ndq
        if newci >= 0:
            dk[nn] = bk.c_id[newci]
            nn += 1
        m = _union_order(a, bk.ordn[t], dk, nn, o)
        n = 0
        for i in range(m):
            ci = 0 if o[i] == 0 else 1 + tb.dec_of[o[i] - 1]
            inp = 0
            for j in range(bk.ordn[t]):
                if bk.ordv[t * MC + j] == ci:
                    inp = 1
                    break
            ind = 0
            x = NULL
            if ci == newci:
                ind = 1
                x = bk.c_new[ci]
            else:
                for j in range(ndq):
                    if bk.dqord[t * MC + j] == ci:
                        ind = 1
                        x = bk.c_dq[ci][t]
                        break
            ro = tb.roff[bk.c_book[ci]]
            U0 = _U(bk, ci, t - 1)
            U1 = _U(bk, ci, t)
            keep = 0
            for r in range(bk.c_n[ci]):
                u = 0.0
                if inp:
                    u = u + U0[r]
                if ind:
                    xx = x[r]
                    u = u + xx
                    if inp:
                        p0 = U0[r]
                        if p0 != 0.0 and ((xx < 0 and p0 > 0) or (xx > 0 and p0 < 0)) \
                                and fabs(u) <= TOL * (fabs(p0) if fabs(p0) > 1.0 else 1.0):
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
        for k in range(NS):
            bk.mtm_post[t * NS + k] = 0.0
        for i in range(n):
            ci = bk.ordv[(t + 1) * MC + i]
            b = bk.c_book[ci]
            nb = _nb(tb, b)
            U1 = _U(bk, ci, t)
            for k in range(NS):
                mt[k] = 0.0
            for r in range(bk.c_n[ci]):
                p = bk.c_rows[ci][r]
                if nb.netting[p] >= 0 and U1[r] != 0.0:
                    mt[nb.netting[p]] += U1[r] * _pv(tb, bk.c_slots[ci][r], t, 2)
            for k in range(NS):
                bk.mtm_post[t * NS + k] = bk.mtm_post[t * NS + k] + mt[k]
    mv = 0.0
    for i in range(bk.ordn[t + 1]):
        ci = bk.ordv[(t + 1) * MC + i]
        mv = mv + _dot(bk.c_n[ci], _U(bk, ci, t), _vals(bk, ci, t, 0, bk.s4))
    bk.mv[t] = mv
    return 0


cpdef double k_mtm_post(KBook bk, int t, int n) noexcept:
    return bk.mtm_post[t * bk.NS + n]


cpdef double k_mv(KBook bk, int t) noexcept:
    return bk.mv[t]


cpdef int k_kind(KBook bk, int t) noexcept:
    return bk.kind[t]


cpdef double k_s(KBook bk, int t) noexcept:
    return bk.fs[t]


cpdef double k_cost(KBook bk, int t) noexcept:
    return bk.cost[t]


cpdef double k_x(KBook bk, int t, int g) noexcept:
    return bk.xg[t * bk.G + g]


cpdef double k_f(KBook bk, int t, int g) noexcept:
    return bk.fg[t * bk.G + g]


cdef int _locate(KBook bk, long long i, int t, int *ci_out) noexcept:
    """Cohort and row of universe instrument i (opening rows, then decision j's class g at
    nopen + j * G + g) held after month t; -1 if none."""
    cdef PathTab tb = bk.tb
    cdef int ci, g, r, j, alive = 0
    cdef long long ro
    if i < tb.nopen:
        ci = 0
        r = <int>i
    else:
        j = <int>((i - tb.nopen) // bk.G)
        g = <int>((i - tb.nopen) % bk.G)
        ci = 1 + j
        if bk.c_born[ci] < 0 or bk.c_born[ci] > t:
            return -1
        ro = tb.roff[ci]
        r = -1
        for j in range(bk.c_n[ci]):
            if tb.cls[ro + bk.c_rows[ci][j]] == g:
                r = j
        if r < 0:
            return -1
    for j in range(bk.ordn[t + 1]):
        if bk.ordv[(t + 1) * bk.MC + j] == ci:
            alive = 1
    if not alive:
        return -1
    ci_out[0] = ci
    return r


cpdef double k_units(KBook bk, long long i, int t) noexcept:
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r]


cpdef double k_value_i(KBook bk, long long i, int t) noexcept:
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r] * _pv(bk.tb, bk.c_slots[ci][r], t, 0)


cpdef double k_trade_i(KBook bk, long long i, int t) noexcept:
    """Units bought (+) or sold (-) of instrument i in month t."""
    cdef int ci = 0, r, j, g
    cdef PathTab tb = bk.tb
    if i < tb.nopen:
        ci = 0
        r = <int>i
    else:
        j = <int>((i - tb.nopen) // bk.G)
        g = <int>((i - tb.nopen) % bk.G)
        ci = 1 + j
        r = -1
        if bk.c_born[ci] >= 0:
            for j in range(bk.c_n[ci]):
                if tb.cls[tb.roff[ci] + bk.c_rows[ci][j]] == g:
                    r = j
        if r < 0:
            return 0.0
        if bk.c_born[ci] == t:
            return bk.c_new[ci][r]
    for j in range(bk.ndq[t] if bk.kind[t] else 0):
        if bk.dqord[t * bk.MC + j] == ci:
            return bk.c_dq[ci][t][r]
    return 0.0


cpdef double k_class_value(KBook bk, int g, int t) noexcept:
    """Value after month t of the rows of class g (rating; G - 1: none), cohorts in order."""
    cdef PathTab tb = bk.tb
    cdef int i, ci, r
    cdef double v = 0.0
    cdef double *U
    for i in range(bk.ordn[t + 1]):
        ci = bk.ordv[(t + 1) * bk.MC + i]
        U = _U(bk, ci, t)
        for r in range(bk.c_n[ci]):
            if U[r] != 0.0 and tb.cls[tb.roff[bk.c_book[ci]] + bk.c_rows[ci][r]] == g:
                v += U[r] * _pv(tb, bk.c_slots[ci][r], t, 0)
    return v


cpdef double k_sold(KBook bk, int t) noexcept:
    """Value (pvc) sold in month t (a funding month's sale)."""
    cdef int i, ci, r
    cdef double v = 0.0
    cdef double *x
    if bk.kind[t] == 0:
        return 0.0
    for i in range(bk.ndq[t]):
        ci = bk.dqord[t * bk.MC + i]
        x = bk.c_dq[ci][t]
        for r in range(bk.c_n[ci]):
            if x[r] < 0:
                v -= x[r] * _pv(bk.tb, bk.c_slots[ci][r], t, 1)
    return v


cpdef int k_ncoh(KBook bk, int t) noexcept:
    return bk.ordn[t + 1]
