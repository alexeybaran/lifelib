# Task E: the Scenario Space. One item per EBS rate scenario, Scenario[scen_id]. Everything here depends
# on the scenario only, so one item is shared by every trial of its scenario (the only sharing allowed
# between trials). Time is in months from the valuation date: time tau is the end of month tau - 1 and
# the start of month tau; the curve of time tau prices cash flows at times tau + k, k >= 0.

def zero_rate(tau, k):
    """The annually compounded zero rate at time ``tau`` for a term of ``k`` months.

    Linear in the term in years, ``y = k / 12``, between the annual knots 1 .. 30 years of
    ``zero_curves.csv`` (row ``tau`` of the scenario), flat below 1 year and above 30 years.
    """
    y = k / 12.0
    if y <= 1.0:
        return knot(tau, 1)
    if y >= 30.0:
        return knot(tau, 30)
    j = int(y)                       # the knot at or below y, 1 .. 29
    w = y - j
    return knot(tau, j) + (knot(tau, j + 1) - knot(tau, j)) * w


def knot(tau, j):
    """The zero rate of the knot of ``j`` years at time ``tau`` (column ``z{j}`` of the scenario's row)."""
    return float(zero_curve[tau, j - 1])                             # noqa: F821


def disc(tau, k):
    """The price at time ``tau`` of 1 paid at time ``tau + k``: ``(1 + z) ** (-k / 12)``."""
    return (1.0 + zero_rate(tau, k)) ** (-k / 12.0)


def disc_row(tau):
    """``disc(tau, k)`` for ``k = 0 .. max_term_months``, as one row (a convenience for the kernels)."""
    return [disc(tau, k) for k in range(max_term_months + 1)]        # noqa: F821


def one_month_growth(tau):
    """The growth of cash over month ``tau`` (from time ``tau`` to ``tau + 1``): ``1 / disc(tau, 1)``."""
    return 1.0 / disc(tau, 1)


def par_coupon(tau, g):
    """The annual coupon rate of a new bond of class ``g`` bought at par at time ``tau``.

    Term ``n = 12 * reinv_term_years[g]`` months, coupons of ``c / 2`` every 6 months, at
    ``tau + 6, tau + 12, ..., tau + n``, and 1 at ``tau + n``. Par on the curve of time ``tau``:
    ``c = 2 (1 - disc(tau, n)) / sum_{j=1..n/6} disc(tau, 6 j)``.
    """
    n = 12 * reinv_term_years[g]                                     # noqa: F821
    s = 0.0
    for j in range(1, n // 6 + 1):
        s += disc(tau, 6 * j)
    return 2.0 * (1.0 - disc(tau, n)) / s


def rate_shift(t):
    """The shift that moves the liability's market rate and MVA reference yield in month ``t``.

    Column ``liab_rate_shift`` of the scenario's row ``t``: the scenario's 7-year zero rate less
    the base scenario's (0.0 throughout the base scenario).
    """
    return float(liab_shift[t])                                      # noqa: F821


# ---------------------------------------------------------------------------
# References (bound per item from ebs-inputs; see README.md)

scen_id = 0                 # the scenario's number, 0 .. 8, in the order of params.json "scenarios"
zero_curve = None           # float64 [T + 1, 30]: zero_curves.csv rows of this scenario, tau = 0 .. T; column j-1 = knot j years
liab_shift = None           # float64 [T + 1]: the liab_rate_shift column of the same rows
reinv_term_years = (5, 10, 20)
max_term_months = 360
