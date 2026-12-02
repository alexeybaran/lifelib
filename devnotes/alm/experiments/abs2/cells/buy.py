"""Path[s].Buy[c]: the loans bought in month c on the path (reference Cells)."""


def res():
    return Loan.collect(0)


def unit():
    """[7, nw] rows of the unit cohort of month c."""
    return np.array(res().sum.rows)


def states():
    """[nbought, ndates * nst] states of the cohort's loans at the valuation dates."""
    ind = res().individual
    return np.stack([ind[t].st for t in Data.bought(c)])
