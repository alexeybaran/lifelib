"""Assets[s]: path-determined asset data (ARCHITECTURE 4.2 / 4.2a).

Only what depends on the market path alone lives here, so that it could be shared by every
run on the path: the opening book (cohort 0) and its receipts block, the path curves at the
as-of months asked for, and the candidate pool on offer at each decision date.  The candidate
Cells are *uncached* (set in model.py): the pool is evaluated for the decision at its date and
leaves nothing behind; the cohorts actually bought are decision-determined and belong to the
run (Portfolio[s]).

Decision date d (d >= 1) is at as-of month 12 d, after close 12 d - 1."""


def opening_book():
    """Cohort 0: the opening book, an immutable prepared book."""
    return kern.opening_book(n_open, seed)


def opening_receipts():
    """R block of cohort 0, month-major [months 0..last, rows]."""
    return kern.receipts(opening_book())


def curve(a, shock):
    """Discount factors P(a, a + k), k = 0..max_tenor - 1, on path s with key shock (-1 base)."""
    return Market(a, s, shock).df_curve(Strategy.max_tenor - 1)


def curves(a):
    """The key-rate shocked curves at as-of month a, [J, max_tenor]."""
    n = len(Strategy.key_months())
    out = np.empty((n, Strategy.max_tenor))
    for j in range(n):
        out[j] = curve(a, j)
    return out


def candidates(d):
    """Uncached. CandidateSet on offer at decision d: prepared book of par / discount / zero
    bonds over the listed tenors and spreads, priced on the path curve at 12 d."""
    a = 12 * d
    return kern.candidate_pool(a, curve(a, -1), Strategy.cand_tenors, Strategy.cand_spreads,
                               Strategy.cand_coupon_shifts)


def candidate_value(d):
    """Uncached. Value per unit of every candidate at its decision date (no receipts block)."""
    a = 12 * d
    return kern.pool_values(candidates(d), a, curve(a, -1))


def candidate_risk(d):
    """Uncached. Key-rate risk per unit [m, J] of every candidate at its decision date."""
    a = 12 * d
    return kern.pool_risk(candidates(d), a, curve(a, -1), curves(a))
