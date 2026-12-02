"""Representation (a), nested loans -> views -> months: LoanV[i, s, d] projects loan i from its
state on path s at valuation date d under the date's six views at once (x = 0 base, 1..5 key
rates). State, attributes, severity, hazard and the default rate mdr(w) are computed once per
item and shared by the views; rate, burnout, prepayment and balance are per view (w, x).
Outputs are flattened over q = x * nw + w (one-argument output Cells accumulate natively).
"""


def v0():
    return int(vdate_arr[d])


def st(k):
    return float(Hist.date_state(s, d)[i, k])


def vid(x):
    return Views.of(s, d, x - 1)


def kind():
    return Data.kind(i)


def cpn0():
    return Data.cpn0(i)


def term():
    return Data.term(i)


def age0():
    return Data.age0(i)


def io():
    return Data.io(i)


def sev():
    v = sev_a + sev_b * (Data.ltv(i) - 0.5)
    if v < sev_min:
        return sev_min
    if v > sev_max:
        return sev_max
    return v


def hazard():
    y = Data.ltv(i) / ltv_ref
    return cdr_base * math.exp(-(Data.fico(i) - fico_ref) / fico_scale) * y * y


def last():
    v = v0()
    if st(0) == 0.0:
        k = 3
        while k < nstate and st(k) == 0.0:
            k = k + 1
        if k == nstate:
            return v
    m = term() - age0()
    if m < v:
        m = v
    m = m + lag
    return m if m < nw - 1 else nw - 1


def mdr(w):
    """Shared by the views: depends on the loan's age and attributes only."""
    a = age0() + w
    if a < 30:
        f = a / 30.0
    else:
        f = 1.0 - 0.6 * (a - 30) / 90.0
        if f < 0.4:
            f = 0.4
    if io() > 0 and io() < a and a <= io() + io_shock_m:
        f = f * io_shock
    cdr = hazard() * f
    if cdr > 0.5:
        cdr = 0.5
    return -math.expm1(math.log1p(-cdr) / 12.0)


def rate(w, x):
    if w <= v0():
        return st(1)
    if kind() == 1:
        if (age0() + w - 1) % Data.rfreq(i) == 0:
            r = Mkt.idx(vid(x), w - 1) + Data.margin(i)
            if r < Data.floor_(i):
                r = Data.floor_(i)
            if r > Data.cap(i):
                r = Data.cap(i)
            return r
        return rate(w - 1, x)
    return cpn0()


def alive(w, x):
    return bal(w - 1, x) > 0.0 and age0() + w - 1 < term()


def cum(w, x):
    if w <= v0():
        return st(2)
    if alive(w, x):
        inc = rate(w, x) - Mkt.mr(vid(x), w - 1)
        if inc > 0.0:
            return cum(w - 1, x) + inc / 12.0
    return cum(w - 1, x)


def smm(w, x):
    a = age0() + w
    seas = a / ramp
    if seas > 1.0:
        seas = 1.0
    inc = rate(w, x) - Mkt.mr(vid(x), w - 1)
    cpr = turnover * seas + refi_max / (1.0 + math.exp(-(inc - refi_mid) / refi_slope)) * math.exp(-cum(w - 1, x) / burn)
    if cpr > cpr_cap:
        cpr = cpr_cap
    return -math.expm1(math.log1p(-cpr) / 12.0)


def dflt(w, x):
    if alive(w, x):
        return bal(w - 1, x) * mdr(w)
    return 0.0


def dlag(w, x):
    m = w - lag
    v = v0()
    if m > v:
        return dflt(m, x)
    return st(3 + m - v + lag - 1)


def bal(w, x):
    if w == v0():
        return st(0)
    if not alive(w, x):
        return 0.0
    ap = age0() + w - 1
    n_rem = term() - ap
    perf = bal(w - 1, x) - dflt(w, x)
    if ap + 1 <= io():
        frac = 0.0
    elif n_rem == 1:
        frac = 1.0
    else:
        r = rate(w, x) / 12.0
        frac = 1.0 / n_rem if r == 0.0 else r / math.expm1(n_rem * math.log1p(r))
    sched = perf * frac
    return perf - sched - (perf - sched) * smm(w, x)


def o_ni(q):
    w = q % nw
    x = q // nw
    if w <= v0() or w > last() or not alive(w, x):
        return 0.0
    perf = bal(w - 1, x) - dflt(w, x)
    return perf * rate(w, x) / 12.0 - perf * Data.sfee(i) / 12.0


def o_pr(q):
    w = q % nw
    x = q // nw
    if w <= v0() or w > last() or not alive(w, x):
        return 0.0
    return bal(w - 1, x) - dflt(w, x) - bal(w, x)


def o_rc(q):
    w = q % nw
    if w <= v0() or w > last():
        return 0.0
    return dlag(w, q // nw) * (1.0 - sev())


def o_ls(q):
    w = q % nw
    if w <= v0() or w > last():
        return 0.0
    return dlag(w, q // nw) * sev()


def o_bl(q):
    w = q % nw
    if w < v0() or w > last():
        return 0.0
    return bal(w, q // nw)
