"""The toy asset model written as relationships (compare rust/src/main.rs, the same model as one
sequential loop). Each function states one variable. Order of calculation: derived.
Bond prices, par coupons and discount tables are direct code, called with whole arrays."""
from relproj import (Model, where, minimum, maximum, mod_eq, sum_over,
                     discount_tables, bond_price, par_coupon)

M = Model("bondproj")
tenor, m0, c0, bucket = M.input("tenor"), M.input("m0"), M.input("c0"), M.input("bucket")
weight = M.input("weight", "scalar")
curve_shape = M.input("curve_shape", "aux")
rate, liability = M.time_series("rate"), M.time_series("liability")


@M.table
def df(t):
    return discount_tables(rate(t), curve_shape())


@M.per_instrument
def months_before(t):
    return months(t - 1) - 1


@M.per_instrument
def matured(t):
    return months_before(t) == 0


@M.per_instrument
def months(t):
    if t == 0:
        return m0()
    return where(matured(t), tenor(), months_before(t))


@M.per_instrument
def coupon(t):
    if t == 0:
        return c0()
    return where(matured(t), par_coupon(df(t), bucket(), tenor(), only=matured(t)), coupon(t - 1))


@M.per_instrument
def coupon_cash(t):
    return where(mod_eq(months_before(t), 6, 0), units(t - 1) * coupon(t - 1) * 0.5, 0.0)


@M.per_instrument
def redemption(t):
    return where(matured(t), units(t - 1), 0.0)


@M.per_instrument
def units_held(t):
    return where(matured(t), 0.0, units(t - 1))


@M.per_instrument
def price(t):
    return bond_price(df(t), bucket(), coupon(t), months(t))


@M.total
def cash_before(t):
    return cash(t - 1) + sum_over(coupon_cash(t) + redemption(t)) - liability(t)


@M.total
def value_before(t):
    return sum_over(units_held(t) * price(t))


@M.total
def excess(t):
    return cash_before(t) - 0.02 * (value_before(t) + cash_before(t))


@M.total
def purchase(t):
    return maximum(excess(t), 0.0)


@M.total
def sale_fraction(t):
    selling = (excess(t) < 0.0) & (value_before(t) > 0.0)
    return where(selling, minimum(1.0, -excess(t) / value_before(t)), 0.0)


@M.per_instrument
def units(t):
    if t == 0:
        return 1000.0
    return units_held(t) * (1.0 - sale_fraction(t)) + purchase(t) * weight() / price(t)


@M.total
def cash(t):
    if t == 0:
        return 0.0
    return cash_before(t) - purchase(t) + sale_fraction(t) * value_before(t)


@M.total
def market_value(t):
    return value_before(t) + purchase(t) - sale_fraction(t) * value_before(t)
