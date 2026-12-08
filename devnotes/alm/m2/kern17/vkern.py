"""X17 valuation kernels (Cython pure-Python mode; compiled by ``m2/kern17/build.py``, runs as
plain Python uncompiled).  Not Milestone I code: core is not edited.

The valuation path of ``assetlib.values`` (``legkern.leg_value_risk`` + three
``pkg_value_risk`` passes, no risk) restated with the same arithmetic in the same order, so every
variant here is bit-equal to ``assetlib.values`` on the values it computes, except
``cohort_values_mtab`` (the per-month discount table, (ii)), which changes the discounting:

* ``cohort_values(b, mk, lv, pv, pvc, pvd)``      one cohort-month, every package (lean entry);
* ``rows_values(b, mk, rows, lv, pv, pvc, pvd)``  one cohort-month, only packages ``rows``
  (others left 0): skipping zero-unit rows, (iii);
* ``block_values(b, mks, lv, pv, pvc, pvd)``      one cohort over a block of months (one
  context per month; outputs [month, ...]): each flow read once for all months of the block, (i);
* ``cohort_values_mtab(b, mk, t, lv, pv, pvc, pvd)``  discount factors from the context's
  per-month table at the flow's model month (``df_month(c, cf_month - t)``) instead of the
  per-day memo, (ii).

``PBook`` holds a leg book's arrays (``legkern.Book``'s, built from ``attach``'s set arrays) and
the package arrays.
"""
import cython
import numpy as np

if cython.compiled:
    from cython.cimports.libc.math import exp
    from cython.cimports.almcore.marketlib.context import MarketContext
else:
    from math import exp
    from almcore.marketlib.context import MarketContext

FIXED = cython.declare(cython.int, 0)


@cython.final
@cython.cclass
class PBook:
    nleg = cython.declare(cython.Py_ssize_t, visibility="readonly")
    npkg = cython.declare(cython.Py_ssize_t, visibility="readonly")
    err = cython.declare(cython.int, visibility="readonly")
    cf_lo: cython.longlong[::1]
    lg_ccy: cython.int[::1]
    lg_disc: cython.int[::1]
    lg_proj: cython.int[::1]
    lg_index: cython.int[::1]
    lg_zs: cython.double[::1]
    cf_kind: cython.int[::1]
    cf_date: cython.int[::1]
    cf_month: cython.int[::1]
    cf_amount: cython.double[::1]
    cf_nominal: cython.double[::1]
    cf_accrual_period: cython.double[::1]
    cf_gearing: cython.double[::1]
    cf_spread: cython.double[::1]
    cf_fixing_date: cython.int[::1]
    cf_index_start: cython.int[::1]
    cf_index_end: cython.int[::1]
    cf_index_tau: cython.double[::1]
    pk_lo: cython.longlong[::1]
    pk_leg: cython.longlong[::1]
    pk_ratio: cython.double[::1]
    pk_cash_ratio: cython.double[::1]
    pk_deriv_ratio: cython.double[::1]

    def __init__(self, sa, pk_lo, pk_leg, pk_ratio, pk_cash_ratio, pk_deriv_ratio):
        self.nleg = len(sa["cf_lo"]) - 1
        self.npkg = len(pk_lo) - 1
        self.err = 0
        self.cf_lo = sa["cf_lo"]
        self.lg_ccy = sa["lg_ccy"]
        self.lg_disc = sa["lg_disc"]
        self.lg_proj = sa["lg_proj"]
        self.lg_index = sa["lg_index"]
        self.lg_zs = sa["lg_zs"]
        self.cf_kind = sa["cf_kind"]
        self.cf_date = sa["cf_date"]
        self.cf_month = sa["cf_month"]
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


@cython.cfunc
@cython.exceptval(check=False)
def _amount(b: PBook, mk: MarketContext, q: cython.Py_ssize_t, ix: cython.int,
            p: cython.int, date: cython.int) -> cython.double:
    """Amount of flow q seen from ``date`` (legkern's three cases)."""
    fi: cython.int
    F: cython.double
    R: cython.double
    if b.cf_kind[q] == FIXED:
        return b.cf_amount[q]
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
        return (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]
    R = mk.df_day(p, b.cf_index_start[q] - date) / mk.df_day(p, b.cf_index_end[q] - date)
    F = (R - 1.0) / b.cf_index_tau[q]
    return (b.cf_gearing[q] * F + b.cf_spread[q]) * b.cf_accrual_period[q] * b.cf_nominal[q]


@cython.cfunc
@cython.exceptval(check=False)
def _leg(b: PBook, mk: MarketContext, l: cython.Py_ssize_t) -> cython.double:
    q: cython.Py_ssize_t
    c: cython.int = b.lg_disc[l]
    p: cython.int = b.lg_proj[l]
    ix: cython.int = b.lg_index[l]
    zs: cython.double = b.lg_zs[l]
    date: cython.int = mk.date
    day: cython.int
    tp: cython.double
    Pp: cython.double
    v: cython.double = 0.0
    for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
        day = b.cf_date[q] - date
        if day <= 0:
            continue
        tp = day / 365.0
        Pp = mk.df_day(c, day)
        if zs != 0.0:
            Pp = Pp * exp(-zs * tp)
        v += _amount(b, mk, q, ix, p, date) * Pp
    return v


@cython.cfunc
@cython.exceptval(check=False)
def _pkg(b: PBook, mk: MarketContext, p: cython.Py_ssize_t, lv: cython.double[::1],
         pv: cython.double[::1], pvc: cython.double[::1], pvd: cython.double[::1]) -> cython.void:
    """Package p from its legs' values lv (pkg_value_risk's loop, three ratio sets; the
    spot-date terms are evaluated per ratio set exactly as the three passes do)."""
    e: cython.Py_ssize_t
    l: cython.Py_ssize_t
    c: cython.int
    sd: cython.int = mk.spot_day
    Prep: cython.double = mk.df_day(mk.rep_curve, sd)
    x0: cython.double = 0.0
    x1: cython.double = 0.0
    x2: cython.double = 0.0
    for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
        l = b.pk_leg[e]
        if b.lg_ccy[l] == mk.rep:
            x0 += b.pk_ratio[e] * lv[l]
            x1 += b.pk_cash_ratio[e] * lv[l]
            x2 += b.pk_deriv_ratio[e] * lv[l]
            continue
        c = b.lg_disc[l]
        x0 += b.pk_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd) * lv[l]
        x1 += b.pk_cash_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd) * lv[l]
        x2 += b.pk_deriv_ratio[e] * mk.fxq[b.lg_ccy[l]] * Prep / mk.df_day(c, sd) * lv[l]
    pv[p] = x0
    pvc[p] = x1
    pvd[p] = x2


@cython.ccall
def cohort_values(b: PBook, mk: MarketContext, lv: cython.double[::1], pv: cython.double[::1],
                  pvc: cython.double[::1], pvd: cython.double[::1]) -> cython.int:
    l: cython.Py_ssize_t
    p: cython.Py_ssize_t
    b.err = 0
    for l in range(b.nleg):
        lv[l] = _leg(b, mk, l)
    for p in range(b.npkg):
        _pkg(b, mk, p, lv, pv, pvc, pvd)
    return b.err


@cython.ccall
def rows_values(b: PBook, mk: MarketContext, rows: cython.longlong[::1],
                lv: cython.double[::1], pv: cython.double[::1], pvc: cython.double[::1],
                pvd: cython.double[::1]) -> cython.int:
    """Only packages ``rows`` (their legs and the package sums); outputs of other packages and
    legs are left as given (the caller passes zeros)."""
    i: cython.Py_ssize_t
    e: cython.Py_ssize_t
    p: cython.Py_ssize_t
    l: cython.Py_ssize_t
    b.err = 0
    for i in range(rows.shape[0]):
        p = rows[i]
        for e in range(b.pk_lo[p], b.pk_lo[p + 1]):
            l = b.pk_leg[e]
            lv[l] = _leg(b, mk, l)
        _pkg(b, mk, p, lv, pv, pvc, pvd)
    return b.err


@cython.ccall
def block_values(b: PBook, mks: list, lv: cython.double[:, ::1], pv: cython.double[:, ::1],
                 pvc: cython.double[:, ::1], pvd: cython.double[:, ::1]) -> cython.int:
    """One cohort over the months of ``mks`` (one context each): for each leg, each flow is read
    once and discounted at every month of the block (accumulated per month in flow order, as
    the per-month kernel does); then the packages per month."""
    nm: cython.Py_ssize_t = len(mks)
    m: cython.Py_ssize_t
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    p: cython.Py_ssize_t
    c: cython.int
    pj: cython.int
    ix: cython.int
    zs: cython.double
    day: cython.int
    tp: cython.double
    Pp: cython.double
    mk: MarketContext
    dates = np.empty(nm, np.int32)
    dt: cython.int[::1] = dates
    for m in range(nm):
        mk = mks[m]
        dt[m] = mk.date
    b.err = 0
    for l in range(b.nleg):
        c = b.lg_disc[l]
        pj = b.lg_proj[l]
        ix = b.lg_index[l]
        zs = b.lg_zs[l]
        for m in range(nm):
            lv[m, l] = 0.0
        for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
            for m in range(nm):
                day = b.cf_date[q] - dt[m]
                if day <= 0:
                    continue
                mk = mks[m]
                tp = day / 365.0
                Pp = mk.df_day(c, day)
                if zs != 0.0:
                    Pp = Pp * exp(-zs * tp)
                lv[m, l] += _amount(b, mk, q, ix, pj, dt[m]) * Pp
    for m in range(nm):
        mk = mks[m]
        for p in range(b.npkg):
            _pkg(b, mk, p, lv[m], pv[m], pvc[m], pvd[m])
    return b.err


@cython.ccall
def cohort_values_mtab(b: PBook, mk: MarketContext, t: cython.int, lv: cython.double[::1],
                       pv: cython.double[::1], pvc: cython.double[::1],
                       pvd: cython.double[::1]) -> cython.int:
    """(ii) As ``cohort_values`` with each flow discounted at the per-month table point of its
    model month (cf_month - t months after the close of month t: the end of the flow's month) instead of its day:
    exact only for flows on month nodes; other flows move by up to a month's discounting."""
    l: cython.Py_ssize_t
    q: cython.Py_ssize_t
    p: cython.Py_ssize_t
    c: cython.int
    pj: cython.int
    ix: cython.int
    zs: cython.double
    m: cython.int
    date: cython.int = mk.date
    day: cython.int
    v: cython.double
    Pp: cython.double
    b.err = 0
    for l in range(b.nleg):
        c = b.lg_disc[l]
        pj = b.lg_proj[l]
        ix = b.lg_index[l]
        zs = b.lg_zs[l]
        v = 0.0
        for q in range(b.cf_lo[l], b.cf_lo[l + 1]):
            day = b.cf_date[q] - date
            if day <= 0:
                continue
            m = b.cf_month[q] - t
            Pp = mk.df_month(c, m)
            if zs != 0.0:
                Pp = Pp * exp(-zs * (m / 12.0))
            v += _amount(b, mk, q, ix, pj, date) * Pp
        lv[l] = v
    for p in range(b.npkg):
        _pkg(b, mk, p, lv, pv, pvc, pvd)
    return b.err


@cython.ccall
def universe_values(src: PBook, mk: MarketContext, srows: cython.longlong[::1],
                    cpk: cython.longlong[::1], cb: PBook,
                    pslot: cython.longlong[::1], lslot: cython.longlong[::1],
                    done: cython.uchar[::1], tlv: cython.double[::1], tpv: cython.double[::1],
                    tpvc: cython.double[::1], tpvd: cython.double[::1],
                    slv: cython.double[::1], spv: cython.double[::1], spvc: cython.double[::1],
                    spvd: cython.double[::1],
                    lv: cython.double[::1], pv: cython.double[::1], pvc: cython.double[::1],
                    pvd: cython.double[::1]) -> cython.Py_ssize_t:
    """X17 (v): source rows ``srows`` of a path's universe table at one month (by slot
    ``pslot`` / ``lslot``; ``done`` marks slots computed), filling the slots not yet done
    with the same arithmetic as ``rows_values`` (scratch ``s*`` dense over the source), then
    gathering into a cohort's outputs: package ``cpk[i]`` of cohort book ``cb`` is source
    package ``srows[i]`` (same legs in the same order).  Returns the number computed;
    ``src.err`` is set on a missing fixing."""
    i: cython.Py_ssize_t
    e: cython.Py_ssize_t
    j: cython.Py_ssize_t
    s: cython.Py_ssize_t
    c: cython.Py_ssize_t
    k: cython.Py_ssize_t
    l: cython.Py_ssize_t
    x: cython.double
    n: cython.Py_ssize_t = 0
    src.err = 0
    for i in range(srows.shape[0]):
        s = srows[i]
        k = pslot[s]
        if not done[k]:
            for e in range(src.pk_lo[s], src.pk_lo[s + 1]):
                l = src.pk_leg[e]
                x = _leg(src, mk, l)
                slv[l] = x
                tlv[lslot[l]] = x
            _pkg(src, mk, s, slv, spv, spvc, spvd)
            tpv[k] = spv[s]
            tpvc[k] = spvc[s]
            tpvd[k] = spvd[s]
            done[k] = 1
            n += 1
        c = cpk[i]
        pv[c] = tpv[k]
        pvc[c] = tpvc[k]
        pvd[c] = tpvd[k]
        j = cb.pk_lo[c]
        for e in range(src.pk_lo[s], src.pk_lo[s + 1]):
            lv[cb.pk_leg[j]] = tlv[lslot[src.pk_leg[e]]]
            j += 1
    return n
