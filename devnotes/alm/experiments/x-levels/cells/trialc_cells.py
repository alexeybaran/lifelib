# L3: the trial recursion as Cells of the Path item itself, funding b as the first Cells argument
# (generated from trial_cells.py by xlmodel; edit that file, not this one).

def opening_state(b):
    return kern.opening(P, strat, b, data.book(), data.v0())


def qty(b, u):
    if u == 0:
        return opening_state(b)[0]
    return trades(b, u)[0]


def cash(b, u):
    if u == 0:
        return opening_state(b)[1]
    return cash_before_trades(b, u) + trades(b, u)[1]


def receipts(b, u):
    return float(qty(b, u - 1) @ unit_receipts()[u])


def mv_pre(b, u):
    return float(qty(b, u - 1) @ unit_values()[u])


def cash_before_trades(b, u):
    c = cash(b, u - 1)
    if c >= 0.0:
        g = cash_growth()[u]
    else:
        g = borrow_growth()[u]
    return c * g + receipts(b, u) - liab()[u]


def liq_pre(b, u):
    """Liquidation value before trades: cash plus all holdings sold at (1 - cost) V."""
    return cash_before_trades(b, u) + (1.0 - cost) * mv_pre(b, u)


def trades(b, u):
    return kern.trade(P, strat, qty(b, u - 1), cash_before_trades(b, u), unit_values()[u], u,
                      data.order(), unit_pvtau())


def min_liq(b):
    """Min over test months (every ``step`` months) of the liquidation value before trades."""
    m = liq_pre(b, step)
    for u in range(2 * step, T + 1, step):
        x = liq_pre(b, u)
        if x < m:
            m = x
    return m


def min_dliq(b):
    """Liquidation value before trades deflated to t0 at the path rate, min over months:
    the same sign as min_liq month by month, but no compounding of borrowed cash."""
    d = deflator()
    m = liq_pre(b, step) * d[step]
    for u in range(2 * step, T + 1, step):
        x = liq_pre(b, u) * d[u]
        if x < m:
            m = x
    return m


def min_cash(b):
    m = cash(b, step)
    for u in range(2 * step, T + 1, step):
        x = cash(b, u)
        if x < m:
            m = x
    return m


def borrow_months(b):
    n = 0
    for u in range(step, T + 1, step):
        if cash(b, u) < 0.0:
            n += 1
    return n


def end_value(b):
    return cash(b, T) + float(qty(b, T) @ unit_values()[T])
