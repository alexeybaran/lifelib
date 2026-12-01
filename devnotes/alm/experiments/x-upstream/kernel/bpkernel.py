# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""Batch NPV kernel over BondPortfolio's prepared legs (X-UPSTREAM, experiment code).

Python-authored Cython (pure-Python mode): runs as plain Python, and compiles
with ``cythonize`` to C. It reproduces ``Valuation[scen_id, t].npv(b)`` of
lifelib-assets' BondPortfolio for every bond of one (scen_id, t) item, from

* the model's own CSR leg arrays (``Legs.cf_lo/cf_date/cf_amount/cf_ex_date``,
  ``bk_spread_idx``): no schedule, calendar or coupon logic is re-implemented;
* the curve inputs of the item (``Data`` arrays): ZeroCurve (linear in the
  continuous zero rate, flat-forward extrapolation) or FlatForward, the
  ZeroSpreaded round trip for bonds with a spread;
* the three occurrence flags (R, T, F).

Same operation order as the model's Cells (sequential ``+=`` in leg order,
the ZeroSpreaded round trip without algebraic shortcut, ``x / D(npvDate)``),
so the result is meant to be bit-identical. Curve quantities are memoised per
day offset ``kd``, as the model's cached Cells are.

This is an independent re-statement of the model's formulas for measurement
purposes; it is not part of either library.
"""

import cython


if cython.compiled:
    from cython.cimports.libc.math import exp, log, pow as cpow, fabs
else:
    from math import exp, log, fabs
    from math import pow as cpow

COMP_SIMPLE = cython.declare(cython.int, 0)
COMP_COMPOUNDED = cython.declare(cython.int, 1)
COMP_CONTINUOUS = cython.declare(cython.int, 2)
COMP_SIMPLE_THEN_COMPOUNDED = cython.declare(cython.int, 3)
COMP_COMPOUNDED_THEN_SIMPLE = cython.declare(cython.int, 4)
FREQ_NO_FREQUENCY = cython.declare(cython.int, -1)
FREQ_ONCE = cython.declare(cython.int, 0)
DC_ACT360 = cython.declare(cython.int, 1)
DC_ACT365F = cython.declare(cython.int, 2)
DC_30360_USA = cython.declare(cython.int, 10)
DC_30360_BB = cython.declare(cython.int, 11)
DC_30360_EU = cython.declare(cython.int, 12)
CURVE_ZERO = cython.declare(cython.int, 0)
CURVE_FLAT = cython.declare(cython.int, 1)
MAX_SERIAL = cython.declare(cython.int, 109574)
QL_EPSILON = cython.declare(cython.double, 2.220446049250313e-16)
CLOSE_N = cython.declare(cython.double, 42.0)

# error codes (the model raises ValueError with pureql's text; the kernel returns a code)
ERR_OK = cython.declare(cython.int, 0)
ERR_RANGE = cython.declare(cython.int, 1)        # time past max curve time / negative time
ERR_RATE = cython.declare(cython.int, 2)         # invalid InterestRate convention / non-positive compound factor
ERR_DC = cython.declare(cython.int, 3)           # unsupported day counter
ERR_CURVE = cython.declare(cython.int, 4)        # unsupported curve type / bad nodes


@cython.cclass
class Ctx:
    """The market of one (scen_id, t) item and its per-kd memo."""
    v: cython.int
    ctype: cython.int
    cdc: cython.int
    ccomp: cython.int
    cfreq: cython.int
    extrap: cython.bint
    flat: cython.double
    scomp: cython.int
    sfreq: cython.int
    n: cython.int
    nt: cython.double[::1]
    nzc: cython.double[::1]
    nslope: cython.double[::1]
    maxt: cython.double
    yy: cython.int[::1]
    mm: cython.int[::1]
    dd: cython.int[::1]
    leap: cython.int[::1]
    memo_t: cython.double[::1]
    memo_df: cython.double[::1]
    memo_zb: cython.double[::1]
    memo_zs: cython.double[:, ::1]
    flag_zs: cython.schar[:, ::1]
    mode: cython.int
    flag: cython.schar[::1]
    err: cython.int


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _day_count(c: Ctx, dc: cython.int, d1: cython.int, d2: cython.int) -> cython.long:
    dd1: cython.int
    dd2: cython.int
    mm1: cython.int
    mm2: cython.int
    yy1: cython.int
    yy2: cython.int
    if dc == DC_ACT360 or dc == DC_ACT365F:
        return d2 - d1
    dd1 = c.dd[d1]
    dd2 = c.dd[d2]
    mm1 = c.mm[d1]
    mm2 = c.mm[d2]
    yy1 = c.yy[d1]
    yy2 = c.yy[d2]
    if dc == DC_30360_USA:
        if mm1 == 2 and dd1 == 28 + c.leap[d1]:
            if mm2 == 2 and dd2 == 28 + c.leap[d2]:
                dd2 = 30
            dd1 = 30
        if dd2 == 31 and dd1 >= 30:
            dd2 = 30
        if dd1 == 31:
            dd1 = 30
    elif dc == DC_30360_BB:
        if dd1 == 31:
            dd1 = 30
        if dd2 == 31 and dd1 == 30:
            dd2 = 30
    elif dc == DC_30360_EU:
        if dd1 == 31:
            dd1 = 30
        if dd2 == 31:
            dd2 = 30
    else:
        c.err = ERR_DC
        return 0
    return 360 * (yy2 - yy1) + 30 * (mm2 - mm1) + (dd2 - dd1)


@cython.cfunc
@cython.exceptval(check=False)
def _year_fraction(c: Ctx, dc: cython.int, d1: cython.int, d2: cython.int) -> cython.double:
    if dc == DC_ACT360:
        return (cython.cast(cython.double, d2 - d1) + 0.0) / 360.0
    elif dc == DC_ACT365F:
        return cython.cast(cython.double, d2 - d1) / 365.0
    return cython.cast(cython.double, _day_count(c, dc, d1, d2)) / 360.0


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _rate_ok(comp: cython.int, freq: cython.int) -> cython.bint:
    if comp == COMP_COMPOUNDED or comp == COMP_SIMPLE_THEN_COMPOUNDED or comp == COMP_COMPOUNDED_THEN_SIMPLE:
        if not (freq != FREQ_ONCE and freq != FREQ_NO_FREQUENCY):
            return False
    return True


@cython.cfunc
@cython.exceptval(check=False)
def _compound_factor(c: Ctx, r: cython.double, comp: cython.int, freq: cython.int,
                     tt: cython.double) -> cython.double:
    f: cython.double = cython.cast(cython.double, freq)
    if not (tt >= 0.0):
        c.err = ERR_RANGE
        return 1.0
    if comp == COMP_SIMPLE:
        return 1.0 + r * tt
    elif comp == COMP_COMPOUNDED:
        return cpow(1.0 + r / f, f * tt)
    elif comp == COMP_CONTINUOUS:
        return exp(r * tt)
    elif comp == COMP_SIMPLE_THEN_COMPOUNDED:
        if tt <= 1.0 / f:
            return 1.0 + r * tt
        return cpow(1.0 + r / f, f * tt)
    elif comp == COMP_COMPOUNDED_THEN_SIMPLE:
        if tt > 1.0 / f:
            return 1.0 + r * tt
        return cpow(1.0 + r / f, f * tt)
    c.err = ERR_RATE
    return 1.0


@cython.cfunc
@cython.exceptval(check=False)
def _implied_rate(c: Ctx, compound: cython.double, comp: cython.int, freq: cython.int,
                  tt: cython.double) -> cython.double:
    f: cython.double = cython.cast(cython.double, freq)
    r: cython.double
    if not (compound > 0.0):
        c.err = ERR_RATE
        return 0.0
    if compound == 1.0:
        if not (tt >= 0.0):
            c.err = ERR_RANGE
        return 0.0
    if not (tt > 0.0):
        c.err = ERR_RANGE
        return 0.0
    if comp == COMP_SIMPLE:
        r = (compound - 1.0) / tt
    elif comp == COMP_COMPOUNDED:
        r = (cpow(compound, 1.0 / (f * tt)) - 1.0) * f
    elif comp == COMP_CONTINUOUS:
        r = log(compound) / tt
    elif comp == COMP_SIMPLE_THEN_COMPOUNDED:
        if tt <= 1.0 / f:
            r = (compound - 1.0) / tt
        else:
            r = (cpow(compound, 1.0 / (f * tt)) - 1.0) * f
    elif comp == COMP_COMPOUNDED_THEN_SIMPLE:
        if tt > 1.0 / f:
            r = (compound - 1.0) / tt
        else:
            r = (cpow(compound, 1.0 / (f * tt)) - 1.0) * f
    else:
        c.err = ERR_RATE
        return 0.0
    return r


@cython.cfunc
@cython.exceptval(check=False)
def _locate(c: Ctx, x: cython.double) -> cython.int:
    lo: cython.int
    hi: cython.int
    mid: cython.int
    n: cython.int = c.n
    if x < c.nt[0]:
        return 0
    elif x > c.nt[n - 1]:
        return n - 2
    lo = 0
    hi = n - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if x < c.nt[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo - 1


@cython.cfunc
@cython.exceptval(check=False)
def _close_enough(x: cython.double, y: cython.double) -> cython.bint:
    diff: cython.double
    tol: cython.double = CLOSE_N * QL_EPSILON
    if x == y:
        return True
    diff = fabs(x - y)
    if x == 0.0 or y == 0.0:
        return diff < tol * tol
    return diff <= tol * fabs(x) or diff <= tol * fabs(y)


@cython.cfunc
@cython.exceptval(check=False)
def _fill(c: Ctx, kd: cython.int) -> cython.void:
    """curve_time(kd), range_ok(kd) and discount_core(kd), memoised."""
    tt: cython.double
    r: cython.double
    i: cython.int
    tl: cython.double
    zmax: cython.double
    inst: cython.double
    tt = _year_fraction(c, c.cdc, c.v, c.v + kd)
    c.memo_t[kd] = tt
    # range_ok
    if not (tt >= 0.0):
        c.err = ERR_RANGE
    elif not (c.extrap or tt <= c.maxt or _close_enough(tt, c.maxt)):
        c.err = ERR_RANGE
    # discount_core
    if c.ctype == CURVE_ZERO:
        if tt == 0.0:
            c.memo_df[kd] = 1.0
        else:
            tl = c.nt[c.n - 1]
            if tt <= tl:
                i = _locate(c, tt)
                r = c.nzc[i] + (tt - c.nt[i]) * c.nslope[i]
            else:
                zmax = c.nzc[c.n - 1]
                i = _locate(c, tl)
                inst = zmax + tl * c.nslope[i]
                r = (zmax * tl + inst * (tt - tl)) / tt
            c.memo_df[kd] = exp(-r * tt)
    else:
        c.memo_df[kd] = 1.0 / _compound_factor(c, c.flat, c.ccomp, c.cfreq, tt)
    c.flag[kd] = 1


@cython.cfunc
@cython.exceptval(check=False)
def _discount(c: Ctx, kd: cython.int) -> cython.double:
    if c.flag[kd] == 0:
        _fill(c, kd)
    return c.memo_df[kd]


@cython.cfunc
@cython.exceptval(check=False)
def _zs_discount(c: Ctx, kd: cython.int, z: cython.double) -> cython.double:
    tt: cython.double
    zr: cython.double
    rc: cython.double
    if c.flag[kd] == 0:
        _fill(c, kd)
    tt = c.memo_t[kd]
    if tt == 0.0:
        return 1.0
    if c.flag[kd] == 1:
        # zs_base(kd): the plain curve's zero rate in the spread convention
        c.memo_zb[kd] = _implied_rate(c, 1.0 / c.memo_df[kd], c.scomp, c.sfreq, tt)
        c.flag[kd] = 2
    zr = c.memo_zb[kd] + z
    rc = _implied_rate(c, _compound_factor(c, zr, c.scomp, c.sfreq, tt),
                       COMP_CONTINUOUS, FREQ_NO_FREQUENCY, tt)
    return exp(-rc * tt)


@cython.cfunc
@cython.exceptval(check=False)
def _zs_any(c: Ctx, kd: cython.int, z: cython.double, idx: cython.longlong) -> cython.double:
    """mode 0: the model's per-flow ZeroSpreaded round trip; 1: the same, memoised per (kd, spread id);
    2: NOT the model's convention -- a continuously compounded additive spread, D(t) * exp(-z t)."""
    tt: cython.double
    if c.mode == 0:
        return _zs_discount(c, kd, z)
    if c.mode == 1:
        if c.flag_zs[kd, idx] == 0:
            c.memo_zs[kd, idx] = _zs_discount(c, kd, z)
            c.flag_zs[kd, idx] = 1
        return c.memo_zs[kd, idx]
    if c.flag[kd] == 0:
        _fill(c, kd)
    tt = c.memo_t[kd]
    if tt == 0.0:
        return 1.0
    return c.memo_df[kd] * exp(-z * tt)


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _has_occurred(d: cython.int, ref: cython.int, include_flag: cython.int, eval_date: cython.int,
                  todays: cython.int, ref_events: cython.int) -> cython.bint:
    inc: cython.int = include_flag
    refd: cython.int
    ince: cython.int
    if ref != 0:
        if ref < d:
            return False
        if d < ref:
            return True
    if ref == 0 or ref == eval_date:
        if todays != -1:
            inc = todays
    refd = ref if ref != 0 else eval_date
    ince = inc if inc != -1 else ref_events
    if ince:
        return d < refd
    return d <= refd


@cython.cfunc
@cython.exceptval(check=False)
def _first_live(cf_date: cython.longlong[::1], lo: cython.Py_ssize_t, hi: cython.Py_ssize_t,
                ref: cython.int, inc: cython.int, v: cython.int, tod: cython.int,
                rev: cython.int) -> cython.Py_ssize_t:
    mid: cython.Py_ssize_t
    while lo < hi:
        mid = (lo + hi) // 2
        if _has_occurred(cython.cast(cython.int, cf_date[mid]), ref, inc, v, tod, rev):
            lo = mid + 1
        else:
            hi = mid
    return lo


def make_ctx(v, ctype, cdc, ccomp, cfreq, extrap, flat, scomp, sfreq, node_dates, node_rates,
             yy, mm, dd, leap, max_kd, mode=0, nsid=0):
    """Set up the market of one item: node times, continuous zero rates and slopes as ZeroCurve does."""
    import numpy as np
    c = Ctx()
    c.v = int(v); c.ctype = int(ctype); c.cdc = int(cdc); c.ccomp = int(ccomp); c.cfreq = int(cfreq)
    c.extrap = bool(extrap); c.flat = float(flat); c.scomp = int(scomp); c.sfreq = int(sfreq)
    c.yy = yy; c.mm = mm; c.dd = dd; c.leap = leap
    c.err = ERR_OK
    n = len(node_dates)
    c.n = n
    nt = np.zeros(max(n, 1)); nzc = np.zeros(max(n, 1)); ns = np.zeros(max(n, 1))
    if c.ctype == CURVE_ZERO:
        for k in range(n):
            nt[k] = _year_fraction(c, c.cdc, c.v, int(node_dates[k]))
        for k in range(n):
            r = float(node_rates[k])
            if c.ccomp != COMP_CONTINUOUS:
                dt = 1.0 / 365 if k == 0 else float(nt[k])
                if not _rate_ok(c.ccomp, c.cfreq):
                    c.err = ERR_RATE
                r = _implied_rate(c, _compound_factor(c, r, c.ccomp, c.cfreq, dt), COMP_CONTINUOUS,
                                  FREQ_NO_FREQUENCY, dt)
            nzc[k] = r
        for k in range(n - 1):
            ns[k] = (nzc[k + 1] - nzc[k]) / (nt[k + 1] - nt[k])
        c.maxt = float(nt[n - 1])
    elif c.ctype == CURVE_FLAT:
        if not _rate_ok(c.ccomp, c.cfreq):
            c.err = ERR_RATE
        c.maxt = _year_fraction(c, c.cdc, c.v, MAX_SERIAL)
    else:
        c.err = ERR_CURVE
    if not _rate_ok(c.scomp, c.sfreq):
        pass  # checked lazily by the model only for spread bonds; see npv_item
    c.nt = nt; c.nzc = nzc; c.nslope = ns
    c.memo_t = np.empty(max_kd); c.memo_df = np.empty(max_kd); c.memo_zb = np.empty(max_kd)
    c.flag = np.zeros(max_kd, dtype=np.int8)
    c.mode = int(mode)
    k2 = max_kd if mode == 1 else 1
    c.memo_zs = np.empty((k2, max(int(nsid), 1))); c.flag_zs = np.zeros((k2, max(int(nsid), 1)), dtype=np.int8)
    return c


@cython.ccall
def npv_item(c: Ctx, cf_lo: cython.longlong[::1], cf_date: cython.longlong[::1],
             cf_amount: cython.double[::1], cf_ex_date: cython.longlong[::1],
             bk_spread_idx: cython.longlong[::1], spreads: cython.double[::1],
             engine_flag: cython.int, todays: cython.int, ref_events: cython.int,
             out: cython.double[::1]) -> cython.int:
    """out[b] = Valuation[scen_id, t].npv(b) for every bond; returns an error code (0 = ok)."""
    nb: cython.Py_ssize_t = cf_lo.shape[0] - 1
    b: cython.Py_ssize_t
    p: cython.Py_ssize_t
    lo: cython.Py_ssize_t
    hi: cython.Py_ssize_t
    fl: cython.Py_ssize_t
    v: cython.int = c.v
    total: cython.double
    dn: cython.double
    z: cython.double
    idx: cython.longlong
    ex: cython.longlong
    kd: cython.int
    if c.err != ERR_OK:
        return c.err
    for b in range(nb):
        lo = cf_lo[b]
        hi = cf_lo[b + 1]
        # is_expired: EXPIRY role (ref v, include None)
        if _first_live(cf_date, lo, hi, v, -1, v, todays, ref_events) == hi:
            out[b] = 0.0
            continue
        if hi == lo:
            out[b] = 0.0
            continue
        fl = _first_live(cf_date, lo, hi, v, engine_flag, v, todays, ref_events)
        idx = bk_spread_idx[b]
        total = 0.0
        if idx >= 0:
            if not _rate_ok(c.scomp, c.sfreq):
                c.err = ERR_RATE
            z = spreads[idx]
            for p in range(fl, hi):
                ex = cf_ex_date[p]
                if not (ex != 0 and ex <= v):
                    kd = cython.cast(cython.int, cf_date[p]) - v
                    total += cf_amount[p] * _zs_any(c, kd, z, idx)
            dn = _zs_any(c, 0, z, idx)
        else:
            for p in range(fl, hi):
                ex = cf_ex_date[p]
                if not (ex != 0 and ex <= v):
                    kd = cython.cast(cython.int, cf_date[p]) - v
                    total += cf_amount[p] * _discount(c, kd)
            dn = _discount(c, 0)
        out[b] = total / dn
    return c.err
