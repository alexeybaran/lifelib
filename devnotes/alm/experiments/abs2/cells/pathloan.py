"""Path[s].Loan[i, part]: loan i of the cut-off pool on the path (derived from LoanRef).

Collected over every loan: part 0 gives the pool rows (sum) and each loan's state at the
valuation dates (individual); part 1 gives its rate inputs (smm, mdr rows; burnout at the dates).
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
    return 0


def st(k, x):
    """State at the cut-off: balance, coupon, nothing else."""
    if k == 0:
        return Data.bal0(i)
    if k == 1:
        return Data.cpn0(i)
    return 0.0


def mr(w, x):
    return P.mr_w(w)


def ix(w, x):
    return P.ix_w(w)


def dom():
    return Data.ids()
