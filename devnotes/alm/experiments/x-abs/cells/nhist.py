"""Unit states of the revolving pool's new loans on path s (rep. a); one array per (s, c, date)."""


def res(s, c):
    return NewLoan.collect(c, s * vpp)


def states(s, c):
    ind = res(s, c).individual
    return np.stack([np.fromiter(ind[i].st.values(), np.float64) for i in ind]).reshape(
        len(ind), -1, nstate)


def date_state(s, c, d):
    return np.ascontiguousarray(states(s, c)[:, d, :])
