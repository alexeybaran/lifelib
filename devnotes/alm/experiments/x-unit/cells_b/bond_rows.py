"""Tuned (b): Cells added to / overridden in BondRows, a Space derived from Bond.

risk(d, j) visits only the flows inside key j's triangle (tenors sorted within a bond), and
the collect outputs are three whole rows built by compiled list comprehensions over the
scalar Cells (one numpy array per output instead of one Python value per element).
"""


def risk(d, j):
    if j == 13 or not alive(d):
        return 0.0
    total = 0.0
    k = first_flow(d)
    n = n_flows()
    if j == 12:
        while k < n:
            a = -bp * tau(d, k)
            total = total + pv(d, k) * (a * (1.0 + a / 2.0 * (1.0 + a / 3.0 * (1.0 + a / 4.0 * (
                1.0 + a / 5.0 * (1.0 + a / 6.0))))))
            k = k + 1
        return total
    kj = Market.key(j)
    lo = Market.key(j - 1) if j > 0 else -1.0
    hi = Market.key(j + 1) if j < 11 else 1.0e9
    while k < n and tau(d, k) <= lo:
        k = k + 1
    while k < n:
        x = tau(d, k)
        if x >= hi:
            break
        if x <= kj:
            w = 1.0 if j == 0 else (x - lo) / (kj - lo)
        else:
            w = 1.0 if j == 11 else (hi - x) / (hi - kj)
        a = -bp * w * x
        total = total + pv(d, k) * (a * (1.0 + a / 2.0 * (1.0 + a / 3.0 * (1.0 + a / 4.0 * (
            1.0 + a / 5.0 * (1.0 + a / 6.0))))))
        k = k + 1
    return total


def r_row():
    return np.array([receipt(m) for m in range(n_months)])


def v_row():
    return np.array([value(d) for d in range(n_dates)])


def k_row():
    return np.array([risk_q(q) for q in range(n_dates * 14)]).reshape(n_dates, 14)
