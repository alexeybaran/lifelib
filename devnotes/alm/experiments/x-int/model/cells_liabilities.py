"""Cells of ``Liabilities[scen_id]``: the adapter over dv01_sec's Actual and Valuation collects
(ARCHITECTURE 4.4).  One-way coupled: the liabilities read ``Market`` (the same contexts the
assets read), never the portfolio.

Signs (2.1): payment > 0 is cash paid; value > 0 is an obligation; sensitivity =
value(shocked) - value(base).  ``v`` is a close; the value is on Market(v + 1, scen_id, j).
Shock j = 0..4 are the market library's five USD key rates (continuous compounding), the
same columns the asset risk uses.
"""


def actual_sums():
    return Actual.collect(scen_id).sum


def payment(t):
    """Net cash paid in month t (premiums received are negative payments)."""
    if 0 <= t < horizon:
        return -actual_sums().net_cf[t]
    return 0.0


def value(v, shock):
    return Valuation.collect(v, scen_id, shock).sum.pv


def sensitivity(v, j):
    return value(v, j) - value(v, -1)


def sensitivities(v):
    """Key-rate sensitivities at close v, as a vector over the five USD keys."""
    out = np.zeros(n_keys)
    for j in range(n_keys):
        out[j] = sensitivity(v, j)
    return out


def expected_flows(v):
    cf = Valuation.collect(v, scen_id, -1).sum.cf
    out = np.zeros(len(cf))
    for k in cf:
        out[k] = -cf[k]
    return out
