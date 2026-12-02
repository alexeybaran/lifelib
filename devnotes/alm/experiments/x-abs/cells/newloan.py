"""A loan bought by the revolving pool in month c (NewLoan[i, c, view], derived from Loan).

i indexes the purchase template (the same K templates every month: a collect domain cannot
depend on c). Unit purchase: the K balances sum to 1; the pool scales cohort c by the amount
bought (Pool.purchase). The loan starts at the later of the view's close and c: bought after
the valuation date, it starts fresh at c on the view's market; bought before, it restarts from
its own (unit) state on the path. Everything else is Loan's formulas.
"""


def kind():
    return TData.kind(i)


def margin():
    return TData.margin(i)


def rfreq():
    return TData.rfreq(i)


def floor_():
    return TData.floor_(i)


def cap():
    return TData.cap(i)


def term():
    return TData.term(i)


def age0():
    return -c


def io():
    return TData.io(i)


def fico():
    return TData.fico(i)


def ltv():
    return TData.ltv(i)


def sfee():
    return TData.sfee(i)


def bal0():
    return TData.bal0(i)


def cpn0():
    """Note rate at purchase: market mortgage rate + the template's add-on (fixed), or the index
    + margin within floor and cap (floating), on the view's market in month c."""
    if TData.kind(i) == 1:
        r = Mkt.idx(view, c) + TData.margin(i)
        if r < TData.floor_(i):
            r = TData.floor_(i)
        if r > TData.cap(i):
            r = TData.cap(i)
        return r
    return Mkt.mr(view, c) + TData.cpn0(i)


def v0():
    v = Views.vdate(view)
    return v if v > c else c


def st(k):
    if Views.vdate(view) < c:
        if k == 0:
            return bal0()
        if k == 1:
            return cpn0()
        return 0.0
    return float(NHist.date_state(view // vpp, c, Views.date(view))[i, k])
