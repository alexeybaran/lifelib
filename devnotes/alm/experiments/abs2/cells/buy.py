"""Path[s].Buy[c]: the loans bought in month c on the path (reference Cells)."""


def res():
    return Loan.collect(0)


def unit():
    """[7, nw] rows of the unit cohort of month c."""
    r = res().sum
    out = np.zeros((7, nw))
    for k, nm in enumerate(rows_names):
        out[k] = np.fromiter(getattr(r, nm).values(), np.float64, nw)
    return out


def states():
    """[nbought, ndates * nst] states of the cohort's loans at the valuation dates."""
    ind = res().individual
    return np.stack([np.fromiter(ind[t].st.values(), np.float64) for t in Data.bought(c)])
