"""Assembles Bond.collect's individual outputs into the R, V, K matrices (numpy)."""


def outputs(part):
    """part 0: R, V, K; 1: R; 2: V; 3: K.  A dict of matrices."""
    ind = Bond.collect(part).individual
    n = len(Bond.ids)
    out = {}
    if part <= 1:
        R = np.empty((n, 600))
        for i in Bond.ids:
            R[i] = np.fromiter(ind[i].r.values(), np.float64, 600)
        out['R'] = R
    if part % 2 == 0:
        V = np.empty((n, 50))
        for i in Bond.ids:
            V[i] = np.fromiter(ind[i].v.values(), np.float64, 50)
        out['V'] = V
    if part % 3 == 0:
        K = np.empty((n, 50, 14))
        for i in Bond.ids:
            K[i] = np.fromiter(ind[i].k.values(), np.float64, 700).reshape(50, 14)
        out['K'] = K
    return out


def outputs_rows(part):
    """The same matrices from BondRows (whole-row outputs)."""
    ind = BondRows.collect(part).individual
    ids = BondRows.ids
    out = {}
    if part <= 1:
        out['R'] = np.stack([ind[i].r for i in ids])
    if part % 2 == 0:
        out['V'] = np.stack([ind[i].v for i in ids])
    if part % 3 == 0:
        out['K'] = np.stack([ind[i].k for i in ids])
    return out
