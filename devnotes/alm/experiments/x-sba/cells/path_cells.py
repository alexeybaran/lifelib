# modelx formulas of Path[k]: unit economics and liability flows of one prescribed path.
# Funding-independent: computed once per path, read by every trial on that path.

def short_rate():
    return sbadata.short_rate(P, k, T)


def cash_growth():
    return np.exp(short_rate() / 12.0)


def borrow_growth():
    return np.exp((short_rate() + P['borrow_spread']) / 12.0)


def unit_economics():
    return kern.unit_economics(P, data.book(), k)


def unit_receipts():
    return unit_economics()[0]


def unit_values():
    return unit_economics()[1]


def unit_pvtau():
    return unit_economics()[2]


def liab():
    return kern.liabilities(P, short_rate(), data.base_rate())


def deflator():
    """exp(-sum of the path's monthly short rates up to u): discount from u to t0."""
    return np.exp(-np.concatenate([[0.0], np.cumsum(short_rate()[1:] / 12.0)]))


def pv_liab():
    return float((liab() * deflator()).sum())


def hi():
    return 1.5 * pv_liab()


def solve(strat, method):
    """The least funding on this path: method 0 bisection on the no-borrowing predicate,
    1 Brent on the residual min_liq, 2 Brent on the deflated residual min_dliq.  Each trial is one Trial.collect (a disposable item)."""
    if method == 0:
        return solverlib.least_feasible(
            lambda bb: Trial.collect(k, bb, strat).sum.min_liq >= 0.0, 0.0, hi(), rtol=solve_rtol)
    if method == 1:
        return solverlib.root(
            lambda bb: Trial.collect(k, bb, strat).sum.min_liq, 0.0, hi(), rtol=solve_rtol)
    return solverlib.root(
        lambda bb: Trial.collect(k, bb, strat).sum.min_dliq, 0.0, hi(), rtol=solve_rtol)
