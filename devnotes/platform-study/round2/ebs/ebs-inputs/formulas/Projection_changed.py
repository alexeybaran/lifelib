# Task E (EBS BEL with portfolio interaction): the two Cells of MYGA_US_SEC's Projection that change,
# and the one Reference added. Every other Cell and Reference of the stored model
# (models/fixed_deferred_annuity/MYGA_US_SEC/Projection/__init__.py) is used unchanged, and the
# Data Space is unchanged. The changed lines carry the comment "# EBS".
#
# Old source of each Cell: the stored model file, credit_rate at line 1471, scenario_rate at line 1419.

def scenario_rate(t, name):
    """Step-function lookup of column ``name`` in the model point's rate scenario, moved by
    the EBS rate scenario.

    As the stored Cell, then the EBS scenario's rate shift at valuation month ``t``,
    ``portfolio.rate_shift(t)``, is added to the level read. The shift is the change of the
    scenario's 7-year zero rate from the base curve at month ``t`` (0.0 in every month of the
    base scenario, so the base scenario reads the stored table exactly). It is read at ``t``
    itself, not at ``min(t, scenario_last_mth())``: the table's level holds past its last
    month, the scenario's shift keeps moving.
    """
    s = scenario_number()
    if t < data.scenario_first_mths()[s]:                            # noqa: F821
        raise ValueError(f"point_id {point_id()}: the rate scenario sets no level of the "
                         f"point's scenario at t = {t}")
    m = min(t, data.scenario_last_mth())                             # noqa: F821
    if name == MVA_REF_YIELD:                                        # noqa: F821
        return float(data.mva_ref_yield_array()[s, m]) + portfolio.rate_shift(t)   # noqa: F821  # EBS
    elif name == MARKET_RATE:                                        # noqa: F821
        return float(data.market_rate_array()[s, m]) + portfolio.rate_shift(t)     # noqa: F821  # EBS
    raise ValueError("invalid name")


def credit_rate(t):
    """i_cr(t): the declared credited rate in force, effective annual, renewed from the
    portfolio's earned rate.

    As the stored Cell, except the renewal rule: a rate declared at valuation month ``m``
    (``m >= t_entry()``) is ``max(GMIR, portfolio.renewal_rate(m))``, where
    ``portfolio.renewal_rate(m)`` is the portfolio's earned rate at the end of month
    ``m - 1`` less the crediting spread. It replaces ``max(GMIR, MR(m) - s_ren)``. The rate
    then holds until the next redeclaration, as before; a declaration before ``t_entry()`` is
    still the opening state's ``credit_rate_init()``.
    """
    if not is_active(t):
        return 0.0
    if duration_mth(t) < 12 * guar_period():
        return declared_rate_initial()
    m = redeclare_month(t) - duration_mth_init()
    if m < t_entry():
        return credit_rate_init()
    floor_rate = gmir()
    renewal = portfolio.renewal_rate(m)                              # noqa: F821  # EBS
    return max(floor_rate, renewal)


# ---------------------------------------------------------------------------
# References added to Projection

portfolio = None    # the trial's Portfolio item (Portfolio.py); bound per trial, as `data` is bound to Data
