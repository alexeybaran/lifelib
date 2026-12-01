# modelx formulas of Data (static): the book and base-curve quantities shared by all paths.

def book():
    return sbadata.book(P)


def base_rate():
    return sbadata.short_rate(P, 0, T)


def v0():
    """Book unit values at t0 on the base curve: the measure of funding b."""
    return kern.values_at0(P, book(), base_rate())


def order():
    return kern.sale_order(P, book())
