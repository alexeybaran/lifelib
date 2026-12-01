# cython: boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False
"""A fixed-flow asset kernel that prices on a MarketContext (X-MKT demonstration).

Book layout follows lifelib-assets' ``Legs`` (CSR): ``row_ptr`` (cf_lo), per-flow day serial
(cf_date), month index and amount (cf_amount); per-row curve index and instrument spread.

* ``npv_dates``: per-flow interpolation at Act/365F tau = (day - val_day) / 365, flows on or
  before ``val_day`` excluded (QuantLib's default for the reference date), optional
  ZeroSpreaded instrument spread with explicit compounding; result divided by D(0) = 1 as
  BondPortfolio does.
* ``npv_months``: whole-month flows read from the context's per-month table (one table per
  curve; a spread role's table is already spreaded).

Python-authored Cython: the context is typed through ``context.pxd``, so ``ctx.df`` and
``ctx.df_month`` are direct C calls when compiled; uncompiled it is plain Python.
"""
import cython

if cython.compiled:
    from cython.cimports.marketlib.context import MarketContext
else:   # Cython's shadow module cannot resolve a dotted cimport when run as plain Python
    from marketlib.context import MarketContext


@cython.ccall
def npv_dates(ctx: MarketContext, row_ptr: cython.longlong[::1], flow_day: cython.longlong[::1],
              flow_amt: cython.double[::1], curve: cython.int[::1], spread: cython.double[::1],
              has_spread: cython.schar[::1], comp: cython.int, freq: cython.int,
              val_day: cython.longlong, out: cython.double[::1]) -> cython.void:
    n: cython.Py_ssize_t = row_ptr.shape[0] - 1
    b: cython.Py_ssize_t
    p: cython.Py_ssize_t
    lo: cython.Py_ssize_t
    hi: cython.Py_ssize_t
    mid: cython.Py_ssize_t
    total: cython.double
    tau: cython.double
    c: cython.int
    for b in range(n):
        lo = row_ptr[b]
        hi = row_ptr[b + 1]
        while lo < hi:                          # first flow after val_day
            mid = (lo + hi) // 2
            if flow_day[mid] <= val_day:
                lo = mid + 1
            else:
                hi = mid
        c = curve[b]
        total = 0.0
        if has_spread[b]:
            for p in range(lo, row_ptr[b + 1]):
                tau = cython.cast(cython.double, flow_day[p] - val_day) / 365.0
                total += flow_amt[p] * ctx.df_spread(c, tau, spread[b], comp, freq)
        else:
            for p in range(lo, row_ptr[b + 1]):
                tau = cython.cast(cython.double, flow_day[p] - val_day) / 365.0
                total += flow_amt[p] * ctx.df(c, tau)
        out[b] = total


@cython.ccall
def npv_months(ctx: MarketContext, row_ptr: cython.longlong[::1], flow_month: cython.int[::1],
               flow_amt: cython.double[::1], curve: cython.int[::1],
               out: cython.double[::1]) -> cython.void:
    n: cython.Py_ssize_t = row_ptr.shape[0] - 1
    b: cython.Py_ssize_t
    p: cython.Py_ssize_t
    lo: cython.Py_ssize_t
    hi: cython.Py_ssize_t
    mid: cython.Py_ssize_t
    total: cython.double
    a: cython.int = ctx.as_of
    c: cython.int
    for b in range(n):
        lo = row_ptr[b]
        hi = row_ptr[b + 1]
        while lo < hi:
            mid = (lo + hi) // 2
            if flow_month[mid] <= a:
                lo = mid + 1
            else:
                hi = mid
        c = curve[b]
        total = 0.0
        for p in range(lo, row_ptr[b + 1]):
            total += flow_amt[p] * ctx.df_month(c, flow_month[p] - a)
        out[b] = total


@cython.ccall
def npv_months_interp(ctx: MarketContext, row_ptr: cython.longlong[::1],
                      flow_month: cython.int[::1], flow_amt: cython.double[::1],
                      curve: cython.int[::1], out: cython.double[::1]) -> cython.void:
    """As npv_months but interpolating per flow (no table): the X-COST comparison."""
    n: cython.Py_ssize_t = row_ptr.shape[0] - 1
    b: cython.Py_ssize_t
    p: cython.Py_ssize_t
    lo: cython.Py_ssize_t
    hi: cython.Py_ssize_t
    mid: cython.Py_ssize_t
    total: cython.double
    a: cython.int = ctx.as_of
    c: cython.int
    for b in range(n):
        lo = row_ptr[b]
        hi = row_ptr[b + 1]
        while lo < hi:
            mid = (lo + hi) // 2
            if flow_month[mid] <= a:
                lo = mid + 1
            else:
                hi = mid
        c = curve[b]
        total = 0.0
        for p in range(lo, row_ptr[b + 1]):
            total += flow_amt[p] * ctx.df(c, (flow_month[p] - a) / 12.0)
        out[b] = total
