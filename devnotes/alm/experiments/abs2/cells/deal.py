"""Path[s].Deal: the waterfall on the path (derived from Waterfall); starts at the closing."""


def p(w, k):
    return float(P.wf_rows()[k, w])


def index(w):
    return P.ix_w(w)
