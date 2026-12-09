# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""W1: the kernel-held book on the real state of the monthly step, for modelx Cells compiled with
``native_kernels: ['nkern.kreal']``.

N1/N2's ``kbook`` held a reduced state (one cohort per decision, no merges, two currencies, a
fixed universe).  Here the book is the step's carry (X1-SPEC §1) as kernel-owned state:

* a **cohort registry that grows**: the opening cohort(s), one cohort per purchase (decision or
  monthly reinvestment, id t + 1), merged cohorts (id MERGE_BASE + t + 1) made by the merge
  policy (at decisions, or above a threshold), each a list of global rows of any length; the
  book's row count is dynamic (no fixed universe, no declared maximum);
* the cohort order of the step's dicts (``portfoliolib.apply``: ``set(prev) | set(dq)`` in
  CPython's set order, emulated; after a merge, the kept cohorts then the merged one);
* **currencies and netting sets** in any number (C < 16, NS < 16), receipts and trade cash by
  currency, derivative MTM by netting set; FX in valuation (the leg kernel's conversion), in
  trade cash (a derivative leg's value through its CSA currency), and the plans' FX conversions;
* **haircuts with holding-period clocks** on receipts and on sale proceeds (the step's rate
  table by rule pattern and months held; months held from each row's stable origin), and
  **encumbrance** per row, carried through trades, maturities and merges, never sold;
* trades: decision and reinvestment plans replayed from a tape (sales by (cohort, row), new
  cohorts, costs, FX conversions), and **Milestone I's funding sale** sized here: pro rata or by
  **priority over lots** (liquidity rank, then the row's origin), net of costs (bond half-spread
  plus the derivative part's annuity cost), sale haircuts, FX cost; encumbered units excluded.

Exactness against ``m2/step.py`` (Milestone I identity settings): the same arithmetic in the same
order.  ``a @ b`` of float64 vectors is NumPy's bundled OpenBLAS ``ddot`` (called here); for
fewer than 16 terms it is a chain of fused multiply-adds from 0 (``fma3``, used by the Cells);
``np.bincount`` is a sequential sum in index order; a row with zero units adds +-0 to a sum that
starts at +0, so rows not held are skipped.

Objects: ``WTab`` (one path and one tape: the source books and their per-unit value table,
contexts, per-row attributes, haircut table, the tape, the opening) and ``WBook`` (one run).
Month entries, in the order the Cells call them: ``k_pre(t)``, ``k_vpre``, one of ``k_plan`` /
``k_fund`` / ``k_none``, then ``k_close(t)``.  Each writes only month t's slots; a recompute of
month t truncates the registry and the order to the state before month t (later months'
records become stale; Cells are not recomputed in a compiled model).
"""
from libc.stdlib cimport malloc, calloc, realloc, free, qsort
from libc.string cimport memset, memcpy, memcmp, memchr
from libc.math cimport fabs, exp, fma, isfinite, log, pow, NAN
from libc.limits cimport INT_MIN
from posix.time cimport clock_gettime, timespec, CLOCK_MONOTONIC
from cpython.pycapsule cimport PyCapsule_GetPointer, PyCapsule_GetName
from almcore.marketlib.context cimport MarketContext
from nkern.nstep cimport NBook
import numpy as np

cdef double TOL = 1e-9
cdef double DPM = 365.25 / 12
cdef long long MERGE_BASE = 1000000
cdef long long FLOW_BASE = 500000
cdef int FIXED = 0
cdef int FLOAT = 1
cdef int D_IRS = 1
cdef int D_XCCY = 2
cdef int D_FXFWD = 3


# ---- [ORDER] Milestone I's arithmetic order.  Four mechanisms exist only to reproduce it
# (W1 RECORD, "order emulation"): (O1) NumPy's bundled OpenBLAS ddot, found by file path and
# called through a pointer (``a @ b``); (O2) CPython 3.13's set iteration order (the cohort
# order after ``portfoliolib.apply``); (O3) the FMA chain ``fma3`` the Cells use for C-vector
# dot products (OpenBLAS ddot below 16 terms); (O4) CPython 3.12+'s compensated float ``sum``
# (the funding sale's total liquidity).  ``set_plain(1)`` (assembly time, not in the monthly
# loop) replaces all four by plain sequential C in a library-defined order: dot products and
# the funding total summed left to right, cohorts in registry order (held ones in their order,
# then the month's new ones), ``fma3`` = s + x * y.  The MarketContext vtable slots (DFDAY, DF) are not
# about order: they call the same functions without Python dispatch.

def _ddot_address():
    import ctypes, glob, os, numpy
    d = os.path.join(os.path.dirname(numpy.__file__), os.pardir, 'numpy.libs')
    libs = sorted(glob.glob(os.path.join(d, 'libscipy_openblas*.so')))
    if not libs:
        return 0
    lib = ctypes.CDLL(libs[0])
    for name in ('scipy_cblas_ddot64_', 'cblas_ddot64_', 'cblas_ddot'):
        if hasattr(lib, name):
            return ctypes.cast(getattr(lib, name), ctypes.c_void_p).value
    return 0


cdef ddot_t DDOT = <ddot_t><size_t>_ddot_address()
cdef int PLAIN = 1 if DDOT == NULL else 0


def set_plain(int on):
    """1: plain sequential order (no emulation of Milestone I's order); 0: Milestone I's
    order (needs NumPy's bundled OpenBLAS).  Set before a run, at assembly."""
    global PLAIN
    if not on and DDOT == NULL:
        raise ImportError('kreal: NumPy\'s bundled OpenBLAS ddot not found: only plain order')
    PLAIN = 1 if on else 0


def plain():
    return PLAIN


cdef void **_vtab():
    cap = MarketContext.__pyx_vtable__
    return <void **>PyCapsule_GetPointer(cap, PyCapsule_GetName(cap))


# MarketContext's vtable slots (kbook's: df_day 16, df 5; checked on the path's contexts)
cdef dfday_t DFDAY = <dfday_t>_vtab()[16]
cdef df_t DF = <df_t>_vtab()[5]


cdef inline double _now() noexcept nogil:
    cdef timespec ts
    clock_gettime(CLOCK_MONOTONIC, &ts)
    return ts.tv_sec + ts.tv_nsec * 1e-9


cdef inline double _dot(long long n, const double *x, const double *y) noexcept:
    """``float(x @ y)`` as NumPy computes it (0. + cblas_ddot)."""
    cdef long long i
    cdef double s = 0.0
    if n <= 0:
        return 0.0
    if PLAIN:
        for i in range(n):
            s += x[i] * y[i]
        return s
    return 0.0 + DDOT(n, x, 1, y, 1)


cpdef double fma3(double x, double y, double s) noexcept:
    """One step of OpenBLAS ddot for fewer than 16 terms: s + x * y rounded once.  A Cell
    computes ``float(a @ b)`` of two C-vectors as s = 0.0; s = fma3(a[k], b[k], s) for k in
    order (checked against NumPy for 1..15 terms).  Plain order: s + x * y."""
    if PLAIN:
        return s + x * y
    return fma(x, y, s)


cdef double _pw(const double *a, long long n) noexcept:
    """``x.sum()`` of a contiguous float64 vector as NumPy computes it (pairwise; kbook's
    ``_pw``); plain order: left to right."""
    cdef double r[8]
    cdef double res
    cdef long long i, j, n2
    if PLAIN or n < 8:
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
# (kbook's emulation: the step's cohort order after portfoliolib.apply)

DEF SETMAX = 4096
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
    cdef PSet *A = <PSet *>malloc(sizeof(PSet))
    cdef PSet *B = <PSet *>malloc(sizeof(PSet))
    cdef PSet *R = <PSet *>malloc(sizeof(PSet))
    cdef long long i, n = 0
    _ps_from(A, a, na)
    _ps_from(B, b, nb)
    _ps_init(R)
    _ps_merge(R, A)
    _ps_merge(R, B)
    for i in range(R.mask + 1):
        if R.tab[i] >= 0:
            out[n] = R.tab[i]
            n += 1
    free(A)
    free(B)
    free(R)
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


# ------------------------------------------------------------------ C views, valuation (N2's)

cdef void _bkc(BkC *c, NBook nb) noexcept:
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


cdef void _cxc(CxC *c, MarketContext mk):
    c.obj = <void *>mk
    c.nz = NULL
    c.ni = NULL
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


# ------------------------------------------------------------------ W15: markets from plain arrays
# marketlib/context.py's discount factors (``MarketContext.df``: ``_lnp_plain``, ``_spread_value``,
# ``df_spread``, ``implied_rate``, ``compound_factor``, ``locate``), statement for statement, on a
# node's zero-rate rows read in place: the per-node slopes and log discount factors the context
# stores are the same expressions, recomputed where they are used (no per-node arrays).

cdef inline double _cfac(double r, int comp, int freq, double t) noexcept nogil:
    cdef double f = freq
    if comp == 0:
        return 1.0 + r * t
    elif comp == 1:
        return pow(1.0 + r / f, f * t)
    return exp(r * t)


cdef inline double _irate(double compound, int comp, int freq, double t) noexcept nogil:
    cdef double f = freq
    if compound == 1.0:
        return 0.0
    if comp == 0:
        return (compound - 1.0) / t
    elif comp == 1:
        return (pow(compound, 1.0 / (f * t)) - 1.0) * f
    return log(compound) / t


cdef inline int _locate(const double *grid, int n, double tau) noexcept nogil:
    cdef int lo, hi, mid
    if tau < grid[0]:
        return 0
    if tau > grid[n - 1]:
        return n - 2
    lo = 0
    hi = n - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if tau < grid[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo - 1


cdef inline double _nslope(const NInfo *ni, const double *zc, int c, int g) noexcept nogil:
    cdef const double *gv = ni.grid
    if ni.interp == 0 or ni.kind[c] == 2:
        return (zc[g + 1] - zc[g]) / (gv[g + 1] - gv[g])
    return ((-zc[g + 1] * gv[g + 1]) - (-zc[g] * gv[g])) / (gv[g + 1] - gv[g])


cdef inline double _nlnp(const NInfo *ni, const double *z, int c, double tau) noexcept nogil:
    cdef int n = ni.G, i
    cdef const double *zc = z + <long long>c * n
    cdef const double *gv = ni.grid
    cdef double r, tl, zmax, inst
    if tau < 0.0:
        return NAN
    if tau == 0.0:
        return 0.0
    tl = gv[n - 1]
    if ni.interp == 0:
        if tau <= tl:
            i = _locate(gv, n, tau)
            r = zc[i] + (tau - gv[i]) * _nslope(ni, zc, c, i)
        else:
            zmax = zc[n - 1]
            inst = zmax + tl * _nslope(ni, zc, c, n - 2)
            r = (zmax * tl + inst * (tau - tl)) / tau
        return -r * tau
    if tau <= tl:
        i = _locate(gv, n, tau)
        return -zc[i] * gv[i] + (tau - gv[i]) * _nslope(ni, zc, c, i)
    return -zc[n - 1] * gv[n - 1] + (tau - tl) * _nslope(ni, zc, c, n - 2)


cdef inline double _nspread(const NInfo *ni, const double *z, int c, double tau) noexcept nogil:
    cdef int n = ni.G, i
    cdef const double *zc = z + <long long>c * n
    if tau >= ni.grid[n - 1]:
        return zc[n - 1]
    i = _locate(ni.grid, n, tau)
    return zc[i] + (tau - ni.grid[i]) * _nslope(ni, zc, c, i)


cdef double _ndf_spread(const NInfo *ni, const double *z, int c, double tau, double extra,
                        int comp, int freq) noexcept nogil:
    cdef int b = c
    cdef double s = extra, zr, rc
    if tau < 0.0:
        return NAN
    if tau == 0.0:
        return 1.0
    if ni.kind[c] == 2:
        b = ni.base[c]
        s = _nspread(ni, z, c, tau) + extra
        if comp < 0:
            comp = ni.scomp[c]
            freq = ni.sfreq[c]
    elif comp < 0:
        comp = 2
    zr = _irate(1.0 / exp(_nlnp(ni, z, b, tau)), comp, freq, tau) + s
    rc = _irate(_cfac(zr, comp, freq, tau), 2, -1, tau)
    return exp(-rc * tau)


cdef double ndf(const NInfo *ni, const double *z, int c, double tau) noexcept nogil:
    """``MarketContext.df(c, tau)`` of the node whose zero rates are ``z`` [roles, grid]."""
    if ni.kind[c] == 2:
        return _ndf_spread(ni, z, c, tau, 0.0, -1, 0)
    return exp(_nlnp(ni, z, c, tau))


cdef inline double _cdf(CxC *m, int c, double tau) noexcept nogil:
    if m.obj == NULL:
        return ndf(m.ni, m.nz, c, tau)
    return DF(m.obj, c, tau, 0)


cdef inline double _clnp(const double *gv, int n, const double *z, double tau,
                         int interp) noexcept nogil:
    """``scenariolib.curves.lnp`` of one tau (NumPy's elementwise arithmetic, in C)."""
    cdef int lo = 0, hi = n, mid, i
    cdef double tl = gv[n - 1], r, inst, s
    if tau == 0.0:
        return 0.0
    while lo < hi:                      # searchsorted(grid, tau, 'right')
        mid = (lo + hi) // 2
        if gv[mid] <= tau:
            lo = mid + 1
        else:
            hi = mid
    i = lo - 1
    if i < 0:
        i = 0
    if i > n - 2:
        i = n - 2
    if interp == 0:
        if tau <= tl:
            r = z[i] + (tau - gv[i]) * ((z[i + 1] - z[i]) / (gv[i + 1] - gv[i]))
        else:
            inst = z[n - 1] + tl * ((z[n - 1] - z[n - 2]) / (gv[n - 1] - gv[n - 2]))
            r = (z[n - 1] * tl + inst * (tau - tl)) / tau
        return -r * tau
    if tau <= tl:
        s = ((-z[i + 1] * gv[i + 1]) - (-z[i] * gv[i])) / (gv[i + 1] - gv[i])
        return (-z[i] * gv[i]) + (tau - gv[i]) * s
    s = ((-z[n - 1] * gv[n - 1]) - (-z[n - 2] * gv[n - 2])) / (gv[n - 1] - gv[n - 2])
    return (-z[n - 1] * gv[n - 1]) + (tau - tl) * s


cdef class NMarket:
    """W15: one scenario's market for the kernel, built from plain arrays with no Python object
    per node: the zero curves [nodes, roles, grid] (read in place), FX [nodes, currencies], the
    nodes' dates and FX spot lags, the fixing table [index, day] from ``fix_base``.  Node i is
    what ``marketlib.make_context(info, path, i, Shock('none'), n_table, fixings)`` gives on the
    same arrays: the same discount factors (``ndf``), the quote for the spot date (``fxq``, set by
    ``set_fxq`` from ``quote_logdiff``: NumPy's ``exp`` is applied by the caller, as ``_quote``
    applies it) and the fixing table seen up to the node's date."""

    def __init__(self, zero, fx, grid, kind, base, scomp, sfreq, disc_of, int rep, int interp,
                 int memo_days, date, spot, fix_table, int fix_base):
        cdef const double[:, :, ::1] zv = zero
        cdef const double[:, ::1] fv = fx
        cdef const double[::1] gv = grid
        cdef const int[::1] kv = kind, bv = base, cv = scomp, qv = sfreq, dv = date, sv = spot
        cdef const int[:, ::1] dov = disc_of
        cdef const double[:, ::1] xv
        self.N, self.R, self.G = zv.shape[0], zv.shape[1], zv.shape[2]
        self.K = fv.shape[1]
        if (fv.shape[0] != self.N or gv.shape[0] != self.G or kv.shape[0] != self.R
                or bv.shape[0] != self.R or cv.shape[0] != self.R or qv.shape[0] != self.R
                or dov.shape[0] != self.K or dov.shape[1] != self.K or dv.shape[0] != self.N
                or sv.shape[0] != self.N or self.G < 2):
            raise ValueError('kreal.NMarket: zero [N, R, G], fx [N, K], grid [G], role codes [R], '
                             'disc_of [K, K], date and spot [N]')
        self.keep = (zero, fx, grid, kind, base, scomp, sfreq, disc_of, date, spot, fix_table)
        self.z = &zv[0, 0, 0]
        self.fxa = &fv[0, 0]
        self.ni.grid = &gv[0]
        self.ni.G = self.G
        self.ni.interp = interp
        self.ni.kind = &kv[0]
        self.ni.base = &bv[0]
        self.ni.scomp = &cv[0]
        self.ni.sfreq = &qv[0]
        self.disc_of = &dov[0, 0]
        self.date = &dv[0]
        self.spot = &sv[0]
        self.rep = rep
        self.rep_curve = dov[rep, rep]
        self.interp = interp
        self.memo_days = memo_days
        if fix_table is None:
            self.fix = NULL
            self.fix_s0 = 0
            self.fix_cols = 0
            self.fix_base = 0
        else:
            xv = fix_table
            self.fix = &xv[0, 0] if xv.shape[0] > 0 and xv.shape[1] > 0 else NULL
            self.fix_s0 = xv.strides[0]
            self.fix_cols = xv.shape[1]
            self.fix_base = fix_base
        self.fxq = <double *>calloc(max(self.N * self.K, 1), sizeof(double))
        if self.fxq == NULL:
            raise MemoryError()
        self.has_fxq = 0

    def __dealloc__(self):
        free(self.fxq)

    def __reduce__(self):
        raise TypeError('NMarket is path-level kernel state: rebuild it from the arrays')

    def quote_logdiff(self, int quote_convention=0):
        """(d, use) [N, K]: ``_quote``'s exponent l_k - l_rep (``curves.lnp`` at the spot lag on
        the curve of k collateralised in the reporting currency, and on the reporting curve) and
        where ``_quote`` applies it (not the reporting currency, a curve defined, a spot lag)."""
        d = np.zeros((self.N, self.K))
        use = np.zeros((self.N, self.K), np.bool_)
        cdef double[:, ::1] dv = d
        cdef unsigned char[:, ::1] uv = use.view(np.uint8)
        cdef int i, k, ck
        cdef double tau, lrep
        cdef long long RG = <long long>self.R * self.G
        for i in range(self.N):
            if quote_convention or self.spot[i] == 0:
                continue
            tau = self.spot[i] / 365.0
            lrep = _clnp(self.ni.grid, self.G, self.z + i * RG + self.rep_curve * self.G, tau,
                         self.interp)
            for k in range(self.K):
                ck = self.disc_of[k * self.K + self.rep]
                if k == self.rep or ck < 0:
                    continue
                dv[i, k] = _clnp(self.ni.grid, self.G, self.z + i * RG + ck * self.G, tau,
                                 self.interp) - lrep
                uv[i, k] = 1
        return d, use

    def set_fxq(self, q):
        """The quotes for the spot date [N, K] (``_quote``)."""
        cdef const double[:, ::1] qv = q
        cdef int i, k
        if qv.shape[0] != self.N or qv.shape[1] != self.K:
            raise ValueError('kreal.NMarket.set_fxq: [N, K]')
        for i in range(self.N):
            for k in range(self.K):
                self.fxq[i * self.K + k] = qv[i, k]
        self.has_fxq = 1

    def fxq_array(self):
        return np.array([[self.fxq[i * self.K + k] for k in range(self.K)]
                         for i in range(self.N)])

    def fx_today(self):
        """``MarketContext.fx_today(k)`` of every node [N, K]."""
        if not self.has_fxq:
            raise ValueError('kreal.NMarket: set_fxq first')
        out = np.empty((self.N, self.K))
        cdef double[:, ::1] ov = out
        cdef int i, k
        cdef double a, tau
        cdef long long RG = <long long>self.R * self.G
        cdef const double *zi
        for i in range(self.N):
            zi = self.z + i * RG
            tau = self.spot[i] / 365.0
            for k in range(self.K):
                if k == self.rep:
                    ov[i, k] = 1.0
                    continue
                a = self.fxq[i * self.K + k] * ndf(&self.ni, zi, self.rep_curve, tau)
                ov[i, k] = a / ndf(&self.ni, zi, self.disc_of[k * self.K + self.rep], tau)
        return out

    def df(self, int i, int c, double tau):
        """``MarketContext.df(c, tau)`` of node i (checks)."""
        if not (0 <= i < self.N and 0 <= c < self.R):
            raise IndexError((i, c))
        return ndf(&self.ni, self.z + i * <long long>self.R * self.G, c, tau)

    cdef void cxc(self, CxC *c, int i) noexcept:
        cdef int n
        c.obj = NULL
        c.nz = self.z + i * <long long>self.R * self.G
        c.ni = &self.ni
        c.date = self.date[i]
        c.spot_day = self.spot[i]
        c.rep = self.rep
        c.rep_curve = self.rep_curve
        c.memo_days = self.memo_days
        c.memo = NULL
        c.memo_stride = 0
        c.fxq = &self.fxq[i * self.K]
        n = self.date[i] - self.fix_base + 1
        if n > self.fix_cols:
            n = self.fix_cols
        if n < 0 or self.fix == NULL:
            n = 0
        c.fix = <const char *>self.fix if n > 0 else NULL
        c.fix_s0 = self.fix_s0
        c.fix_s1 = sizeof(double)
        c.fix_base = self.fix_base
        c.fix_n = n


def fixing_logdiff(zero, grid, const long long[::1] nd, int start, int ndays, roles, lags,
                   tenors, int interp):
    """``marketlib.fixings.build``'s exponent for every index and day start .. start + ndays - 1:
    l1 - l2 = lnp(t1) - lnp(t2) on the projection curve of the last node on or before the day
    (``curves.lnp``, NumPy's elementwise arithmetic in C); the caller applies ``np.expm1`` and
    the index's year fraction, as ``build`` does."""
    cdef const double[:, :, ::1] zv = zero
    cdef const double[::1] gv = grid
    cdef int nix = len(roles), ix, c, lag, N = nd.shape[0], G = gv.shape[0], i, lo, hi, mid
    cdef long long d, day
    cdef double t1, t2, tdy
    out = np.empty((nix, ndays))
    cdef double[:, ::1] ov = out
    cdef const double *z
    for ix in range(nix):
        c = roles[ix]
        lag = lags[ix]
        tdy = tenors[ix] / 365.0
        i = 0
        for d in range(ndays):
            day = start + d
            lo = 0                      # clip(searchsorted(nd, day, 'right') - 1, 0, N - 1)
            hi = N
            while lo < hi:
                mid = (lo + hi) // 2
                if nd[mid] <= day:
                    lo = mid + 1
                else:
                    hi = mid
            i = lo - 1
            if i < 0:
                i = 0
            if i > N - 1:
                i = N - 1
            t1 = <double>(day + lag - nd[i]) / 365.0
            t2 = t1 + tdy
            z = &zv[i, c, 0]
            ov[ix, d] = _clnp(&gv[0], G, z, t1, interp) - _clnp(&gv[0], G, z, t2, interp)
    return out


def sparse_receipts(const long long[::1] cf_lo, const int[::1] cf_month, const int[::1] cf_kind,
                    const double[::1] cf_amount, const int[::1] cf_fixing_date,
                    const double[::1] cf_gearing, const double[::1] cf_spread,
                    const double[::1] cf_accrual_period, const double[::1] cf_nominal,
                    const int[::1] lg_index, fix_table, int fix_base, int m0, int nm,
                    int shift):
    """``kbook.sparse_rows(assetlib.receipts(att, fix, m0, nm))`` without the dense table:
    per leg, the cash per unit paid in model months m0 .. m0 + nm - 1 (``legkern.leg_receipts``:
    flows added in their order to 0.0), its nonzero months ascending (+ ``shift``) and values."""
    cdef const double[:, ::1] fx = fix_table
    cdef long long nleg = cf_lo.shape[0] - 1, l, q, k = 0, cap = 1024
    cdef int m, mn, mx, ix, fi, nf = fx.shape[1], err = 0
    cdef double F
    cdef double *acc = <double *>calloc(max(nm, 1), sizeof(double))
    cdef int *bm = <int *>malloc(cap * sizeof(int))
    cdef double *bv = <double *>malloc(cap * sizeof(double))
    lo = np.zeros(nleg + 1, np.int64)
    cdef long long[::1] lov = lo
    if acc == NULL or bm == NULL or bv == NULL:
        free(acc); free(bm); free(bv)
        raise MemoryError()
    try:
        for l in range(nleg):
            ix = lg_index[l]
            mn = nm
            mx = -1
            for q in range(cf_lo[l], cf_lo[l + 1]):
                m = cf_month[q] - m0
                if m < 0 or m >= nm:
                    continue
                if cf_kind[q] == FIXED:
                    acc[m] += cf_amount[q]
                else:
                    fi = cf_fixing_date[q] - fix_base
                    if fi < 0 or fi >= nf:
                        err = 1
                        continue
                    F = fx[ix, fi]
                    if F != F:
                        err = 1
                        continue
                    acc[m] += (cf_gearing[q] * F + cf_spread[q]) * cf_accrual_period[q] * cf_nominal[q]
                if m < mn:
                    mn = m
                if m > mx:
                    mx = m
            for m in range(mn, mx + 1):
                if acc[m] != 0.0:
                    if k == cap:
                        cap *= 2
                        bm = <int *>realloc(bm, cap * sizeof(int))
                        bv = <double *>realloc(bv, cap * sizeof(double))
                        if bm == NULL or bv == NULL:
                            raise MemoryError()
                    bm[k] = m + shift
                    bv[k] = acc[m]
                    k += 1
                acc[m] = 0.0
            lov[l + 1] = k
        if err:
            raise ValueError('missing fixing in receipts')
        mo = np.empty(k, np.int32)
        va = np.empty(k)
        if k:
            memcpy(<void *><size_t>mo.ctypes.data, bm, k * sizeof(int))
            memcpy(<void *><size_t>va.ctypes.data, bv, k * sizeof(double))
    finally:
        free(acc)
        free(bm)
        free(bv)
    return lo, mo, va


cdef inline double _dfd_c(CxC *m, int c, int day, Scr *sc) noexcept nogil:
    cdef double x
    cdef long long k
    if 0 <= day < m.memo_days:
        k = c * m.memo_days + day
        x = sc.m[k]
        if x == 0.0:
            x = _cdf(m, c, day / 365.0)
            sc.m[k] = x
            sc.used[sc.nused] = k
            sc.nused += 1
        return x
    return _cdf(m, c, day / 365.0)


cdef inline void _sc_clear(Scr *sc) noexcept nogil:
    cdef long long i
    for i in range(sc.nused):
        sc.m[sc.used[i]] = 0.0
    sc.nused = 0


cdef double _leg_value_c(const BkC *b, CxC *mk, long long l, long long lo,
                         int *err, Scr *sc) noexcept nogil:
    """nlegkern.leg_value_from on the C views, statement for statement (kbook's)."""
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


# ------------------------------------------------------------------ the path and tape table

cdef class WTab:
    """One path and one tape: what every run on them shares (the source books and their value
    table, contexts, per-row attributes, the haircut table, the tape, the opening)."""

    def __init__(self, dict d):
        cdef int i, T, s, ti
        cdef long long nb_
        cdef NBook nb
        cdef MarketContext mk
        cdef NMarket nm_
        cdef Src *S
        self.keep = d
        self.T, self.C, self.NS, self.REP, self.v0 = d['T'], d['C'], d['NS'], d['REP'], d['v0']
        if self.C >= 16 or self.NS >= 16:
            raise ValueError('kreal: fewer than 16 currencies and netting sets')
        T = self.T
        self.books = list(d['books'])
        self.market = d.get('market')
        self.ctxs = None if self.market is not None else list(d['ctxs'])
        self.nsrc = len(self.books)
        m0 = np.ascontiguousarray(d['m0'], np.int64)
        rmaj = np.ascontiguousarray(d.get('rowmaj', np.zeros(len(d['books']), np.int32)), np.int32)
        roff = np.ascontiguousarray(d['roff'], np.int64)
        loff = np.ascontiguousarray(d['loff'], np.int64)
        self.nrow = int(roff[self.nsrc])
        self.nleg = int(loff[self.nsrc])
        self.src = <Src *>calloc(max(self.nsrc, 1), sizeof(Src))
        self.rsrc = <int *>malloc(max(self.nrow, 1) * sizeof(int))
        Rlo, Rm, Rv = d['rlo'], d['rm'], d['rv']
        for s in range(self.nsrc):
            nb = <NBook>self.books[s]
            S = &self.src[s]
            _bkc(&S.bk, nb)
            S.npkg = <int>nb.npkg
            S.nleg = <int>nb.nleg
            S.m0 = <int>m0[s]
            S.nt = T - S.m0
            S.rmaj = int(rmaj[s])
            S.roff = roff[s]
            S.loff = loff[s]
            nb_ = (T - S.m0) * <long long>S.npkg
            S.pv = <double *>calloc(max(nb_, 1), sizeof(double))
            S.pvc = <double *>calloc(max(nb_, 1), sizeof(double))
            S.pvd = <double *>calloc(max(nb_, 1), sizeof(double))
            S.has = <unsigned char *>calloc(max(nb_, 1), 1)
            S.full = <unsigned char *>calloc(max(T - S.m0, 1), 1)
            S.lv = <double *>calloc(max((T - S.m0) * <long long>S.nleg, 1), sizeof(double))
            lo_, mo_, va_ = Rlo[s], Rm[s], Rv[s]
            if not (lo_.dtype == np.int64 and mo_.dtype == np.int32 and va_.dtype == np.float64
                    and lo_.flags['C_CONTIGUOUS'] and mo_.flags['C_CONTIGUOUS']
                    and va_.flags['C_CONTIGUOUS'] and lo_.shape[0] == S.nleg + 1):
                raise ValueError('kreal: sparse receipts (kbook.sparse_rows) of each source')
            S.rlo = <const long long *><size_t>lo_.ctypes.data
            S.rm = <const int *><size_t>mo_.ctypes.data if mo_.size else NULL
            S.rv = <const double *><size_t>va_.ctypes.data if va_.size else NULL
            for i in range(S.npkg):
                self.rsrc[S.roff + i] = s
        self.cx = <CxC *>calloc(T + 1, sizeof(CxC))
        self.memo_n = 0
        if self.market is not None:     # W15: the market from plain arrays (NMarket)
            nm_ = <NMarket?>self.market
            if nm_.N != T + 1 or not nm_.has_fxq:
                raise ValueError(f'kreal: the market has {nm_.N} nodes (T + 1 = {T + 1}) '
                                 'and needs its FX quotes (set_fxq)')
            for i in range(T + 1):
                nm_.cxc(&self.cx[i], i)
            self.memo_n = nm_.R * max(nm_.memo_days, 1)
        else:
            for i in range(T + 1):
                mk = <MarketContext>self.ctxs[i]
                _cxc(&self.cx[i], mk)
                self.memo_n = max(self.memo_n, mk.n_curves * max(mk.memo_days, 1))
        self.sc.m = <double *>calloc(self.memo_n, sizeof(double))
        self.sc.used = <long long *>malloc(self.memo_n * sizeof(long long))
        self.sc.nused = 0
        self.sc_t = INT_MIN
        if self.market is None:
            _check_df(self)
        for k in ('lp', 'liq', 'dtype', 'pkccy', 'net', 'dc', 'hprec', 'hpsal', 'org0', 'org1',
                  'cls'):
            if len(d[k]) != self.nrow:
                raise ValueError(f'kreal: {k} has {len(d[k])} rows, not {self.nrow}')
        self.lp = d['lp']
        self.liq = d['liq']
        self.dtype = d['dtype']
        self.pkccy = d['pkccy']
        self.net = d['net']
        self.dc = d['dc']
        self.hprec = d['hprec']
        self.hpsal = d['hpsal']
        self.org0 = d['org0']
        self.org1 = d['org1']
        self.cls = d['cls']
        self.hs0 = d['hs0']
        self.hasderp = d['hasderp']
        self.lder = d['lder']
        self.fxv = d['fxv']
        # Milestone I's funding inputs (trade FX, derivative types, bond half-spreads): a path
        # table of the simple policy (fund mode 2) may leave them out (ms_inputs 0)
        self.ms_inputs = int(d.get('ms_inputs', 1))
        self.fxt = d['fxt'] if self.ms_inputs else np.zeros(max((T + 1) * self.C, 1))
        self.date = d['date']
        self.cur = np.zeros(max(self.nleg, 1), np.int64)
        self.curd = np.full(max(self.nleg, 1), INT_MIN, np.int32)
        self.rcur = np.zeros(max(self.nleg, 1), np.int64)
        self.rcurt = np.full(max(self.nleg, 1), 2 ** 30, np.int32)
        for s in range(self.nsrc):
            S = &self.src[s]
            for i in range(S.nleg):
                self.cur[S.loff + i] = S.bk.cf_lo[i]
        self.hc_on, self.hc_run = d['hc_on'], d['hc_run']
        self.hc_lo, self.hc_hi, self.hc_G = d['hc_lo'], d['hc_hi'], d['hc_G']
        self.hc_pre = d['hc_pre']
        self.htab = d['htab']
        self.sale_mode = d['sale_mode']
        self.fx_cost, self.swap_bp, self.xccy_bp = d['fx_cost'], d['swap_bp'], d['xccy_bp']
        self.m_on, self.m_at_dec, self.m_thr = d['m_on'], d['m_at_dec'], d['m_thr']
        self.isdec = d['isdec']
        self.tp_kind = d['tp_kind']
        self.tp_slo, self.tp_sc, self.tp_sr, self.tp_sd = d['tp_slo'], d['tp_sc'], d['tp_sr'], d['tp_sd']
        self.tp_cost = d['tp_cost']
        self.tp_flo, self.tp_ff, self.tp_ft = d['tp_flo'], d['tp_ff'], d['tp_ft']
        self.tp_fa, self.tp_fr, self.tp_fcr = d['tp_fa'], d['tp_fr'], d['tp_fcr']
        self.tp_nlo, self.tp_nid, self.tp_nsrc = d['tp_nlo'], d['tp_nid'], d['tp_nsrc']
        self.tp_ulo, self.tp_u = d['tp_ulo'], d['tp_u']
        self.op_kind = d['op_kind']
        self.wopen = d['wopen']
        self.op_id, self.op_src, self.op_ulo = d['op_id'], d['op_src'], d['op_ulo']
        self.op_u, self.op_e, self.op_hase, self.op_cash = d['op_u'], d['op_e'], d['op_hase'], d['op_cash']
        self.n_valued = 0
        # W0: the simple policy (native decisions, pro-rata funding)
        self.fmode = int(d.get('fund_mode', self.sale_mode))
        if self.fmode not in (0, 1, 2):
            raise ValueError(f'kreal: fund mode {self.fmode} (0 Milestone I pro rata, 1 by '
                             'priority, 2 the simple policy\'s pro rata)')
        self.nd = int(d.get('nd', 0))
        if self.nd:
            self.dec_of = np.ascontiguousarray(d['dec_of'], np.int32)
            self.dsrc = np.ascontiguousarray(d['dsrc'], np.int32)
            self.cand_lo = np.ascontiguousarray(d['cand_lo'], np.int64)
            self.cand = np.ascontiguousarray(d['cand'], np.int64)
            self.fcls = np.ascontiguousarray(d['fcls'], np.int64)
            self.fhs = np.ascontiguousarray(d['fhs'], float)
            self.cashi = np.ascontiguousarray(d['cashi'], np.uint8)
            if (len(self.dec_of) != T or len(self.dsrc) != self.nd
                    or len(self.cand_lo) != self.nd + 1 or len(self.fcls) != self.nrow
                    or len(self.fhs) != self.nrow or len(self.cashi) != self.nrow):
                raise ValueError('kreal: decision arrays (dec_of [T], dsrc [nd], cand_lo [nd + 1], '
                                 'fcls / fhs / cashi [rows])')
            for i in range(self.nd):
                if not 0 <= self.dsrc[i] < self.nsrc:
                    raise ValueError(f'kreal: decision {i}: pool source {self.dsrc[i]}')
        else:
            self.dec_of = np.full(max(T, 1), -1, np.int32)
            self.dsrc = np.zeros(1, np.int32)
            self.cand_lo = np.zeros(1, np.int64)
            self.cand = np.zeros(1, np.int64)
            self.fcls = np.zeros(max(self.nrow, 1), np.int64)
            self.fhs = np.zeros(max(self.nrow, 1))
            self.cashi = np.zeros(max(self.nrow, 1), np.uint8)
        self.fast_hold = int(d.get('fast_hold', 0))
        if not self.ms_inputs and self.fmode != 2:
            raise ValueError('kreal: Milestone I funding (fund mode 0 or 1) needs its inputs '
                             '(ms_inputs 1: fxt, dtype, hs0)')
        self.o_mat = NULL
        self.filled = 0
        self.fill_s = 0.0

    def __dealloc__(self):
        cdef int s
        if self.src != NULL:
            for s in range(self.nsrc):
                free(self.src[s].pv)
                free(self.src[s].pvc)
                free(self.src[s].pvd)
                free(self.src[s].has)
                free(self.src[s].lv)
                free(self.src[s].rc_lo)
                free(self.src[s].rc_p)
                free(self.src[s].rc_e)
                free(self.src[s].rc_v)
                free(self.src[s].dn_p)
                free(self.src[s].mt_lo)
                free(self.src[s].mt_p)
                free(self.src[s].dr_p)
                free(self.src[s].full)
            free(self.src)
        free(self.rsrc)
        free(self.cx)
        free(self.o_mat)
        free(self.sc.m)
        free(self.sc.used)

    def __reduce__(self):
        raise TypeError('WTab is path-level kernel state (contexts, books, the value table): '
                        'rebuild it from the path and tape (nalm_w1.path_tab), do not pickle it')

    def table_bytes(self):
        """Bytes of the value table allocated (pv, pvc, pvd, has, leg values)."""
        cdef int s
        cdef long long n = 0
        for s in range(self.nsrc):
            n += (self.T - self.src[s].m0) * (<long long>self.src[s].npkg * 25
                                              + <long long>self.src[s].nleg * 8)
        return n

    def reset_table(self):
        """Forget every value (a first run on the path again): the table's flags and the legs'
        flow cursors."""
        cdef int s, i
        cdef Src *S
        for s in range(self.nsrc):
            S = &self.src[s]
            memset(S.has, 0, (self.T - S.m0) * <long long>S.npkg)
            memset(S.pv, 0, (self.T - S.m0) * <long long>S.npkg * sizeof(double))
            memset(S.pvc, 0, (self.T - S.m0) * <long long>S.npkg * sizeof(double))
            memset(S.pvd, 0, (self.T - S.m0) * <long long>S.npkg * sizeof(double))
        for s in range(self.nsrc):
            S = &self.src[s]
            for i in range(S.nleg):
                self.cur[S.loff + i] = S.bk.cf_lo[i]
                self.curd[S.loff + i] = INT_MIN
        self.n_valued = 0

    def table_digest(self):
        """sha1 of the value table (per source: flags, pv, pvc, pvd, leg values; W15 checks)."""
        import hashlib
        cdef int s
        cdef Src *S
        cdef long long n, nl
        h = hashlib.sha1()
        for s in range(self.nsrc):
            S = &self.src[s]
            n = (self.T - S.m0) * <long long>S.npkg
            nl = (self.T - S.m0) * <long long>S.nleg
            h.update((<char *>S.has)[:n] if n else b'')
            h.update((<char *>S.pv)[:n * 8] if n else b'')
            h.update((<char *>S.pvc)[:n * 8] if n else b'')
            h.update((<char *>S.pvd)[:n * 8] if n else b'')
            h.update((<char *>S.lv)[:nl * 8] if nl else b'')
        return h.hexdigest()

    def pvc_of(self, long long g, int t):
        """Per-unit value of the cash part of global row g at month t (valued if needed)."""
        _val(self, g, t)
        return _pvg(self, g, t, 1)

    def cd_of(self, long long g, int t):
        """The derivative part's annuity cost of global row g at month t (checks)."""
        if not self.ms_inputs:
            raise ValueError('kreal.cd_of: the path table has no Milestone I funding inputs')
        return _cd(self, g, t)


cdef int _build_lists(WTab tb, int s) except -1:
    """The opening source's per-path lists (receipts by month, netting rows, maturities by
    month; see Src), once: a whole cohort of the source then reads them and the table's rows in
    place (N2's lists for the opening cohort).  Sources not month-major from month -1: none."""
    cdef Src *S = &tb.src[s]
    cdef BkC *b = &S.bk
    cdef int T = tb.T, p, m, lo_, hi_, mid
    cdef long long e, l, q, k, n
    cdef long long *pos
    if S.lists or S.rmaj or S.m0 != -1:
        return 0
    S.rc_lo = <long long *>calloc(T + 1, sizeof(long long))
    S.mt_lo = <long long *>calloc(T + 2, sizeof(long long))
    pos = <long long *>calloc(T + 1, sizeof(long long))
    if S.rc_lo == NULL or S.mt_lo == NULL or pos == NULL:
        free(pos)
        raise MemoryError()
    try:
        for p in range(S.npkg):
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                l = b.pk_leg[e]
                for q in range(S.rlo[l], S.rlo[l + 1]):
                    m = S.rm[q]
                    if 0 <= m < T:
                        S.rc_lo[m + 1] += 1
        for m in range(T):
            S.rc_lo[m + 1] += S.rc_lo[m]
            pos[m] = S.rc_lo[m]
        n = S.rc_lo[T]
        S.rc_p = <int *>malloc(max(n, 1) * sizeof(int))
        S.rc_e = <int *>malloc(max(n, 1) * sizeof(int))
        S.rc_v = <double *>malloc(max(n, 1) * sizeof(double))
        if S.rc_p == NULL or S.rc_e == NULL or S.rc_v == NULL:
            raise MemoryError()
        for p in range(S.npkg):             # rows ascending, entries ascending: k_pre's order
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                l = b.pk_leg[e]
                for q in range(S.rlo[l], S.rlo[l + 1]):
                    m = S.rm[q]
                    if 0 <= m < T:
                        k = pos[m]
                        S.rc_p[k] = p
                        S.rc_e[k] = <int>e
                        S.rc_v[k] = S.rv[q]
                        pos[m] = k + 1
        S.ndn = 0
        for p in range(S.npkg):
            if tb.net[S.roff + p] >= 0:
                S.ndn += 1
        S.dn_p = <int *>malloc(max(S.ndn, 1) * sizeof(int))
        if S.dn_p == NULL:
            raise MemoryError()
        k = 0
        for p in range(S.npkg):
            if tb.net[S.roff + p] >= 0:
                S.dn_p[k] = p
                k += 1
        # W15: rows with a derivative leg, ascending
        S.ndr = 0
        for p in range(S.npkg):
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                if tb.lder[S.loff + b.pk_leg[e]]:
                    S.ndr += 1
                    break
        S.dr_p = <int *>malloc(max(S.ndr, 1) * sizeof(int))
        if S.dr_p == NULL:
            raise MemoryError()
        k = 0
        for p in range(S.npkg):
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                if tb.lder[S.loff + b.pk_leg[e]]:
                    S.dr_p[k] = p
                    k += 1
                    break
        # maturity month: the first t in [0, T) with lp <= date[t + 1] (dates rise), T if none
        S.mt_p = <int *>malloc(max(S.npkg, 1) * sizeof(int))
        if S.mt_p == NULL:
            raise MemoryError()
        memset(pos, 0, (T + 1) * sizeof(long long))
        for p in range(S.npkg):
            lo_ = 0
            hi_ = T
            while lo_ < hi_:
                mid = (lo_ + hi_) // 2
                if tb.lp[S.roff + p] <= tb.date[mid + 1]:
                    hi_ = mid
                else:
                    lo_ = mid + 1
            S.mt_lo[lo_ + 1] += 1
        for m in range(T + 1):
            S.mt_lo[m + 1] += S.mt_lo[m]
            pos[m] = S.mt_lo[m]
        for p in range(S.npkg):
            lo_ = 0
            hi_ = T
            while lo_ < hi_:
                mid = (lo_ + hi_) // 2
                if tb.lp[S.roff + p] <= tb.date[mid + 1]:
                    hi_ = mid
                else:
                    lo_ = mid + 1
            S.mt_p[pos[lo_]] = p
            pos[lo_] += 1
    finally:
        free(pos)
    S.lists = 1
    return 0


def build_lists(WTab tb):
    """Build the opening sources' lists (per path, read only afterwards; set-up).  Returns
    the receipt entries listed."""
    cdef int s
    cdef long long n = 0
    for s in range(tb.nsrc):
        _build_lists(tb, s)
        if tb.src[s].lists:
            n += tb.src[s].rc_lo[tb.T]
    return n


cdef void _check_df(WTab tb) except *:
    cdef MarketContext mk = <MarketContext>tb.ctxs[0]
    cdef int c, day
    for c in range(mk.n_curves):
        for day in (0, 1, 30, 400, 3000):
            if DFDAY(<void *>mk, c, day, 0) != mk.df_day(c, day):
                raise ImportError('kreal: MarketContext vtable slot 16 is not df_day')
            if DF(<void *>mk, c, day / 365.0, 0) != mk.df_day(c, day):
                raise ImportError('kreal: MarketContext vtable slot 5 is not df')


cdef int _val_core(Src *S, CxC *mk, long long p, int ti, long long *cur, int *curd,
                   Scr *sc) noexcept nogil:
    """Per-unit values of row p of source S at table month ti (= t - m0) into the table: N2's
    ``_ensure_c`` (the leg kernel per leg from its cursor, then nstep's package conversion,
    statement for statement).  ``cur``/``curd``: the source's per-leg cursors (by local leg);
    discount factors through the scratch memo ``sc`` (df(c, day / 365), the double df_day
    keeps: the contexts' own memos are not touched, so threads can share contexts).  Returns
    1 if a fixing is missing, 2 if the package has more than 32 legs."""
    cdef int k, c, sd, date, err = 0
    cdef long long e, e0, e1, l, hi, ix = _ix(S, ti, p)
    cdef BkC *nb = &S.bk
    cdef double lvl[32]
    cdef double v, Prep, x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2, dfc
    date = mk.date
    sd = mk.spot_day
    Prep = _dfd_c(mk, mk.rep_curve, sd, sc)
    e0 = nb.pk_lo[p]
    e1 = nb.pk_lo[p + 1]
    if e1 - e0 > 32:
        return 2
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        if date < curd[l]:
            cur[l] = nb.cf_lo[l]
        curd[l] = date
        hi = nb.cf_lo[l + 1]
        while cur[l] < hi and nb.cf_date[cur[l]] <= date:
            cur[l] += 1
        lvl[e - e0] = _leg_value_c(nb, mk, l, cur[l], &err, sc)
    for e in range(e0, e1):
        l = nb.pk_leg[e]
        v = lvl[e - e0]
        if nb.lg_ccy[l] == mk.rep:
            x0 += nb.pk_ratio[e] * v
            x1 += nb.pk_cash_ratio[e] * v
            x2 += nb.pk_deriv_ratio[e] * v
            continue
        c = nb.lg_disc[l]
        dfc = _dfd_c(mk, c, sd, sc)
        w0 = nb.pk_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        w1 = nb.pk_cash_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        w2 = nb.pk_deriv_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        x0 += w0 * v
        x1 += w1 * v
        x2 += w2 * v
    S.pv[ix] = x0
    S.pvc[ix] = x1
    S.pvd[ix] = x2
    for e in range(e0, e1):
        S.lv[_lx(S, ti, nb.pk_leg[e])] = lvl[e - e0]
    S.has[ix] = 1
    return err


cdef int _val(WTab tb, long long g, int t) except -1:
    """Per-unit values of global row g at month t in the table (valued now if not there, on
    the run's thread: the table's cursors and scratch memo, which holds one month at a time)."""
    cdef int s = tb.rsrc[g], ti, err
    cdef Src *S = &tb.src[s]
    cdef long long p = g - S.roff, ix
    cdef double c0
    ti = t - S.m0
    if ti < 0 or t >= tb.T:
        raise IndexError(f'kreal: row {g} valued at month {t}, before its book exists ({S.m0})')
    ix = _ix(S, ti, p)
    if S.has[ix]:
        return 0
    c0 = _now()
    if tb.sc_t != t:
        _sc_clear(&tb.sc)
        tb.sc_t = t
    err = _val_core(S, &tb.cx[t + 1], p, ti, &tb.cur[S.loff], &tb.curd[S.loff], &tb.sc)
    tb.n_valued += 1
    tb.t_val += _now() - c0
    if err == 2:
        raise ValueError('kreal: more than 32 legs in a package')
    if err:
        raise ValueError(f'kreal: a fixing on or before the date is missing (row {g}, month {t})')
    return 0


cdef inline void _copy_row(Src *S, const Src *B, long long p, long long ti,
                           long long ix) noexcept nogil:
    """W15: row p's values at table month ti copied from the base table B (same book)."""
    cdef BkC *nb = &S.bk
    cdef long long e, lx
    S.pv[ix] = B.pv[ix]
    S.pvc[ix] = B.pvc[ix]
    S.pvd[ix] = B.pvd[ix]
    for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
        lx = _lx(S, ti, nb.pk_leg[e])
        S.lv[lx] = B.lv[lx]
    S.has[ix] = 1


cdef inline void _conv_row(Src *S, const Src *B, CxC *mk, long long p, long long ti,
                           long long ix, Scr *sc) noexcept nogil:
    """W15: row p at table month ti from the base table's leg values (its curves and fixings
    unchanged): ``_val_core``'s conversion to the reporting currency on this market (its quotes
    for the spot date), statement for statement."""
    cdef BkC *nb = &S.bk
    cdef long long e, l
    cdef int c, sd = mk.spot_day
    cdef double v, Prep, x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2, dfc
    Prep = _dfd_c(mk, mk.rep_curve, sd, sc)
    for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
        l = nb.pk_leg[e]
        v = B.lv[_lx(S, ti, l)]
        if nb.lg_ccy[l] == mk.rep:
            x0 += nb.pk_ratio[e] * v
            x1 += nb.pk_cash_ratio[e] * v
            x2 += nb.pk_deriv_ratio[e] * v
            continue
        c = nb.lg_disc[l]
        dfc = _dfd_c(mk, c, sd, sc)
        w0 = nb.pk_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        w1 = nb.pk_cash_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        w2 = nb.pk_deriv_ratio[e] * mk.fxq[nb.lg_ccy[l]] * Prep / dfc
        x0 += w0 * v
        x1 += w1 * v
        x2 += w2 * v
    S.pv[ix] = x0
    S.pvc[ix] = x1
    S.pvd[ix] = x2
    for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
        S.lv[_lx(S, ti, nb.pk_leg[e])] = B.lv[_lx(S, ti, nb.pk_leg[e])]
    S.has[ix] = 1


cdef long long _fill_src0(Src *S, CxC *cx, const double *w, const int *om, int t0, int t1,
                          long long *cur, int *curd, Scr *sc, int *err, const Src *B,
                          const unsigned char *cls, long long *nre) noexcept nogil:
    """Opening rows a run can hold (month -1: every row; later: rows with a weight, not matured
    before month t), months t0 .. t1 - 1 in order (the cursors move forward); discount factors in
    the thread's scratch memo, cleared after each month.  W15: with a base table B (same book,
    ``_reuse_classes``), a row the market change does not reach is copied from it (class 0) and
    a row reached only through FX is converted from its leg values there (class 1), where B has
    the row valued; every other row is valued."""
    cdef int t, r
    cdef long long n = 0, ix
    for t in range(t0, t1):
        for r in range(S.npkg):
            if t < 0 or (w[r] != 0.0 and om[r] >= t):
                ix = _ix(S, t - S.m0, r)
                if not S.has[ix]:
                    if B != NULL and cls[r] < 2 and B.has[ix]:
                        if cls[r] == 0:
                            _copy_row(S, B, r, t - S.m0, ix)
                            nre[0] += 1
                        else:
                            _conv_row(S, B, &cx[t + 1], r, t - S.m0, ix, sc)
                            nre[1] += 1
                    else:
                        err[0] |= _val_core(S, &cx[t + 1], r, t - S.m0, cur, curd, sc)
                    n += 1
        _sc_clear(sc)
    return n


def _fill_range(WTab tb, int t0, int t1, WTab base=None, cls=None):
    """One thread's share of fill_open: months t0 .. t1 - 1 without the GIL, own cursors and
    scratch memo (the contexts are read only); W15: ``base`` and ``cls`` as ``_fill_src0``."""
    cdef Src *S = &tb.src[0]
    cdef const Src *B = NULL
    cdef const unsigned char[::1] cv
    cdef const unsigned char *cp = NULL
    cdef long long[::1] cur = np.array([S.bk.cf_lo[i] for i in range(S.nleg)] or [0], np.int64)
    cdef int[::1] curd = np.full(max(S.nleg, 1), INT_MIN, np.int32)
    cdef long long nval = 0
    cdef long long nre[2]
    cdef int err = 0
    cdef Scr sc
    nre[0] = 0
    nre[1] = 0
    if base is not None and cls is not None:
        B = &base.src[0]
        cv = cls
        cp = &cv[0]
    sc.m = <double *>calloc(tb.memo_n, sizeof(double))
    sc.used = <long long *>malloc(tb.memo_n * sizeof(long long))
    sc.nused = 0
    if sc.m == NULL or sc.used == NULL:
        free(sc.m)
        free(sc.used)
        raise MemoryError()
    with nogil:
        nval = _fill_src0(S, tb.cx, &tb.wopen[0], tb.o_mat, t0, t1, &cur[0], &curd[0], &sc, &err,
                          B, cp, nre)
    free(sc.m)
    free(sc.used)
    return nval, err, nre[0], nre[1]


def _reuse_classes(WTab tb, WTab base, int t_from):
    """W15: per opening row, what a fill from month ``t_from`` on this table can take from the
    table ``base`` (another market on the same book): 0 copy (none of the row's curves,
    fixings or conversion inputs differ), 1 convert from the base's leg values (only its
    conversion differs: the reporting curve or the quote of a leg's currency), 2 value.  The
    markets are compared bit for bit at the nodes the fill reads (t_from + 1 ..): each role's
    zero rates (a spread role also through its base curve), each currency's quote, the fixing
    table.  None: no reuse (not the same book and grid, or a market made of contexts)."""
    cdef Src *S = &tb.src[0]
    cdef Src *B = &base.src[0]
    cdef NMarket m, q
    cdef int n0 = t_from + 1, i, c, k, R, K, G, lc
    cdef long long p, e, l, f
    cdef unsigned char rc[64]
    cdef unsigned char kc[16]
    cdef unsigned char fixc, full, conv
    if base is tb or tb.market is None or base.market is None:
        return None
    if (tb.T != base.T or tb.nsrc != base.nsrc or tb.nrow != base.nrow or tb.nleg != base.nleg
            or len(tb.books) != len(base.books)
            or any(a is not b for a, b in zip(tb.books, base.books))
            or S.m0 != -1 or B.m0 != -1 or S.rmaj != B.rmaj
            or not np.array_equal(np.asarray(tb.date), np.asarray(base.date))):
        return None
    m = <NMarket>tb.market
    q = <NMarket>base.market
    R, K, G = m.R, m.K, m.G
    if (q.R != R or q.K != K or q.G != G or q.N != m.N or R > 64 or K > 16 or m.rep != q.rep
            or m.interp != q.interp or m.memo_days != q.memo_days
            or not np.array_equal(m.keep[2], q.keep[2])
            or not np.array_equal(m.keep[3], q.keep[3]) or not np.array_equal(m.keep[4], q.keep[4])
            or not np.array_equal(m.keep[5], q.keep[5]) or not np.array_equal(m.keep[6], q.keep[6])
            or not np.array_equal(m.keep[7], q.keep[7]) or not np.array_equal(m.keep[8], q.keep[8])
            or not np.array_equal(m.keep[9], q.keep[9])):
        return None
    for c in range(R):
        rc[c] = 0
        for i in range(n0, m.N):
            if memcmp(m.z + (<long long>i * R + c) * G, q.z + (<long long>i * R + c) * G,
                      G * sizeof(double)) != 0:
                rc[c] = 1
                break
    for c in range(R):
        if m.ni.kind[c] == 2 and rc[m.ni.base[c]]:
            rc[c] = 1
    for k in range(K):
        kc[k] = 0
        for i in range(n0, m.N):
            if memcmp(&m.fxq[i * K + k], &q.fxq[i * K + k], sizeof(double)) != 0:
                kc[k] = 1
                break
    fixc = 0
    if m.fix != q.fix:
        fa, fb = m.keep[10], q.keep[10]
        if (fa is None) != (fb is None) or m.fix_base != q.fix_base or (
                fa is not None and (fa.shape != fb.shape or fa.tobytes() != fb.tobytes())):
            fixc = 1
    cls = np.empty(S.npkg, np.uint8)
    cdef unsigned char[::1] cv = cls
    cdef BkC *nb = &S.bk
    for p in range(S.npkg):
        full = 0
        conv = 0
        for e in range(nb.pk_lo[p], nb.pk_lo[p + 1]):
            l = nb.pk_leg[e]
            if rc[nb.lg_disc[l]] or (nb.lg_proj[l] >= 0 and rc[nb.lg_proj[l]]):
                full = 1
            if fixc:
                for f in range(nb.cf_lo[l], nb.cf_lo[l + 1]):
                    if nb.cf_kind[f] != FIXED:
                        full = 1
                        break
            lc = nb.lg_ccy[l]
            if lc != m.rep and (rc[m.rep_curve] or kc[lc]):
                conv = 1
        cv[p] = 2 if full else (1 if conv else 0)
    return cls


cdef int _omat(WTab tb) except -1:
    """Maturity month of each opening row: the first t with last payment <= date[t + 1] (T if
    none); dates rise with t."""
    cdef Src *S = &tb.src[0]
    cdef int r, lo_, hi_, mid, T = tb.T
    if tb.o_mat != NULL:
        return 0
    tb.o_mat = <int *>malloc(max(S.npkg, 1) * sizeof(int))
    for r in range(S.npkg):
        lo_ = 0
        hi_ = T
        while lo_ < hi_:
            mid = (lo_ + hi_) // 2
            if tb.lp[S.roff + r] <= tb.date[mid + 1]:
                hi_ = mid
            else:
                lo_ = mid + 1
        tb.o_mat[r] = lo_
    return 0


def fill_need(WTab tb):
    """Row-months the opening fill values, per month t = -1 .. T - 1."""
    cdef int t, r, k
    cdef Src *S = &tb.src[0]
    _omat(tb)
    out = []
    for t in range(-1, tb.T):
        if t < 0:
            out.append(S.npkg)
            continue
        k = 0
        for r in range(S.npkg):
            if tb.wopen[r] != 0.0 and tb.o_mat[r] >= t:
                k += 1
        out.append(k)
    return out


def fill_open(WTab tb, int nthreads=1, int t_from=-1, WTab base=None):
    """N2's table fill on the real-state table: value every opening row a run can hold, for
    months -1 .. T - 1, into the table before the first run, in ``nthreads`` threads that split
    the months (balanced by row count; each thread its own cursors and scratch memo, the GIL
    released).  The same values as the runs' lazy valuation.  A Scaled opening only (the rows a
    run can hold follow from the weights).  ``t_from`` (W14): months t_from .. T - 1 only (a
    forward valuation from month t_from).  W15: ``base``, a table of another market on the same
    book (its opening values filled): rows the market change does not reach are copied from it,
    rows it reaches only through FX converted from its leg values (``_reuse_classes``; the same
    values as valuing them).  Returns the row-months filled."""
    import threading, time
    cdef int t, k, T = tb.T
    if tb.op_kind != 0:
        raise ValueError('kreal.fill_open: a Scaled opening only (opening weights)')
    if not -1 <= t_from < T:
        raise ValueError(f'kreal.fill_open: t_from {t_from}')
    t0_ = time.perf_counter()
    need = fill_need(tb)
    for t in range(-1, t_from):
        need[t + 1] = 0
    tot = float(sum(need))
    cuts = [t_from]
    acc = 0.0
    k = 1
    for t in range(t_from, T):
        acc += need[t + 1]
        if k < nthreads and acc >= tot * k / nthreads:
            cuts.append(t + 1)
            k += 1
    cuts.append(T)
    cls = None if base is None else _reuse_classes(tb, base, t_from)
    if nthreads <= 1:
        out = [_fill_range(tb, t_from, T, base, cls)]
    else:
        out = [None] * (len(cuts) - 1)

        def work(i):
            out[i] = _fill_range(tb, cuts[i], cuts[i + 1], base, cls)
        th = [threading.Thread(target=work, args=(i,)) for i in range(len(cuts) - 1)]
        for x in th:
            x.start()
        for x in th:
            x.join()
    nv = sum(o[0] for o in out)
    err = max(o[1] for o in out)
    tb.n_copied += sum(o[2] for o in out)
    tb.n_conv += sum(o[3] for o in out)
    tb.n_valued += nv
    tb.filled = T + 1
    tb.fill_s = time.perf_counter() - t0_
    if err & 2:
        raise ValueError('kreal.fill_open: more than 32 legs in a package')
    if err:
        raise ValueError('kreal.fill_open: a fixing on or before a date is missing')
    return nv


cdef inline long long _ix(const Src *S, long long ti, long long p) noexcept nogil:
    """Index of row p at table month ti (= t - m0): month-major (the opening, the tape's
    cohorts: a month's rows contiguous) or row-major (the simple policy's pools: a bought row's
    months contiguous, the rows never bought not touched)."""
    if S.rmaj:
        return p * S.nt + ti
    return ti * <long long>S.npkg + p


cdef inline long long _lx(const Src *S, long long ti, long long l) noexcept nogil:
    if S.rmaj:
        return l * S.nt + ti
    return ti * <long long>S.nleg + l


cdef inline double _pvg(WTab tb, long long g, int t, int which) noexcept:
    cdef Src *S = &tb.src[tb.rsrc[g]]
    cdef long long ix = _ix(S, t - S.m0, g - S.roff)
    if which == 0:
        return S.pv[ix]
    if which == 1:
        return S.pvc[ix]
    return S.pvd[ix]


cdef inline double _pvq(WTab tb, long long g, int t, int which) noexcept:
    """The table's value if the row is valued at month t, else 0.0 (rows not held)."""
    cdef Src *S = &tb.src[tb.rsrc[g]]
    cdef long long ix
    if t < S.m0:
        return 0.0
    ix = _ix(S, t - S.m0, g - S.roff)
    if not S.has[ix]:
        return 0.0
    if which == 0:
        return S.pv[ix]
    if which == 1:
        return S.pvc[ix]
    return S.pvd[ix]


cdef inline int _valq(WTab tb, long long g, int t) except -1:
    """_val with the table's flag read inline (a row valued already: no call)."""
    cdef Src *S = &tb.src[tb.rsrc[g]]
    if t >= S.m0 and t < tb.T and S.has[_ix(S, t - S.m0, g - S.roff)]:
        return 0
    return _val(tb, g, t)


cdef inline double _hrate(WTab tb, long long g, int t, int sales) noexcept:
    """Haircut rate of row g at month t (Milestone I ``haircut_rates``: the step's table by
    rule pattern and months held, the holding-period clock from the row's origin)."""
    cdef long long pid = tb.hpsal[g] if sales else tb.hprec[g]
    cdef long long org, born, held, hi
    if not tb.hc_on or pid < 0:
        return 0.0
    org = tb.org0[g]
    if org >= MERGE_BASE:
        born = org - MERGE_BASE - 1
    elif org >= FLOW_BASE:
        born = org - FLOW_BASE - 1
    else:
        born = org - 1
    if org > 0:
        held = t - born
    elif tb.hc_run:
        held = t - tb.v0 + 1
    else:
        held = tb.hc_pre
    if held == tb.hc_pre:
        hi = tb.hc_G - 1
    elif tb.hc_lo <= held <= tb.hc_hi:
        hi = held - tb.hc_lo
    else:
        return -1.0
    return tb.htab[pid * tb.hc_G + hi]


cdef double _cd(WTab tb, long long g, int t) noexcept:
    """``portfoliolib.decision.deriv_annuity_cost`` of row g at month t (the half-spread cost of
    trading one unit of the package's derivative part), statement for statement per package."""
    cdef int s = tb.rsrc[g], ty = <int>tb.dtype[g], lc, c, date, k, C = tb.C
    cdef Src *S = &tb.src[s]
    cdef BkC *b = &S.bk
    cdef long long p = g - S.roff, e, l, q
    cdef CxC *mk = &tb.cx[t + 1]
    cdef double irs = 0.0, xp = 0.0, xr = 0.0, fr = 0.0, fa = 0.0, ratio, fxl, ann, dlv, df, w
    cdef double acc, nom
    cdef int hasfix, hasflt, paid
    if not tb.hasderp[g]:
        return 0.0
    date = mk.date
    for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
        l = b.pk_leg[e]
        if not tb.lder[S.loff + l]:
            continue
        ratio = fabs(b.pk_ratio[e])
        lc = b.lccy[l]
        c = b.lg_disc[l]
        fxl = tb.fxt[(t + 1) * C + lc]
        ann = 0.0
        dlv = 0.0
        hasfix = 0
        hasflt = 0
        paid = 0
        for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
            if b.cf_date[q] <= date:
                continue
            df = _cdf(mk, c, (b.cf_date[q] - date) / 365.0)
            w = fxl * ratio * df
            acc = b.cf_accrual_period[q]
            nom = b.cf_nominal[q]
            ann += fabs(acc * nom) * w if acc != 0.0 else 0.0
            dlv += fabs(b.cf_amount[q]) * w if b.cf_kind[q] == FIXED else 0.0
            if b.cf_kind[q] == FIXED:
                hasfix = 1
            if b.cf_kind[q] == FLOAT:
                hasflt = 1
            if nom < 0.0:
                paid = 1
        if ty == D_IRS and hasfix and ann > 0:
            if ann > irs:
                irs = ann
        if ty == D_XCCY and hasflt:
            if paid:
                if ann > xp:
                    xp = ann
            elif ann > xr:
                xr = ann
        if ty == D_FXFWD:
            if lc == 0 and dlv > fr:
                fr = dlv
            if dlv > fa:
                fa = dlv
    if ty == D_FXFWD:
        return tb.fx_cost * (fr if fr > 0 else fa)
    if ty == D_XCCY:
        return tb.xccy_bp * 1e-4 * (xp if xp > 0 else xr)
    if ty == D_IRS:
        return tb.swap_bp * 1e-4 * irs
    return 0.0


# ------------------------------------------------------------------ one run's book

cdef class WBook:
    """One run's book (kernel-owned state): the cohort registry, units and encumbered units
    after every month, the cohort order, the month's trades and results."""

    def __cinit__(self, WTab tb, long long path=0, double key=0.0):
        cdef int T
        if tb is None:
            raise ValueError('WBook: the path table is None: an exported or compiled model '
                             'needs the path registry attached before an item is made '
                             '(w0alm.attach)')
        T = tb.T
        self.tb = tb
        self.owner = key
        self.owner_p = path
        self.opened = 0
        self.w_month = -1
        self.xg = <double *>calloc(T * 16, sizeof(double))
        self.last = -2
        self.T, self.C, self.NS = tb.T, tb.C, tb.NS
        self.capc = 64
        self.coh = <Coh *>calloc(self.capc, sizeof(Coh))
        self.ncoh = 0
        self.reg_lo = <int *>calloc(T + 1, sizeof(int))
        self.capord = 1024
        self.ordv = <int *>malloc(self.capord * sizeof(int))
        self.nord = 0
        self.ord_lo = <long long *>calloc(T + 1, sizeof(long long))
        self.ord_n = <int *>calloc(T + 1, sizeof(int))
        self.captr = 256
        self.tr_ci = <int *>malloc(self.captr * sizeof(int))
        self.tr_dq = <double **>malloc(self.captr * sizeof(double *))
        self.tr_new = <unsigned char *>malloc(self.captr)
        self.ntr = 0
        self.tr_lo = <long long *>calloc(T + 1, sizeof(long long))
        self.tr_n = <int *>calloc(T + 1, sizeof(int))
        self.capblk = 1024
        self.blk = <double **>malloc(self.capblk * sizeof(double *))
        self.nblk = 0
        self.rec = <double *>calloc(T * tb.C, sizeof(double))
        self.lost = <double *>calloc(T * tb.C, sizeof(double))
        self.tcs = <double *>calloc(T * tb.C, sizeof(double))
        self.conv = <double *>calloc(T * tb.C, sizeof(double))
        self.hl = <double *>calloc(T * tb.C, sizeof(double))
        self.mtm_pre = <double *>calloc(T * tb.NS, sizeof(double))
        self.mtm_post = <double *>calloc(T * tb.NS, sizeof(double))
        self.vpre = <double *>calloc(T, sizeof(double))
        self.mv = <double *>calloc(T, sizeof(double))
        self.raised = <double *>calloc(T, sizeof(double))
        self.fcost = <double *>calloc(T, sizeof(double))
        self.kind = <int *>calloc(T, sizeof(int))
        self.mtm0 = <double *>calloc(tb.NS, sizeof(double))
        self.ns = 0
        self.s1 = NULL
        self.s2 = NULL
        self.s3 = NULL
        self.s4 = NULL
        self.fidx = NULL
        self.held_months = 0
        self.nblk_bytes = 0
        self.pre_t = -2
        self.plan_t = -2
        self.tm[0] = 0.0
        self.tm[1] = 0.0
        self.tm[2] = 0.0
        self.tm[3] = 0.0

    def __dealloc__(self):
        cdef long long i
        if self.coh == NULL:
            return
        for i in range(self.nblk):
            free(self.blk[i])
        free(self.blk)
        free(self.coh)
        free(self.reg_lo)
        free(self.ordv)
        free(self.ord_lo)
        free(self.ord_n)
        free(self.tr_ci)
        free(self.tr_dq)
        free(self.tr_new)
        free(self.tr_lo)
        free(self.tr_n)
        free(self.rec); free(self.lost); free(self.tcs); free(self.conv); free(self.hl)
        free(self.mtm_pre); free(self.mtm_post); free(self.vpre); free(self.mv)
        free(self.raised); free(self.fcost); free(self.kind); free(self.mtm0); free(self.xg)
        free(self.s1); free(self.s2); free(self.s3); free(self.s4); free(self.fidx)

    def __reduce__(self):
        raise TypeError('WBook is one run\'s kernel state: a new item makes a new book; it is '
                        'not pickled')

    def parts(self):
        """Seconds by part of this book's months (valuation excluded; the table's valuation
        seconds are ``tb.t_val``, shared by the runs on the path)."""
        return dict(receipts_margin=self.tm[0], decisions_funding=self.tm[1],
                    book_update=self.tm[2])

    def nbytes(self):
        """Bytes this book allocated (units, encumbrance, trades, cohort tables, month records)."""
        cdef long long i, n = 0
        for i in range(self.ncoh):
            n += self.coh[i].n * 4 + 2 * (self.T + 1) * 8
        n += self.nblk_bytes
        n += self.capord * 4 + self.captr * 17 + (self.T + 1) * 40
        n += self.T * (self.C * 5 + self.NS * 2 + 5) * 8
        return n

    def order(self, int t):
        """Cohort ids after month t (dict order)."""
        return [self.coh[self.ordv[self.ord_lo[t + 1] + j]].id for j in range(self.ord_n[t + 1])]

    def units(self, int t):
        """{cohort id: units after month t} (copies; checks)."""
        out = {}
        cdef int j, ci, r
        for j in range(self.ord_n[t + 1]):
            ci = self.ordv[self.ord_lo[t + 1] + j]
            out[self.coh[ci].id] = np.array([self.coh[ci].u[t + 1][r] for r in range(self.coh[ci].n)])
        return out

    def trades(self, int t):
        """Month t's trades (checks): [(cohort id, dq, new flag, cash [C], lost [C])]."""
        cdef int j, r, k
        cdef long long q
        cdef double cs[16]
        cdef double ls[16]
        out = []
        for j in range(self.tr_n[t]):
            q = self.tr_lo[t] + j
            ci = self.tr_ci[q]
            _trade_cash(self, ci, self.tr_dq[q], t, not self.tr_new[q], self.tr_new[q] == 1, cs, ls)
            out.append((self.coh[ci].id,
                        np.array([self.tr_dq[q][r] for r in range(self.coh[ci].n)]),
                        int(self.tr_new[q]), [cs[k] for k in range(self.C)],
                        [ls[k] for k in range(self.C)]))
        return out

    def enc(self, int t):
        out = {}
        cdef int j, ci, r
        for j in range(self.ord_n[t + 1]):
            ci = self.ordv[self.ord_lo[t + 1] + j]
            if self.coh[ci].e[t + 1] != NULL:
                out[self.coh[ci].id] = np.array([self.coh[ci].e[t + 1][r] for r in range(self.coh[ci].n)])
        return out


cdef double *_alloc(WBook bk, long long n) except NULL:
    cdef double *x = <double *>calloc(max(n, 1), sizeof(double))
    if x == NULL:
        raise MemoryError()
    if bk.nblk == bk.capblk:
        bk.capblk *= 2
        bk.blk = <double **>realloc(bk.blk, bk.capblk * sizeof(double *))
    bk.blk[bk.nblk] = x
    bk.nblk += 1
    bk.nblk_bytes += max(n, 1) * 8
    return x


cdef double *_allocw(WBook bk, long long n) except NULL:
    """_alloc for a block the caller writes in full (not zeroed)."""
    cdef double *x = <double *>malloc(max(n, 1) * sizeof(double))
    if x == NULL:
        raise MemoryError()
    if bk.nblk == bk.capblk:
        bk.capblk *= 2
        bk.blk = <double **>realloc(bk.blk, bk.capblk * sizeof(double *))
    bk.blk[bk.nblk] = x
    bk.nblk += 1
    bk.nblk_bytes += max(n, 1) * 8
    return x


cdef int _scratch(WBook bk, long long n) except -1:
    if n <= bk.ns:
        return 0
    n = max(n, 2 * bk.ns, 1024)
    free(bk.s1); free(bk.s2); free(bk.s3); free(bk.s4); free(bk.fidx)
    bk.s1 = <double *>malloc(n * sizeof(double))
    bk.s2 = <double *>malloc(n * sizeof(double))
    bk.s3 = <double *>malloc(n * sizeof(double))
    bk.s4 = <double *>malloc(n * sizeof(double))
    bk.fidx = <int *>malloc(n * 3 * sizeof(int))
    bk.ns = n
    return 0


cdef int _new_coh(WBook bk, long long cid, int n, int born) except -1:
    """A registry entry (rows to be set by the caller)."""
    cdef Coh *c
    if bk.ncoh == bk.capc:
        bk.capc *= 2
        bk.coh = <Coh *>realloc(bk.coh, bk.capc * sizeof(Coh))
    c = &bk.coh[bk.ncoh]
    c.id = cid
    c.n = n
    c.born = born
    c.hasder = 0
    c.ws = -1
    c.vd_t = INT_MIN
    c.vd_u = NULL
    c.nz_t = INT_MIN
    c.nz_u = NULL
    c.nz = 0
    c.g = <int *>_alloc(bk, (n + 1) // 2 + 1)
    c.u = <double **>_alloc(bk, bk.T + 1)
    c.e = <double **>_alloc(bk, bk.T + 1)
    bk.ncoh += 1
    _scratch(bk, n)
    return bk.ncoh - 1


cdef void _set_hasder(WBook bk, int ci) noexcept:
    cdef WTab tb = bk.tb
    cdef Coh *c = &bk.coh[ci]
    cdef int r, s
    cdef long long g, e
    cdef Src *S
    c.hasder = 0
    for r in range(c.n):
        g = c.g[r]
        s = tb.rsrc[g]
        S = &tb.src[s]
        for e in range(S.bk.pk_lo[g - S.roff], S.bk.pk_lo[g - S.roff + 1]):
            if tb.lder[S.loff + S.bk.pk_leg[e]]:
                c.hasder = 1
                return


cdef inline int _on(WBook bk, int t) noexcept:
    """Cohorts held after month t (t = -1: the opening)."""
    return bk.ord_n[t + 1]


cdef inline int _oc(WBook bk, int t, int j) noexcept:
    return bk.ordv[bk.ord_lo[t + 1] + j]


cdef void _ord_begin(WBook bk, int t) noexcept:
    """Start writing the order after month t (right after month t - 1's)."""
    if t < 0:
        bk.ord_lo[0] = 0
        bk.nord = 0
    else:
        bk.ord_lo[t + 1] = bk.ord_lo[t] + bk.ord_n[t]
        bk.nord = bk.ord_lo[t + 1]
    bk.ord_n[t + 1] = 0


cdef void _ord_push(WBook bk, int t, int ci) noexcept:
    if bk.nord == bk.capord:
        bk.capord *= 2
        bk.ordv = <int *>realloc(bk.ordv, bk.capord * sizeof(int))
    bk.ordv[bk.nord] = ci
    bk.nord += 1
    bk.ord_n[t + 1] += 1


cdef void _tr_begin(WBook bk, int t) noexcept:
    bk.tr_lo[t] = bk.tr_lo[t - 1] + bk.tr_n[t - 1] if t > 0 else 0
    bk.ntr = bk.tr_lo[t]
    bk.tr_n[t] = 0


cdef long long _tr_push(WBook bk, int t, int ci, double *dq, int new) noexcept:
    if bk.ntr == bk.captr:
        bk.captr *= 2
        bk.tr_ci = <int *>realloc(bk.tr_ci, bk.captr * sizeof(int))
        bk.tr_dq = <double **>realloc(bk.tr_dq, bk.captr * sizeof(double *))
        bk.tr_new = <unsigned char *>realloc(bk.tr_new, bk.captr)
    bk.tr_ci[bk.ntr] = ci
    bk.tr_dq[bk.ntr] = dq
    bk.tr_new[bk.ntr] = new
    bk.ntr += 1
    bk.tr_n[t] += 1
    return bk.ntr - 1


cdef int _owned(WBook bk, long long path, double key) except -1:
    if bk is None:
        raise ValueError('kreal: no kernel book (the Space is not an item, or its book '
                         'Reference is None)')
    if bk.owner != key or bk.owner_p != path:
        raise RuntimeError(f'kreal: this kernel book belongs to the item {(bk.owner_p, bk.owner)!r}, '
                           f'not to {(path, key)!r}: two items cannot share one book (a copied or '
                           'reassigned book Reference); each item (path, key) makes its own')
    return 0


cdef inline int _chk(WBook bk, long long path, double key, int t) except -1:
    if bk is None or bk.owner != key or bk.owner_p != path:
        return _owned(bk, path, key)
    if <unsigned int>t >= <unsigned int>bk.T:
        raise IndexError(f'kreal: month {t} outside [0, {bk.T})')
    return 0


cdef int _gather(WBook bk, int ci, int t, int which, double *out) except -1:
    """Per-unit values of the cohort's rows at month t, contiguous (rows not valued: 0.0)."""
    cdef WTab tb = bk.tb
    cdef Coh *c = &bk.coh[ci]
    cdef int r
    for r in range(c.n):
        out[r] = _pvq(tb, c.g[r], t, which)
    return 0


cdef inline const double *_vrow(WBook bk, int ci, int t, int which, double *out) except NULL:
    """_gather's values: a whole opening cohort's row of the table in place (the same values:
    the table holds 0.0 where a row is not valued), else gathered into ``out``."""
    cdef Coh *c = &bk.coh[ci]
    cdef Src *S
    cdef long long ix
    if c.ws >= 0:
        S = &bk.tb.src[c.ws]
        ix = _ix(S, t - S.m0, 0)
        if which == 0:
            return &S.pv[ix]
        if which == 1:
            return &S.pvc[ix]
        return &S.pvd[ix]
    _gather(bk, ci, t, which, out)
    return out


cdef inline int _full(Src *S, int t) noexcept:
    """1 if every row of the whole opening source S that a run can hold at month t is valued
    at t: the rows not matured before t (maturity month >= t, the path's lists), the only rows
    with units after t - 1 or after t's trades (k_close zeroes a row in its maturity month).
    The table's flags once set stay set, so the answer 1 is kept."""
    cdef int ti = t - S.m0
    cdef long long q
    cdef const unsigned char *hs
    if S.full[ti]:
        return 1
    hs = &S.has[_ix(S, ti, 0)]
    for q in range(S.mt_lo[t], S.mt_lo[S.nt]):
        if not hs[S.mt_p[q]]:
            return 0
    S.full[ti] = 1
    return 1


cdef int _whole(WBook bk, int ci, int s) except -1:
    """Mark cohort ci as the whole opening source s when its lists are built."""
    cdef WTab tb = bk.tb
    _build_lists(tb, s)
    if tb.src[s].lists:
        bk.coh[ci].ws = s
    return 0


# ------------------------------------------------------------------ opening

cpdef int k_open(WBook bk, long long path, double key, double target, double cash0) except -1:
    """The opening carry (step.opening_carry): Scaled -- the opening book valued at month -1,
    units w * ((target - cash) / (w @ pv)); Position -- the tape's cohorts, units and
    encumbered units (min(enc, max(q, 0))).  Derivative MTM per netting set and the opening
    holdings' value.  Resets the run."""
    _owned(bk, path, key)
    cdef WTab tb = bk.tb
    cdef int ci, r, n, j, NS = bk.NS, s
    cdef long long g, nn, k
    cdef double scale, x
    cdef double *u
    cdef double *e
    cdef double mt[16]
    cdef Src *S
    cdef Coh *c
    bk.ncoh = 0
    bk.opened = 1
    bk.pre_t = -1
    bk.plan_t = -1
    bk.last = -1
    bk.held_months = 0
    _ord_begin(bk, -1)
    for j in range(NS):
        bk.mtm0[j] = 0.0
    if tb.op_kind == 0:
        S = &tb.src[0]
        n = S.npkg
        ci = _new_coh(bk, 0, n, -1)
        c = &bk.coh[ci]
        for r in range(n):
            c.g[r] = <int>(S.roff + r)
            _valq(tb, S.roff + r, -1)
        _set_hasder(bk, ci)
        _whole(bk, ci, 0)
        scale = (target - cash0) / _dot(n, &tb.wopen[0], _vrow(bk, ci, -1, 0, bk.s1))
        u = _alloc(bk, n)
        for r in range(n):
            u[r] = tb.wopen[r] * scale
        c.u[0] = u
        _ord_push(bk, -1, ci)
    else:
        for j in range(len(tb.op_id)):
            s = tb.op_src[j]
            S = &tb.src[s]
            n = S.npkg
            ci = _new_coh(bk, tb.op_id[j], n, -1)
            c = &bk.coh[ci]
            for r in range(n):
                c.g[r] = <int>(S.roff + r)
                _valq(tb, S.roff + r, -1)
            _set_hasder(bk, ci)
            _whole(bk, ci, s)
            u = _alloc(bk, n)
            k = tb.op_ulo[j]
            for r in range(n):
                u[r] = tb.op_u[k + r]
            c.u[0] = u
            if tb.op_hase[j]:
                e = _alloc(bk, n)
                for r in range(n):
                    x = u[r] if u[r] > 0.0 else 0.0
                    e[r] = tb.op_e[k + r] if tb.op_e[k + r] < x else x
                c.e[0] = e
            _ord_push(bk, -1, ci)
    bk.vopen_mv = 0.0
    for j in range(_on(bk, -1)):
        ci = _oc(bk, -1, j)
        c = &bk.coh[ci]
        for r in range(NS):
            mt[r] = 0.0
        for r in range(c.n):
            g = c.g[r]
            nn = tb.net[g]
            if nn >= 0 and c.u[0][r] != 0.0:
                mt[nn] += c.u[0][r] * _pvg(tb, g, -1, 2)
        for r in range(NS):
            bk.mtm0[r] = bk.mtm0[r] + mt[r]
        bk.vopen_mv = bk.vopen_mv + _dot(c.n, c.u[0], _vrow(bk, ci, -1, 0, bk.s1))
    bk.reg_lo[0] = bk.ncoh
    bk.cash0 = cash0
    return 0


cpdef int k_open_from(WBook bk, long long path, double key, WBook src, int v,
                      double lam) except -1:
    """W14: start this run at month v from the state of the run ``src`` after its month v - 1
    (a forward valuation: the outer run's book held at v), every cohort's units (and encumbered
    units) times ``lam`` (the trial's scale; 1.0 copies the bits), the cohort order and ids, and
    the simple policy's target shares and tenors.  The table may be another path's (a stressed
    market from v) but must hold the same source books (rows), checked.  Cash and collateral
    after month v - 1 are Cells' state: the run's Cells read them scaled the same way.  Months
    before v are not this run's (reading them raises in the Cells; the kernel holds nothing)."""
    _owned(bk, path, key)
    cdef WTab tb = bk.tb
    cdef WTab ts
    cdef int j, ci, si, r, n, s
    cdef double *u
    cdef double *e
    cdef double x
    cdef Coh *c
    cdef Coh *d
    if src is None or src is bk:
        raise ValueError('kreal.k_open_from: the source run book is None or this book')
    ts = src.tb
    if not 1 <= v < bk.T or src.last < v - 1:
        raise ValueError(f'kreal.k_open_from: month {v}: the source run must have closed month '
                         f'{v - 1} (it closed {src.last})')
    if ts is not tb:
        if ts.nsrc != tb.nsrc or ts.nrow != tb.nrow or ts.T != tb.T or ts.C != tb.C:
            raise ValueError('kreal.k_open_from: the source run\'s table holds other books')
        for s in range(tb.nsrc):
            if ts.books[s] is not tb.books[s] or ts.src[s].roff != tb.src[s].roff:
                raise ValueError('kreal.k_open_from: the source run\'s table holds other books '
                                 '(the same book item is needed: rows are global)')
    if tb.op_kind != 0 or ts.op_kind != 0:
        raise ValueError('kreal.k_open_from: the simple policy\'s tables only')
    bk.ncoh = 0
    bk.opened = 1
    bk.held_months = 0
    for j in range(bk.NS):
        bk.mtm0[j] = 0.0
    bk.ord_lo[v] = 0
    bk.ord_n[v] = 0
    bk.nord = 0
    for j in range(src.ord_n[v]):
        si = src.ordv[src.ord_lo[v] + j]
        d = &src.coh[si]
        n = d.n
        ci = _new_coh(bk, d.id, n, d.born)
        c = &bk.coh[ci]
        for r in range(n):
            c.g[r] = d.g[r]
        c.hasder = d.hasder
        if d.ws >= 0:
            _whole(bk, ci, d.ws)
        u = _alloc(bk, n)
        for r in range(n):
            u[r] = d.u[v][r] * lam
        c.u[v] = u
        if d.e[v] != NULL:
            e = _alloc(bk, n)
            for r in range(n):
                x = u[r] if u[r] > 0.0 else 0.0
                e[r] = d.e[v][r] * lam
                if e[r] > x:
                    e[r] = x
            c.e[v] = e
        if bk.nord == bk.capord:
            bk.capord *= 2
            bk.ordv = <int *>realloc(bk.ordv, bk.capord * sizeof(int))
        bk.ordv[bk.nord] = ci
        bk.nord += 1
        bk.ord_n[v] += 1
    bk.reg_lo[v] = bk.ncoh
    for j in range(16):
        bk.w[j] = src.w[j]
        bk.tau[j] = src.tau[j]
    bk.w_month = src.w_month
    bk.tr_lo[v - 1] = 0
    bk.tr_n[v - 1] = 0
    bk.last = v - 1
    bk.pre_t = v - 1
    bk.plan_t = v - 1
    bk.cash0 = 0.0
    bk.vopen_mv = 0.0
    return 0


def state_mv(WTab tb, WBook src, int v):
    """W14: the value at month v - 1, on the table ``tb`` (a forward valuation's market), of the
    units the run ``src`` holds after its month v - 1: each cohort's ``u @ pv`` in the run's
    order, as k_close sums its closing value (rows held valued on ``tb`` if needed)."""
    cdef int j, ci, r, t = v - 1
    cdef double mv = 0.0
    cdef double *buf
    cdef const double *row
    cdef Coh *c
    cdef Src *S
    if src is None or src.last < t or not 1 <= v < tb.T:
        raise ValueError(f'kreal.state_mv: month {v}: the run must have closed month {t}')
    for j in range(src.ord_n[v]):
        ci = src.ordv[src.ord_lo[v] + j]
        c = &src.coh[ci]
        for r in range(c.n):
            if c.u[v][r] != 0.0:
                _val(tb, c.g[r], t)
        buf = <double *>malloc(max(c.n, 1) * sizeof(double))
        try:
            if c.ws >= 0:
                S = &tb.src[c.ws]
                row = &S.pv[_ix(S, t - S.m0, 0)]
            else:
                for r in range(c.n):
                    buf[r] = _pvq(tb, c.g[r], t, 0)
                row = buf
            mv = mv + _dot(c.n, c.u[v], row)
        finally:
            free(buf)
    return mv


cpdef double k_mtm_open(WBook bk, long long path, double key, int n) except? -1:
    _chk(bk, path, key, 0)
    return bk.mtm0[n]


cpdef double k_mv_open(WBook bk, long long path, double key) except? -1:
    _chk(bk, path, key, 0)
    return bk.vopen_mv


cpdef double k_cash_open(WBook bk, long long path, double key, int k) except? -1:
    """The opening cash before collateral: Scaled -- cash0 in the reporting currency;
    Position -- the position's cash by currency."""
    _chk(bk, path, key, 0)
    if bk.tb.op_kind == 0:
        return bk.cash0 if k == bk.tb.REP else 0.0
    return bk.tb.op_cash[k]


# ------------------------------------------------------------------ month t before trades

cdef int _k_pre(WBook bk, long long path, double key, int t) except -1:
    """Month t before trades on the units after t - 1: per cohort in order, the rows held valued
    (table), receipts by currency less the haircut on receipts (portfoliolib.receipts_ccy), the
    haircut lost, derivative MTM per netting set (mtm_by_netting); each cohort's sums added to
    the month's."""
    _chk(bk, path, key, t)
    if not bk.opened or bk.last != t - 1:
        raise RuntimeError(f'kreal: month {t} entered after month {bk.last} closed (the months '
                           'run in order from the opening, each once)')
    cdef WTab tb = bk.tb
    cdef int C = bk.C, NS = bk.NS, j, ci, r, k, s, hk
    cdef long long g, e, l, nn, p, nh = 0, gl, q, qh, base, hp
    cdef const unsigned char *hs
    cdef const double *pd
    cdef double *U
    cdef double u, lu, a, h, Rv
    cdef double rc[16]
    cdef double lc[16]
    cdef double mt[16]
    cdef Coh *c
    cdef Src *S
    cdef BkC *b
    for k in range(C):
        bk.rec[t * C + k] = 0.0
        bk.lost[t * C + k] = 0.0
    for k in range(NS):
        bk.mtm_pre[t * NS + k] = 0.0
    for j in range(_on(bk, t - 1)):
        ci = _oc(bk, t - 1, j)
        c = &bk.coh[ci]
        U = c.u[t]
        for k in range(C):
            rc[k] = 0.0
            lc[k] = 0.0
        for k in range(NS):
            mt[k] = 0.0
        if c.ws >= 0:
            # the whole opening source (N2's opening cohort): the rows held valued (the table's
            # flags read in place), then the month's receipts and the netting rows from the
            # path's lists, in row then entry order -- the same terms in the same order
            S = &tb.src[c.ws]
            b = &S.bk
            base = _ix(S, t - S.m0, 0)
            hs = &S.has[base]
            if c.nz_t == t and c.nz_u == U and _full(S, t):
                nh += c.nz                  # W15: the count k_close kept; every row valued
            else:
                q = 0
                for r in range(c.n):
                    if U[r] != 0.0:
                        q += 1
                        if not hs[r]:
                            _val(tb, S.roff + r, t)
                nh += q
                c.nz_t = t
                c.nz_u = U
                c.nz = q
            hp = -1
            h = 0.0
            for q in range(S.rc_lo[t], S.rc_lo[t + 1]):
                p = S.rc_p[q]
                u = U[p]
                if u == 0.0:
                    continue
                e = S.rc_e[q]
                l = b.pk_leg[e]
                lu = 0.0 + b.pk_ratio[e] * u
                a = lu * S.rc_v[q]
                rc[b.lccy[l]] += a
                if tb.lder[S.loff + l]:
                    continue
                if p != hp:
                    h = _hrate(tb, S.roff + p, t, 0)
                    hp = p
                    if h < 0.0:
                        raise ValueError(f'kreal: months held of row {S.roff + p} outside the '
                                         'haircut table')
                if h != 0.0:
                    lc[b.lccy[l]] += a * h
            pd = &S.pvd[base]
            for q in range(S.ndn):
                p = S.dn_p[q]
                u = U[p]
                if u != 0.0:
                    mt[tb.net[S.roff + p]] += u * pd[p]
            for k in range(C):
                bk.rec[t * C + k] = bk.rec[t * C + k] + (rc[k] - lc[k])
                bk.lost[t * C + k] = bk.lost[t * C + k] + lc[k]
            for k in range(NS):
                bk.mtm_pre[t * NS + k] = bk.mtm_pre[t * NS + k] + mt[k]
            continue
        for r in range(c.n):
            u = U[r]
            if u == 0.0:
                continue
            nh += 1
            g = c.g[r]
            _valq(tb, g, t)
            S = &tb.src[tb.rsrc[g]]
            b = &S.bk
            p = g - S.roff
            hk = 0
            h = 0.0
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                l = b.pk_leg[e]
                gl = S.loff + l
                if t < tb.rcurt[gl]:
                    tb.rcur[gl] = S.rlo[l]
                tb.rcurt[gl] = t
                q = tb.rcur[gl]
                qh = S.rlo[l + 1]
                while q < qh and S.rm[q] < t:
                    q += 1
                tb.rcur[gl] = q
                if q >= qh or S.rm[q] != t:
                    continue
                Rv = S.rv[q]
                lu = 0.0 + b.pk_ratio[e] * u
                a = lu * Rv
                rc[b.lccy[l]] += a
                if tb.lder[gl]:
                    continue
                if not hk:
                    h = _hrate(tb, g, t, 0)
                    hk = 1
                    if h < 0.0:
                        raise ValueError(f'kreal: months held of row {g} outside the haircut '
                                         'table')
                if h != 0.0:
                    lc[b.lccy[l]] += a * h
            nn = tb.net[g]
            if nn >= 0:
                mt[nn] += u * _pvg(tb, g, t, 2)
        for k in range(C):
            bk.rec[t * C + k] = bk.rec[t * C + k] + (rc[k] - lc[k])
            bk.lost[t * C + k] = bk.lost[t * C + k] + lc[k]
        for k in range(NS):
            bk.mtm_pre[t * NS + k] = bk.mtm_pre[t * NS + k] + mt[k]
    bk.held_months += nh
    bk.pre_t = t
    return 0

cpdef int k_pre(WBook bk, long long path, double key, int t) except -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef int r = _k_pre(bk, path, key, t)
    bk.tm[0] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


cpdef double k_rec(WBook bk, long long path, double key, int t, int k) except? -1:
    _chk(bk, path, key, t)
    return bk.rec[t * bk.C + k]


cpdef double k_lost(WBook bk, long long path, double key, int t, int k) except? -1:
    _chk(bk, path, key, t)
    return bk.lost[t * bk.C + k]


cpdef double k_mtm_pre(WBook bk, long long path, double key, int t, int n) except? -1:
    _chk(bk, path, key, t)
    return bk.mtm_pre[t * bk.NS + n]


cdef double _k_vpre(WBook bk, long long path, double key, int t, double start) except? -1:
    """value_pre: ``start`` (cash and collateral) plus each cohort's ``u @ pv`` in order."""
    _chk(bk, path, key, t)
    cdef int j, ci
    cdef double vp = start, d
    cdef Coh *c
    for j in range(_on(bk, t - 1)):
        ci = _oc(bk, t - 1, j)
        c = &bk.coh[ci]
        d = _dot(c.n, c.u[t], _vrow(bk, ci, t, 0, bk.s1))
        if bk.pre_t == t:                   # the rows held valued: the term k_close may reuse
            c.vd = d
            c.vd_t = t
            c.vd_u = c.u[t]
        vp += d
    bk.vpre[t] = vp
    return vp

cpdef double k_vpre(WBook bk, long long path, double key, int t, double start) except? -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef double r = _k_vpre(bk, path, key, t, start)
    bk.tm[0] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


# ------------------------------------------------------------------ trades

cdef int _find(WBook bk, int t, long long cid) noexcept:
    """Registry index of cohort id held after month t, -1 if none."""
    cdef int j, ci
    for j in range(_on(bk, t)):
        ci = _oc(bk, t, j)
        if bk.coh[ci].id == cid:
            return ci
    return -1


cdef int _trade_cash(WBook bk, int ci, const double *dq, int t, int held, int entry,
                     double *cash, double *lost) except -1:
    """portfoliolib.trade_cash of cohort ci's trade dq at month t (helpers.plan_trades' call:
    deriv_ccy from the CSA of each package's netting set, fx of month t; the sale haircut when
    the cohort was held before the month; ``entry`` for a new cohort): cash legs at value by
    currency (bincount, negated), each derivative leg's value through its CSA currency
    (subtract.at, entry order), the haircut on sale proceeds of cash legs."""
    cdef WTab tb = bk.tb
    cdef Coh *c = &bk.coh[ci]
    cdef int C = bk.C, r, k, d
    cdef long long g, e, l, lc, p
    cdef double x, lu, vrep, h, sp, lh
    cdef double sm[16]
    cdef double ls[16]
    cdef Src *S
    cdef Src *Sw
    cdef BkC *b
    cdef const double *fx = &tb.fxv[(t + 1) * C]
    cdef const unsigned char *hs
    cdef const unsigned char *ld
    cdef const double *lvr
    for k in range(C):
        sm[k] = 0.0
        ls[k] = 0.0
    if c.ws >= 0:
        # the whole opening source: its rows, flags and leg values read in place (the same terms)
        S = &tb.src[c.ws]
        b = &S.bk
        hs = &S.has[_ix(S, t - S.m0, 0)]
        lvr = &S.lv[_lx(S, t - S.m0, 0)]
        ld = &tb.lder[S.loff]
        for r in range(c.n):
            x = dq[r]
            if x == 0.0:
                continue
            if not hs[r]:
                _val(tb, S.roff + r, t)
            for e in range(b.pk_lo[r], b.pk_lo[r + 1]):
                l = b.pk_leg[e]
                if ld[l]:
                    continue
                lu = 0.0 + b.pk_ratio[e] * x
                sm[b.lccy[l]] += lu * lvr[l]
    for r in range(0 if c.ws >= 0 else c.n):   # any other cohort: row by row
        x = dq[r]
        if x == 0.0:
            continue
        g = c.g[r]
        _valq(tb, g, t)
        S = &tb.src[tb.rsrc[g]]
        b = &S.bk
        p = g - S.roff
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            if tb.lder[S.loff + l]:
                continue
            lu = 0.0 + b.pk_ratio[e] * x
            sm[b.lccy[l]] += lu * S.lv[_lx(S, t - S.m0, l)]
    for k in range(C):
        cash[k] = -sm[k]
    if not entry and c.hasder:
        # W15: a whole opening source visits its rows with a derivative leg only (the others
        # add nothing here): the same terms in the same order
        Sw = &tb.src[c.ws] if c.ws >= 0 else NULL
        for k in range(Sw.ndr if Sw != NULL else c.n):
            r = Sw.dr_p[k] if Sw != NULL else k
            x = dq[r]
            if x == 0.0:
                continue
            g = c.g[r]
            S = &tb.src[tb.rsrc[g]]
            b = &S.bk
            p = g - S.roff
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                l = b.pk_leg[e]
                if not tb.lder[S.loff + l]:
                    continue
                lc = b.lccy[l]
                vrep = x * b.pk_ratio[e] * S.lv[_lx(S, t - S.m0, l)] * fx[lc]
                d = <int>tb.dc[g]
                if d < 0:
                    d = <int>lc
                cash[d] = cash[d] - vrep / fx[d]
    if held and tb.hc_on:
        for r in range(c.n):
            x = dq[r]
            if x >= 0.0:
                continue
            g = c.g[r]
            h = _hrate(tb, g, t, 1)
            if h < 0.0:
                raise ValueError(f'kreal: months held of row {g} outside the haircut table')
            sp = x * h
            if sp == 0.0:
                continue
            S = &tb.src[tb.rsrc[g]]
            b = &S.bk
            p = g - S.roff
            for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
                l = b.pk_leg[e]
                if tb.lder[S.loff + l]:
                    continue
                lh = 0.0 + sp * b.pk_ratio[e]
                ls[b.lccy[l]] += -lh * S.lv[_lx(S, t - S.m0, l)]
    for k in range(C):
        cash[k] = cash[k] - ls[k]
        lost[k] = ls[k]
    return 0


cdef int _apply(WBook bk, int t, long long ns, const long long *sc, const long long *sr,
                const double *sd, long long nn, const long long *nid, const int *nsrc,
                const long long *nulo, const double *nu, const double *cost, long long nf,
                const long long *ff, const long long *ft, const double *fa, const double *fr,
                double fcr, int kind) except -1:
    """Month t's plan applied (step._apply_plan, helpers.plan_trades, plan_fx): unit changes by
    cohort in the plan's order (sales accumulated per (cohort, row)), the new cohorts after
    them; trade cash and haircut lost by currency summed over the cohorts in that order, less
    the plan's cost; the FX conversions."""
    cdef WTab tb = bk.tb
    cdef int C = bk.C, k, ci, j, r, n, s, any_cost = 0
    cdef long long i, q, m
    cdef double *dq
    cdef double cs[16]
    cdef double ls[16]
    cdef double tc[16]
    cdef double hl[16]
    cdef Coh *c
    if bk.pre_t != t:
        raise RuntimeError(f'kreal: month {t}\'s plan before its k_pre')
    bk.ncoh = bk.reg_lo[t]
    _tr_begin(bk, t)
    bk.kind[t] = kind
    bk.plan_t = t
    for k in range(C):
        bk.tcs[t * C + k] = 0.0
        bk.conv[t * C + k] = 0.0
        bk.hl[t * C + k] = 0.0
        if cost[k] != 0.0:
            any_cost = 1
    if ns == 0 and nn == 0 and nf == 0 and not any_cost:
        return 0
    for i in range(ns):
        ci = -1
        for j in range(bk.tr_n[t]):
            if bk.coh[bk.tr_ci[bk.tr_lo[t] + j]].id == sc[i]:
                ci = bk.tr_ci[bk.tr_lo[t] + j]
                dq = bk.tr_dq[bk.tr_lo[t] + j]
                break
        if ci < 0:
            ci = _find(bk, t - 1, sc[i])
            if ci < 0:
                raise ValueError(f'kreal: month {t}: a sale from cohort {sc[i]}, which the run '
                                 'does not hold')
            dq = _alloc(bk, bk.coh[ci].n)
            _tr_push(bk, t, ci, dq, 0)
        if sr[i] < 0 or sr[i] >= bk.coh[ci].n:
            raise ValueError(f'kreal: month {t}: row {sr[i]} of cohort {sc[i]}')
        dq[sr[i]] += sd[i]
    for i in range(nn):
        s = nsrc[i]
        n = tb.src[s].npkg
        ci = _new_coh(bk, nid[i], n, t)
        c = &bk.coh[ci]
        for r in range(n):
            c.g[r] = <int>(tb.src[s].roff + r)
        _set_hasder(bk, ci)
        dq = _alloc(bk, n)
        for r in range(n):
            dq[r] = nu[nulo[i] + r]
        _tr_push(bk, t, ci, dq, 1)
    for k in range(C):
        tc[k] = 0.0
        hl[k] = 0.0
    for j in range(bk.tr_n[t]):
        q = bk.tr_lo[t] + j
        _trade_cash(bk, bk.tr_ci[q], bk.tr_dq[q], t, not bk.tr_new[q], bk.tr_new[q], cs, ls)
        for k in range(C):
            tc[k] = tc[k] + cs[k]
            hl[k] = hl[k] + ls[k]
    for k in range(C):
        bk.tcs[t * C + k] = tc[k] - cost[k]
        bk.hl[t * C + k] = hl[k]
    for i in range(nf):
        bk.conv[t * C + ff[i]] -= fa[i]
        bk.conv[t * C + ft[i]] += fa[i] * fr[i] * (1.0 - fcr)
    return 0


cdef int _k_none(WBook bk, long long path, double key, int t) except -1:
    """Month t without a plan (the step's empty plan)."""
    _chk(bk, path, key, t)
    cdef double z[16]
    cdef int k
    for k in range(16):
        z[k] = 0.0
    return _apply(bk, t, 0, NULL, NULL, NULL, 0, NULL, NULL, NULL, NULL, z, 0, NULL, NULL,
                  NULL, NULL, 0.0, 0)

cpdef int k_none(WBook bk, long long path, double key, int t) except -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef int r = _k_none(bk, path, key, t)
    bk.tm[1] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


cdef int _k_plan(WBook bk, long long path, double key, int t) except -1:
    """Month t's decision or reinvestment plan, replayed from the tape and applied."""
    _chk(bk, path, key, t)
    cdef WTab tb = bk.tb
    cdef long long s0 = tb.tp_slo[t], s1 = tb.tp_slo[t + 1], n0 = tb.tp_nlo[t], n1 = tb.tp_nlo[t + 1]
    cdef long long f0 = tb.tp_flo[t], f1 = tb.tp_flo[t + 1]
    if tb.tp_kind[t] not in (1, 2):
        raise ValueError(f'kreal: no decision or reinvestment plan on the tape at month {t}')
    return _apply(bk, t, s1 - s0, &tb.tp_sc[s0] if s1 > s0 else NULL,
                  &tb.tp_sr[s0] if s1 > s0 else NULL, &tb.tp_sd[s0] if s1 > s0 else NULL,
                  n1 - n0, &tb.tp_nid[n0] if n1 > n0 else NULL,
                  &tb.tp_nsrc[n0] if n1 > n0 else NULL, &tb.tp_ulo[n0] if n1 > n0 else NULL,
                  &tb.tp_u[0] if len(tb.tp_u) else NULL, &tb.tp_cost[t * bk.C],
                  f1 - f0, &tb.tp_ff[f0] if f1 > f0 else NULL, &tb.tp_ft[f0] if f1 > f0 else NULL,
                  &tb.tp_fa[f0] if f1 > f0 else NULL, &tb.tp_fr[f0] if f1 > f0 else NULL,
                  tb.tp_fcr[t], tb.tp_kind[t])

cpdef int k_plan(WBook bk, long long path, double key, int t) except -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef int r = _k_plan(bk, path, key, t)
    bk.tm[1] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


# ------------------------------------------------------------------ funding (Milestone I)

cdef struct FRow:
    long long rank
    long long o0
    long long o1
    long long i


cdef int _frow_cmp(const void *a, const void *b) noexcept nogil:
    cdef const FRow *x = <const FRow *>a
    cdef const FRow *y = <const FRow *>b
    if x.rank != y.rank:
        return -1 if x.rank < y.rank else 1
    if x.o0 != y.o0:
        return -1 if x.o0 < y.o0 else 1
    if x.o1 != y.o1:
        return -1 if x.o1 < y.o1 else 1
    if x.i != y.i:
        return -1 if x.i < y.i else 1
    return 0


cdef double _k_fund(WBook bk, long long path, double key, int t, double need) except? -1:
    """Milestone I's funding sale of month t (strategy.fund -> portfoliolib.funding_sale ->
    plan_from_dq), sized here: every free long unit (units less encumbered) of a package with
    a positive cash part; net liquidity pvc (1 - cost - haircut) (less pvc x fx_cost outside the
    reporting currency), cost = the bond half-spread plus the derivative part's annuity cost per
    unit of |pvc|; rows in (liquidity rank, origin) order; pro rata (one fraction) or by
    priority (whole rows in order until the need is met, the last split).  The sales are then
    applied as the plan's (cohorts in id order, rows ascending), cost in the reporting
    currency.  Returns the liquidity raised."""
    _chk(bk, path, key, t)
    if bk.pre_t != t:
        raise RuntimeError(f'kreal: month {t}\'s plan before its k_pre')
    if bk.tb.fmode == 2:
        return _k_fund2(bk, t, need)
    cdef WTab tb = bk.tb
    cdef int REP = tb.REP, j, jj, ci, r, nc = _on(bk, t - 1), k, w
    cdef long long g, i, nr = 0, m = 0, ns = 0
    cdef double u, free_, pvc, h, cst, lq, base, A, frac, x, raised = 0.0, cost = 0.0, hl = 0.0
    cdef double tt, cmp_
    cdef double *E
    cdef double *U
    cdef double *dq
    cdef Coh *c
    cdef double z[16]
    cdef int *ord_ = <int *>malloc(max(nc, 1) * sizeof(int))
    cdef int *pos = NULL
    cdef FRow *fr = NULL
    cdef double *F = NULL
    cdef double *X = NULL
    cdef int *RC = NULL
    cdef long long *sc = NULL
    cdef long long *sr = NULL
    cdef double *sd = NULL
    cdef double *L
    cdef double *V
    cdef double *H
    cdef double *K
    cdef int *RR
    for j in range(nc):                         # sorted(q)
        ord_[j] = _oc(bk, t - 1, j)
    for j in range(1, nc):
        jj = j
        while jj > 0 and bk.coh[ord_[jj - 1]].id > bk.coh[ord_[jj]].id:
            ord_[jj - 1], ord_[jj] = ord_[jj], ord_[jj - 1]
            jj -= 1
    for j in range(nc):
        nr += bk.coh[ord_[j]].n
    try:
        fr = <FRow *>malloc(max(nr, 1) * sizeof(FRow))
        F = <double *>malloc(max(nr, 1) * 6 * sizeof(double))
        RC = <int *>malloc(max(nr, 1) * 2 * sizeof(int))
        if fr == NULL or F == NULL or RC == NULL:
            raise MemoryError()
        L = F + nr
        V = L + nr
        H = V + nr
        K = H + nr
        X = K + nr
        RR = RC + nr
        for j in range(nc):
            ci = ord_[j]
            c = &bk.coh[ci]
            U = c.u[t]
            E = c.e[t]
            for r in range(c.n):
                u = U[r]
                free_ = u - (E[r] if E != NULL else 0.0)
                if not (free_ > 1e-15):
                    continue
                g = c.g[r]
                pvc = _pvg(tb, g, t, 1)
                if not (pvc > 0):
                    continue
                h = _hrate(tb, g, t, 1)
                if h < 0.0:
                    raise ValueError(f'kreal: months held of row {g} outside the haircut table')
                base = fabs(pvc)
                cst = tb.hs0[g] + (_cd(tb, g, t) / base if base > 0 else 0.0)
                lq = pvc * (1.0 - cst - h)
                if tb.fx_cost != 0.0 and tb.pkccy[g] != REP:
                    lq = lq - pvc * tb.fx_cost
                if not (lq > 0):
                    continue
                fr[m].rank = tb.liq[g]
                fr[m].o0 = tb.org0[g]
                fr[m].o1 = tb.org1[g]
                fr[m].i = m
                F[m] = free_
                L[m] = lq
                V[m] = pvc
                H[m] = h
                K[m] = cst
                X[m] = 0.0
                RC[m] = j
                RR[m] = r
                m += 1
        if need > 0 and m > 0:
            qsort(fr, m, sizeof(FRow), _frow_cmp)
            if tb.fmode == 0:                           # pro rata
                # [ORDER] (O4) Python's built-in ``sum`` of floats (funding_sale's A): CPython
                # 3.12+ sums floats with Neumaier's compensation; plain order: left to right
                A = 0.0
                cmp_ = 0.0
                for i in range(m):
                    x = F[fr[i].i] * L[fr[i].i]
                    if PLAIN:
                        A = A + x
                        continue
                    tt = A + x
                    if fabs(A) >= fabs(x):
                        cmp_ += (A - tt) + x
                    else:
                        cmp_ += (x - tt) + A
                    A = tt
                if not PLAIN and cmp_ != 0.0 and isfinite(cmp_):
                    A += cmp_
                if A > 0:
                    frac = need / A if need <= A else 1.0
                    if frac < 0.0:
                        frac = 0.0
                    if frac > 1.0:
                        frac = 1.0
                    for i in range(m):
                        k = <int>fr[i].i
                        x = F[k] * frac
                        X[k] = X[k] - x
                        cost += x * V[k] * K[k]
                        hl += x * V[k] * H[k]
                    raised = frac * A - 0.0
            else:                                       # priority
                for i in range(m):
                    if raised >= need:
                        break
                    k = <int>fr[i].i
                    x = (need - raised) / (L[k] - 0.0)
                    if F[k] < x:
                        x = F[k]
                    X[k] = X[k] - x
                    cost += x * V[k] * K[k]
                    hl += x * V[k] * H[k]
                    raised += x * (L[k] - 0.0)
        # plan_from_dq: cohorts in id order, rows ascending, nonzero dq (one row per cohort
        # row: a row enters the list once, so X is its dq)
        sc = <long long *>malloc(max(m, 1) * sizeof(long long))
        sr = <long long *>malloc(max(m, 1) * sizeof(long long))
        sd = <double *>malloc(max(m, 1) * sizeof(double))
        for i in range(m):                      # rows were listed in (cohort id, row) order
            if X[i] != 0.0:
                sc[ns] = bk.coh[ord_[RC[i]]].id
                sr[ns] = RR[i]
                sd[ns] = X[i]
                ns += 1
        bk.raised[t] = raised
        bk.fcost[t] = cost
        for w in range(16):
            z[w] = 0.0
        z[REP] = cost
        _apply(bk, t, ns, sc, sr, sd, 0, NULL, NULL, NULL, NULL, z, 0, NULL, NULL, NULL, NULL,
               0.0, 3)
    finally:
        free(ord_)
        free(fr)
        free(F)
        free(RC)
        free(sc)
        free(sr)
        free(sd)
    return raised

cpdef double k_fund(WBook bk, long long path, double key, int t, double need) except? -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef double r = _k_fund(bk, path, key, t, need)
    bk.tm[1] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


cpdef double k_tc(WBook bk, long long path, double key, int t, int k) except? -1:
    """Trade cash of month t in currency k, after the plan's cost."""
    _chk(bk, path, key, t)
    return bk.tcs[t * bk.C + k]


cpdef double k_conv(WBook bk, long long path, double key, int t, int k) except? -1:
    """The plan's FX conversions: change of cash in currency k."""
    _chk(bk, path, key, t)
    return bk.conv[t * bk.C + k]


cpdef double k_hl(WBook bk, long long path, double key, int t, int k) except? -1:
    """Haircut on sale proceeds lost in month t, currency k."""
    _chk(bk, path, key, t)
    return bk.hl[t * bk.C + k]


cpdef int k_kind(WBook bk, long long path, double key, int t) except -1:
    """Month t's plan: 0 none, 1 decision, 2 reinvestment, 3 funding."""
    _chk(bk, path, key, t)
    return bk.kind[t]


cpdef double k_fcost(WBook bk, long long path, double key, int t) except? -1:
    _chk(bk, path, key, t)
    return bk.fcost[t]



# ------------------------------------------------------------------ the simple policy (W0)

cdef int _plan_begin(WBook bk, int t, int kind) except -1:
    """Month t's plan starts: the registry as before the month, no trades yet."""
    cdef int k, C = bk.C
    if bk.pre_t != t:
        raise RuntimeError(f'kreal: month {t}\'s plan before its k_pre')
    bk.ncoh = bk.reg_lo[t]
    _tr_begin(bk, t)
    bk.kind[t] = kind
    bk.plan_t = t
    bk.raised[t] = 0.0
    bk.fcost[t] = 0.0
    for k in range(C):
        bk.tcs[t * C + k] = 0.0
        bk.conv[t * C + k] = 0.0
        bk.hl[t * C + k] = 0.0
    return 0


cdef int _tc_sum(WBook bk, int t, double cost) except -1:
    """Trade cash of month t's trades (cohorts in the trades' order; a new issue of the simple
    policy with its derivative legs, as fixedprop2.apply_array_plan), less the plan's cost in
    the reporting currency."""
    cdef int C = bk.C, j, k
    cdef long long q
    cdef double cs[16]
    cdef double ls[16]
    cdef double tc[16]
    for k in range(C):
        tc[k] = 0.0
    for j in range(bk.tr_n[t]):
        q = bk.tr_lo[t] + j
        _trade_cash(bk, bk.tr_ci[q], bk.tr_dq[q], t, 0, 0, cs, ls)
        for k in range(C):
            tc[k] = tc[k] + cs[k]
    for k in range(C):
        bk.tcs[t * C + k] = tc[k] - (cost if k == bk.tb.REP else 0.0)
    return 0


cdef int _k_decide(WBook bk, long long path, double key, int t, double L, double F) except -1:
    """The simple policy's decision of month t (fixedprop2.FixedProportions2.plan + rebalance +
    apply_array_plan; kbook.k_decide statement for statement on the real-state registry):
    target shares and tenors by rating class fixed at the first decision; class factors on the
    rows held (cash part, long, not matured), new issues from the decision's pool (the row of
    each class nearest the class's tenor), four rebalance iterations for cost and FX; the
    trades are the month's (cohorts held in order, then the new cohort, id t + 1)."""
    _chk(bk, path, key, t)
    cdef WTab tb = bk.tb
    cdef int G = LP, C = bk.C, j, ci, r, g, k, it, i, a2, nb_new, ncand, kk, nc
    cdef int date = tb.date[t + 1]
    cdef long long gg, q, rp, m = 0, tot = 0
    cdef double *U
    cdef double *dq
    cdef double u, cost = 0.0, X, S, d, tol = 12.0
    cdef const double *pc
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
    cdef Coh *c
    if tb.nd == 0:
        raise ValueError('kreal: k_decide on a path table without the simple policy\'s pools '
                         '(a tape replay decides with k_plan)')
    j = tb.dec_of[t]
    if j < 0:
        raise ValueError(f'kreal: month {t} is not a decision month of the simple policy')
    _plan_begin(bk, t, 1)
    nc = _on(bk, t - 1)
    for i in range(nc):
        tot += bk.coh[_oc(bk, t - 1, i)].n
    _scratch(bk, tot + 16)
    rp = tb.src[tb.dsrc[j]].roff
    for g in range(G):
        H[g] = 0.0
        hsv[g] = 0.0
        lvs[g] = 0.0
        fr[g] = 0.0
        at[g] = 0
        newc[g] = -1
        dmin[g] = 0.0
    # gather: rows that can trade, in cohort order
    for i in range(nc):
        ci = _oc(bk, t - 1, i)
        c = &bk.coh[ci]
        U = c.u[t]
        pc = _vrow(bk, ci, t, 1, bk.s4)
        for r in range(c.n):
            gg = c.g[r]
            u = U[r]
            if tb.cashi[gg] and u > 0 and tb.lp[gg] > date:
                bk.fidx[m] = <int>tb.fcls[gg]
                bk.s1[m] = u * pc[r]
                bk.s2[m] = (tb.lp[gg] - date) / DPM
                bk.s3[m] = tb.fhs[gg]
                m += 1
    if bk.w_month < 0 or bk.w_month == t:
        for k in range(m):
            H[bk.fidx[k]] += bk.s1[k]
        S = _pw(H, G)
        for g in range(G):
            bk.w[g] = H[g] / S
        for k in range(m):
            lvs[bk.fidx[k]] += bk.s1[k] * bk.s2[k]
        for g in range(G):
            bk.tau[g] = lvs[g] / H[g] if H[g] > 0 else 0.0
            H[g] = 0.0
        bk.w_month = t
    # rebalance (fixedprop2.rebalance)
    for k in range(m):
        g = bk.fidx[k]
        H[g] += bk.s1[k]
        hsv[g] += bk.s1[k] * bk.s3[k]
        if fabs(bk.s2[k] - bk.tau[g]) <= tol and bk.s1[k] > 0:
            at[g] = 1
        fr[g] += bk.s1[k]
    for g in range(G):
        hsbar[g] = hsv[g] / H[g] if H[g] > 0 else 0.0
    ncand = <int>(tb.cand_lo[j + 1] - tb.cand_lo[j])
    for kk in range(ncand):
        q = tb.cand[tb.cand_lo[j] + kk]
        g = <int>tb.fcls[rp + q]
        d = fabs((tb.lp[rp + q] - date) / DPM - bk.tau[g])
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
                hsk[g] = tb.fhs[rp + tb.cand[tb.cand_lo[j] + newc[g]]] if ncand else 0.0
            else:
                hsk[g] = hsbar[g]
            ax[g] = fabs(x[g])
        X = L - F - _dot(G, hsk, ax) - tb.fx_cost * fabs(X)
    S = _pw(H, G)
    for g in range(G):
        x[g] = bk.w[g] * (S + X) - H[g]
        if x[g] < -fr[g]:
            x[g] = -fr[g]
        buy[g] = x[g] > 0 and not at[g] and newc[g] >= 0
        f[g] = 1.0 + x[g] / H[g] if (H[g] > 0 and not buy[g]) else 1.0
        bk.xg[t * 16 + g] = x[g]
    # per cohort unit changes and costs (cohorts held, in order)
    for i in range(nc):
        ci = _oc(bk, t - 1, i)
        c = &bk.coh[ci]
        U = c.u[t]
        a2 = 0
        for r in range(c.n):
            gg = c.g[r]
            u = U[r]
            if tb.cashi[gg] and u > 0 and tb.lp[gg] > date:
                bk.s1[r] = f[tb.fcls[gg]] - 1.0
            else:
                bk.s1[r] = 0.0
            if bk.s1[r] != 0.0:
                a2 = 1
        if not a2:
            continue
        dq = _allocw(bk, c.n)
        pc = _vrow(bk, ci, t, 1, bk.s4)
        for r in range(c.n):
            gg = c.g[r]
            dq[r] = U[r] * bk.s1[r]
            bk.s2[r] = fabs((U[r] * pc[r]) * bk.s1[r])
            bk.s3[r] = tb.fhs[gg]
        cost += _dot(c.n, bk.s2, bk.s3)
        _tr_push(bk, t, ci, dq, 0)
    # new issues (rows of the pool in order), units = purchase / price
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
        ci = _new_coh(bk, t + 1, nb_new, t)
        c = &bk.coh[ci]
        dq = _alloc(bk, nb_new)
        for i in range(nb_new):
            gg = rp + srow[i]
            c.g[i] = <int>gg
            _val(tb, gg, t)
            dq[i] = x[sel[i]] / _pvg(tb, gg, t, 1)
            bk.s1[i] = fabs(x[sel[i]])
            bk.s2[i] = tb.fhs[gg]
        cost += _dot(nb_new, bk.s1, bk.s2)
        _set_hasder(bk, ci)
        _tr_push(bk, t, ci, dq, 2)
    _tc_sum(bk, t, cost)
    bk.fcost[t] = cost
    return 1

cpdef int k_decide(WBook bk, long long path, double key, int t, double L, double F) except -1:
    """The simple policy's decision of month t, given the liquidity before trades L and the
    floor F (Cells); returns 1 (the month's plan kind)."""
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef int r = _k_decide(bk, path, key, t, L, F)
    bk.tm[1] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


cdef double _k_fund2(WBook bk, int t, double need) except? -1:
    """The simple policy's pro-rata funding of month t (fixedprop2.prorata_funding +
    apply_array_plan; kbook.k_fund): one factor s on every row with a positive cash part held
    long (net of the bond half-spread), every cohort held a trade in order; cost in the
    reporting currency.  Returns s."""
    cdef WTab tb = bk.tb
    cdef int i, ci, r, nc, date = tb.date[t + 1]
    cdef long long m, gg, tot = 0
    cdef double *U
    cdef double *dq
    cdef double net = 0.0, s, ks, kr, cost = 0.0, u, pvc
    cdef const double *pc
    cdef Coh *c
    _plan_begin(bk, t, 3)
    nc = _on(bk, t - 1)
    for i in range(nc):
        tot = max(tot, bk.coh[_oc(bk, t - 1, i)].n)
    _scratch(bk, tot + 16)
    for i in range(nc):
        ci = _oc(bk, t - 1, i)
        c = &bk.coh[ci]
        U = c.u[t]
        pc = _vrow(bk, ci, t, 1, bk.s4)
        m = 0
        for r in range(c.n):
            gg = c.g[r]
            u = U[r]
            pvc = pc[r]
            if u > 0 and tb.lp[gg] > date and pvc > 0:
                bk.s1[m] = u * pvc
                bk.s2[m] = 1.0 - tb.fhs[gg]
                m += 1
        net += _dot(m, bk.s1, bk.s2) - 0.0
    s = need * (1.0 + tb.fx_cost) / net if net > 0 else 0.0
    if s > 0:
        ks = s if s <= 1.0 else 1.0
        for i in range(nc):
            ci = _oc(bk, t - 1, i)
            c = &bk.coh[ci]
            U = c.u[t]
            dq = _allocw(bk, c.n)
            pc = _vrow(bk, ci, t, 1, bk.s4)
            for r in range(c.n):
                gg = c.g[r]
                u = U[r]
                pvc = pc[r]
                kr = ks if (u > 0 and tb.lp[gg] > date and pvc > 0) else 0.0
                dq[r] = -kr * u
                bk.s1[r] = kr * (u * pvc)
                bk.s2[r] = tb.fhs[gg]
            cost += _dot(c.n, bk.s1, bk.s2)
            _tr_push(bk, t, ci, dq, 0)
    _tc_sum(bk, t, cost)
    bk.raised[t] = s
    bk.fcost[t] = cost
    return s


cpdef double k_x(WBook bk, long long path, double key, int t, int g) except? -1:
    """The simple policy's net purchase of rating class g at decision month t."""
    _chk(bk, path, key, t)
    return bk.xg[t * 16 + g]


cpdef double k_raised(WBook bk, long long path, double key, int t) except? -1:
    """Month t's funding: the liquidity raised (Milestone I's sale) or the factor s (the
    simple policy's pro rata)."""
    _chk(bk, path, key, t)
    return bk.raised[t]


# ------------------------------------------------------------------ closing the month

cdef inline int _matq(WTab tb, Coh *c, const double *U, int t, int date) noexcept:
    """1 if a row held (U != 0) matures at month t (last payment on or before date[t + 1]).
    A whole opening cohort reads the rows maturing at t from the path's list: a row held after
    t - 1 has not matured by date[t] (k_close zeroed it, or the opening's month 0 lists it)."""
    cdef Src *S
    cdef long long q
    cdef int r
    if c.ws >= 0:
        S = &tb.src[c.ws]
        for q in range(S.mt_lo[t], S.mt_lo[t + 1]):
            if U[S.mt_p[q]] != 0.0:
                return 1
        return 0
    for r in range(c.n):
        if U[r] != 0.0 and tb.lp[c.g[r]] <= date:
            return 1
    return 0


cdef int _k_close(WBook bk, long long path, double key, int t) except -1:
    """Units after month t (portfoliolib.apply: units before plus the trade, a sale of the
    whole holding within the checks' tolerance snapped to 0, matured rows zeroed, empty cohorts
    dropped, the cohorts in set order), encumbrance after (min(enc, max(q, 0)), dropped when
    none is left), the merge policy (step.merge_ids / _merge: every cohort held folded into
    cohort MERGE_BASE + t + 1, its rows the parts' rows held, in id order), the post-trade MTM
    per netting set and the closing holdings' value.  Returns the cohorts held."""
    _chk(bk, path, key, t)
    if bk.last < t - 1:
        raise RuntimeError(f'kreal: month {t} closed before month {t - 1}')
    cdef WTab tb = bk.tb
    cdef int NS = bk.NS, i, j, ci, r, n, k, date = tb.date[t + 1], na, nb_, inp, keep, nk = 0
    cdef int thr, merge = 0, mi_, nm, any_e, hold, same, trd
    cdef long long m, q, g, nn, tot, base, nz
    cdef Src *S
    cdef long long *a
    cdef long long *b
    cdef long long *o
    cdef int *kept
    cdef double *U0
    cdef double *U1
    cdef double *E0
    cdef double *E1
    cdef const double *x
    cdef double u, p0, xx, mv, ee
    cdef double mt[16]
    cdef Coh *c
    cdef bint mat
    if bk.plan_t != t:
        raise RuntimeError(f'kreal: month {t} closed before its plan (k_plan, k_fund or k_none)')
    na = _on(bk, t - 1)
    nb_ = bk.tr_n[t]
    a = <long long *>malloc((na + nb_ + 1) * sizeof(long long) * 3)
    b = a + na + nb_ + 1
    o = b + na + nb_ + 1
    kept = <int *>malloc((na + nb_ + 1) * sizeof(int))
    try:
        for i in range(na):
            a[i] = bk.coh[_oc(bk, t - 1, i)].id
        for i in range(nb_):
            b[i] = bk.coh[bk.tr_ci[bk.tr_lo[t] + i]].id
        hold = 0
        if tb.fast_hold and nb_ == 0:       # f8's fast hold: no trade and no row maturing,
            hold = 1                        # the order of month t - 1 kept
            for i in range(na):
                c = &bk.coh[_oc(bk, t - 1, i)]
                if _matq(tb, c, c.u[t], t, date):
                    hold = 0
                    break
        if hold:
            m = na
            for i in range(na):
                o[i] = a[i]
        elif PLAIN:                         # library order: held ones, then the new ones
            m = 0
            for i in range(na):
                o[m] = a[i]
                m += 1
            for i in range(nb_):
                inp = 0
                for j in range(na):
                    if a[j] == b[i]:
                        inp = 1
                        break
                if not inp:
                    o[m] = b[i]
                    m += 1
        else:
            m = _union_order(a, na, b, nb_, o)
        for i in range(m):
            ci = -1
            inp = 0
            x = NULL
            for j in range(na):
                if a[j] == o[i]:
                    ci = _oc(bk, t - 1, j)
                    inp = 1
                    break
            for j in range(nb_):
                if b[j] == o[i]:
                    ci = bk.tr_ci[bk.tr_lo[t] + j]
                    x = bk.tr_dq[bk.tr_lo[t] + j]
                    break
            c = &bk.coh[ci]
            U0 = c.u[t] if inp else NULL
            if x == NULL:
                mat = _matq(tb, c, U0, t, date)
                if not mat:
                    c.u[t + 1] = U0
                    if c.nz_t == t and c.nz_u == U0:
                        c.nz_t = t + 1          # W15: the same units, the same count
                    kept[nk] = ci
                    nk += 1
                    continue
            U1 = _allocw(bk, c.n)
            if x == NULL and c.ws >= 0:
                # no trade, a row maturing: 0.0 + U0 (the general loop's sum), then the rows
                # maturing at t zeroed from the path's list (rows that matured before t are
                # not held: 0.0 + 0.0 is 0.0 as the loop's u = 0.0)
                S = &tb.src[c.ws]
                nz = 0
                for r in range(c.n):
                    U1[r] = 0.0 + U0[r]
                    nz += U1[r] != 0.0
                for q in range(S.mt_lo[t], S.mt_lo[t + 1]):
                    r = S.mt_p[q]
                    nz -= U1[r] != 0.0
                    U1[r] = 0.0
                keep = nz > 0
                c.u[t + 1] = U1 if keep else NULL
                c.nz_t = t + 1
                c.nz_u = U1
                c.nz = nz
                if keep:
                    kept[nk] = ci
                    nk += 1
                continue
            keep = 0
            nz = 0
            for r in range(c.n):
                u = 0.0
                if inp:
                    u = u + U0[r]
                if x != NULL:
                    xx = x[r]
                    u = u + xx
                    if inp:
                        p0 = U0[r]
                        if p0 != 0.0 and ((xx < 0 and p0 > 0) or (xx > 0 and p0 < 0)) \
                                and fabs(u) <= TOL * (fabs(p0) if fabs(p0) > 1.0 else 1.0):
                            u = 0.0
                if tb.lp[c.g[r]] <= date:
                    u = 0.0
                U1[r] = u
                if u != 0.0:
                    keep = 1
                    nz += 1
            c.u[t + 1] = U1 if keep else NULL
            c.nz_t = t + 1
            c.nz_u = U1
            c.nz = nz
            if keep:
                kept[nk] = ci
                nk += 1
        # encumbrance after the trades
        for i in range(nk):
            c = &bk.coh[kept[i]]
            c.e[t + 1] = NULL
            E0 = c.e[t] if c.born < t else NULL
            if E0 == NULL:
                continue
            U1 = c.u[t + 1]
            if U1 == c.u[t]:
                c.e[t + 1] = E0
                continue
            E1 = _allocw(bk, c.n)
            any_e = 0
            for r in range(c.n):
                ee = U1[r] if U1[r] > 0.0 else 0.0
                E1[r] = E0[r] if E0[r] < ee else ee
                if E1[r] > 0:
                    any_e = 1
            c.e[t + 1] = E1 if any_e else NULL
        # merge policy
        if tb.m_on:
            if tb.m_at_dec and tb.isdec[t]:
                merge = nk > 1
            elif tb.m_thr > 0:
                merge = nk > tb.m_thr
        _ord_begin(bk, t)
        if merge:
            for i in range(1, nk):              # the merged cohorts in id order (sorted)
                j = i
                while j > 0 and bk.coh[kept[j - 1]].id > bk.coh[kept[j]].id:
                    kept[j - 1], kept[j] = kept[j], kept[j - 1]
                    j -= 1
            tot = 0
            any_e = 0
            for i in range(nk):
                c = &bk.coh[kept[i]]
                for r in range(c.n):
                    if c.u[t + 1][r] != 0.0:
                        tot += 1
                if c.e[t + 1] != NULL:
                    any_e = 1
            mi_ = _new_coh(bk, MERGE_BASE + t + 1, <int>tot, t)
            U1 = _alloc(bk, tot)
            E1 = _alloc(bk, tot) if any_e else NULL
            q = 0
            for i in range(nk):
                c = &bk.coh[kept[i]]
                for r in range(c.n):
                    if c.u[t + 1][r] != 0.0:
                        bk.coh[mi_].g[q] = c.g[r]
                        U1[q] = c.u[t + 1][r]
                        if E1 != NULL:
                            ee = U1[q] if U1[q] > 0.0 else 0.0
                            u = c.e[t + 1][r] if c.e[t + 1] != NULL else 0.0
                            E1[q] = u if u < ee else ee
                        q += 1
            c = &bk.coh[mi_]
            c.u[t + 1] = U1
            c.e[t + 1] = NULL
            if E1 != NULL:
                for r in range(c.n):
                    if E1[r] > 0:
                        c.e[t + 1] = E1
                        break
            _set_hasder(bk, mi_)
            _ord_push(bk, t, mi_)
        else:
            for i in range(nk):
                _ord_push(bk, t, kept[i])
        # post-trade MTM per netting set, closing value of the holdings.  Nothing moved (the
        # order and every cohort's units those of t - 1): the post-trade MTM is k_pre's, the
        # same terms in the same order (N2); a cohort's units unchanged: its rows held are
        # valued (k_pre) and its value term is k_vpre's
        same = (not merge) and _on(bk, t) == na
        if same:
            for i in range(na):
                ci = _oc(bk, t, i)
                if ci != _oc(bk, t - 1, i) or bk.coh[ci].u[t + 1] != bk.coh[ci].u[t]:
                    same = 0
                    break
        if same:
            for k in range(NS):
                bk.mtm_post[t * NS + k] = bk.mtm_pre[t * NS + k]
        else:
            for k in range(NS):
                bk.mtm_post[t * NS + k] = 0.0
        mv = 0.0
        for i in range(_on(bk, t)):
            ci = _oc(bk, t, i)
            c = &bk.coh[ci]
            U1 = c.u[t + 1]
            if not same:
                for k in range(NS):
                    mt[k] = 0.0
                if c.ws >= 0:
                    S = &tb.src[c.ws]
                    base = _ix(S, t - S.m0, 0)
                    trd = c.born >= t
                    for q in range(bk.tr_n[t]):
                        if bk.tr_ci[bk.tr_lo[t] + q] == ci:
                            trd = 1
                    if trd and not _full(S, t):     # rows bought at t valued (else held at
                        for r in range(c.n):            # k_pre); W15: none to value if all are
                            if U1[r] != 0.0 and not S.has[base + r]:
                                _val(tb, S.roff + r, t)
                    for q in range(S.ndn):
                        r = S.dn_p[q]
                        if U1[r] != 0.0:
                            mt[tb.net[S.roff + r]] += U1[r] * S.pvd[base + r]
                else:
                    for r in range(c.n):
                        if U1[r] == 0.0:
                            continue
                        g = c.g[r]
                        _valq(tb, g, t)
                        nn = tb.net[g]
                        if nn >= 0:
                            mt[nn] += U1[r] * _pvg(tb, g, t, 2)
                for k in range(NS):
                    bk.mtm_post[t * NS + k] = bk.mtm_post[t * NS + k] + mt[k]
            if c.vd_t == t and c.vd_u == U1:
                mv = mv + c.vd
            else:
                mv = mv + _dot(c.n, U1, _vrow(bk, ci, t, 0, bk.s1))
        bk.mv[t] = mv
        bk.reg_lo[t + 1] = bk.ncoh
        bk.last = t
    finally:
        free(a)
        free(kept)
    return _on(bk, t)

cpdef int k_close(WBook bk, long long path, double key, int t) except -1:
    cdef double c0 = _now(), v0 = bk.tb.t_val if bk is not None else 0.0
    cdef int r = _k_close(bk, path, key, t)
    bk.tm[2] += (_now() - c0) - (bk.tb.t_val - v0)
    return r


cpdef double k_mtm_post(WBook bk, long long path, double key, int t, int n) except? -1:
    _chk(bk, path, key, t)
    return bk.mtm_post[t * bk.NS + n]


cpdef double k_mv(WBook bk, long long path, double key, int t) except? -1:
    _chk(bk, path, key, t)
    return bk.mv[t]


# ------------------------------------------------------------------ detail on request

cdef int _closed(WBook bk, int t) except -1:
    if bk.last < t:
        raise RuntimeError(f'kreal: month {t} is not closed')
    return 0


cpdef int k_ncoh(WBook bk, long long path, double key, int t) except -1:
    """Cohorts held after month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    return _on(bk, t)


cpdef long long k_nrows(WBook bk, long long path, double key, int t) except -1:
    """Rows of the cohorts held after month t (held or sold out, not yet dropped)."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef int j
    cdef long long n = 0
    for j in range(_on(bk, t)):
        n += bk.coh[_oc(bk, t, j)].n
    return n


cpdef long long k_nheld(WBook bk, long long path, double key, int t) except -1:
    """Rows with units after month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef int j, r
    cdef long long n = 0
    cdef Coh *c
    for j in range(_on(bk, t)):
        c = &bk.coh[_oc(bk, t, j)]
        for r in range(c.n):
            if c.u[t + 1][r] != 0.0:
                n += 1
    return n


cpdef double k_class_value(WBook bk, long long path, double key, int t, int g) except? -1:
    """Value after month t of the rows of rating class g (0..7; 8 unrated), cohorts in order,
    rows held in order."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef WTab tb = bk.tb
    cdef int j, r
    cdef double v = 0.0
    cdef Coh *c
    for j in range(_on(bk, t)):
        c = &bk.coh[_oc(bk, t, j)]
        for r in range(c.n):
            if c.u[t + 1][r] != 0.0 and tb.cls[c.g[r]] == g:
                v += c.u[t + 1][r] * _pvg(tb, c.g[r], t, 0)
    return v


cpdef double k_ccy_value(WBook bk, long long path, double key, int t, int k) except? -1:
    """Value after month t of the packages of currency k (reporting currency)."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef WTab tb = bk.tb
    cdef int j, r
    cdef double v = 0.0
    cdef Coh *c
    for j in range(_on(bk, t)):
        c = &bk.coh[_oc(bk, t, j)]
        for r in range(c.n):
            if c.u[t + 1][r] != 0.0 and tb.pkccy[c.g[r]] == k:
                v += c.u[t + 1][r] * _pvg(tb, c.g[r], t, 0)
    return v


cpdef double k_enc_value(WBook bk, long long path, double key, int t) except? -1:
    """Value after month t of the encumbered units."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef WTab tb = bk.tb
    cdef int j, r
    cdef double v = 0.0
    cdef Coh *c
    for j in range(_on(bk, t)):
        c = &bk.coh[_oc(bk, t, j)]
        if c.e[t + 1] == NULL:
            continue
        for r in range(c.n):
            if c.e[t + 1][r] != 0.0:
                v += c.e[t + 1][r] * _pvg(tb, c.g[r], t, 0)
    return v


cpdef double k_sold(WBook bk, long long path, double key, int t) except? -1:
    """Cash-part value (pvc) of the units sold in month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    cdef WTab tb = bk.tb
    cdef int j, r, ci
    cdef long long q
    cdef double v = 0.0
    cdef double *x
    for j in range(bk.tr_n[t]):
        q = bk.tr_lo[t] + j
        if bk.tr_new[q] == 1:
            continue
        ci = bk.tr_ci[q]
        x = bk.tr_dq[q]
        for r in range(bk.coh[ci].n):
            if x[r] < 0:
                v -= x[r] * _pvg(tb, bk.coh[ci].g[r], t, 1)
    return v


cpdef long long k_coh_id(WBook bk, long long path, double key, int t, int j) except? -1:
    """Id of the j-th cohort held after month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    if j < 0 or j >= _on(bk, t):
        raise IndexError(f'kreal: cohort {j} of {_on(bk, t)} after month {t}')
    return bk.coh[_oc(bk, t, j)].id


cpdef int k_coh_n(WBook bk, long long path, double key, int t, int j) except -1:
    _chk(bk, path, key, t)
    _closed(bk, t)
    if j < 0 or j >= _on(bk, t):
        raise IndexError(f'kreal: cohort {j} of {_on(bk, t)} after month {t}')
    return bk.coh[_oc(bk, t, j)].n


cpdef double k_units(WBook bk, long long path, double key, int t, int j, int r) except? -1:
    """Units of row r of the j-th cohort held after month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    if j < 0 or j >= _on(bk, t) or r < 0 or r >= bk.coh[_oc(bk, t, j)].n:
        raise IndexError(f'kreal: cohort {j}, row {r} after month {t}')
    return bk.coh[_oc(bk, t, j)].u[t + 1][r]


cpdef double k_value_i(WBook bk, long long path, double key, int t, int j, int r) except? -1:
    """Value of row r of the j-th cohort held after month t."""
    _chk(bk, path, key, t)
    _closed(bk, t)
    if j < 0 or j >= _on(bk, t) or r < 0 or r >= bk.coh[_oc(bk, t, j)].n:
        raise IndexError(f'kreal: cohort {j}, row {r} after month {t}')
    cdef Coh *c = &bk.coh[_oc(bk, t, j)]
    if c.u[t + 1][r] == 0.0:
        return 0.0
    return c.u[t + 1][r] * _pvg(bk.tb, c.g[r], t, 0)
