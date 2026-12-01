# modelx formulas of Trial[k, b, strat, dummy]: one inner portfolio run (a disposable trial).
# Month order: accrue cash, receipts, liability payment, trades (sales or reinvestment).

def one():
    return (0,)


def opening_state():
    return kern.opening(P, strat, b, data.book(), data.v0())


def qty(u):
    if u == 0:
        return opening_state()[0]
    return trades(u)[0]


def cash(u):
    if u == 0:
        return opening_state()[1]
    return cash_before_trades(u) + trades(u)[1]


def receipts(u):
    return float(qty(u - 1) @ path.unit_receipts()[u])


def mv_pre(u):
    return float(qty(u - 1) @ path.unit_values()[u])


def cash_before_trades(u):
    c = cash(u - 1)
    if c >= 0.0:
        g = path.cash_growth()[u]
    else:
        g = path.borrow_growth()[u]
    return c * g + receipts(u) - path.liab()[u]


def liq_pre(u):
    """Liquidation value before trades: cash plus all holdings sold at (1 - cost) V."""
    return cash_before_trades(u) + (1.0 - cost) * mv_pre(u)


def trades(u):
    return kern.trade(P, strat, qty(u - 1), cash_before_trades(u), path.unit_values()[u], u,
                      data.order(), path.unit_pvtau())


def min_liq():
    """Min over test months (every ``step`` months) of the liquidation value before trades."""
    m = liq_pre(step)
    for u in range(2 * step, T + 1, step):
        x = liq_pre(u)
        if x < m:
            m = x
    return m


def min_dliq():
    """Liquidation value before trades deflated to t0 at the path rate, min over months:
    the same sign as min_liq month by month, but no compounding of borrowed cash."""
    d = path.deflator()
    m = liq_pre(step) * d[step]
    for u in range(2 * step, T + 1, step):
        x = liq_pre(u) * d[u]
        if x < m:
            m = x
    return m


def min_cash():
    m = cash(step)
    for u in range(2 * step, T + 1, step):
        x = cash(u)
        if x < m:
            m = x
    return m


def borrow_months():
    n = 0
    for u in range(step, T + 1, step):
        if cash(u) < 0.0:
            n += 1
    return n


def end_value():
    return cash(T) + float(qty(T) @ path.unit_values()[T])
