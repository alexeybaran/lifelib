"""Path[s].Date[d].Buy[c]: the loans bought in month c, in the views of date d (reference Cells)."""


def unit():
    """[nv, 7, nw] rows of the unit cohort of month c in each view."""
    return np.array(Loan.collect(0).sum.rows)
