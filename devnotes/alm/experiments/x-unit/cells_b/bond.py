"""One bond: schedule, receipts, value and risk per unit, scalar Cells."""


def issue_month():
    return Data.issue(i)


def n_flows():
    return Data.nflows(i)


def day():
    return Data.day(i)


def coupon_amt():
    return Data.coupon(i) / 2.0


def zspread():
    return Data.zspread(i)


def maturity_month():
    return issue_month() + 6 * n_flows()


def flow_month(k):
    return issue_month() + 6 * (k + 1)


def flow_amount(k):
    if k == n_flows() - 1:
        return coupon_amt() + 1.0
    return coupon_amt()


def flow_time(k):
    """Years from the base date to the k-th flow's exact date (days / 365.25)."""
    m = flow_month(k)
    y = base_year + m // 12
    mo = m % 12 + 1
    if mo <= 2:
        y = y - 1
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    mp = mo - 3 if mo > 2 else mo + 9
    doy = (153 * mp + 2) // 5 + day() - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return (era * 146097 + doe - 719468 - base_days) / 365.25


def receipt(m):
    h = m - issue_month()
    if h <= 0 or h % 6 != 0:
        return 0.0
    k = h // 6 - 1
    if k >= n_flows():
        return 0.0
    return flow_amount(k)


def alive(d):
    return issue_month() <= 12 * d <= maturity_month()


def first_flow(d):
    h = 12 * d - issue_month()
    k = -((-h) // 6) - 1
    return k if k > 0 else 0


def tau(d, k):
    return flow_time(k) - Market.val_time(d)


def pv(d, k):
    x = tau(d, k)
    t = 12 * d
    j = Market.seg(int(x * 12.0))
    x0 = Market.knot(j)
    x1 = Market.knot(j + 1)
    l0 = Market.lnp(t, j)
    l1 = Market.lnp(t, j + 1)
    return flow_amount(k) * math.exp(l0 + (x - x0) * (l1 - l0) / (x1 - x0) - zspread() * x)


def value(d):
    if not alive(d):
        return 0.0
    v = 0.0
    for k in range(first_flow(d), n_flows()):
        v = v + pv(d, k)
    return v


def risk(d, j):
    """value(shock j) - value(base) per unit at date d; j < 12 key rate, 12 spread, 13 placeholder."""
    if j == 13 or not alive(d):
        return 0.0
    total = 0.0
    for k in range(first_flow(d), n_flows()):
        x = tau(d, k)
        if j == 12:
            w = 1.0
        else:
            kj = Market.key(j)
            if x <= kj:
                if j == 0:
                    w = 1.0
                else:
                    lo = Market.key(j - 1)
                    w = (x - lo) / (kj - lo) if x > lo else 0.0
            else:
                if j == 11:
                    w = 1.0
                else:
                    hi = Market.key(j + 1)
                    w = (hi - x) / (hi - kj) if x < hi else 0.0
        if w != 0.0:
            a = -bp * w * x
            # expm1(a) by its series (|a| <= 6e-3: truncation < 1e-16 relative); math.expm1 is
            # not among modelx-cython's native math functions.
            total = total + pv(d, k) * (a * (1.0 + a / 2.0 * (1.0 + a / 3.0 * (1.0 + a / 4.0 * (
                1.0 + a / 5.0 * (1.0 + a / 6.0))))))
    return total


def risk_q(q):
    return risk(q // 14, q % 14)
