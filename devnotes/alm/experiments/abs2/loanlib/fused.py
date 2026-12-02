"""Fused entry point: the standard behavioural formulas applied inside the engine's loan loop
(Cython pure-Python mode). No rate table is materialised.

``project_std`` gives exactly what ``behaviour.fill_prepay`` / ``fill_default`` /
``fill_severity`` followed by ``engine.amortise`` give with one table row per loan: it calls the
same functions (behaviour.std_cpr, std_cdr, std_hazard, std_sev, monthly; engine.note_rate,
sched_frac, last_month) on the same operands in the same order, and accumulates in the same
loan order. Loans -> views -> months; a loan's default rates are view-independent and computed
once per loan into a scratch row shared by its views. Outputs as engine.amortise, plus the
burnout state bst[i, q] at the closes in save_v (view 0).
"""
import cython

if cython.compiled:
    from cython.cimports.loanlib.behaviour import monthly, std_cdr, std_cpr, std_hazard, std_sev
    from cython.cimports.loanlib.engine import last_month, note_rate, sched_frac
else:
    from loanlib.behaviour import monthly, std_cdr, std_cpr, std_hazard, std_sev
    from loanlib.engine import last_month, note_rate, sched_frac

NI = cython.declare(cython.int, 0)
SP = cython.declare(cython.int, 1)
UP = cython.declare(cython.int, 2)
RC = cython.declare(cython.int, 3)
BL = cython.declare(cython.int, 4)
LS = cython.declare(cython.int, 5)
DF = cython.declare(cython.int, 6)
MAXLAG = 24
MAXNW = 512


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
def project_std(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
                rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
                term: cython.longlong[::1], age0: cython.longlong[::1], io: cython.longlong[::1],
                sfee: cython.double[::1], fico: cython.double[::1], ltv: cython.double[::1],
                v0s: cython.longlong[::1], coh: cython.longlong[::1],
                bal0: cython.double[::1], rate0: cython.double[::1], cum0: cython.double[::1],
                pend0: cython.double[:, ::1], mr: cython.double[:, ::1],
                idx: cython.double[:, ::1], cp: cython.double[::1], cd: cython.double[::1],
                cs: cython.double[::1], lag: cython.int, rows: cython.double[:, :, :, ::1],
                save_v: cython.longlong[::1], est: cython.double[:, :, ::1],
                bst: cython.double[:, ::1]) -> cython.void:
    n: cython.Py_ssize_t = kind.shape[0]
    nv: cython.Py_ssize_t = idx.shape[0]
    nw: cython.Py_ssize_t = idx.shape[1]
    ns: cython.Py_ssize_t = save_v.shape[0]
    i: cython.Py_ssize_t
    k: cython.Py_ssize_t
    j: cython.Py_ssize_t
    q: cython.Py_ssize_t
    c: cython.Py_ssize_t
    w: cython.longlong
    v0: cython.longlong
    last: cython.longlong
    wend: cython.longlong
    a_prev: cython.longlong
    dead: cython.int
    b: cython.double
    rate: cython.double
    cum: cython.double
    inc: cython.double
    sv: cython.double
    hz: cython.double
    d: cython.double
    perf: cython.double
    sched: cython.double
    prep: cython.double
    dl: cython.double
    frac: cython.double
    s: cython.double
    dbuf: cython.double[24]
    mbuf: cython.double[512]
    turnover: cython.double = cp[0]
    ramp: cython.double = cp[1]
    refi_max: cython.double = cp[2]
    refi_mid: cython.double = cp[3]
    refi_slope: cython.double = cp[4]
    burn: cython.double = cp[5]
    cpr_cap: cython.double = cp[6]
    if not cython.compiled:
        dbuf = [0.0] * MAXLAG
        mbuf = [0.0] * MAXNW
    with cython.nogil:
        for i in range(n):
            v0 = v0s[i]
            c = coh[i]
            last = last_month(v0, term[i], age0[i], lag, nw)
            dead = 1 if bal0[i] == 0.0 else 0
            for j in range(lag):
                if pend0[i, j] != 0.0:
                    dead = 0
            if dead == 1 and ns == 0:
                continue
            sv = std_sev(ltv[i], cs[0], cs[1], cs[2], cs[3], cs[4])
            # view-independent: the default rate by month (behaviour.fill_default)
            hz = std_hazard(fico[i], ltv[i], cd[0], cd[1], cd[2], cd[3])
            wend = term[i] - age0[i]
            if wend > nw - 1:
                wend = nw - 1
            w = v0 + 1
            while w <= wend:
                mbuf[w] = monthly(std_cdr(age0[i] + w, hz, io[i], cd[4], cd[5], cd[6], cd[7],
                                          cd[8], cd[9], cd[10]))
                w += 1
            for k in range(nv):
                b = bal0[i]
                rate = rate0[i]
                cum = cum0[i]
                for j in range(lag):
                    dbuf[(v0 + 1 + j) % lag] = pend0[i, j]
                rows[k, c, BL, v0] += b
                q = 0
                if k == 0:
                    while q < ns and save_v[q] < v0:
                        q += 1
                    if q < ns and save_v[q] == v0:
                        est[i, q, 0] = b
                        est[i, q, 1] = rate
                        for j in range(lag):
                            est[i, q, 2 + j] = pend0[i, j]
                        bst[i, q] = cum
                        q += 1
                w = v0 + 1
                while w <= last:
                    a_prev = age0[i] + w - 1
                    rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[k, w - 1], rate)
                    d = 0.0
                    if a_prev < term[i]:
                        inc = rate - mr[k, w - 1]
                        if b > 0.0:
                            s = monthly(std_cpr(a_prev + 1, inc, cum, turnover, ramp, refi_max,
                                                refi_mid, refi_slope, burn, cpr_cap))
                            frac = sched_frac(rate, term[i] - a_prev, a_prev + 1, io[i])
                            d = b * mbuf[w]
                            perf = b - d
                            sched = perf * frac
                            prep = (perf - sched) * s
                            b = perf - sched - prep
                            rows[k, c, NI, w] += perf * rate / 12.0 - perf * sfee[i] / 12.0
                            rows[k, c, SP, w] += sched
                            rows[k, c, UP, w] += prep
                            rows[k, c, DF, w] += d
                        if inc > 0.0:
                            cum = cum + inc / 12.0
                    else:
                        b = 0.0
                    dl = dbuf[w % lag]
                    dbuf[w % lag] = d
                    rows[k, c, RC, w] += dl * (1.0 - sv)
                    rows[k, c, LS, w] += dl * sv
                    rows[k, c, BL, w] += b
                    if q < ns and save_v[q] == w:
                        est[i, q, 0] = b
                        est[i, q, 1] = rate
                        for j in range(lag):
                            est[i, q, 2 + j] = dbuf[(w + 1 + j) % lag]
                        bst[i, q] = cum
                        q += 1
                    w += 1
