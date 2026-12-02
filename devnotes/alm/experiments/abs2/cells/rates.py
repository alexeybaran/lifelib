"""Rates: one loan's behavioural rates as scalar Cells, collected into the engine's rate tables
(base Space; Behaviour.prepay_model / default_model = 2).

A user's own behavioural model goes here: the engine reads only what these Cells produce
(smm_row, mdr_row; cum_at is the burnout state handed to the valuation dates). As shipped they
encode the library's standard formulas operation for operation (loanlib.behaviour), so the
projection equals the library's bit for bit (tests/test_model.py). x is the market view (0 on
a path; 0..5 base and key rates at a valuation date). A derived Space says where the loan's
attributes, its state at the start close v0() and the market come from: kind() .. sfee(),
coupon(x), v0(), st(k, x) (1 note rate, 2 burnout), mr(w, x), ix(w, x).

    smm(w, x)   prepayment: seasoning ramp + refinancing S-curve with burnout cum(w - 1, x)
    mdr(w)      default: hazard by score and LTV x age curve x IO payment shock; it does not
                depend on the market (one row shared by the views)
The loan's note rate (rate) is needed for the refinancing incentive; the amortisation itself
is the engine's (loanlib.engine), not repeated here.
"""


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
