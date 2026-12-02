"""Path[s].Date[d].Buy[c]: the loans bought in month c, in the views of date d (reference Cells)."""


def unit():
    """[nv, 7, nw] rows of the unit cohort of month c in each view."""
    r = Loan.collect(0).sum
    out = np.zeros((nv * nw, 7))
    for k, nm in enumerate(rows_names):
        keys = np.fromiter(getattr(r, nm).keys(), np.int64)
        out[keys, k] = np.fromiter(getattr(r, nm).values(), np.float64, len(keys))
    return np.ascontiguousarray(out.reshape(nv, nw, 7).transpose(0, 2, 1))
