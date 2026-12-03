"""Cells of Space ``Strategy``: the mandate as Cells over plain data and small functions.

References: ``xm`` (almopt.xmandate), ``rules`` (almopt.rules), ``base`` (an xmandate.Mandate),
``replace``.  The mandate's numbers are Cells (by decision date where a user may want them to
vary); the rule set is a Cell returning ((name, function), ...) -- override one constraint by
redefining that Cell, e.g.

    Strategy.rule_set.formula = lambda: base.rules + (('no EUR 30y', my_rule),)
    Strategy.turnover_max.formula = lambda d: 0.10

and the method ('lp' outer management, 'rule' inner projections) and the rule's sale mode."""


def turnover_max(d):
    return base.params.turnover_max


def kr_tol_rel(d):
    return base.params.kr_tol_rel


def ladder_buffer(d):
    return base.params.ladder_buffer


def carry_weight():
    return base.params.carry_weight


def sell_granularity():
    """'group' (pro rata by currency x rating x 2-year band; the default) or 'unit'."""
    return base.params.sell_granularity


def rule_set():
    return base.rules


def params(d):
    return replace(base.params, turnover_max=turnover_max(d), kr_tol_rel=kr_tol_rel(d),
                   ladder_buffer=ladder_buffer(d), carry_weight=carry_weight(),
                   sell_granularity=sell_granularity())


def mandate(d):
    return replace(base, params=params(d), rules=rule_set())


def method():
    """'lp' (outer management) or 'rule' (inner projections)."""
    return 'lp'


def pricing():
    return 300


def sale_mode():
    """Shortfall sales of the rule: 'priority' (LLSBA code 1) or 'pro_rata' (code P)."""
    return 'priority'
