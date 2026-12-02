"""Pool rows by view, any representation: the cut-off pool plus, for a revolving pool, each
purchase month's new loans scaled by the amount bought (unit economics inside the pool).

purchase(view, c): all principal collections (scheduled + prepaid + recoveries) of month c,
c <= revolve. Bought before the view's close: the path's amount; after: the view's own
collections, from the cut-off pool and the loans bought before c (a recursion over months).
"""


def rows(view):
    r = np.array(orig(view), dtype=np.float64)
    if revolve == 0:
        return r
    u = unit(view)
    for c in range(1, revolve + 1):
        r = r + purchase(view, c) * u[c - 1]
    return r


def purchase(view, c):
    if view % vpp != 0 and c <= Views.vdate(view):
        return purchase((view // vpp) * vpp, c)
    o = orig(view)
    u = unit(view)
    x = float(o[1, c]) + float(o[2, c])
    for k in range(1, c):
        x = x + purchase(view, k) * (float(u[k - 1, 1, c]) + float(u[k - 1, 2, c]))
    return x
