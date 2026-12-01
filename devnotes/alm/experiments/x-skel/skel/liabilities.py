"""Liabilities[s]: adapter over dv01_sec's Actual and Valuation collects (ARCHITECTURE 4.4).

Signs (ARCHITECTURE 2.1): payment > 0 is cash paid by the company; value > 0 is an obligation;
sensitivity = value(shocked) - value(base).  ``v`` is a close (valuation month); the value is
on Market(v + 1, s, shock), i.e. as of time v + 1."""


def actual_sums():
    """The book's summed monthly net cash flow on path s (Actual.collect, X-SKEL output)."""
    return Actual.collect(s).sum


def payment(t):
    """Net cash paid in month t (premiums received are negative payments)."""
    if 0 <= t < horizon:
        return -actual_sums().net_cf[t]
    return 0.0


def value(v, shock):
    """Liability value at close v on curve ``shock`` (-1 base), positive = obligation."""
    return Valuation.collect(v, s, shock).sum.pv


def sensitivity(v, j):
    return value(v, j) - value(v, -1)


def sensitivities(v):
    """Key-rate sensitivities at close v as a vector over the key tenors."""
    n = len(Valuation.data.shock_key_months())
    out = np.empty(n)
    for j in range(n):
        out[j] = sensitivity(v, j)
    return out


def expected_flows(v):
    """Expected payments by month after close v on the base curve (positive = paid)."""
    cf = Valuation.collect(v, s, -1).sum.cf
    out = np.zeros(len(cf))
    for k in cf:
        out[k] = -cf[k]
    return out


def premium_inflow(n):
    """Cash received from the book (negative payments) in months 0..n-1."""
    total = 0.0
    for t in range(n):
        p = payment(t)
        if p < 0.0:
            total -= p
    return total
