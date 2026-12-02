"""Pool rows of the six views of a valuation date from LoanV (rep. a, loans -> views -> months)."""


def rows_date(s, d):
    """[6, 6, 361]: view x (0 base, 1..5 key rates), rows ni, pr, rc, bl, ls, (df not kept)."""
    Hist.date_state(s, d)
    r = LoanV.collect(s, d).sum
    out = np.zeros((6, 6, nw))
    out[:, 0] = np.fromiter(r.ni.values(), np.float64, 6 * nw).reshape(6, nw)
    out[:, 1] = np.fromiter(r.pr.values(), np.float64, 6 * nw).reshape(6, nw)
    out[:, 2] = np.fromiter(r.rc.values(), np.float64, 6 * nw).reshape(6, nw)
    out[:, 3] = np.fromiter(r.bl.values(), np.float64, 6 * nw).reshape(6, nw)
    out[:, 4] = np.fromiter(r.ls.values(), np.float64, 6 * nw).reshape(6, nw)
    return out
