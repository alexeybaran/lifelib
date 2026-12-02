"""Representation (a): one loan in one view, scalar Cells (tuned style).

Cached state per month: rate, cum (burnout), smm, mdr, dflt, bal. Flows are read off the state
in the output Cells (o_*): principal = bal(w-1) - dflt(w) - bal(w), interest on the performing
balance, recoveries and losses from dlag(w), the default of month w - lag. Months outside (v0, last] return 0 without
touching the recursion. The state at the close v0 comes from Data (the path, v0 = 0) or from
Hist (a conditional view: the loan's own state on the path at the valuation date).
"""


def v0():
    return Views.vdate(view)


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


def margin():
    return Data.margin(i)


def rfreq():
    return Data.rfreq(i)


def floor_():
    return Data.floor_(i)


def cap():
    return Data.cap(i)


def fico():
    return Data.fico(i)


def ltv():
    return Data.ltv(i)


def sfee():
    return Data.sfee(i)


def bal0():
    return Data.bal0(i)


def sev():
    s = sev_a + sev_b * (ltv() - 0.5)
    if s < sev_min:
        return sev_min
    if s > sev_max:
        return sev_max
    return s


def hazard():
    """Annual default hazard before the age curve and the IO payment shock."""
    x = ltv() / ltv_ref
    return cdr_base * math.exp(-(fico() - fico_ref) / fico_scale) * x * x


def st(k):
    """State component k at v0: 0 bal, 1 rate, 2 cumulative incentive, 3.. pending defaults."""
    if view % vpp == 0:
        if k == 0:
            return bal0()
        if k == 1:
            return cpn0()
        return 0.0
    return float(Hist.date_state(view // vpp, Views.date(view))[i, k])


def last():
    """Last month with a flow: maturity or v0, plus the recovery lag; v0 for a dead loan."""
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


def rate(w):
    if w <= v0():
        return st(1)
    if kind() == 1:
        if (age0() + w - 1) % rfreq() == 0:
            r = Mkt.idx(view, w - 1) + margin()
            if r < floor_():
                r = floor_()
            if r > cap():
                r = cap()
            return r
        return rate(w - 1)
    return cpn0()


def alive(w):
    return bal(w - 1) > 0.0 and age0() + w - 1 < term()


def cum(w):
    if w <= v0():
        return st(2)
    if alive(w):
        inc = rate(w) - Mkt.mr(view, w - 1)
        if inc > 0.0:
            return cum(w - 1) + inc / 12.0
    return cum(w - 1)


def smm(w):
    """Single monthly prepayment rate: seasoned turnover + refinancing S-curve with burnout."""
    a = age0() + w
    seas = a / ramp
    if seas > 1.0:
        seas = 1.0
    inc = rate(w) - Mkt.mr(view, w - 1)
    cpr = turnover * seas + refi_max / (1.0 + math.exp(-(inc - refi_mid) / refi_slope)) * math.exp(-cum(w - 1) / burn)
    if cpr > cpr_cap:
        cpr = cpr_cap
    return -math.expm1(math.log1p(-cpr) / 12.0)


def mdr(w):
    """Monthly default rate: hazard x age curve x IO payment shock."""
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


def dflt(w):
    """Expected default in month w > v0."""
    if alive(w):
        return bal(w - 1) * mdr(w)
    return 0.0


def dlag(w):
    """The default of month w - lag (w > v0): projected, or pending in the state at v0."""
    m = w - lag
    v = v0()
    if m > v:
        return dflt(m)
    return st(3 + m - v + lag - 1)


def bal(w):
    if w == v0():
        return st(0)
    if not alive(w):
        return 0.0
    ap = age0() + w - 1
    n_rem = term() - ap
    perf = bal(w - 1) - dflt(w)
    if ap + 1 <= io():
        frac = 0.0
    elif n_rem == 1:
        frac = 1.0
    else:
        r = rate(w) / 12.0
        frac = 1.0 / n_rem if r == 0.0 else r / math.expm1(n_rem * math.log1p(r))
    sched = perf * frac
    return perf - sched - (perf - sched) * smm(w)


def o_ni(w):
    if w <= v0() or w > last() or not alive(w):
        return 0.0
    perf = bal(w - 1) - dflt(w)
    return perf * rate(w) / 12.0 - perf * sfee() / 12.0


def o_pr(w):
    if w <= v0() or w > last() or not alive(w):
        return 0.0
    return bal(w - 1) - dflt(w) - bal(w)


def o_rc(w):
    if w <= v0() or w > last():
        return 0.0
    return dlag(w) * (1.0 - sev())


def o_ls(w):
    if w <= v0() or w > last():
        return 0.0
    return dlag(w) * sev()


def o_bl(w):
    if w < v0() or w > last():
        return 0.0
    return bal(w)


def o_st(q):
    """State at valuation date q // nstate, component q % nstate (outputs of the path view)."""
    v = int(vdate_arr[q // nstate])
    k = q % nstate
    if v < v0() or v > last():
        return 0.0
    if k == 0:
        return bal(v)
    if k == 1:
        return rate(v)
    if k == 2:
        return cum(v)
    return dlag(v + 1 + k - 3)
