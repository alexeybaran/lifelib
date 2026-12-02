"""Pool rows from representation (a): sums of Loan.collect(view) and NewLoan.collect(c, view)."""


def sums(view, c):
    """[6, 361] rows of the cut-off pool (c = 0) or per unit bought in month c (c >= 1)."""
    if view % vpp != 0:                  # the path's loan states first (outside the collect)
        if c == 0:
            Hist.date_state(view // vpp, Views.date(view))
        else:
            NHist.date_state(view // vpp, c, Views.date(view))
    r = Loan.collect(view).sum if c == 0 else NewLoan.collect(c, view).sum
    out = np.zeros((6, nw))
    keys = np.fromiter(r.ni.keys(), np.int64)          # months from the view's close
    out[0, keys] = np.fromiter(r.ni.values(), np.float64, len(keys))
    out[1, keys] = np.fromiter(r.pr.values(), np.float64, len(keys))
    out[2, keys] = np.fromiter(r.rc.values(), np.float64, len(keys))
    out[3, keys] = np.fromiter(r.bl.values(), np.float64, len(keys))
    out[4, keys] = np.fromiter(r.ls.values(), np.float64, len(keys))
    return out


def orig(view):
    if nested == 1 and view % vpp != 0:      # loans -> views -> months (LoanV)
        return rows_date(view // vpp, Views.date(view))[Views.shock(view) + 1]
    return sums(view, 0)


def unit(view):
    """[revolve, 6, 361] rows per unit bought in each month."""
    return np.stack([sums(view, c) for c in range(1, revolve + 1)])
