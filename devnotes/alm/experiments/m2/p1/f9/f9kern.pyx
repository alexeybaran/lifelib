# cython: language_level=3, boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""F9: the step's valuation kernel (m2/native/nkern: nlegkern.leg_value, nstep.value_held) taken
apart.  Counts of what it does per bound row, and stage-by-stage variants over the same rows
(each returns a checksum so nothing is optimised away):
  s_sched   live-flow loop: schedule access and the day test only (sum of amounts)
  s_df      + the discount factor per flow (MarketContext.df_day: the per-day memo)
  s_dfm     the same with the memo read inline (no cpdef call), warm memo only
  s_dfz     + the z-spread factor exp(-zs tp) per flow (as leg_value)
  s_dfzt    the z-spread factor from a per-(zs, day) table built once per process (exact)
  s_leg     leg_value per leg (fixed, fixed-fixing and projected floating flows)
  s_full    value_held (legs + package accumulation of pv, pvc, pvd), production
  s_pv      legs + package accumulation of pv only
  s_rec     receipts_add (units to legs, legs x receipts table column)
  s_mar     margin_add
  s_inl     value_held with the memo read inline (no df_day call per flow); bit-equal; modes:
            0 pv, pvc, pvd (production), 1 pv only, 2 derivative rows (netting set) pvd only
  s_fac     s_inl mode 0 with the z-spread factor split exp(-zs (T-d0)/365) per flow (a
            per-book constant) x exp(zs (date-d0)/365) per leg and month: one multiply per
            flow instead of an exp; not bit-equal (a few ulp, reported)
Memo helpers: memo_copy (the context's per-day memo), memo_prefill (fill given (curve, day)
cells with the same df(c, day/365) the lazy fill computes), live_by_pkg (live flows per held row).
"""
from libc.math cimport exp
from libc.string cimport memset
import numpy as np
from nkern.nlegkern cimport PBook, leg_value
from nkern.nstep cimport NBook, NAcc, value_held, receipts_add, margin_add
from almcore.marketlib.context cimport MarketContext

cdef int FIXED = 0


def counts(NBook b, MarketContext mk, long long[::1] hist_days, double[::1] out):
    """out[:] += (rows, legs, flows, live, fixed live, float fixed live, float projected live,
    zs live (exp calls), df_day calls in legs, pkg legs in other currency (3 df_day each))."""
    cdef Py_ssize_t i, e, l, q, p
    cdef int day
    cdef int date = mk.date
    for i in range(b.nrows):
        p = b.rows[i]
        out[0] += 1
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            out[1] += 1
            if b.lg_ccy[l] != mk.rep:
                out[9] += 1
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                out[2] += 1
                day = b.cf_date[q] - date
                if day <= 0:
                    continue
                out[3] += 1
                hist_days[min(day // 365, hist_days.shape[0] - 1)] += 1
                out[8] += 1
                if b.lg_zs[l] != 0.0:
                    out[7] += 1
                if b.cf_kind[q] == FIXED:
                    out[4] += 1
                elif b.cf_fixing_date[q] <= date:
                    out[5] += 1
                else:
                    out[6] += 1
                    out[8] += 2


def s_sched(NBook b, MarketContext mk):
    cdef Py_ssize_t i, e, l, q, p
    cdef int date = mk.date
    cdef double v = 0.0
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                if b.cf_date[q] - date <= 0:
                    continue
                v += b.cf_amount[q]
    return v


def s_df(NBook b, MarketContext mk):
    cdef Py_ssize_t i, e, l, q, p
    cdef int date = mk.date, day
    cdef double v = 0.0
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                day = b.cf_date[q] - date
                if day <= 0:
                    continue
                v += b.cf_amount[q] * mk.df_day(b.lg_disc[l], day)
    return v


def s_dfm(NBook b, MarketContext mk):
    cdef Py_ssize_t i, e, l, q, p
    cdef int date = mk.date, day, c
    cdef double v = 0.0
    cdef double[:, ::1] M = mk._memo
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            c = b.lg_disc[l]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                day = b.cf_date[q] - date
                if day <= 0:
                    continue
                v += b.cf_amount[q] * M[c, day]
    return v


def s_dfz(NBook b, MarketContext mk):
    cdef Py_ssize_t i, e, l, q, p
    cdef int date = mk.date, day
    cdef double v = 0.0, Pp, zs
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            zs = b.lg_zs[l]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                day = b.cf_date[q] - date
                if day <= 0:
                    continue
                Pp = mk.df_day(b.lg_disc[l], day)
                if zs != 0.0:
                    Pp = Pp * exp(-zs * (day / 365.0))
                v += b.cf_amount[q] * Pp
    return v


def s_dfzt(NBook b, MarketContext mk, long long[::1] zid, double[:, ::1] E):
    """As s_dfz with exp(-zs tp) read from E[zid[leg], day] (filled once: the same double)."""
    cdef Py_ssize_t i, e, l, q, p
    cdef int date = mk.date, day
    cdef double v = 0.0, Pp
    cdef long long z
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            z = zid[l]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                day = b.cf_date[q] - date
                if day <= 0:
                    continue
                Pp = mk.df_day(b.lg_disc[l], day)
                if z >= 0:
                    Pp = Pp * E[z, day]
                v += b.cf_amount[q] * Pp
    return v


def s_leg(NBook b, MarketContext mk):
    cdef Py_ssize_t i, e, p
    cdef double v = 0.0
    for i in range(b.nrows):
        p = b.rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            v += leg_value(b, mk, b.pk_leg[e])
    return v


def s_full(NBook b, MarketContext mk):
    return value_held(b, mk)


def s_pv(NBook b, MarketContext mk):
    """Legs, then pv only (what a month without a reader of pvc / pvd needs)."""
    cdef Py_ssize_t i, e, p, l
    cdef int c, sd = mk.spot_day
    cdef double Prep = mk.df_day(mk.rep_curve, sd)
    cdef double x0, lvv
    cdef double v = 0.0
    for i in range(b.nrows):
        p = b.rows[i]
        x0 = 0.0
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            lvv = leg_value(b, mk, l)
            if b.lg_ccy[l] == mk.rep:
                x0 += b.pk_ratio[e] * lvv
            else:
                c = b.lg_disc[l]
                x0 += b.pk_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd) * lvv
        v += x0
    return v


def s_rec(NBook b, int m, NAcc acc):
    return receipts_add(b, m, acc)


def s_mar(NBook b, NAcc acc):
    return margin_add(b, acc)


def fill_E(double[::1] zs_values, int ndays):
    """E[z, day] = exp(-zs * (day / 365.0)), the leg kernel's expression for every day."""
    import numpy as np
    out = np.zeros((zs_values.shape[0], ndays))
    cdef double[:, ::1] E = out
    cdef Py_ssize_t z, d
    for z in range(zs_values.shape[0]):
        for d in range(ndays):
            E[z, d] = exp(-zs_values[z] * (d / 365.0))
    return out


# ---- inline memo read (F9 B2/B3) --------------------------------------------------------------
cdef inline double[:, ::1] _memo_of(MarketContext mk):
    if mk._has_memo == 0 and mk.memo_days > 1:
        mk.df_day(mk.rep_curve, 1)          # allocates the memo (the same value it would hold)
    return mk._memo


cdef inline double _dfm(MarketContext mk, double[:, ::1] M, int c, int day) noexcept:
    cdef double x
    if 0 <= day < M.shape[1]:
        x = M[c, day]
        if x != 0.0:
            return x
    return mk.df_day(c, day)


cdef double _leg_inl(NBook b, MarketContext mk, double[:, ::1] M, Py_ssize_t l,
                     double[::1] A, double Bl, bint fac, long long[::1] cur, bint usecur) noexcept:
    """nlegkern.leg_value statement for statement, df_day read inline from the memo
    (fac: the z-spread factor as A[q] * Bl)."""
    cdef Py_ssize_t q
    cdef int c = b.lg_disc[l]
    cdef int p = b.lg_proj[l]
    cdef int ix = b.lg_index[l]
    cdef double zs = b.lg_zs[l]
    cdef int date = mk.date
    cdef int day, fi
    cdef double tp, Pp, R, F, amt
    cdef double v = 0.0
    cdef long long lo = b.cf_lo[l], hi = b.cf_lo[l + 1]
    if usecur:
        # first flow not yet paid: dates only move forward, so the cursor only advances; flows
        # after it are still tested (exact whatever the flow order)
        while cur[l] < hi and b.cf_date[cur[l]] <= date:
            cur[l] += 1
        lo = cur[l]
    for q in range(lo, hi):
        day = b.cf_date[q] - date
        if day <= 0:
            continue
        tp = day / 365.0
        Pp = _dfm(mk, M, c, day)
        if zs != 0.0:
            if fac:
                Pp = Pp * (A[q] * Bl)
            else:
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
        R = _dfm(mk, M, p, b.cf_index_start[q] - date) / _dfm(mk, M, p, b.cf_index_end[q] - date)
        F = (R - 1.0) / b.cf_index_tau[q]
        amt = (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
        v += amt * Pp
    return v


cdef double _run(NBook b, MarketContext mk, int mode, double[::1] A, int d0, bint fac,
                 long long[::1] cur, bint usecur) noexcept:
    cdef double[:, ::1] M = _memo_of(mk)
    cdef Py_ssize_t i, e, p, l
    cdef int c, sd = mk.spot_day
    cdef double Prep = _dfm(mk, M, mk.rep_curve, sd)
    cdef double x0, x1, x2, w, f, Bl
    b.err = 0
    if b.npkg:
        memset(&b.pv[0], 0, b.npkg * sizeof(double))
        memset(&b.pvc[0], 0, b.npkg * sizeof(double))
        memset(&b.pvd[0], 0, b.npkg * sizeof(double))
    for i in range(b.nrows):
        p = b.rows[i]
        if mode == 2 and b.netting[p] < 0:
            continue
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            Bl = exp(b.lg_zs[l] * ((mk.date - d0) / 365.0)) if fac and b.lg_zs[l] != 0.0 else 1.0
            b.lv[l] = _leg_inl(b, mk, M, l, A, Bl, fac, cur, usecur)
        x0 = x1 = x2 = 0.0
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            if b.lg_ccy[l] == mk.rep:
                if mode != 2:
                    x0 += b.pk_ratio[e] * b.lv[l]
                if mode == 0:
                    x1 += b.pk_cash_ratio[e] * b.lv[l]
                if mode != 1:
                    x2 += b.pk_deriv_ratio[e] * b.lv[l]
                continue
            c = b.lg_disc[l]
            f = mk.fxq[b.lg_ccy[l]]
            if mode != 2:
                w = b.pk_ratio[e] * f * Prep / _dfm(mk, M, c, sd)
                x0 += w * b.lv[l]
            if mode == 0:
                w = b.pk_cash_ratio[e] * f * Prep / _dfm(mk, M, c, sd)
                x1 += w * b.lv[l]
            if mode != 1:
                w = b.pk_deriv_ratio[e] * f * Prep / _dfm(mk, M, c, sd)
                x2 += w * b.lv[l]
        b.pv[p] = x0
        b.pvc[p] = x1
        b.pvd[p] = x2
    return b.err


_Z = np.zeros(1)
_ZL = np.zeros(1, np.int64)


def s_inl(NBook b, MarketContext mk, int mode):
    return _run(b, mk, mode, _Z, 0, False, _ZL, False)


def s_cur(NBook b, MarketContext mk, int mode, long long[::1] cur):
    """s_inl with a per-leg cursor past the paid flows (cur: cf_lo[:-1] at the first month)."""
    return _run(b, mk, mode, _Z, 0, False, cur, True)


def s_fac(NBook b, MarketContext mk, double[::1] A, int d0):
    return _run(b, mk, 0, A, d0, True, _ZL, False)


def s_faccur(NBook b, MarketContext mk, double[::1] A, int d0, long long[::1] cur):
    return _run(b, mk, 0, A, d0, True, cur, True)


def cur0(NBook b):
    return np.array(b.cf_lo[:b.nleg], np.int64)


def fac_A(NBook b, int d0):
    """A[q] = exp(-zs (T_q - d0) / 365) for flows of z-spread legs (1 elsewhere)."""
    out = np.ones(b.cf_date.shape[0])
    cdef double[::1] A = out
    cdef Py_ssize_t l, q
    for l in range(b.nleg):
        if b.lg_zs[l] != 0.0:
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                A[q] = exp(-b.lg_zs[l] * ((b.cf_date[q] - d0) / 365.0))
    return out


def memo_copy(MarketContext mk):
    if mk._has_memo == 0:
        return np.zeros((0, 0))
    return np.array(mk._memo, copy=True)


def memo_prefill(MarketContext mk, int[::1] cs, int[::1] ds):
    """M[c, d] = df(c, d / 365) for the given cells (what df_day's lazy fill stores)."""
    cdef double[:, ::1] M = _memo_of(mk)
    cdef Py_ssize_t k
    for k in range(cs.shape[0]):
        M[cs[k], ds[k]] = mk.df(cs[k], ds[k] / 365.0)
    return cs.shape[0]


def live_by_pkg(NBook b, int date, double[::1] out):
    """out[p] += live flows (date < payment) of each held row p."""
    cdef Py_ssize_t i, e, l, p
    cdef long long q, n
    for i in range(b.nrows):
        p = b.rows[i]
        n = 0
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
                if b.cf_date[q] > date:
                    n += 1
        out[p] += n
    return 0
