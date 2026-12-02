"""LoanRef: one loan as scalar Cells, the inspectable reference model (base Space).

The same formulas as the library (loanlib.behaviour for the rates, loanlib.engine for the
mechanics), operation for operation, so that they agree to the last bit or nearly. x is the
market view (0 on a path; 0..5 base and key rates at a valuation date). A derived Space says
where the loan's attributes, its state at the start close v0() and the market come from:
kind() .. sfee(), coupon(x), v0(), st(k, x), mr(w, x), ix(w, x).

Rates (read by the projection, or collected as rate tables for the engine: part 1):
    smm(w, x)   prepayment: seasoning ramp + refinancing S-curve with burnout cum(w - 1, x)
    mdr(w)      default: hazard x age curve x IO payment shock (view-independent)
    sev()       loss severity by LTV
Mechanics: rate, alive, dflt, bal, dlag; flows o_* by month (what collect sums).
"""


def sev():
    s = B.cs(SEV_A) + B.cs(SEV_B) * (ltv() - B.cs(SEV_PIVOT))
    if s < B.cs(SEV_MIN):
        return B.cs(SEV_MIN)
    if s > B.cs(SEV_MAX):
        return B.cs(SEV_MAX)
    return s


def hazard():
    """Annual default hazard by score and LTV, before the age curve."""
    y = ltv() / B.cd(LTV_REF)
    return B.cd(CDR_BASE) * math.exp(-(fico() - B.cd(FICO_REF)) / B.cd(FICO_SCALE)) * y * y


def last():
    """Last month with a flow: maturity or v0, plus the recovery lag."""
    m = term() - age0()
    if m < v0():
        m = v0()
    m = m + lag
    return m if m < nw - 1 else nw - 1


def rate(w, x):
    """Note rate of month w: fixed coupon, or a floating reset to the view's index + margin."""
    if w <= v0():
        return st(1, x)
    if kind() == 1:
        if (age0() + w - 1) % rfreq() == 0:
            r = ix(w - 1, x) + margin()
            if r < floor_():
                r = floor_()
            if r > cap():
                r = cap()
            return r
        return rate(w - 1, x)
    return coupon(x)


def cum(w, x):
    """Burnout state: cumulative positive incentive, accrued while before maturity."""
    if w <= v0():
        return st(2, x)
    c = cum(w - 1, x)
    if age0() + w - 1 < term():
        inc = rate(w, x) - mr(w - 1, x)
        if inc > 0.0:
            c = c + inc / 12.0
    return c


def smm(w, x):
    """Single monthly prepayment rate."""
    a = age0() + w
    seas = a / B.cp(RAMP)
    if seas > 1.0:
        seas = 1.0
    inc = rate(w, x) - mr(w - 1, x)
    cpr = (B.cp(TURNOVER) * seas + B.cp(REFI_MAX)
           / (1.0 + math.exp(-(inc - B.cp(REFI_MID)) / B.cp(REFI_SLOPE)))
           * math.exp(-cum(w - 1, x) / B.cp(BURN)))
    if cpr > B.cp(CPR_CAP):
        cpr = B.cp(CPR_CAP)
    return -math.expm1(math.log1p(-cpr) / 12.0)


def mdr(w):
    """Monthly default rate."""
    a = age0() + w
    if a < B.cd(AGE_PEAK):
        f = a / B.cd(AGE_PEAK)
    else:
        f = 1.0 - B.cd(AGE_DECLINE) * (a - B.cd(AGE_PEAK)) / B.cd(AGE_SPAN)
        if f < B.cd(AGE_FLOOR):
            f = B.cd(AGE_FLOOR)
    if io() > 0 and io() < a and a <= io() + B.cd(IO_SHOCK_M):
        f = f * B.cd(IO_SHOCK)
    cdr = hazard() * f
    if cdr > B.cd(CDR_CAP):
        cdr = B.cd(CDR_CAP)
    return -math.expm1(math.log1p(-cdr) / 12.0)


def alive(w, x):
    return bal(w - 1, x) > 0.0 and age0() + w - 1 < term()


def dflt(w, x):
    if alive(w, x):
        return bal(w - 1, x) * mdr(w)
    return 0.0


def dlag(w, x):
    """The default of month w - lag: projected, or pending in the state at v0."""
    m = w - lag
    if m > v0():
        return dflt(m, x)
    return st(3 + m - v0() + lag - 1, x)


def frac(w, x):
    """Scheduled share of the performing balance (IO period, last payment, level payment)."""
    ap = age0() + w - 1
    n_rem = term() - ap
    if ap + 1 <= io():
        return 0.0
    if n_rem == 1:
        return 1.0
    r = rate(w, x) / 12.0
    return 1.0 / n_rem if r == 0.0 else r / math.expm1(n_rem * math.log1p(r))


def perf(w, x):
    return bal(w - 1, x) - dflt(w, x)


def sched(w, x):
    return perf(w, x) * frac(w, x)


def prep(w, x):
    return (perf(w, x) - sched(w, x)) * smm(w, x)


def bal(w, x):
    if w == v0():
        return st(0, x)
    if not alive(w, x):
        return 0.0
    return perf(w, x) - sched(w, x) - prep(w, x)


def o_ni(w, x):
    if w <= v0() or w > last() or not alive(w, x):
        return 0.0
    return perf(w, x) * rate(w, x) / 12.0 - perf(w, x) * sfee() / 12.0


def o_sp(w, x):
    if w <= v0() or w > last() or not alive(w, x):
        return 0.0
    return sched(w, x)


def o_up(w, x):
    if w <= v0() or w > last() or not alive(w, x):
        return 0.0
    return prep(w, x)


def o_df(w, x):
    if w <= v0() or w > last():
        return 0.0
    return dflt(w, x)


def o_rc(w, x):
    if w <= v0() or w > last():
        return 0.0
    return dlag(w, x) * (1.0 - sev())


def o_ls(w, x):
    if w <= v0() or w > last():
        return 0.0
    return dlag(w, x) * sev()


def o_bl(w, x):
    if w < v0() or w > last():
        return 0.0
    return bal(w, x)


def o_st(q):
    """State at valuation date q // nst, component q % nst (bal, rate, cum, pend..): view 0;
    zero after the loan's last month (as the library)."""
    v = int(vdates[q // nst])
    k = q % nst
    if v < v0() or v > last():
        return 0.0
    if k == 0:
        return bal(v, 0)
    if k == 1:
        return rate(v, 0)
    if k == 2:
        return cum(v, 0)
    return dlag(v + 1 + k - 3, 0)


def rows_out(x):
    """[7, nw] flows of view x by month: ni, sp, up, rc, bl, ls, df (what collect sums: one
    array per loan, added as arrays)."""
    return np.array([[o_ni(w, x) for w in range(nw)], [o_sp(w, x) for w in range(nw)],
                     [o_up(w, x) for w in range(nw)], [o_rc(w, x) for w in range(nw)],
                     [o_bl(w, x) for w in range(nw)], [o_ls(w, x) for w in range(nw)],
                     [o_df(w, x) for w in range(nw)]])


def st_out():
    """[ndates * nst] the loan's states at the valuation dates (view 0)."""
    return np.array([o_st(q) for q in range(nq)])


def smm_row(x):
    """SMM of view x by month (0 outside v0+1 .. maturity), as the library's rate table."""
    out = np.zeros(nw)
    w = v0() + 1
    end = term() - age0()
    while w <= end and w < nw:
        out[w] = smm(w, x)
        w = w + 1
    return out


def mdr_row():
    out = np.zeros(nw)
    w = v0() + 1
    end = term() - age0()
    while w <= end and w < nw:
        out[w] = mdr(w)
        w = w + 1
    return out


def cum_at():
    """Burnout state at the valuation dates (view 0), zero after the last month."""
    out = np.zeros(len(vdates))
    for q in range(len(vdates)):
        v = int(vdates[q])
        if v0() <= v <= last():
            out[q] = cum(v, 0)
    return out
