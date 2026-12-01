# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""A dedicated book for one family (vanilla single-currency IRS), for the C9 comparison only.

Same mathematics as ``xd/legkern.leg_value_risk`` (memoised per-day discount factors,
forecast (P(s)/P(e) - 1)/tau, exact expm1 risk) but one row per swap with its fixed and
floating flows in two fused CSR tables, no flow-kind dispatch, no credit or basis shocks:
key rates of one currency only.  What a dedicated book saves in time, and costs in code."""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1
else:
    from math import exp, expm1


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _logdf(grid: cython.double[::1], logdf: cython.double[:, ::1], slope: cython.double[:, ::1],
           c: cython.int, tau: cython.double) -> cython.double:
    lo: cython.Py_ssize_t = 0
    hi: cython.Py_ssize_t = grid.shape[0] - 1
    mid: cython.Py_ssize_t
    if tau >= grid[hi]:
        lo = hi - 1
    else:
        while hi - lo > 1:
            mid = (lo + hi) >> 1
            if grid[mid] <= tau:
                lo = mid
            else:
                hi = mid
    return logdf[c, lo] + (tau - grid[lo]) * slope[c, lo]


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _df(grid: cython.double[::1], logdf: cython.double[:, ::1], slope: cython.double[:, ::1],
        dfm: cython.double[:, ::1], c: cython.int, day: cython.int) -> cython.double:
    x: cython.double
    if day < dfm.shape[1]:
        x = dfm[c, day]
        if x != x:
            x = exp(_logdf(grid, logdf, slope, c, day / 365.0))
            dfm[c, day] = x
        return x
    return exp(_logdf(grid, logdf, slope, c, day / 365.0))


@cython.cfunc
@cython.inline
@cython.exceptval(check=False)
def _kr(keys: cython.double[::1], tau: cython.double, k: cython.int) -> cython.double:
    """Weight of key k at tau (hat function, flat outside)."""
    nk: cython.Py_ssize_t = keys.shape[0]
    if tau <= keys[0]:
        return 1.0 if k == 0 else 0.0
    if tau >= keys[nk - 1]:
        return 1.0 if k == nk - 1 else 0.0
    if k > 0 and keys[k - 1] < tau <= keys[k]:
        return (tau - keys[k - 1]) / (keys[k] - keys[k - 1])
    if k < nk - 1 and keys[k] <= tau < keys[k + 1]:
        return (keys[k + 1] - tau) / (keys[k + 1] - keys[k])
    return 0.0


@cython.ccall
def irs_value_risk(sw_disc: cython.int[::1], sw_proj: cython.int[::1],
                   fx_lo: cython.longlong[::1], fx_pay: cython.int[::1], fx_amt: cython.double[::1],
                   fl_lo: cython.longlong[::1], fl_pay: cython.int[::1], fl_fix: cython.int[::1],
                   fl_fs: cython.int[::1], fl_fe: cython.int[::1], fl_ftau: cython.double[::1],
                   fl_na: cython.double[::1], fl_spr: cython.double[::1],
                   fix: cython.double[::1], fix_base: cython.int, as_of: cython.int,
                   grid: cython.double[::1], logdf: cython.double[:, ::1],
                   slope: cython.double[:, ::1], dfm: cython.double[:, ::1],
                   keys: cython.double[::1], bp: cython.double, do_risk: cython.bint,
                   out_v: cython.double[::1], out_k: cython.double[:, ::1]) -> cython.void:
    """Value per unit of each swap and its key-rate risk (one currency)."""
    i: cython.Py_ssize_t
    q: cython.Py_ssize_t
    k: cython.int
    nk: cython.int = cython.cast(cython.int, keys.shape[0])
    c: cython.int
    p: cython.int
    day: cython.int
    Pp: cython.double
    R: cython.double
    F: cython.double
    amt: cython.double
    v: cython.double
    tp: cython.double
    ts: cython.double
    te: cython.double
    w: cython.double
    x: cython.double
    a: cython.double
    for i in range(sw_disc.shape[0]):
        c = sw_disc[i]
        p = sw_proj[i]
        v = 0.0
        if do_risk:
            for k in range(nk):
                out_k[i, k] = 0.0
        for q in range(fx_lo[i], fx_lo[i + 1]):
            day = fx_pay[q] - as_of
            if day <= 0:
                continue
            Pp = _df(grid, logdf, slope, dfm, c, day)
            v += fx_amt[q] * Pp
            if do_risk:
                tp = day / 365.0
                for k in range(nk):
                    w = _kr(keys, tp, k)
                    if w != 0.0:
                        out_k[i, k] += fx_amt[q] * Pp * expm1(-bp * w * tp)
        for q in range(fl_lo[i], fl_lo[i + 1]):
            day = fl_pay[q] - as_of
            if day <= 0:
                continue
            Pp = _df(grid, logdf, slope, dfm, c, day)
            if fl_fix[q] <= as_of:
                F = fix[fl_fix[q] - fix_base]
                amt = (F + fl_spr[q]) * fl_na[q]
                v += amt * Pp
                if do_risk:
                    tp = day / 365.0
                    for k in range(nk):
                        w = _kr(keys, tp, k)
                        if w != 0.0:
                            out_k[i, k] += amt * Pp * expm1(-bp * w * tp)
                continue
            R = _df(grid, logdf, slope, dfm, p, fl_fs[q] - as_of) / _df(grid, logdf, slope, dfm, p, fl_fe[q] - as_of)
            F = (R - 1.0) / fl_ftau[q]
            amt = (F + fl_spr[q]) * fl_na[q]
            v += amt * Pp
            if do_risk:
                tp = day / 365.0
                ts = (fl_fs[q] - as_of) / 365.0
                te = (fl_fe[q] - as_of) / 365.0
                for k in range(nk):
                    x = -bp * (_kr(keys, ts, k) * ts - _kr(keys, te, k) * te)
                    a = amt
                    if x != 0.0:
                        a = amt + fl_na[q] * R * expm1(x) / fl_ftau[q]
                    w = _kr(keys, tp, k)
                    if w != 0.0 or x != 0.0:
                        out_k[i, k] += Pp * (a * (1.0 + expm1(-bp * w * tp)) - amt)
        out_v[i] = v
