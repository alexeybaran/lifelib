"""Generic amortisation engine (Cython pure-Python mode; runs uncompiled too).

It knows loan contracts and nothing about behaviour: the monthly prepayment rate (SMM) and
default rate (MDR) of every loan and month are INPUTS, read from rate tables

    smm[gp[i], ks, w + offp[i]]      mdr[gd[i], kd, w + offd[i]]

where ``gp``/``gd`` map a loan to a table row (its own row, a group of loans, or one row
shared by all loans) and ``offp``/``offd`` shift the column (0: the table is by calendar month
w; age0[i]: by the loan's age at the end of month w). The second axis is the market view k, or
has length 1 when the rates do not depend on the view (they are then shared by all views).
Tables are row-major by loan (or group) so that a block of loans is a contiguous slice.
Loss severity ``sev[i]`` and the recovery lag ``lag`` are inputs as well.

A fixed loan's scheduled share may be read from ftab[fg[i], n_rem] (frac_table: the same
sched_frac by coupon and remaining term, filled once for the loans that share a coupon; fg empty
or fg[i] < 0: computed per loan).

``amortise`` runs loans -> views -> months: loan i from its state at its start close v0s[i]
(balance, note rate, defaults of the last ``lag`` months) to month nw-1 under each of the
nv market views (idx[k] is the index that floating loans reset to), adds the flows into
``rows[k, coh[i], w, :]`` (ROWS below; a month's seven sums in one cache line) and, for view 0,
writes the loan's state at every close in ``save_v`` into ``est[i, q, :]`` = (balance, rate, defaults of months v-lag+1 .. v).

Contract mechanics per month w (a_prev = age0 + w - 1 is the age at the start of the month):
  rate   fixed: cpn0; floating: at a_prev % rfreq == 0 reset to clip(idx[w-1] + margin, floor,
         cap), else unchanged
  alive  balance > 0 and a_prev < term
  d = b * MDR; perf = b - d; sched = perf * frac; prep = (perf - sched) * SMM; b' = perf - sched - prep
  frac   0 while a_prev + 1 <= io (interest only); 1 in the last payment; else r / E,
         E = (1+r)^n - 1, r = rate / 12, n = term - a_prev (1/n if r == 0). E = expm1(n log1p(r))
         for a fixed loan (once per loan and month, shared by the views); for a floating loan the
         same expression when the rate changes and in months w = 1 mod 12, else the recurrence
         E(n-1) = (E(n) - r) / (1 + r) (exact in real arithmetic; within 1e-15 in floating point:
         the oracle evaluates (1+r)^n directly)
  net interest = perf * rate / 12 - perf * sfee / 12
  recovery(w) = d(w - lag) * (1 - sev), loss(w) = d(w - lag) * sev; none after month nw-1
A loan's last month is max(v0 + lag, maturity + lag) capped at nw-1; states saved after it are 0.
The caller allocates (and zeroes) every output. Stateless; releases the GIL.
"""
import cython

if cython.compiled:
    from cython.cimports.libc.math import expm1, log1p
else:
    from math import expm1, log1p

# rows: net interest, scheduled principal, prepayment, recovery, balance, loss, default
ROWS = ('ni', 'sp', 'up', 'rc', 'bl', 'ls', 'df')
NI = cython.declare(cython.int, 0)
SP = cython.declare(cython.int, 1)
UP = cython.declare(cython.int, 2)
RC = cython.declare(cython.int, 3)
BL = cython.declare(cython.int, 4)
LS = cython.declare(cython.int, 5)
DF = cython.declare(cython.int, 6)
MAXLAG = 24


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def note_rate(kind: cython.longlong, cpn0: cython.double, margin: cython.double,
              rfreq: cython.longlong, floor_: cython.double, cap: cython.double,
              a_prev: cython.longlong, idx_prev: cython.double, prev: cython.double) -> cython.double:
    """Note rate of month w: fixed coupon, or a floating reset (a_prev >= 0 here)."""
    r: cython.double
    if kind == 1:
        if a_prev % rfreq == 0:
            r = idx_prev + margin
            if r < floor_:
                r = floor_
            if r > cap:
                r = cap
            return r
        return prev
    return cpn0


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def sched_frac(rate: cython.double, n_rem: cython.longlong, a: cython.longlong,
               io: cython.longlong) -> cython.double:
    """Share of the performing balance repaid by schedule (level payment, IO period, last payment)."""
    r: cython.double
    if a <= io:
        return 0.0
    if n_rem == 1:
        return 1.0
    r = rate / 12.0
    if r == 0.0:
        return 1.0 / n_rem
    return r / expm1(n_rem * log1p(r))


@cython.cfunc
@cython.nogil
@cython.cdivision(True)
@cython.exceptval(check=False)
def last_month(v0: cython.longlong, term: cython.longlong, age0: cython.longlong,
               lag: cython.longlong, nw: cython.longlong) -> cython.longlong:
    """The last month with a flow: maturity or v0, plus the recovery lag, capped at nw - 1."""
    last: cython.longlong = v0 + lag
    if term - age0 + lag > last:
        last = term - age0 + lag
    if last > nw - 1:
        last = nw - 1
    return last


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
@cython.cdivision(True)
def amortise(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
             rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
             term: cython.longlong[::1], age0: cython.longlong[::1], io: cython.longlong[::1],
             sfee: cython.double[::1], v0s: cython.longlong[::1], coh: cython.longlong[::1],
             bal0: cython.double[::1], rate0: cython.double[::1], pend0: cython.double[:, ::1],
             smm: cython.double[:, :, ::1], gp: cython.longlong[::1], offp: cython.longlong[::1],
             mdr: cython.double[:, :, ::1], gd: cython.longlong[::1], offd: cython.longlong[::1],
             sev: cython.double[::1], lag: cython.int, idx: cython.double[:, ::1],
             rows: cython.double[:, :, :, ::1], save_v: cython.longlong[::1],
             est: cython.double[:, :, ::1], ftab: cython.double[:, ::1],
             fg: cython.longlong[::1]) -> cython.void:
    n: cython.Py_ssize_t = kind.shape[0]
    nv: cython.Py_ssize_t = idx.shape[0]
    nw: cython.Py_ssize_t = idx.shape[1]
    ns: cython.Py_ssize_t = save_v.shape[0]
    nsv: cython.Py_ssize_t = smm.shape[1]
    nfg: cython.Py_ssize_t = fg.shape[0]
    ndv: cython.Py_ssize_t = mdr.shape[1]
    i: cython.Py_ssize_t
    k: cython.Py_ssize_t
    j: cython.Py_ssize_t
    q: cython.Py_ssize_t
    c: cython.Py_ssize_t
    ks: cython.Py_ssize_t
    kd: cython.Py_ssize_t
    w: cython.longlong
    v0: cython.longlong
    last: cython.longlong
    a_prev: cython.longlong
    dead: cython.int
    b: cython.double
    rate: cython.double
    sv: cython.double
    d: cython.double
    perf: cython.double
    sched: cython.double
    prep: cython.double
    dl: cython.double
    frac: cython.double
    rm: cython.double
    E: cython.double
    r_e: cython.double
    slot: cython.Py_ssize_t
    wend: cython.longlong
    nk: cython.Py_ssize_t
    kk: cython.Py_ssize_t
    xni: cython.double
    xsp: cython.double
    xup: cython.double
    dbuf: cython.double[24]
    fbuf: cython.double[512]
    if not cython.compiled:
        dbuf = [0.0] * MAXLAG
        fbuf = [0.0] * 512
    with cython.nogil:
        for i in range(n):
            v0 = v0s[i]
            c = coh[i]
            sv = sev[i]
            last = last_month(v0, term[i], age0[i], lag, nw)
            dead = 1 if bal0[i] == 0.0 else 0
            for j in range(lag):
                if pend0[i, j] != 0.0:
                    dead = 0
            if dead == 1 and ns == 0:
                continue                      # nothing left to pay or recover
            if kind[i] == 0:                  # a fixed loan's schedule: the same in every view
                wend = term[i] - age0[i]
                if wend > nw - 1:
                    wend = nw - 1
                w = v0 + 1
                if nfg > 0 and fg[i] >= 0:    # shared by coupon: ftab[fg[i], n] (frac_table)
                    while w <= wend:
                        if age0[i] + w <= io[i]:
                            fbuf[w] = 0.0
                        elif term[i] - (age0[i] + w - 1) == 1:
                            fbuf[w] = 1.0
                        else:
                            fbuf[w] = ftab[fg[i], term[i] - (age0[i] + w - 1)]
                        w += 1
                while w <= wend:
                    fbuf[w] = sched_frac(cpn0[i], term[i] - (age0[i] + w - 1), age0[i] + w, io[i])
                    w += 1
            # a fixed loan whose rate tables are shared by the views has the same flows in
            # every view: projected once (view 0), its increments added to every view's rows
            nk = 1 if (kind[i] == 0 and nsv == 1 and ndv == 1) else nv
            for k in range(nk):
                ks = k if nsv > 1 else 0
                kd = k if ndv > 1 else 0
                b = bal0[i]
                rate = rate0[i]
                r_e = -1.0
                E = 0.0
                for j in range(lag):
                    dbuf[(v0 + 1 + j) % lag] = pend0[i, j]
                slot = (v0 + 1) % lag             # dbuf[slot]: the default of month w - lag
                if nk == 1:
                    for kk in range(nv):
                        rows[kk, c, v0, BL] += b
                else:
                    rows[k, c, v0, BL] += b
                q = 0
                if k == 0:
                    while q < ns and save_v[q] < v0:
                        q += 1
                    if q < ns and save_v[q] == v0:
                        est[i, q, 0] = b
                        est[i, q, 1] = rate
                        for j in range(lag):
                            est[i, q, 2 + j] = pend0[i, j]
                        q += 1
                w = v0 + 1
                while w <= last:
                    a_prev = age0[i] + w - 1
                    rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                     a_prev, idx[k, w - 1], rate)
                    d = 0.0
                    xni = 0.0
                    xsp = 0.0
                    xup = 0.0
                    if b > 0.0 and a_prev < term[i]:
                        if kind[i] == 0:
                            frac = fbuf[w]
                        elif a_prev + 1 <= io[i]:
                            frac = 0.0
                        elif term[i] - a_prev == 1:
                            frac = 1.0
                        else:
                            rm = rate / 12.0
                            if rm == 0.0:
                                frac = 1.0 / (term[i] - a_prev)
                            else:
                                if rate != r_e or (w - 1) % 12 == 0:
                                    E = expm1((term[i] - a_prev) * log1p(rm))
                                    r_e = rate
                                else:
                                    E = (E - rm) / (1.0 + rm)
                                frac = rm / E
                        d = b * mdr[gd[i], kd, w + offd[i]]
                        perf = b - d
                        sched = perf * frac
                        prep = (perf - sched) * smm[gp[i], ks, w + offp[i]]
                        b = perf - sched - prep
                        xni = perf * rate / 12.0 - perf * sfee[i] / 12.0
                        xsp = sched
                        xup = prep
                    else:
                        b = 0.0
                    dl = dbuf[slot]                  # the default of month w - lag
                    dbuf[slot] = d
                    slot += 1
                    if slot == lag:
                        slot = 0
                    if nk == 1:
                        for kk in range(nv):
                            rows[kk, c, w, NI] += xni
                            rows[kk, c, w, SP] += xsp
                            rows[kk, c, w, UP] += xup
                            rows[kk, c, w, DF] += d
                            rows[kk, c, w, RC] += dl * (1.0 - sv)
                            rows[kk, c, w, LS] += dl * sv
                            rows[kk, c, w, BL] += b
                    else:
                        rows[k, c, w, NI] += xni
                        rows[k, c, w, SP] += xsp
                        rows[k, c, w, UP] += xup
                        rows[k, c, w, DF] += d
                        rows[k, c, w, RC] += dl * (1.0 - sv)
                        rows[k, c, w, LS] += dl * sv
                        rows[k, c, w, BL] += b
                    if q < ns and save_v[q] == w:
                        est[i, q, 0] = b
                        est[i, q, 1] = rate
                        for j in range(lag):
                            est[i, q, 2 + j] = dbuf[(w + 1 + j) % lag]
                        q += 1
                    w += 1


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
def rate_path(kind: cython.longlong[::1], cpn0: cython.double[::1], margin: cython.double[::1],
              rfreq: cython.longlong[::1], floor_: cython.double[::1], cap: cython.double[::1],
              term: cython.longlong[::1], age0: cython.longlong[::1], v0s: cython.longlong[::1],
              rate0: cython.double[::1], lag: cython.int, idx: cython.double[::1],
              out: cython.double[:, ::1]) -> cython.void:
    """Inspection only (not called by amortise): each loan's note rate by month, out[i, w] for
    w = v0 .. last (the months amortise runs, by the same note_rate; 0 elsewhere) in the view
    whose index is idx."""
    n: cython.Py_ssize_t = kind.shape[0]
    nw: cython.Py_ssize_t = idx.shape[0]
    i: cython.Py_ssize_t
    w: cython.longlong
    last: cython.longlong
    rate: cython.double
    with cython.nogil:
        for i in range(n):
            last = last_month(v0s[i], term[i], age0[i], lag, nw)
            rate = rate0[i]
            out[i, v0s[i]] = rate
            w = v0s[i] + 1
            while w <= last:
                rate = note_rate(kind[i], cpn0[i], margin[i], rfreq[i], floor_[i], cap[i],
                                 age0[i] + w - 1, idx[w - 1], rate)
                out[i, w] = rate
                w += 1


@cython.ccall
@cython.boundscheck(False)
@cython.wraparound(False)
def frac_table(rates: cython.double[::1], out: cython.double[:, ::1]) -> cython.void:
    """out[c, n] = sched_frac(rates[c], n, ...) of an amortising month, n = 2 .. out.shape[1]-1
    (the interest-only and last-payment cases are decided by the caller)."""
    c: cython.Py_ssize_t
    n: cython.longlong
    with cython.nogil:
        for c in range(rates.shape[0]):
            for n in range(2, out.shape[1]):
                out[c, n] = sched_frac(rates[c], n, 1, 0)
