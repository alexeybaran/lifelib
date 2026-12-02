"""Path[s].Buy[c].Loan[t, part]: template t bought in month c on the path (from LoanRef).

The collect domain is Data.bought(c), the templates bought in month c (it depends on c).
Unit purchase: the month's balances sum to 1; Path.purchase(c) scales the cohort.
"""


def kind():
    return Data.ukind(t)


def coupon(x):
    """Note rate at purchase from the market in month c: fixed, mortgage rate + the template's
    add-on; floating, clip(index + margin, floor, cap)."""
    if Data.ukind(t) == 1:
        r = ix(c, x) + Data.umargin(t)
        if r < Data.ufloor(t):
            r = Data.ufloor(t)
        if r > Data.ucap(t):
            r = Data.ucap(t)
        return r
    return mr(c, x) + Data.ucpn0(t)


def margin():
    return Data.umargin(t)


def rfreq():
    return Data.urfreq(t)


def floor_():
    return Data.ufloor(t)


def cap():
    return Data.ucap(t)


def term():
    return Data.uterm(t)


def age0():
    return -c


def io():
    return Data.uio(t)


def fico():
    return Data.ufico(t)


def ltv():
    return Data.ultv(t)


def sfee():
    return Data.usfee(t)


def v0():
    return c


def st(k, x):
    if k == 0:
        return Data.weight(c, t)
    if k == 1:
        return coupon(x)
    return 0.0


def mr(w, x):
    return P.mr_w(w)


def ix(w, x):
    return P.ix_w(w)


def dom():
    return Data.bought(c)
