"""View ids: view = path * vpp + local; local 0 is the path itself, 1 + d * vpd + shock + 1 is
the conditional view from valuation date d with key-rate shock (-1 none, 0..4)."""


def path(view):
    return view // vpp


def loc(view):
    return view % vpp


def is_actual(view):
    return view % vpp == 0


def date(view):
    return (view % vpp - 1) // vpd


def shock(view):
    return (view % vpp - 1) % vpd - 1


def vdate(view):
    """The close the view starts from: 0 for the path, the valuation month otherwise."""
    if view % vpp == 0:
        return 0
    return int(vdate_arr[(view % vpp - 1) // vpd])


def actual(view):
    return (view // vpp) * vpp


def of(s, d, sh):
    return s * vpp + 1 + d * vpd + sh + 1
