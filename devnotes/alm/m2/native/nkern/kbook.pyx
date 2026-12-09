# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""N1, N2: the simple policy's book (W1, fixed proportions at decisions, pro-rata funding) as native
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

N2 (same arithmetic, same order; bit-equal):

* the valuation (``_ensure``) runs on C views of the books, contexts and table (``BookC``,
  ``CtxC``, ``TabC``) so that it runs without the GIL; ``fill_open(tb, nthreads)`` values every
  opening row that a run can hold, for every month, in threads (months split between them; a
  thread keeps its own cursors; a context is used by one thread);
* per-path lists shared by every run (built once in ``PathTab``): the opening book's nonzero
  receipts by month, its rows maturing by month, its rows with a netting set and with a
  derivative leg; the month entries read these instead of scanning every row;
* a cohort's units after a month without a change are the month before's row (a pointer), not
  a copy;
* guards: ``KBook(tb, key)`` refuses a PathTab of None (an exported or compiled model read
  before ``attach``) with ValueError; a book belongs to the item whose key made it: ``k_open``
  and ``k_pre`` take the key and raise RuntimeError for a book of another item (two items
  sharing one book) and ValueError for no book.
"""
from libc.stdlib cimport malloc, calloc, realloc, free
from libc.string cimport memset, memcpy
from libc.math cimport fabs, exp
from libc.limits cimport INT_MIN
from cpython.list cimport PyList_GET_ITEM
from cpython.pycapsule cimport PyCapsule_GetPointer, PyCapsule_GetName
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
        return 0                        # no bundled OpenBLAS: plain sequential dots (as kreal)
    lib = ctypes.CDLL(libs[0])
    for name in ('scipy_cblas_ddot64_', 'cblas_ddot64_', 'cblas_ddot'):
        if hasattr(lib, name):
            return ctypes.cast(getattr(lib, name), ctypes.c_void_p).value
    return 0


cdef ddot_t DDOT = <ddot_t><size_t>_ddot_address()


def has_blas():
    """True when ``_dot``/``dot2`` call NumPy's bundled OpenBLAS ddot (NumPy's order); False:
    no bundled OpenBLAS, they add the products left to right (plain order)."""
    return DDOT != NULL


cdef inline double _plain_dot(long long n, const double *x, const double *y) noexcept:
    cdef long long i
    cdef double s = 0.0
    for i in range(n):
        s += x[i] * y[i]
    return s


cdef dfday_t _dfday_slot():
    """MarketContext.df_day's C function: slot 16 of its vtable (the order of the cdef/cpdef
    methods in context.pxd: _lnp_plain, _spread_value, _fill_table, zero_rate, logdf, df,
    df_spread, df_month, df_table, fwd_rate, annual_rate_months, fixing, fx_spot, fx_forward,
    hist_index, _alloc_memo, df_day, ...).  Checked against ``df_day`` on the path's contexts
    when a PathTab is made (``_check_dfday``)."""
    cap = MarketContext.__pyx_vtable__
    cdef void **vt = <void **>PyCapsule_GetPointer(cap, PyCapsule_GetName(cap))
    return <dfday_t>vt[16]


cdef dfday_t DFDAY = _dfday_slot()


cdef df_t _df_slot():
    """MarketContext.df's C function: slot 5 of its vtable (see _dfday_slot); df_day(c, day)
    is df(c, day / 365.0), memoised.  Checked with DFDAY in _check_dfday."""
    cap = MarketContext.__pyx_vtable__
    cdef void **vt = <void **>PyCapsule_GetPointer(cap, PyCapsule_GetName(cap))
    return <df_t>vt[5]


cdef df_t DF = _df_slot()
cdef int FIXED = 0


def huge_zeros(shape, dtype=np.float64):
    """A zeroed array on an anonymous mapping advised for transparent huge pages (2 MB):
    first touches fault a huge page each instead of a 4 kB page (the table fill's page faults
    otherwise serialise its threads in the kernel)."""
    import mmap
    H = 2 << 20
    n = int(np.prod(shape)) * np.dtype(dtype).itemsize
    if n == 0:
        return np.zeros(shape, dtype)
    m = mmap.mmap(-1, n + H)
    try:
        m.madvise(mmap.MADV_HUGEPAGE)
    except (AttributeError, OSError):
        pass
    raw = np.frombuffer(m, dtype=np.uint8)
    off = (-raw.ctypes.data) % H                # start on a 2 MB boundary
    return raw[off:off + n].view(dtype).reshape(shape)


def sparse_rows(double[:, ::1] R):
    """(offsets per row [n + 1], columns int32, values) of the nonzero entries of R, row-major
    (each row's columns ascending): what ``np.nonzero`` gives, in two passes over R."""
    cdef Py_ssize_t n = R.shape[0], m = R.shape[1], i, j, k = 0
    cdef long long[::1] lo = np.zeros(n + 1, np.int64)
    for i in range(n):
        for j in range(m):
            if R[i, j] != 0.0:
                k += 1
        lo[i + 1] = k
    mo = np.empty(k, np.int32)
    va = np.empty(k)
    cdef int[::1] mm = mo
    cdef double[::1] vv = va
    k = 0
    for i in range(n):
        for j in range(m):
            if R[i, j] != 0.0:
                mm[k] = <int>j
                vv[k] = R[i, j]
                k += 1
    return np.asarray(lo), mo, va


cdef inline double _dot(long long n, const double *x, const double *y) noexcept:
    """``float(x @ y)`` as NumPy computes it (DOUBLE_dot: 0. + cblas_ddot)."""
    if n <= 0:
        return 0.0
    if DDOT == NULL:
        return _plain_dot(n, x, y)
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


# ------------------------------------------------------------------ C views (N2)

cdef void _bookc(BookC *c, NBook nb) noexcept:
    c.cf_lo = &nb.cf_lo[0]
    c.lg_ccy = &nb.lg_ccy[0]
    c.lg_disc = &nb.lg_disc[0]
    c.lg_proj = &nb.lg_proj[0]
    c.lg_index = &nb.lg_index[0]
    c.lg_zs = &nb.lg_zs[0]
    c.cf_kind = &nb.cf_kind[0]
    c.cf_date = &nb.cf_date[0]
    c.cf_amount = &nb.cf_amount[0]
    c.cf_nominal = &nb.cf_nominal[0]
    c.cf_accrual_period = &nb.cf_accrual_period[0]
    c.cf_gearing = &nb.cf_gearing[0]
    c.cf_spread = &nb.cf_spread[0]
    c.cf_fixing_date = &nb.cf_fixing_date[0]
    c.cf_index_start = &nb.cf_index_start[0]
    c.cf_index_end = &nb.cf_index_end[0]
    c.cf_index_tau = &nb.cf_index_tau[0]
    c.pk_lo = &nb.pk_lo[0]
    c.pk_leg = &nb.pk_leg[0]
    c.pk_ratio = &nb.pk_ratio[0]
    c.pk_cash_ratio = &nb.pk_cash_ratio[0]
    c.pk_deriv_ratio = &nb.pk_deriv_ratio[0]
    c.lccy = &nb.lccy[0]
    c.netting = &nb.netting[0]


cdef void _ctxc(CtxC *c, MarketContext mk):
    """The context's C view.  N2: the context's own per-day memo is not allocated here (the
    kernel's valuations use a scratch memo: the fill's per thread, the runs' per table); if the
    context has one already it is read."""
    c.obj = <void *>mk
    c.date = mk.date
    c.spot_day = mk.spot_day
    c.rep = mk.rep
    c.rep_curve = mk.rep_curve
    c.memo_days = mk.memo_days
    if mk._has_memo:
        c.memo = &mk._memo[0, 0]
        c.memo_stride = mk._memo.strides[0] // sizeof(double)
    else:
        c.memo = NULL
        c.memo_stride = 0
    c.fxq = &mk.fxq[0]
    if mk.fix.shape[0] > 0 and mk.fix.shape[1] > 0:
        c.fix = <const char *>&mk.fix[0, 0]
    else:
        c.fix = NULL
    c.fix_s0 = mk.fix.strides[0]
    c.fix_s1 = mk.fix.strides[1]
    c.fix_base = mk.fix_base
    c.fix_n = mk.fix_n


cdef inline double _dfd_c(CtxC *m, int c, int day, Scratch *sc) noexcept nogil:
    """nlegkern._dfd: the memo read inline when the day is in it, else df_day (which fills it).
    With a scratch memo (the fill's threads): the thread's own memo of the month being valued,
    else df(c, day / 365.0) (what df_day computes and keeps): the same double, and the
    context's memo pages are not touched by several threads."""
    cdef double x
    cdef long long k
    if sc != NULL:
        if 0 <= day < m.memo_days:
            k = c * m.memo_days + day
            x = sc.m[k]
            if x == 0.0:
                x = DF(m.obj, c, day / 365.0, 0)
                sc.m[k] = x
                sc.used[sc.nused] = k
                sc.nused += 1
            return x
        return DF(m.obj, c, day / 365.0, 0)
    if m.memo != NULL and 0 <= day < m.memo_days:
        x = m.memo[c * m.memo_stride + day]
        if x != 0.0:
            return x
    return DFDAY(m.obj, c, day, 0)


cdef inline double _dfday_c(CtxC *m, int c, int day, Scratch *sc) noexcept nogil:
    """mk.df_day(c, day): the context's own (the lazy path) or the scratch memo (the fill)."""
    if sc == NULL:
        return DFDAY(m.obj, c, day, 0)
    return _dfd_c(m, c, day, sc)


cdef inline void _sc_clear(Scratch *sc) noexcept nogil:
    cdef long long i
    for i in range(sc.nused):
        sc.m[sc.used[i]] = 0.0
    sc.nused = 0


cdef double _leg_value_c(const BookC *b, CtxC *mk, long long l, long long lo,
                         int *err, Scratch *sc) noexcept nogil:
    """nlegkern.leg_value_from on the C views, statement for statement."""
    cdef long long q
    cdef int c = b.lg_disc[l]
    cdef int p = b.lg_proj[l]
    cdef int ix = b.lg_index[l]
    cdef double zs = b.lg_zs[l]
    cdef int date = mk.date
    cdef int day, fi
    cdef double tp, Pp, R, F, amt
    cdef double v = 0.0
    for q in range(lo, b.cf_lo[l + 1]):
        day = b.cf_date[q] - date
        if day <= 0:
            continue
        tp = day / 365.0
        Pp = _dfd_c(mk, c, day, sc)
        if zs != 0.0:
            Pp = Pp * exp(-zs * tp)
        if b.cf_kind[q] == FIXED:
            amt = b.cf_amount[q]
            v += amt * Pp
            continue
        if b.cf_fixing_date[q] <= date:
            fi = b.cf_fixing_date[q] - mk.fix_base
            if fi < 0 or fi >= mk.fix_n:
                err[0] = 1
                F = 0.0
            else:
                F = (<const double *>(mk.fix + ix * mk.fix_s0 + fi * mk.fix_s1))[0]
                if F != F:
                    err[0] = 1
                    F = 0.0
            amt = (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
            v += amt * Pp
            continue
        R = _dfd_c(mk, p, b.cf_index_start[q] - date, sc) / _dfd_c(mk, p, b.cf_index_end[q] - date, sc)
        F = (R - 1.0) / b.cf_index_tau[q]
        amt = (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
        v += amt * Pp
    return v


cdef int _ensure_c(TabC *tc, int s, int t, long long *cur, int *curd,
                   long long *nval, Scratch *sc) noexcept nogil:
    """Per-unit values of slot s at month t in the table (valued now if not there): the leg
    kernel per leg from its cursor, then the package conversion of nstep._pkg, statement for
    statement (N1's ``_ensure``).  ``cur``/``curd``: the cursors (per global leg)."""
    cdef int ti = t + 1, b, k, c, sd, date, err = 0
    cdef long long p, e, e0, e1, l, gl, hi
    cdef Slot *sl = NULL
    cdef BookC *nb
    cdef CtxC *mk
    cdef double lvl[16]
    cdef double v, Prep, x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2
    if s < tc.nopen:
        if tc.o_has[ti * tc.nopen + s]:
            return 0
        b = 0
        p = s
    else:
        sl = &tc.slots[s - tc.nopen]
        if sl.has[ti]:
            return 0
        b = sl.book
        p = sl.row
    nb = &tc.bk[b]
    mk = &tc.cx[ti]
    date = mk.date
    sd = mk.spot_day
    Prep = _dfday_c(mk, mk.rep_curve, sd, sc)
    e0 = nb.pk_lo[p]
    e1 = nb.pk_lo[p + 1]
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        gl = tc.loff[b] + l
        if date < curd[gl]:
            cur[gl] = nb.cf_lo[l]
        curd[gl] = date
        hi = nb.cf_lo[l + 1]
        while cur[gl] < hi and nb.cf_date[cur[gl]] <= date:
            cur[gl] += 1
        lvl[e - e0] = _leg_value_c(nb, mk, l, cur[gl], &err, sc)
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        v = lvl[e - e0]
        if nb.lg_ccy[l] == mk.rep:
            x0 += nb.pk_ratio[e] * v
            x1 += nb.pk_cash_ratio[e] * v
            x2 += nb.pk_deriv_ratio[e] * v
            continue
        c = nb.lg_disc[l]
        w0 = nb.pk_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / _dfday_c(mk, c, sd, sc)
        w1 = nb.pk_cash_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / _dfday_c(mk, c, sd, sc)
        w2 = nb.pk_deriv_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / _dfday_c(mk, c, sd, sc)
        x0 += w0 * v
        x1 += w1 * v
        x2 += w2 * v
    if sl == NULL:
        k = ti * tc.nopen + <int>p
        tc.o_pv[k] = x0
        tc.o_pvc[k] = x1
        tc.o_pvd[k] = x2
        for e in range(e0, e1):
            tc.o_lv[ti * tc.nleg0 + nb.pk_leg[e]] = lvl[e - e0]
        tc.o_has[k] = 1
    else:
        sl.pv[ti] = x0
        sl.pvc[ti] = x1
        sl.pvd[ti] = x2
        for e in range(e0, e1):
            sl.lv[(e - e0) * (tc.T + 1) + ti] = lvl[e - e0]
        sl.has[ti] = 1
    nval[0] += 1
    return err


# ------------------------------------------------------------------ the per-path table

cdef class PathTab:
    def __init__(self, dict d):
        cdef int i, t, r, T, n, nl, ti
        cdef long long q, e, l, lo
        cdef NBook nb0
        cdef MarketContext mk, mk0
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
        nb0 = <NBook>self.books[0]
        self.nopen = nb0.npkg
        self.nleg0 = nb0.nleg
        n = self.nopen
        T = self.T
        self.o_pv = huge_zeros((self.T + 1) * n)
        self.o_pvc = huge_zeros((self.T + 1) * n)
        self.o_pvd = huge_zeros((self.T + 1) * n)
        self.o_lv = huge_zeros((self.T + 1) * self.nleg0)
        self.o_has = huge_zeros((self.T + 1) * n, np.uint8)
        self.cur = d['cur0'].copy()
        self.curd = np.full(len(d['cur0']), -2147483647, np.int32)
        self.slot_of = np.full(self.roff[self.nbooks], -1, np.int64)
        self.cap = 64
        self.slots = <Slot *>calloc(self.cap, sizeof(Slot))
        self.nslots = 0
        self.n_valued = 0
        # C views
        self.bkc = <BookC *>calloc(self.nbooks, sizeof(BookC))
        for i in range(self.nbooks):
            _bookc(&self.bkc[i], <NBook>self.books[i])
        self.cxc = <CtxC *>calloc(T + 1, sizeof(CtxC))
        self.memo_n = 0
        for i in range(T + 1):
            _ctxc(&self.cxc[i], <MarketContext>self.ctxs[i])
            mk = <MarketContext>self.ctxs[i]
            self.memo_n = max(self.memo_n, mk.n_curves * max(mk.memo_days, 1))
        self.lazy_sc.m = <double *>calloc(self.memo_n, sizeof(double))
        self.lazy_sc.used = <long long *>malloc(self.memo_n * sizeof(long long))
        self.lazy_sc.nused = 0
        self.lazy_t = INT_MIN
        _check_dfday(self)
        self.tc.T = T
        self.tc.nopen = n
        self.tc.nleg0 = self.nleg0
        self.tc.bk = self.bkc
        self.tc.cx = self.cxc
        self.tc.loff = &self.loff[0]
        self.tc.o_pv = &self.o_pv[0]
        self.tc.o_pvc = &self.o_pvc[0]
        self.tc.o_pvd = &self.o_pvd[0]
        self.tc.o_lv = &self.o_lv[0]
        self.tc.o_has = &self.o_has[0]
        self.tc.slots = self.slots
        # per-path lists of the opening book (amount-independent)
        self.o_mat = <int *>malloc(max(n, 1) * sizeof(int))
        self.mat_lo = <long long *>calloc(T + 2, sizeof(long long))
        self.mat_r = <int *>malloc(max(n, 1) * sizeof(int))
        cdef int lo_, hi_, mid
        cdef long long *pos
        for r in range(n):                          # first t with lp <= date[t + 1] (dates rise)
            lo_ = 0
            hi_ = T
            while lo_ < hi_:
                mid = (lo_ + hi_) // 2
                if self.lp[r] <= self.date[mid + 1]:
                    hi_ = mid
                else:
                    lo_ = mid + 1
            self.o_mat[r] = lo_
            if lo_ < T:
                self.mat_lo[lo_ + 1] += 1
        for t in range(T):
            self.mat_lo[t + 1] += self.mat_lo[t]
        pos = <long long *>calloc(T + 1, sizeof(long long))
        for t in range(T + 1):
            pos[t] = self.mat_lo[t]
        for r in range(n):                          # rows in order within each month
            if self.o_mat[r] < T:
                self.mat_r[pos[self.o_mat[r]]] = r
                pos[self.o_mat[r]] += 1
        nl = min(nb0.R.shape[1], T)                 # months of the opening receipts table
        self.rcp_lo = <long long *>calloc(T + 1, sizeof(long long))
        for r in range(n):                          # count by month (R row-major: by leg)
            for e in range(nb0.pk_lo[r], nb0.pk_lo[r + 1]):
                l = nb0.pk_leg[e]
                for t in range(nl):
                    if nb0.R[l, t] != 0.0:
                        self.rcp_lo[t + 1] += 1
        for t in range(T):
            self.rcp_lo[t + 1] += self.rcp_lo[t]
        q = self.rcp_lo[T]
        self.rcp_r = <int *>malloc(max(q, 1) * sizeof(int))
        self.rcp_e = <long long *>malloc(max(q, 1) * sizeof(long long))
        self.rcp_v = <double *>malloc(max(q, 1) * sizeof(double))
        for t in range(T + 1):
            pos[t] = self.rcp_lo[t]
        for r in range(n):                          # rows ascending, entries ascending
            for e in range(nb0.pk_lo[r], nb0.pk_lo[r + 1]):
                l = nb0.pk_leg[e]
                for t in range(nl):
                    if nb0.R[l, t] != 0.0:
                        q = pos[t]
                        self.rcp_r[q] = r
                        self.rcp_e[q] = e
                        self.rcp_v[q] = nb0.R[l, t]
                        pos[t] += 1
        free(pos)
        self.dnet_r = <int *>malloc(max(n, 1) * sizeof(int))
        self.dleg_r = <int *>malloc(max(n, 1) * sizeof(int))
        self.n_dnet = 0
        self.n_dleg = 0
        for r in range(n):
            if nb0.netting[r] >= 0:
                self.dnet_r[self.n_dnet] = r
                self.n_dnet += 1
            for e in range(nb0.pk_lo[r], nb0.pk_lo[r + 1]):
                if self.lder[self.loff[0] + nb0.pk_leg[e]]:
                    self.dleg_r[self.n_dleg] = r
                    self.n_dleg += 1
                    break
        self.o_full = <unsigned char *>calloc(T + 1, 1)
        self.filled = 0
        self.fill_s = 0.0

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
        free(self.bkc)
        free(self.cxc)
        free(self.lazy_sc.m)
        free(self.lazy_sc.used)
        free(self.o_mat)
        free(self.mat_lo)
        free(self.mat_r)
        free(self.rcp_lo)
        free(self.rcp_r)
        free(self.rcp_e)
        free(self.rcp_v)
        free(self.dnet_r)
        free(self.dleg_r)
        free(self.o_full)

    def __reduce__(self):
        raise TypeError('PathTab is path-level kernel state (contexts, books, the value '
                        'table): rebuild it from the path (nalm2.path_arrays), do not pickle it')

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
        memset(self.o_full, 0, self.T + 1)
        self.filled = 0
        self.n_valued = 0

    def shared_counts(self):
        """Sizes of the per-path lists (opening book)."""
        return dict(receipts_nonzero=int(self.rcp_lo[self.T]), maturing=int(self.mat_lo[self.T]),
                    netting_rows=self.n_dnet, derivative_rows=self.n_dleg)

    def fill_need(self):
        """(row-months the opening fill values per month t = -1 .. T - 1)."""
        return [_need(self, t) for t in range(-1, self.T)]


cdef int _need(PathTab tb, int t) noexcept:
    cdef int r, k = 0
    if t < 0:
        return tb.nopen
    for r in range(tb.nopen):
        if tb.wopen[r] != 0.0 and tb.o_mat[r] >= t:
            k += 1
    return k


cdef void _check_dfday(PathTab tb) except *:
    """DFDAY is MarketContext.df_day: the same double for a few curves and days."""
    cdef MarketContext mk = <MarketContext>tb.ctxs[0]
    cdef int c, day
    for c in range(mk.n_curves):
        for day in (0, 1, 30, 400, 3000):
            if DFDAY(<void *>mk, c, day, 0) != mk.df_day(c, day):
                raise ImportError('kbook: MarketContext vtable slot 16 is not df_day')
            if DF(<void *>mk, c, day / 365.0, 0) != mk.df_day(c, day):
                raise ImportError('kbook: MarketContext vtable slot 5 is not df')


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
        tb.tc.slots = tb.slots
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


cdef inline int _ensure(PathTab tb, int s, int t) noexcept:
    """The lazy path (a run's own thread, with the GIL): the shared cursors; discount factors
    in the table's scratch memo, which holds one month's context at a time."""
    if tb.lazy_t != t:
        _sc_clear(&tb.lazy_sc)
        tb.lazy_t = t
    return _ensure_c(&tb.tc, s, t, &tb.cur[0], &tb.curd[0], &tb.n_valued, &tb.lazy_sc)


cdef int _fill_months(TabC *tc, const double *wopen, const int *o_mat, int t0, int t1,
                      long long *cur, int *curd, long long *nval, Scratch *sc) noexcept nogil:
    """Opening rows that a run can hold (month -1: every row; later: rows with a weight, not
    matured before month t), months t0 .. t1 - 1, in month order (the cursors move forward);
    discount factors in the thread's scratch memo, cleared after each month."""
    cdef int t, r, err = 0
    for t in range(t0, t1):
        for r in range(tc.nopen):
            if t < 0 or (wopen[r] != 0.0 and o_mat[r] >= t):
                err |= _ensure_c(tc, r, t, cur, curd, nval, sc)
        _sc_clear(sc)
    return err


def _fill_range(PathTab tb, int t0, int t1):
    """One thread's share of fill_open: months t0 .. t1 - 1 without the GIL, own cursors."""
    cdef long long[::1] cur = np.ascontiguousarray(tb.keep['cur0'][:tb.nleg0], np.int64).copy()
    cdef int[::1] curd = np.full(max(tb.nleg0, 1), INT_MIN, np.int32)
    cdef long long nval = 0
    cdef int err
    cdef TabC *tc = &tb.tc
    cdef const double *w = &tb.wopen[0]
    cdef const int *om = tb.o_mat
    cdef Scratch sc
    sc.m = <double *>calloc(tb.memo_n, sizeof(double))
    sc.used = <long long *>malloc(tb.memo_n * sizeof(long long))
    sc.nused = 0
    with nogil:
        err = _fill_months(tc, w, om, t0, t1, &cur[0], &curd[0], &nval, &sc)
    free(sc.m)
    free(sc.used)
    return nval, err


def fill_open(PathTab tb, int nthreads=1, int t_end=-2):
    """Value every opening row a run can hold for months -1 .. T - 1 (``t_end``: up to that
    month) into the table, in ``nthreads`` threads that split the months (balanced by row
    count).  Exact: the same values as the runs' lazy valuation (see ``_ensure_c``).  Returns
    (row-months valued, error flag)."""
    import threading, time
    cdef int t, k, T = tb.T if t_end < -1 else t_end + 1
    t0_ = time.perf_counter()
    need = [_need(tb, t) for t in range(-1, T)]
    tot = float(sum(need))
    cuts = [-1]
    acc = 0.0
    k = 1
    for t in range(-1, T):
        acc += need[t + 1]
        if k < nthreads and acc >= tot * k / nthreads:
            cuts.append(t + 1)
            k += 1
    cuts.append(T)
    out = []
    if nthreads <= 1:
        out.append(_fill_range(tb, -1, T))
    else:
        res = [None] * (len(cuts) - 1)

        def work(i):
            res[i] = _fill_range(tb, cuts[i], cuts[i + 1])
        th = [threading.Thread(target=work, args=(i,)) for i in range(len(cuts) - 1)]
        for x in th:
            x.start()
        for x in th:
            x.join()
        out = res
    nv = sum(o[0] for o in out)
    err = max(o[1] for o in out)
    tb.n_valued += nv
    for t in range(-1, T):
        tb.o_full[t + 1] = 1
    tb.filled = 1
    tb.fill_s = time.perf_counter() - t0_
    return nv, err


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
    def __cinit__(self, PathTab tb, double key=0.0):
        cdef int ci, n, T, j
        if tb is None:
            raise ValueError('KBook: the PathTab Reference is None: an exported or compiled '
                             'model needs the path table attached before an item is made '
                             '(nalm2.attach)')
        T = tb.T
        self.tb = tb
        self.owner = key
        self.opened = 0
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
        self.c_row = <double ***>calloc(MC, sizeof(double **))
        for ci in range(MC):
            n = tb.nopen if ci == 0 else tb.G
            self.c_rows[ci] = <int *>calloc(n, sizeof(int))
            self.c_slots[ci] = <int *>calloc(n, sizeof(int))
            self.c_u[ci] = <double *>calloc((T + 1) * n, sizeof(double))
            self.c_row[ci] = <double **>calloc(T + 1, sizeof(double *))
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
            free(self.c_row[ci])
            for t in range(self.T):
                free(self.c_dq[ci][t])
            free(self.c_dq[ci])
            free(self.c_new[ci])
        free(self.c_id); free(self.c_book); free(self.c_n); free(self.c_born)
        free(self.c_rows); free(self.c_slots); free(self.c_u); free(self.c_dq); free(self.c_new)
        free(self.c_row)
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
        return np.array([_U(self, ci, t)[r] for r in range(n)])

    def __reduce__(self):
        raise TypeError('KBook is one run\'s kernel state: a new item makes a new book; '
                        'it is not pickled')


cdef inline int _stride(KBook bk, int ci) noexcept:
    return bk.tb.nopen if ci == 0 else bk.G


cdef inline double *_U(KBook bk, int ci, int t) noexcept:
    """Units of cohort ci after month t (t = -1: opening): the row written by the month that
    last changed the cohort (N2: a month without a change points at the month before's row)."""
    return bk.c_row[ci][t + 1]


cdef inline double *_Uw(KBook bk, int ci, int t) noexcept:
    """Month t's own storage row of cohort ci's units, made current (to be written)."""
    bk.c_row[ci][t + 1] = bk.c_u[ci] + (t + 1) * _stride(bk, ci)
    return bk.c_row[ci][t + 1]


cdef int _owned(KBook bk, double key) except -1:
    if bk is None:
        raise ValueError('kbook: no kernel book (the Space is not an item, or its book '
                         'Reference is None)')
    if bk.owner != key:
        raise RuntimeError(f'kbook: this kernel book belongs to the item {bk.owner!r}, not to '
                           f'{key!r}: two items cannot share one book (a copied or reassigned '
                           'book Reference); each item makes its own')
    return 0


cdef inline int _chk(KBook bk, double key, int t) except -1:
    """Every kernel entry point: the book is the calling item's (see ``_owned``) and t is a
    month of the run (a Python-level call may pass any t)."""
    if bk is None or bk.owner != key:
        return _owned(bk, key)
    if <unsigned int>t >= <unsigned int>bk.T:
        raise IndexError(f'kbook: month {t} outside [0, {bk.T})')
    return 0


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
    if DDOT == NULL:
        return _plain_dot(2, a, b)
    return 0.0 + DDOT(2, a, 1, b, 1)


cpdef int k_open(KBook bk, double key, double target, double cash0) except -1:
    """The opening carry (step.opening_carry, Scaled): every opening row valued at month -1,
    units w * ((target - cash) / (w @ pv)); derivative MTM per netting set.  Resets the run.
    ``key``: the item's key (the book must be its own)."""
    _owned(bk, key)
    cdef PathTab tb = bk.tb
    cdef int n = tb.nopen, p, err = 0, j, t
    cdef long long nn
    cdef NBook nb = _nb(tb, 0)
    cdef double *u = _Uw(bk, 0, -1)
    cdef double scale
    bk.opened = 1
    if not tb.o_full[0]:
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


cpdef double k_mtm_open(KBook bk, double key, int n) except? -1:
    _chk(bk, key, 0)
    return bk.mtm0[n]


cpdef int k_pre(KBook bk, double key, int t) except -1:
    """Month t before trades, on the units after t - 1 (nhost.TableHost.month): per cohort in
    order, the rows held valued (table), receipts by currency (nstep.receipts_add) and
    derivative MTM per netting set (nstep.margin_add), added to the month's sums.  N2: the
    opening cohort reads the path's lists (nonzero receipts of month t, rows with a netting
    set) in row order: the same terms in the same order (a zero receipt adds +0.0 or -0.0 to
    a sum that is never -0.0); its rows are valued already when the month is filled."""
    _chk(bk, key, t)
    if not bk.opened:
        raise RuntimeError('kbook: k_pre before k_open')
    cdef PathTab tb = bk.tb
    cdef int C = bk.C, NS = bk.NS, j, ci, r, s, b, k, err = 0
    cdef long long p, e, l, nn, q
    cdef double *U
    cdef double u, lu
    cdef double rc[16]
    cdef double mt[16]
    cdef NBook nb
    cdef BookC *bc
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
        if ci == 0:
            bc = &tb.bkc[0]
            if not tb.o_full[t + 1]:
                for r in range(bk.c_n[0]):
                    if U[r] != 0.0:
                        err |= _ensure(tb, r, t)
            if 0 <= t < nb.T:
                for q in range(tb.rcp_lo[t], tb.rcp_lo[t + 1]):
                    u = U[tb.rcp_r[q]]
                    if u == 0.0:
                        continue
                    e = tb.rcp_e[q]
                    lu = 0.0 + bc.pk_ratio[e] * u
                    rc[bc.lccy[bc.pk_leg[e]]] += lu * tb.rcp_v[q]
            for q in range(tb.n_dnet):
                r = tb.dnet_r[q]
                u = U[r]
                if u != 0.0:
                    mt[bc.netting[r]] += u * tb.o_pvd[(t + 1) * tb.nopen + r]
            for k in range(C):
                bk.rec[t * C + k] = bk.rec[t * C + k] + rc[k]
            for k in range(NS):
                bk.mtm_pre[t * NS + k] = bk.mtm_pre[t * NS + k] + mt[k]
            continue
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


cpdef double k_rec(KBook bk, double key, int t, int k) except? -1:
    _chk(bk, key, t)
    return bk.rec[t * bk.C + k]


cpdef double k_mtm_pre(KBook bk, double key, int t, int n) except? -1:
    _chk(bk, key, t)
    return bk.mtm_pre[t * bk.NS + n]


cpdef double k_vpre(KBook bk, double key, int t, double start) except? -1:
    """value_pre: ``start`` (cash and collateral) plus each cohort's ``u @ pv`` in order."""
    _chk(bk, key, t)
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
    cdef int q, nr = tb.n_dleg if ci == 0 else bk.c_n[ci]
    for q in range(nr):
        r = tb.dleg_r[q] if ci == 0 else q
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


cpdef double k_decide(KBook bk, double key, int t, double L, double F, double fxc) except? -1:
    """The decision of month t (fixedprop2.FixedProportions2.plan + rebalance +
    apply_array_plan): class factors on the rows held, new issues from the pool, their cost and
    the trade cash.  Returns the plan's cost; the trades stay in the book."""
    _chk(bk, key, t)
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


cpdef double k_fund(KBook bk, double key, int t, double need, double fx_cost) except? -1:
    """Pro-rata funding of month t (fixedprop2.prorata_funding + apply_array_plan): one factor
    s on every package with cash legs held long; returns s."""
    _chk(bk, key, t)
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


cpdef double k_tc(KBook bk, double key, int t, int k) except? -1:
    _chk(bk, key, t)
    return bk.tcs[t * bk.C + k]


cpdef int k_close(KBook bk, double key, int t) except -1:
    """Units after month t (portfoliolib.apply: trades added, a sale of the whole holding
    within the checks' tolerance snapped to 0, matured rows zeroed, empty cohorts dropped, the
    cohorts in set order), the post-trade MTM (nstep.margin_units_add) and the closing value
    of the holdings (``mv``).  Without a trade or a maturity the units are those of t - 1."""
    _chk(bk, key, t)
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
    cdef long long q
    if knd == 1 and bk.c_born[1 + tb.dec_of[t]] == t:
        newci = 1 + tb.dec_of[t]
    for i in range(bk.ordn[t]):
        ci = bk.ordv[t * MC + i]
        ro = tb.roff[bk.c_book[ci]]
        U0 = _U(bk, ci, t - 1)
        if ci == 0:                     # the opening rows maturing at month t (path's list)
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
    if ndq == 0 and newci < 0 and not mat:
        bk.moved[t] = 0
        bk.ordn[t + 1] = bk.ordn[t]
        for i in range(bk.ordn[t]):
            ci = bk.ordv[t * MC + i]
            bk.ordv[(t + 1) * MC + i] = ci
            bk.c_row[ci][t + 1] = bk.c_row[ci][t]       # unchanged: the same row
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
            U1 = _Uw(bk, ci, t)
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
            if ci == 0:
                for q in range(tb.n_dnet):
                    r = tb.dnet_r[q]
                    if U1[r] != 0.0:
                        mt[nb.netting[r]] += U1[r] * tb.o_pvd[(t + 1) * tb.nopen + r]
            else:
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


cpdef double k_mtm_post(KBook bk, double key, int t, int n) except? -1:
    _chk(bk, key, t)
    return bk.mtm_post[t * bk.NS + n]


cpdef double k_mv(KBook bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.mv[t]


cpdef int k_kind(KBook bk, double key, int t) except -1:
    _chk(bk, key, t)
    return bk.kind[t]


cpdef double k_s(KBook bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.fs[t]


cpdef double k_cost(KBook bk, double key, int t) except? -1:
    _chk(bk, key, t)
    return bk.cost[t]


cpdef double k_x(KBook bk, double key, int t, int g) except? -1:
    _chk(bk, key, t)
    return bk.xg[t * bk.G + g]


cpdef double k_f(KBook bk, double key, int t, int g) except? -1:
    _chk(bk, key, t)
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


cpdef double k_units(KBook bk, double key, long long i, int t) except? -1:
    _chk(bk, key, t)
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r]


cpdef double k_value_i(KBook bk, double key, long long i, int t) except? -1:
    _chk(bk, key, t)
    cdef int ci = 0
    cdef int r = _locate(bk, i, t, &ci)
    if r < 0:
        return 0.0
    return _U(bk, ci, t)[r] * _pv(bk.tb, bk.c_slots[ci][r], t, 0)


cpdef double k_trade_i(KBook bk, double key, long long i, int t) except? -1:
    """Units bought (+) or sold (-) of instrument i in month t."""
    _chk(bk, key, t)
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


cpdef double k_class_value(KBook bk, double key, int g, int t) except? -1:
    """Value after month t of the rows of class g (rating; G - 1: none), cohorts in order."""
    _chk(bk, key, t)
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


cpdef double k_sold(KBook bk, double key, int t) except? -1:
    """Value (pvc) sold in month t (a funding month's sale)."""
    _chk(bk, key, t)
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


cpdef int k_ncoh(KBook bk, double key, int t) except -1:
    _chk(bk, key, t)
    return bk.ordn[t + 1]


def table_dump(PathTab tb):
    """Copies of the opening book's table (checks)."""
    return dict(o_pv=np.asarray(tb.o_pv).copy(), o_pvc=np.asarray(tb.o_pvc).copy(),
                o_pvd=np.asarray(tb.o_pvd).copy(), o_lv=np.asarray(tb.o_lv).copy(),
                o_has=np.asarray(tb.o_has).copy())
