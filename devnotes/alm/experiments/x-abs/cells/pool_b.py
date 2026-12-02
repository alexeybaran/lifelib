"""Pool rows from representation (b): the vector Spaces' rows, one disposable item per view."""


def orig(view):
    if view % vpp != 0:
        VHist.states(view // vpp)
    return Vec.collect(view).individual[0].rows


def unit(view):
    if view % vpp != 0:
        NVHist.states(view // vpp)
    return NewVec.collect(view).individual[0].rows
