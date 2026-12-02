"""Cells of Space ``Strategy``: the mandate as Cells over plain data.

Each mandate field the user may want to vary is a Cell (some by decision date ``d``);
``mandate(d)`` assembles the immutable optlib.Mandate from them.  Override a field by
redefining its Cell (``Strategy.turnover_max.formula = lambda d: 0.10``) or by assigning the
data Reference ``base`` (an optlib.Mandate)."""


def kr_tol_rel(d):
    return base.kr_tol_rel


def turnover_max(d):
    return base.turnover_max


def carry_weight():
    return base.carry_weight


def ladder_buffer(d):
    return base.ladder_buffer


def method():
    """'lp' (outer management), 'rule' (inner projections), 'round' or 'milp'."""
    return 'lp'


def mandate(d):
    return replace(base, kr_tol_rel=kr_tol_rel(d), turnover_max=turnover_max(d),
                   carry_weight=carry_weight(), ladder_buffer=ladder_buffer(d))
