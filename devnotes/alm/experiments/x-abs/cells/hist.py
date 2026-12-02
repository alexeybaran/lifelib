"""Per-loan states on path s at the valuation dates, from the path view's collect (rep. a).

The hand-off is one array per (path, date), built once outside the conditional collect
(Pool.sums evaluates it first); an item only indexes it. Per-loan Cells here (a cache entry
per loan, made on first touch inside the collect) serialise free-threaded workers: a first
touch runs under the model lock, and a native hash-cache hit takes a lock.
"""


def res(s):
    return Loan.collect(s * vpp)


def states(s):
    """[n, ndates, nstate]."""
    ind = res(s).individual
    return np.stack([np.fromiter(ind[i].st.values(), np.float64) for i in ind]).reshape(
        len(ind), -1, nstate)


def date_state(s, d):
    return np.ascontiguousarray(states(s)[:, d, :])
