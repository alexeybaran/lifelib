# Task E: the Portfolio Space. One item per trial, Portfolio[scen_id, opening_amount]: the asset
# portfolio of one EBS scenario funded with one opening amount, stepped month by month together with
# the trial's own Projection items (policies n = 0 .. book_size - 1, item n projecting shipped model
# point n mod 14). Month t runs from time t to time t + 1 (months from the valuation date); every
# month-t quantity below is at time t + 1, the end of the month. t = -1 is the opening, at time 0.
#
# Each month, in this order (the Cells below say it exactly):
#   1. cash accrues one month at the scenario's one-month rate;
#   2. coupons and redemptions falling at time t + 1 arrive;
#   3. the liability's net cash flow of month t (the total over all policies) is paid or received;
#   4. matured bonds leave; the rest are valued at time t + 1 on the scenario curve;
#   5. cash below the buffer is restored by selling every bond pro rata to market value; cash above
#      the buffer is reinvested at par in new bonds of three terms in fixed proportions;
#   6. the earned rate (book yield) of the bonds then held is what a policy redeclaring its credited
#      rate in month t + 1 reads, less the crediting spread (Projection.credit_rate).
# The per-bond arithmetic is in portfolio_kernels.py (kn), direct style.

def liab_cf(t):
    """The liability's net cash flow of month t: the sum over all policies of ``net_cf(t)``,
    over the policies with ``t < proj_len()``. Positive is money received (premiums), negative paid."""
    total = 0.0
    for n in range(book_size):                                       # noqa: F821
        if t < liab[n].proj_len():                                   # noqa: F821
            total += liab[n].net_cf(t)                               # noqa: F821
    return total


def opening_scale():
    """Units of face per unit of ``face_weight`` in the opening portfolio: the opening bonds are worth
    ``(1 - buffer_ratio) * opening_amount`` at time 0 on the scenario curve."""
    P = scen.disc_row(0)                                             # noqa: F821
    v = 0.0
    for i in range(n_open):                                          # noqa: F821
        v += open_face_weight[i] * kn.unit_value(open_coupon[i], open_maturity[i], 0, P)   # noqa: F821
    return (1.0 - buffer_ratio) * opening_amount / v                 # noqa: F821


def holdings(t):
    """The bonds held after month t's trades (see portfolio_kernels.py); the opening portfolio at t = -1."""
    if t < 0:
        return kn.opening(open_coupon, open_maturity, open_face_weight,   # noqa: F821
                          opening_scale(), n_open + len(reinv_weight) * T)  # noqa: F821
    G = len(reinv_weight)                                            # noqa: F821
    new_cpn = [scen.par_coupon(t + 1, g) for g in range(G)]          # noqa: F821
    terms = [12 * reinv_term_years[g] for g in range(G)]             # noqa: F821
    return kn.trade(holdings(t - 1), t, sell_frac(t), reinvest(t), new_cpn,   # noqa: F821
                    reinv_weight, terms, n_open)                     # noqa: F821


def receipts(t):
    """Coupons and redemptions received in month t (at time t + 1) on the bonds held after month t - 1."""
    return kn.receipts(holdings(t - 1), t + 1)                       # noqa: F821


def cash_pre(t):
    """Cash at the end of month t before trades: last month's cash grown one month, plus receipts,
    plus the liability's net cash flow."""
    return cash(t - 1) * scen.one_month_growth(t) + receipts(t) + liab_cf(t)   # noqa: F821


def mv_pre(t):
    """Market value at time t + 1 of the bonds held after month t - 1 (matured ones are worth 0)."""
    return kn.market_value(holdings(t - 1), t + 1, scen.disc_row(t + 1))   # noqa: F821


def floor(t):
    """The cash buffer: ``buffer_ratio`` of the total asset value before trades, 0 if that is not positive."""
    w = cash_pre(t) + mv_pre(t)
    if w > 0.0:
        return buffer_ratio * w                                      # noqa: F821
    return 0.0


def sell_frac(t):
    """The fraction of every bond sold in month t: enough to bring cash up to the buffer, at most 1;
    0 if cash is at or above the buffer or no bond has value."""
    if cash_pre(t) < floor(t) and mv_pre(t) > 0.0:
        return min(1.0, (floor(t) - cash_pre(t)) / mv_pre(t))
    return 0.0


def reinvest(t):
    """The cash reinvested in month t: everything above the buffer."""
    if cash_pre(t) > floor(t):
        return cash_pre(t) - floor(t)
    return 0.0


def cash(t):
    """Cash after month t's trades (may be negative once every bond is sold: borrowing at the same
    one-month rate). At t = -1, the opening cash ``buffer_ratio * opening_amount``."""
    if t < 0:
        return buffer_ratio * opening_amount                         # noqa: F821
    return cash_pre(t) + sell_frac(t) * mv_pre(t) - reinvest(t)


def mv(t):
    """Market value at time t + 1 of the bonds held after month t's trades."""
    return kn.market_value(holdings(t), t + 1, scen.disc_row(t + 1))  # noqa: F821


def value(t):
    """Total asset value after month t: ``cash(t) + mv(t)``."""
    return cash(t) + mv(t)


def earned_rate(t):
    """The portfolio's earned rate after month t: the book yield (face-weighted coupon rate) of the
    bonds held after month t's trades; last month's if no bond is held. At t = -1, the opening
    portfolio's."""
    y = kn.book_yield(holdings(t))                                   # noqa: F821
    if y is None:
        return earned_rate(t - 1)
    return y


def renewal_rate(t):
    """The renewal credited rate a policy redeclaring in month t is offered before its GMIR floor:
    the earned rate at the end of month t - 1 less the crediting spread. Read by
    Projection.credit_rate."""
    return earned_rate(t - 1) - crediting_spread                     # noqa: F821


def rate_shift(t):
    """The scenario's shift of the liability's market rate and MVA reference yield in month t
    (read by Projection.scenario_rate)."""
    return scen.rate_shift(t)                                        # noqa: F821


def total_av(t):
    """Output only: the book's account value at the end of month t, sum over policies of
    ``av_at(t, EOM)`` (policies with ``t < proj_len()``)."""
    total = 0.0
    for n in range(book_size):                                       # noqa: F821
        if t < liab[n].proj_len():                                   # noqa: F821
            total += liab[n].av_at(t, EOM)                           # noqa: F821
    return total


def total_pols(t):
    """Output only: policies in force at the start of month t, sum over policies of ``pols_if(t)``."""
    total = 0.0
    for n in range(book_size):                                       # noqa: F821
        if t < liab[n].proj_len():                                   # noqa: F821
            total += liab[n].pols_if(t)                              # noqa: F821
    return total


def terminal_value():
    """The asset value at the projection end, after every liability cash flow: ``value(T - 1)``."""
    return value(T - 1)                                              # noqa: F821


# ---------------------------------------------------------------------------
# References (bound per item from ebs-inputs; see README.md)

scen = None                  # the trial's Scenario item (Scenario.py), shared by the scenario's trials
opening_amount = 0.0         # the trial's opening amount A (the solve's unknown)
liab = None                  # the trial's Projection items: liab[n], n = 0 .. book_size - 1, data index n mod 14
kn = None                    # portfolio_kernels.py
book_size = 1120
T = 495                      # months projected: t = 0 .. T - 1 (the longest proj_len() of the book)
buffer_ratio = 0.01
crediting_spread = 0.0055
reinv_term_years = (5, 10, 20)
reinv_weight = (0.25, 0.5, 0.25)
n_open = 40                  # rows of opening_portfolio.csv
open_coupon = None           # opening_portfolio.csv column coupon_rate, by row
open_maturity = None         # opening_portfolio.csv column maturity_month (int), by row
open_face_weight = None      # opening_portfolio.csv column face_weight, by row
EOM = 7                      # Projection's timing code (as in the stored model)
