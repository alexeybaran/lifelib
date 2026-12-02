"""Path[s].Date[d].View[x]: the waterfall in view x of valuation date d (derived from Waterfall).

Starts at the date's close from the deal's own state on the path (Path[s].Deal at v); pool rows
and market from the date's view x (0 base, 1..5 key rates).
"""


def v0():
    return D.v()


def rows():
    """[5, nw] pool rows of view x as the waterfall reads them."""
    return np.ascontiguousarray(D.wf_rows(x))


def p(w, k):
    return float(rows()[k, w])


def index(w):
    return D.mkt(x, 1, w)


def ldf(w):
    return D.mkt(x, 2, w)


def init(k, j):
    """The deal's state on the path at the valuation date (no look-ahead: months <= v only)."""
    v = D.v()
    if k == 0:
        return P.Deal.bal(v, j)
    if k == 1:
        return P.Deal.unpaid(v, j)
    if k == 2:
        return P.Deal.res(v)
    if k == 3:
        return 1.0 if P.Deal.failed(v) else 0.0
    if k == 4:
        return 1.0 if P.Deal.called(v) else 0.0
    return P.Deal.cumloss(v)
