# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""F2: the step's monthly kernels as native entries without per-call arrays.

The three library calls of the monthly loop (``assetlib.values``, ``portfoliolib.receipts_ccy``,
``portfoliolib.mtm_by_netting``; F1) restated on one object per cohort book, ``NBook``, that
holds the book's arrays, its receipts table, its outputs (per-unit values) and scratch, so a
call passes only objects and C numbers:

* ``bind(b, u)``            the cohort's units this month (one buffer, once a month); sets the rows
                            held (units != 0) unless the book values every row (``all_rows``);
* ``value_held(b, mk)``     per-unit values of the rows held (X17 (iii)); other rows 0;
* ``receipts_add(b, m, a)`` cash received in month m by currency, added to ``a.rec``;
* ``margin_add(b, a)``      derivative MTM per netting set of the bound units, added to ``a.mtm``;
* ``cohort_month(b, mk, m, a)``  the three in one call (the step's pre-trade kernels);
* ``margin_units_add(b, u, pvd, a)``  the post-trade margin (closing units, given values);
* ``pkg_value(b, mk, p)``   one package, scalar (``nlegkern.pkg_value``).

Bit-equality with the Milestone I calls (verified on the step's identity runs, F2 record):
valuation as ``nlegkern`` / ``kern17.vkern.rows_values`` (legkern's arithmetic, same order);
receipts as ``receipts_ccy`` without haircut (``leg_units`` then ``by_ccy``: two bincounts in
entry / leg order, from 0.0, per cohort into scratch, then added to the accumulator, as the
step's ``rec = rec + a``); margin as ``mtm_by_netting`` (bincount over packages with a
netting set, per cohort, then added).  Rows with zero units add +-0 to every sum, so skipping
them leaves the sums unchanged.  Receipts with a haircut are not here (the host calls
``receipts_ccy`` for such cohorts).
"""
from libc.string cimport memset
from almcore.marketlib.context cimport MarketContext
from nkern.nlegkern cimport PBook, leg_value, leg_value_from
from nkern cimport nlegkern
import numpy as np


cdef class NAcc:
    def __init__(self, int C, int NS):
        self.C = C
        self.NS = NS
        self.rec_np = np.zeros(C)
        self.lost_np = np.zeros(C)
        self.mtm_np = np.zeros(NS)
        self.rec = self.rec_np
        self.lost = self.lost_np
        self.mtm = self.mtm_np


cdef class NBook(PBook):
    def __init__(self, sa, pk_lo, pk_leg, pk_ratio, pk_cash_ratio, pk_deriv_ratio, lg_ccy,
                 pk_netting, R, int C, int NS, bint all_rows=False):
        PBook.__init__(self, sa, pk_lo, pk_leg, pk_ratio, pk_cash_ratio, pk_deriv_ratio)
        self.C = C
        self.NS = NS
        self.all_rows = all_rows
        self.lv_np = np.zeros(self.nleg)
        self.lv = self.lv_np
        self.pv_np = np.zeros(self.npkg)
        self.pvc_np = np.zeros(self.npkg)
        self.pvd_np = np.zeros(self.npkg)
        self.pv = self.pv_np
        self.pvc = self.pvc_np
        self.pvd = self.pvd_np
        self.lccy = np.ascontiguousarray(lg_ccy, np.int32)
        self.netting = np.ascontiguousarray(pk_netting, np.int64)
        self.set_R(R)
        self.u = np.zeros(self.npkg)
        self.rows = np.zeros(self.npkg, np.int64)
        self.nrows = 0
        self.lu = np.zeros(self.nleg)
        self.rc = np.zeros(C)
        self.mt = np.zeros(NS)
        self.cur = np.array(self.cf_lo[:self.nleg], np.int64) if self.nleg else np.zeros(0, np.int64)
        self.cur_date = -2147483647
        self.uv = None

    def set_R(self, R):
        """The cohort's receipts table [nleg, T] (None: none yet, receipts are 0)."""
        self.R_obj = R
        self.R = np.zeros((self.nleg, 0)) if R is None else np.ascontiguousarray(R, float)
        self.T = self.R.shape[1]

    def set_uv(self, uv):
        """The UnitValues the host hands to the step (its arrays are this book's outputs)."""
        self.uv = uv


cpdef int acc_reset(NAcc acc) noexcept:
    memset(&acc.rec[0], 0, acc.C * sizeof(double))
    memset(&acc.lost[0], 0, acc.C * sizeof(double))
    memset(&acc.mtm[0], 0, acc.NS * sizeof(double))
    return 0


cpdef Py_ssize_t bind(NBook b, double[::1] u) noexcept:
    """The units held this month; returns the number of rows that will be valued."""
    cdef Py_ssize_t p, n = 0
    b.u = u
    for p in range(b.npkg):
        if b.all_rows or u[p] != 0.0:
            b.rows[n] = p
            n += 1
    b.nrows = n
    return n


cdef inline void _pkg(NBook b, MarketContext mk, Py_ssize_t p, double Prep) noexcept:
    """Package p from its legs' values (pkg_value_risk's loop, three ratio sets)."""
    cdef Py_ssize_t e, l
    cdef int c
    cdef int sd = mk.spot_day
    cdef double x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2
    for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
        l = b.pk_leg[e]
        if b.lg_ccy[l] == mk.rep:
            x0 += b.pk_ratio[e] * b.lv[l]
            x1 += b.pk_cash_ratio[e] * b.lv[l]
            x2 += b.pk_deriv_ratio[e] * b.lv[l]
            continue
        c = b.lg_disc[l]
        w0 = b.pk_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w1 = b.pk_cash_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w2 = b.pk_deriv_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        x0 += w0 * b.lv[l]
        x1 += w1 * b.lv[l]
        x2 += w2 * b.lv[l]
    b.pv[p] = x0
    b.pvc[p] = x1
    b.pvd[p] = x2


cpdef int value_held(NBook b, MarketContext mk) noexcept:
    cdef Py_ssize_t i, e, p
    cdef double Prep = mk.df_day(mk.rep_curve, mk.spot_day)
    b.err = 0
    if b.nleg:
        memset(&b.lv[0], 0, b.nleg * sizeof(double))
    if b.npkg:
        memset(&b.pv[0], 0, b.npkg * sizeof(double))
        memset(&b.pvc[0], 0, b.npkg * sizeof(double))
        memset(&b.pvd[0], 0, b.npkg * sizeof(double))
    # F10: a cursor per leg past its paid flows (dates move forward within a run; a context
    # dated before the last one, e.g. a new trial, resets it).  Exact: the leg kernel skips
    # paid flows anyway; flows after the cursor are still tested.
    cdef Py_ssize_t l
    cdef long long hi
    cdef int date = mk.date
    if date < b.cur_date:
        for l in range(b.nleg):
            b.cur[l] = b.cf_lo[l]
    b.cur_date = date
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            hi = b.cf_lo[l + 1]
            while b.cur[l] < hi and b.cf_date[b.cur[l]] <= date:
                b.cur[l] += 1
            b.lv[l] = leg_value_from(b, mk, l, b.cur[l])
        _pkg(b, mk, p, Prep)
    return b.err


cpdef int receipts_add(NBook b, int m, NAcc acc) noexcept:
    cdef Py_ssize_t i, e, p, l
    cdef int k
    if m < 0 or m >= b.T:
        return 0
    if b.nleg:
        memset(&b.lu[0], 0, b.nleg * sizeof(double))
    memset(&b.rc[0], 0, b.C * sizeof(double))
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            b.lu[b.pk_leg[e]] += b.pk_ratio[e] * b.u[p]
    for l in range(b.nleg):
        b.rc[b.lccy[l]] += b.lu[l] * b.R[l, m]
    for k in range(b.C):
        acc.rec[k] = acc.rec[k] + b.rc[k]
    return 0


cpdef int margin_add(NBook b, NAcc acc) noexcept:
    cdef Py_ssize_t i, p
    cdef long long n
    cdef int k
    memset(&b.mt[0], 0, b.NS * sizeof(double))
    for i in range(b.nrows):
        p = b.rows[i]
        n = b.netting[p]
        if n >= 0:
            b.mt[n] += b.u[p] * b.pvd[p]
    for k in range(b.NS):
        acc.mtm[k] = acc.mtm[k] + b.mt[k]
    return 0


cpdef int cohort_month(NBook b, MarketContext mk, int m, NAcc acc) noexcept:
    receipts_add(b, m, acc)
    cdef int err = value_held(b, mk)
    margin_add(b, acc)
    return err


cpdef int margin_units_add(NBook b, double[::1] u, double[::1] pvd, NAcc acc) noexcept:
    cdef Py_ssize_t p
    cdef long long n
    cdef int k
    memset(&b.mt[0], 0, b.NS * sizeof(double))
    for p in range(b.npkg):
        n = b.netting[p]
        if n >= 0 and u[p] != 0.0:
            b.mt[n] += u[p] * pvd[p]
    for k in range(b.NS):
        acc.mtm[k] = acc.mtm[k] + b.mt[k]
    return 0


cpdef double pkg_value(NBook b, MarketContext mk, Py_ssize_t p) noexcept:
    return nlegkern.pkg_value(b, mk, p)


def month_all(list books, list units, MarketContext mk, int m, NAcc acc):
    """Native host (reference): bind and cohort_month over a month's cohorts in C."""
    cdef Py_ssize_t k
    cdef int err = 0
    for k in range(len(books)):
        bind(<NBook>books[k], units[k])
        err |= cohort_month(<NBook>books[k], mk, m, acc)
    return err
