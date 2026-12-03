"""Cells of the waterfall Spaces derived from ``AbsWaterfall``.

``Supplier.Deal[i].Wf`` -- the deal on the realised path, from its closing (wf_* below);
``Supplier.Deal[i].Node[a].View[x]`` -- the deal in view x of node a, from the deal's own
state on the path at month a (view_* below).  References ``D`` (Deal item), ``N`` (Node item).
"""


# ---- Deal[i].Wf: on the path -----------------------------------------------------------

def wf_v0():
    return 0


def wf_P0():
    return D.P0()


def wf_coupon(j):
    return D.coupon(j)


def wf_p(w, k):
    return float(D.wf_rows()[k, w])


def wf_index(w):
    return float(D.obs_rows()[1, w])


# ---- Deal[i].Node[a].View[x]: a view of a node -----------------------------------------

def view_v0():
    return N.month()


def view_P0():
    return D.P0()


def view_coupon(j):
    return D.coupon(j)


def view_p(w, k):
    return float(N.wf_rows(x)[k, w])


def view_index(w):
    return float(N.views()[x, 1, w])


def view_init(k, j):
    """The deal's state on the path at the node's month (months <= a only)."""
    a_ = N.month()
    if k == 0:
        return D.Wf.bal(a_, j)
    if k == 1:
        return D.Wf.unpaid(a_, j)
    if k == 2:
        return D.Wf.res(a_)
    if k == 3:
        return 1.0 if D.Wf.failed(a_) else 0.0
    if k == 4:
        return 1.0 if D.Wf.called(a_) else 0.0
    return D.Wf.cumloss(a_)
