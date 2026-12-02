"""Standard behavioural formulas, coefficients passed in (Cython pure-Python mode).

These fill the rate inputs of the engine; the engine never calls them. A different behavioural
model needs none of this module: its rates go to ``engine.amortise`` directly.

Prepayment (coefficients cp, in params.PREPAY_ORDER: turnover, ramp, refi_max, refi_mid,
refi_slope, burn, cpr_cap), month w of a loan of age a = a_prev + 1 at the end of the month:
    inc  = note rate(w) - mortgage market rate(w - 1)            (refinancing incentive)
    CPR  = min(cpr_cap, turnover * min(1, a / ramp)
                        + refi_max / (1 + exp(-(inc - refi_mid) / refi_slope)) * exp(-cum / burn))
    cum  += max(inc, 0) / 12 after the month, while a_prev < term   (burnout state)
Default (cd, in params.DEFAULT_ORDER):
    hazard = cdr_base * exp(-(fico - fico_ref) / fico_scale) * (ltv / ltv_ref)^2
    age(a) = a / age_peak below age_peak, then max(age_floor, 1 - age_decline (a - age_peak) / age_span)
    CDR    = min(cdr_cap, hazard * (age(a) * io_shock if io < a <= io + io_shock_m else age(a)))
Severity (cs: sev_a, sev_b, sev_pivot, sev_min, sev_max): clip(sev_a + sev_b (ltv - sev_pivot)).
SMM, MDR = 1 - (1 - CPR or CDR)^(1/12).

Every rate depends on the loan's terms, its age, the market view and the burnout state, never
on its balance: that is what lets the rates be computed before (and apart from) the engine.
The default rate does not react to the market at all (no rate input: score, LTV, age and IO
period only), so one default table serves every view; the prepayment rate is the only
market-dependent rate, and the two share no code but the annual-to-monthly conversion.
The fused entry point (fused.py) calls the same functions inside the loan loop.
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1, log1p
    from cython.cimports.loanlib.engine import note_rate, last_month
else:
    from math import exp, expm1, log1p
    from loanlib.engine import note_rate, last_month


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def monthly(annual: cython.double) -> cython.double:
    """1 - (1 - annual)^(1/12)."""
    return -expm1(log1p(-annual) / 12.0)


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def std_cpr(a: cython.longlong, inc: cython.double, bfac: cython.double, turnover: cython.double,
            ramp: cython.double, refi_max: cython.double, refi_mid: cython.double,
            refi_slope: cython.double, cpr_cap: cython.double) -> cython.double:
    """CPR from the age, the incentive and the burnout factor bfac = exp(-cum / burn) (the
    callers keep bfac while cum is unchanged: it changes only in months with a positive
    incentive)."""
    seas: cython.double = a / ramp
    cpr: cython.double
    if seas > 1.0:
        seas = 1.0
    cpr = turnover * seas + refi_max / (1.0 + exp(-(inc - refi_mid) / refi_slope)) * bfac
    if cpr > cpr_cap:
        cpr = cpr_cap
    return cpr


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def std_hazard(fico: cython.double, ltv: cython.double, cdr_base: cython.double,
               fico_ref: cython.double, fico_scale: cython.double,
               ltv_ref: cython.double) -> cython.double:
    x: cython.double = ltv / ltv_ref
    return cdr_base * exp(-(fico - fico_ref) / fico_scale) * x * x


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def std_cdr(a: cython.longlong, hazard: cython.double, io: cython.longlong,
            age_peak: cython.double, age_decline: cython.double, age_span: cython.double,
            age_floor: cython.double, io_shock: cython.double, io_shock_m: cython.double,
            cdr_cap: cython.double) -> cython.double:
    f: cython.double
    cdr: cython.double
    if a < age_peak:
        f = a / age_peak
    else:
        f = 1.0 - age_decline * (a - age_peak) / age_span
        if f < age_floor:
            f = age_floor
    if io > 0 and io < a and a <= io + io_shock_m:
        f = f * io_shock
    cdr = hazard * f
    if cdr > cdr_cap:
        cdr = cdr_cap
    return cdr


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def std_sev(ltv: cython.double, sev_a: cython.double, sev_b: cython.double,
            sev_pivot: cython.double, sev_min: cython.double, sev_max: cython.double) -> cython.double:
    s: cython.double = sev_a + sev_b * (ltv - sev_pivot)
    if s < sev_min:
        return sev_min
    if s > sev_max:
        return sev_max
    return s


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
def fill_prepay(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
                rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
                term: cython.longlong[::1], age0: cython.longlong[::1], v0s: cython.longlong[::1],
                rate0: cython.double[::1], cum0: cython.double[::1], mr: cython.double[:, ::1],
                idx: cython.double[:, ::1], cp: cython.double[::1], lag: cython.int,
                out: cython.double[:, :, ::1], save_v: cython.longlong[::1],
                bst: cython.double[:, ::1]) -> cython.void:
    """SMM of row i (a loan) in month w under view k into
    out[i, k, w] for w = v0s[i]+1 .. min(maturity, nw-1); other cells are left as they are.
    The burnout state at the closes in save_v (view 0, up to the row's last month) into bst[i, q]."""
    n: cython.Py_ssize_t = kind.shape[0]
    nv: cython.Py_ssize_t = idx.shape[0]
    nw: cython.Py_ssize_t = idx.shape[1]
    ns: cython.Py_ssize_t = save_v.shape[0]
    i: cython.Py_ssize_t
    k: cython.Py_ssize_t
    q: cython.Py_ssize_t
    w: cython.longlong
    a_prev: cython.longlong
    last: cython.longlong
    rate: cython.double
    cum: cython.double
    cum_b: cython.double
    bfac: cython.double
    inc: cython.double
    turnover: cython.double = cp[0]
    ramp: cython.double = cp[1]
    refi_max: cython.double = cp[2]
    refi_mid: cython.double = cp[3]
    refi_slope: cython.double = cp[4]
    burn: cython.double = cp[5]
    cpr_cap: cython.double = cp[6]
    with cython.nogil:
        for i in range(n):
            last = last_month(v0s[i], term[i], age0[i], lag, nw)
            for k in range(nv):
                rate = rate0[i]
                cum = cum0[i]
                cum_b = cum
                bfac = exp(-cum / burn)
                q = 0
                if k == 0:
                    while q < ns and save_v[q] < v0s[i]:
                        q += 1
                    if q < ns and save_v[q] == v0s[i]:
                        bst[i, q] = cum
                        q += 1
                w = v0s[i] + 1
                while w <= last:
                    a_prev = age0[i] + w - 1
                    if a_prev < term[i]:
                        rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                         a_prev, idx[k, w - 1], rate)
                        inc = rate - mr[k, w - 1]
                        if cum != cum_b:
                            bfac = exp(-cum / burn)
                            cum_b = cum
                        out[i, k, w] = monthly(std_cpr(a_prev + 1, inc, bfac, turnover, ramp,
                                                       refi_max, refi_mid, refi_slope, cpr_cap))
                        if inc > 0.0:
                            cum = cum + inc / 12.0
                    if q < ns and save_v[q] == w:
                        bst[i, q] = cum
                        q += 1
                    w += 1


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
def fill_default(fico: cython.double[::1], ltv: cython.double[::1], io: cython.longlong[::1],
                 term: cython.longlong[::1], age0: cython.longlong[::1],
                 v0s: cython.longlong[::1], cd: cython.double[::1],
                 out: cython.double[:, ::1]) -> cython.void:
    """MDR of row i in month w into out[i, w] for w = v0s[i]+1 .. min(maturity, nw-1): it does not
    depend on the market view (one table shared by all views)."""
    n: cython.Py_ssize_t = fico.shape[0]
    nw: cython.Py_ssize_t = out.shape[1]
    i: cython.Py_ssize_t
    w: cython.longlong
    wend: cython.longlong
    hz: cython.double
    with cython.nogil:
        for i in range(n):
            hz = std_hazard(fico[i], ltv[i], cd[0], cd[1], cd[2], cd[3])
            wend = term[i] - age0[i]
            if wend > nw - 1:
                wend = nw - 1
            w = v0s[i] + 1
            while w <= wend:
                out[i, w] = monthly(std_cdr(age0[i] + w, hz, io[i], cd[4], cd[5], cd[6], cd[7],
                                            cd[8], cd[9], cd[10]))
                w += 1


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
def fill_severity(ltv: cython.double[::1], cs: cython.double[::1],
                  out: cython.double[::1]) -> cython.void:
    n: cython.Py_ssize_t = ltv.shape[0]
    i: cython.Py_ssize_t
    with cython.nogil:
        for i in range(n):
            out[i] = std_sev(ltv[i], cs[0], cs[1], cs[2], cs[3], cs[4])


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
def cum_path(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
             rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
             term: cython.longlong[::1], age0: cython.longlong[::1], v0s: cython.longlong[::1],
             rate0: cython.double[::1], cum0: cython.double[::1], mr: cython.double[::1],
             idx: cython.double[::1], out: cython.double[:, ::1]) -> cython.void:
    """The standard model's burnout state after each month, out[i, w] for w = v0s[i] .. nw-1, in
    one view (as fill_prepay accrues it: frozen from maturity on)."""
    n: cython.Py_ssize_t = kind.shape[0]
    nw: cython.Py_ssize_t = idx.shape[0]
    i: cython.Py_ssize_t
    w: cython.longlong
    a_prev: cython.longlong
    rate: cython.double
    cum: cython.double
    inc: cython.double
    with cython.nogil:
        for i in range(n):
            rate = rate0[i]
            cum = cum0[i]
            out[i, v0s[i]] = cum
            w = v0s[i] + 1
            while w < nw:
                a_prev = age0[i] + w - 1
                if a_prev < term[i]:
                    rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[w - 1], rate)
                    inc = rate - mr[w - 1]
                    if inc > 0.0:
                        cum = cum + inc / 12.0
                out[i, w] = cum
                w += 1
