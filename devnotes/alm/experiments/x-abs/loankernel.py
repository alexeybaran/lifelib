"""Representation (c): batch kernel over loans, Cython pure-Python mode (runs uncompiled too).

``project`` runs loans r0..r1-1, each from its state at its own start close v0s[i] (the
valuation date, or the month a revolving pool bought it), to month 360 under one market view
(mr, idx rows), adds their flows into ``rows[coh[i], 6, 361]`` (ni, pr, rc, bl, ls, df) and,
for each close in ``save_v``, writes each loan's state (bal, rate, cuminc, 6 pending defaults)
into ``states[i, k, :]``. Model constants come in ``prm`` (kerndrv.params()). Stateless; the caller allocates the outputs. Formulas: oracle.py.
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import exp, expm1, log1p
else:
    from math import exp, expm1, log1p


@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
@cython.ccall
def project(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
            rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
            term: cython.longlong[::1], age0: cython.longlong[::1], io: cython.longlong[::1],
            fico: cython.double[::1], ltv: cython.double[::1], sfee: cython.double[::1],
            v0s: cython.longlong[::1], coh: cython.longlong[::1],
            bal0: cython.double[::1], rate0: cython.double[::1],
            cum0: cython.double[::1], pend0: cython.double[:, ::1],
            mr: cython.double[::1], idx: cython.double[::1],
            r0: cython.Py_ssize_t, r1: cython.Py_ssize_t,
            rows: cython.double[:, :, ::1], save_v: cython.longlong[::1],
            states: cython.double[:, :, ::1], prm: cython.double[::1]) -> cython.void:
    # constants as typed locals from prm (module constants would stay Python objects)
    LAG: cython.int = 6
    NM: cython.int = 360
    TURNOVER: cython.double = prm[0]
    RAMP: cython.double = prm[1]
    REFI_MAX: cython.double = prm[2]
    REFI_MID: cython.double = prm[3]
    REFI_SLOPE: cython.double = prm[4]
    BURN: cython.double = prm[5]
    CPR_CAP: cython.double = prm[6]
    CDR_BASE: cython.double = prm[7]
    FICO_REF: cython.double = prm[8]
    FICO_SCALE: cython.double = prm[9]
    LTV_REF: cython.double = prm[10]
    IO_SHOCK: cython.double = prm[11]
    IO_SHOCK_M: cython.longlong = cython.cast(cython.longlong, prm[12])
    SEV_A: cython.double = prm[13]
    SEV_B: cython.double = prm[14]
    SEV_MIN: cython.double = prm[15]
    SEV_MAX: cython.double = prm[16]
    i: cython.Py_ssize_t
    w: cython.int
    k: cython.int
    ns: cython.Py_ssize_t = save_v.shape[0]
    q: cython.Py_ssize_t
    a_prev: cython.longlong
    a: cython.longlong
    n_rem: cython.longlong
    dbuf: cython.double[6]
    b: cython.double
    rate: cython.double
    cum: cython.double
    sev: cython.double
    inc: cython.double
    cpr: cython.double
    smm: cython.double
    cdr: cython.double
    mdr: cython.double
    x: cython.double
    agef: cython.double
    shock: cython.double
    frac: cython.double
    r: cython.double
    d: cython.double
    perf: cython.double
    sched: cython.double
    prep: cython.double
    dl: cython.double
    hfico: cython.double
    last: cython.int
    v0: cython.int
    c: cython.Py_ssize_t
    if not cython.compiled:
        dbuf = [0.0] * 6
    for i in range(r0, r1):
        v0 = v0s[i]
        c = coh[i]
        b = bal0[i]
        rate = rate0[i]
        cum = cum0[i]
        for k in range(LAG):
            dbuf[(v0 - LAG + 1 + k + 6000) % LAG] = pend0[i, k]
        sev = SEV_A + SEV_B * (ltv[i] - 0.5)
        if sev < SEV_MIN:
            sev = SEV_MIN
        if sev > SEV_MAX:
            sev = SEV_MAX
        x = ltv[i] / LTV_REF
        hfico = CDR_BASE * exp(-(fico[i] - FICO_REF) / FICO_SCALE) * x * x
        rows[c, 3, v0] += b
        q = 0
        while q < ns and save_v[q] < v0:
            q += 1
        if q < ns and save_v[q] == v0:
            states[i, q, 0] = b
            states[i, q, 1] = rate
            states[i, q, 2] = cum
            for k in range(LAG):
                states[i, q, 3 + k] = pend0[i, k]
            q += 1
        # the last month that matters: maturity or v0, plus the recovery lag
        last = v0 + LAG
        if term[i] - age0[i] + LAG > last:
            last = term[i] - age0[i] + LAG
        if last > NM:
            last = NM
        w = v0 + 1
        while w <= NM:
            if w > last and q >= ns:
                break
            a_prev = age0[i] + w - 1
            a = a_prev + 1
            if kind[i] == 1:
                if a_prev % rfreq[i] == 0:
                    rate = idx[w - 1] + margin[i]
                    if rate < floor_[i]:
                        rate = floor_[i]
                    if rate > cap[i]:
                        rate = cap[i]
            else:
                rate = cpn0[i]
            d = 0.0
            if b > 0.0 and a_prev < term[i]:
                inc = rate - mr[w - 1]
                agef = a / RAMP
                if agef > 1.0:
                    agef = 1.0
                cpr = TURNOVER * agef + REFI_MAX / (1.0 + exp(-(inc - REFI_MID) / REFI_SLOPE)) * exp(-cum / BURN)
                if cpr > CPR_CAP:
                    cpr = CPR_CAP
                smm = -expm1(log1p(-cpr) / 12.0)
                if inc > 0.0:
                    cum = cum + inc / 12.0
                if a < 30:
                    agef = a / 30.0
                else:
                    agef = 1.0 - 0.6 * (a - 30) / 90.0
                    if agef < 0.4:
                        agef = 0.4
                shock = 1.0
                if io[i] > 0 and io[i] < a and a <= io[i] + IO_SHOCK_M:
                    shock = IO_SHOCK
                cdr = hfico * agef * shock
                if cdr > 0.5:
                    cdr = 0.5
                mdr = -expm1(log1p(-cdr) / 12.0)
                n_rem = term[i] - a_prev
                if a <= io[i]:
                    frac = 0.0
                elif n_rem == 1:
                    frac = 1.0
                else:
                    r = rate / 12.0
                    if r == 0.0:
                        frac = 1.0 / n_rem
                    else:
                        frac = r / expm1(n_rem * log1p(r))
                d = b * mdr
                perf = b - d
                sched = perf * frac
                prep = (perf - sched) * smm
                b = perf - sched - prep
                rows[c, 0, w] += perf * rate / 12.0 - perf * sfee[i] / 12.0
                rows[c, 1, w] += sched + prep
                rows[c, 5, w] += d
            else:
                b = 0.0
            dl = dbuf[w % LAG]          # the default of month w - LAG
            dbuf[w % LAG] = d
            rows[c, 2, w] += dl * (1.0 - sev)
            rows[c, 4, w] += dl * sev
            rows[c, 3, w] += b
            if q < ns and save_v[q] == w:
                states[i, q, 0] = b
                states[i, q, 1] = rate
                states[i, q, 2] = cum
                for k in range(LAG):
                    states[i, q, 3 + k] = dbuf[(w - LAG + 1 + k) % LAG]
                q += 1
            w += 1


@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
@cython.ccall
def project_views(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
                  rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
                  term: cython.longlong[::1], age0: cython.longlong[::1], io: cython.longlong[::1],
                  fico: cython.double[::1], ltv: cython.double[::1], sfee: cython.double[::1],
                  v0: cython.int, bal0: cython.double[::1], rate0: cython.double[::1],
                  cum0: cython.double[::1], pend0: cython.double[:, ::1],
                  mr: cython.double[:, ::1], idx: cython.double[:, ::1],
                  r0: cython.Py_ssize_t, r1: cython.Py_ssize_t,
                  rows: cython.double[:, :, ::1], prm: cython.double[::1]) -> cython.void:
    """``project`` for up to 8 views from one close v0 at once (base and shocks of a valuation
    date): loans -> views -> months instead of views -> loans -> months. The state at v0, the
    default rate, the age curve and a fixed loan's amortisation are computed once per loan-month
    and shared by the views; rows[k] receives view k (mr[k], idx[k])."""
    TURNOVER: cython.double = prm[0]
    RAMP: cython.double = prm[1]
    REFI_MAX: cython.double = prm[2]
    REFI_MID: cython.double = prm[3]
    REFI_SLOPE: cython.double = prm[4]
    BURN: cython.double = prm[5]
    CPR_CAP: cython.double = prm[6]
    CDR_BASE: cython.double = prm[7]
    FICO_REF: cython.double = prm[8]
    FICO_SCALE: cython.double = prm[9]
    LTV_REF: cython.double = prm[10]
    IO_SHOCK: cython.double = prm[11]
    IO_SHOCK_M: cython.longlong = cython.cast(cython.longlong, prm[12])
    SEV_A: cython.double = prm[13]
    SEV_B: cython.double = prm[14]
    SEV_MIN: cython.double = prm[15]
    SEV_MAX: cython.double = prm[16]
    LAG: cython.int = 6
    NM: cython.int = 360
    nv: cython.int = mr.shape[0]
    i: cython.Py_ssize_t
    w: cython.int
    k: cython.int
    j: cython.int
    a_prev: cython.longlong
    a: cython.longlong
    n_rem: cython.longlong
    bb: cython.double[8]
    rr: cython.double[8]
    cc: cython.double[8]
    db: cython.double[48]
    alive: cython.int[8]
    sev: cython.double
    hfico: cython.double
    x: cython.double
    agef: cython.double
    seas: cython.double
    mdr: cython.double
    cdr: cython.double
    ffix: cython.double
    frac: cython.double
    r: cython.double
    inc: cython.double
    cpr: cython.double
    smm: cython.double
    d: cython.double
    perf: cython.double
    sched: cython.double
    prep: cython.double
    dl: cython.double
    rate: cython.double
    last: cython.int
    any_alive: cython.int
    if not cython.compiled:
        bb = [0.0] * 8
        rr = [0.0] * 8
        cc = [0.0] * 8
        db = [0.0] * 48
        alive = [0] * 8
    for i in range(r0, r1):
        for k in range(nv):
            bb[k] = bal0[i]
            rr[k] = rate0[i]
            cc[k] = cum0[i]
            for j in range(LAG):
                db[k * 6 + (v0 - LAG + 1 + j + 6000) % LAG] = pend0[i, j]
            rows[k, 3, v0] += bal0[i]
        sev = SEV_A + SEV_B * (ltv[i] - 0.5)
        if sev < SEV_MIN:
            sev = SEV_MIN
        if sev > SEV_MAX:
            sev = SEV_MAX
        x = ltv[i] / LTV_REF
        hfico = CDR_BASE * exp(-(fico[i] - FICO_REF) / FICO_SCALE) * x * x
        last = v0 + LAG
        if term[i] - age0[i] + LAG > last:
            last = term[i] - age0[i] + LAG
        if last > NM:
            last = NM
        w = v0 + 1
        while w <= last:
            a_prev = age0[i] + w - 1
            a = a_prev + 1
            # shared by the views: age curve, default rate, a fixed loan's amortisation
            if a < 30:
                agef = a / 30.0
            else:
                agef = 1.0 - 0.6 * (a - 30) / 90.0
                if agef < 0.4:
                    agef = 0.4
            if io[i] > 0 and io[i] < a and a <= io[i] + IO_SHOCK_M:
                agef = agef * IO_SHOCK
            cdr = hfico * agef
            if cdr > 0.5:
                cdr = 0.5
            mdr = -expm1(log1p(-cdr) / 12.0)
            seas = a / RAMP
            if seas > 1.0:
                seas = 1.0
            n_rem = term[i] - a_prev
            ffix = 0.0
            if a <= io[i]:
                ffix = 0.0
            elif n_rem == 1:
                ffix = 1.0
            elif kind[i] == 0:
                r = cpn0[i] / 12.0
                ffix = 1.0 / n_rem if r == 0.0 else r / expm1(n_rem * log1p(r))
            for k in range(nv):
                if kind[i] == 1:
                    if a_prev % rfreq[i] == 0:
                        rate = idx[k, w - 1] + margin[i]
                        if rate < floor_[i]:
                            rate = floor_[i]
                        if rate > cap[i]:
                            rate = cap[i]
                        rr[k] = rate
                else:
                    rr[k] = cpn0[i]
                rate = rr[k]
                d = 0.0
                if bb[k] > 0.0 and a_prev < term[i]:
                    inc = rate - mr[k, w - 1]
                    cpr = TURNOVER * seas + REFI_MAX / (1.0 + exp(-(inc - REFI_MID) / REFI_SLOPE)) * exp(-cc[k] / BURN)
                    if cpr > CPR_CAP:
                        cpr = CPR_CAP
                    smm = -expm1(log1p(-cpr) / 12.0)
                    if inc > 0.0:
                        cc[k] = cc[k] + inc / 12.0
                    frac = ffix
                    if kind[i] == 1 and a > io[i] and n_rem != 1:
                        r = rate / 12.0
                        frac = 1.0 / n_rem if r == 0.0 else r / expm1(n_rem * log1p(r))
                    d = bb[k] * mdr
                    perf = bb[k] - d
                    sched = perf * frac
                    prep = (perf - sched) * smm
                    bb[k] = perf - sched - prep
                    rows[k, 0, w] += perf * rate / 12.0 - perf * sfee[i] / 12.0
                    rows[k, 1, w] += sched + prep
                    rows[k, 5, w] += d
                else:
                    bb[k] = 0.0
                dl = db[k * 6 + w % LAG]
                db[k * 6 + w % LAG] = d
                rows[k, 2, w] += dl * (1.0 - sev)
                rows[k, 4, w] += dl * sev
                rows[k, 3, w] += bb[k]
            w += 1
