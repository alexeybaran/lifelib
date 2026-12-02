"""Path[s].Date[d].Loan[i, part]: loan i of the cut-off pool in the six views of date d
(derived from LoanRef). Collected over the loans live at the date (a domain that depends on
the date: nested collect); each item restarts from the loan's own state on the path at v.
"""


def kind():
    return Data.kind(i)


def coupon(x):
    return Data.cpn0(i)


def margin():
    return Data.margin(i)


def rfreq():
    return Data.rfreq(i)


def floor_():
    return Data.floor_(i)


def cap():
    return Data.cap(i)


def term():
    return Data.term(i)


def age0():
    return Data.age0(i)


def io():
    return Data.io(i)


def fico():
    return Data.fico(i)


def ltv():
    return Data.ltv(i)


def sfee():
    return Data.sfee(i)


def v0():
    return D.v()


def st(k, x):
    return float(D.lstate()[i, k])


def mr(w, x):
    return D.mkt(x, 0, w)


def ix(w, x):
    return D.mkt(x, 1, w)


def dom():
    return D.live()
