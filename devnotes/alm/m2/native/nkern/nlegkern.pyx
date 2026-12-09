# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""X1 (native call granularity): the Milestone I leg kernel's valuation path
(``legkern.leg_value_risk`` + ``pkg_value_risk`` with ``do_risk=False``, as ``assetlib.values``
calls them) restated so that it can be called natively at two granularities with the same
arithmetic, in the same order, so results are bit-equal to ``assetlib.values``:

* ``cohort_values(b, mk, pv, pvc, pvd)``: one call per cohort-month (every leg once, then the
  three package conversions);
* ``pkg_value(b, mk, p)``: one call per package (instrument)-month, scalar: no array argument;
  returns pv, leaves pvc / pvd in ``b.o_pvc`` / ``b.o_pvd``.

``PBook`` holds the leg arrays of ``legkern.Book`` and the package arrays, so that the scalar
call carries no buffer to acquire.  Not Milestone I code; core is not edited.  Written as .pyx
with a .pxd because modelx-cython's ``native_kernels`` and cross-module ``cimport`` need a .pxd
(legkern has none: that is what is missing for native calls into the Milestone I kernel).
"""
from libc.math cimport exp
from almcore.marketlib.context cimport MarketContext
import numpy as np

cdef int FIXED = 0


cdef class PBook:
    def __init__(self, sa, pk_lo, pk_leg, pk_ratio, pk_cash_ratio, pk_deriv_ratio):
        self.nleg = len(sa["cf_lo"]) - 1
        self.npkg = len(pk_lo) - 1
        self.cf_lo = sa["cf_lo"]
        self.lg_ccy = sa["lg_ccy"]
        self.lg_disc = sa["lg_disc"]
        self.lg_proj = sa["lg_proj"]
        self.lg_index = sa["lg_index"]
        self.lg_zs = sa["lg_zs"]
        self.cf_kind = sa["cf_kind"]
        self.cf_date = sa["cf_date"]
        self.cf_amount = sa["cf_amount"]
        self.cf_nominal = sa["cf_nominal"]
        self.cf_accrual_period = sa["cf_accrual_period"]
        self.cf_gearing = sa["cf_gearing"]
        self.cf_spread = sa["cf_spread"]
        self.cf_fixing_date = sa["cf_fixing_date"]
        self.cf_index_start = sa["cf_index_start"]
        self.cf_index_end = sa["cf_index_end"]
        self.cf_index_tau = sa["cf_index_tau"]
        self.pk_lo = np.ascontiguousarray(pk_lo, np.int64)
        self.pk_leg = np.ascontiguousarray(pk_leg, np.int64)
        self.pk_ratio = np.ascontiguousarray(pk_ratio, float)
        self.pk_cash_ratio = np.ascontiguousarray(pk_cash_ratio, float)
        self.pk_deriv_ratio = np.ascontiguousarray(pk_deriv_ratio, float)
        self.lv = np.zeros(self.nleg)
        self.err = 0


cdef inline double _dfd(MarketContext mk, int c, int day) noexcept:
    """F10: ``mk.df_day(c, day)`` with the memo read inline when the day is already in it (the
    same double: the memo holds what df_day computed); otherwise the call (which fills it)."""
    cdef double x
    if mk._has_memo and 0 <= day < mk.memo_days:
        x = mk._memo[c, day]
        if x != 0.0:
            return x
    return mk.df_day(c, day)


cdef double leg_value(PBook b, MarketContext mk, Py_ssize_t l) noexcept:
    return leg_value_from(b, mk, l, b.cf_lo[l])


cdef double leg_value_from(PBook b, MarketContext mk, Py_ssize_t l, long long lo) noexcept:
    """The value per unit of leg l at the context date: legkern.leg_value_risk's loop body
    without risk, statement for statement, from flow ``lo`` on (F10: flows before ``lo`` are
    paid at the context date; the caller's cursor), discount factors read inline (``_dfd``)."""
    cdef Py_ssize_t q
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
        Pp = _dfd(mk, c, day)
        if zs != 0.0:
            Pp = Pp * exp(-zs * tp)
        if b.cf_kind[q] == FIXED:
            amt = b.cf_amount[q]
            v += amt * Pp
            continue
        if b.cf_fixing_date[q] <= date:
            fi = b.cf_fixing_date[q] - mk.fix_base
            if fi < 0 or fi >= mk.fix_n:
                b.err = 1
                F = 0.0
            else:
                F = mk.fix[ix, fi]
                if F != F:
                    b.err = 1
                    F = 0.0
            amt = (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
            v += amt * Pp
            continue
        R = _dfd(mk, p, b.cf_index_start[q] - date) / _dfd(mk, p, b.cf_index_end[q] - date)
        F = (R - 1.0) / b.cf_index_tau[q]
        amt = (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
        v += amt * Pp
    return v


cpdef int cohort_values(PBook b, MarketContext mk, double[::1] pv, double[::1] pvc,
                        double[::1] pvd) noexcept:
    """One call per cohort-month: every leg valued once, then the package conversions
    (pkg_value_risk's loop, three ratio sets)."""
    cdef Py_ssize_t l, p, e
    cdef int c
    cdef int sd = mk.spot_day
    cdef double Prep = mk.df_day(mk.rep_curve, sd)
    cdef double x0, x1, x2, w0, w1, w2
    b.err = 0
    for l in range(b.nleg):
        b.lv[l] = leg_value(b, mk, l)
    for p in range(b.npkg):
        x0 = 0.0
        x1 = 0.0
        x2 = 0.0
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
        pv[p] = x0
        pvc[p] = x1
        pvd[p] = x2
    return b.err


cpdef double pkg_value(PBook b, MarketContext mk, Py_ssize_t p) noexcept:
    """One call per package-month, scalar: the package's legs valued here (a leg belongs to one
    package in these books), then the three conversions.  Returns pv; pvc, pvd in b.o_pvc,
    b.o_pvd."""
    cdef Py_ssize_t e, l
    cdef int c
    cdef int sd = mk.spot_day
    cdef double Prep = mk.df_day(mk.rep_curve, sd)
    cdef double x0 = 0.0, x1 = 0.0, x2 = 0.0, w0, w1, w2, v
    for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
        l = b.pk_leg[e]
        v = leg_value(b, mk, l)
        if b.lg_ccy[l] == mk.rep:
            x0 += b.pk_ratio[e] * v
            x1 += b.pk_cash_ratio[e] * v
            x2 += b.pk_deriv_ratio[e] * v
            continue
        c = b.lg_disc[l]
        w0 = b.pk_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w1 = b.pk_cash_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        w2 = b.pk_deriv_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd)
        x0 += w0 * v
        x1 += w1 * v
        x2 += w2 * v
    b.o_pvc = x1
    b.o_pvd = x2
    return x0
