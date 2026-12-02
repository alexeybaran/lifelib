"""Path[s].Date[d].Buy[c].Loan[t, part]: template t bought in month c, in the views of date d.

Bought after the date: starts fresh at c on the view's market (its coupon too). Bought by the
date: restarts at v from its own unit state on the path.
"""


def kind():
    return Data.ukind(t)


def coupon(x):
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
    v = D.v()
    return c if c > v else v


def st(k, x):
    if c > D.v():
        if k == 0:
            return Data.weight(c, t)
        if k == 1:
            return coupon(x)
        return 0.0
    return float(D.nstate()[Data.flat(c, t), k])


def mr(w, x):
    return D.mkt(x, 0, w)


def ix(w, x):
    return D.mkt(x, 1, w)


def dom():
    return Data.bought(c)
