"""A small annuity-like liability written as relationships: 19 variables, no kernels.
This is the "web of relationships over time" case. Compare engine/src/bin/liab_direct.rs,
which holds the same model twice: as one sequential loop, and as memoised recursive cells."""
from relproj import Model, where, minimum, maximum, sum_over

M = Model("liability_toy")
av0, guar, sc0, qx, lapse0 = (M.input(n) for n in ("av0", "guar", "sc0", "qx", "lapse0"))
rate = M.time_series("rate")


@M.per_instrument
def mort_rate(t):
    if t == 0:
        return qx()
    return mort_rate(t - 1) * 1.001


@M.per_instrument
def sc_months(t):
    if t == 0:
        return sc0()
    return maximum(sc_months(t - 1) - 1.0, 0.0)


@M.per_instrument
def sc_rate(t):
    return 0.07 * sc_months(t) / 84.0


@M.per_instrument
def cred_rate(t):
    return maximum(guar(), rate(t) - 0.015)


@M.per_instrument
def lapse_rate(t):
    shortfall = maximum(rate(t) - cred_rate(t) - sc_rate(t), 0.0)
    return minimum(lapse0() * (1.0 + 20.0 * shortfall), 1.0) / 12.0


@M.per_instrument
def deaths(t):
    return pols_if(t - 1) * mort_rate(t)


@M.per_instrument
def lapses(t):
    return (pols_if(t - 1) - deaths(t)) * lapse_rate(t)


@M.per_instrument
def pols_if(t):
    if t == 0:
        return 1.0
    return pols_if(t - 1) - deaths(t) - lapses(t)


@M.per_instrument
def interest(t):
    return av_pp(t - 1) * cred_rate(t) / 12.0


@M.per_instrument
def av_pp(t):
    if t == 0:
        return av0()
    return av_pp(t - 1) + interest(t)


@M.per_instrument
def death_benefit(t):
    return deaths(t) * av_pp(t)


@M.per_instrument
def surrender_benefit(t):
    return lapses(t) * av_pp(t) * (1.0 - sc_rate(t))


@M.total
def inflation(t):
    if t == 0:
        return 1.0
    return inflation(t - 1) * 1.0016515813019202


@M.per_instrument
def expense(t):
    return pols_if(t - 1) * 5.0 * inflation(t)


@M.per_instrument
def net_cf(t):
    return death_benefit(t) + surrender_benefit(t) + expense(t)


@M.total
def total_cf(t):
    return sum_over(net_cf(t))


@M.total
def account_value(t):
    return sum_over(pols_if(t) * av_pp(t))


@M.total
def discount(t):
    if t == 0:
        return 1.0
    return discount(t - 1) / (1.0 + rate(t) / 12.0)


@M.total
def pv_cf(t):
    if t == 0:
        return 0.0
    return pv_cf(t - 1) + total_cf(t) * discount(t)
