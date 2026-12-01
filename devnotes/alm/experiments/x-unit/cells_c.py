"""Formulas of representation (c): Cells keyed by month or date returning NumPy vectors over
instruments.  Rows are cohort-ordered; the rows existing at month m are the prefix
[0, n_created(m)), so a vector's length grows with the month (the evolving universe)."""


def n_created(m):
    """Rows created up to month m (cohort c is created at month 12c)."""
    return int(np.searchsorted(cohort_arr, m // 12, side='right'))


def maturity():
    return issue_arr + term_arr


def receipts(m):
    """Cash per unit in month m, over the rows created up to m (length n_created(m))."""
    n = n_created(m)
    h = m - issue_arr[:n]
    on = (h > 0) & (h % 6 == 0) & (h <= term_arr[:n])
    return np.where(on, coupon_arr[:n] / 2.0 + (h == term_arr[:n]), 0.0)


def R():
    out = np.zeros((len(issue_arr), 600))
    for m in range(600):
        r = receipts(m)
        out[:len(r), m] = r
    return out


def live(d):
    """Rows alive at decision date d (issued and not past maturity), among those created."""
    n = n_created(12 * d)
    M = 12 * d
    return np.nonzero((issue_arr[:n] <= M) & (maturity()[:n] >= M))[0]


def flow_pos(d):
    """For each remaining flow of the live rows at d: its position in live(d) (flat, ragged)."""
    rows = live(d)
    M = 12 * d
    k0 = np.maximum(0, -((issue_arr[rows] - M) // 6) - 1)
    cnt = term_arr[rows] // 6 - k0
    return np.repeat(np.arange(len(rows)), cnt)


def flow_k(d):
    """Flow index within its bond of each remaining flow (flat)."""
    rows = live(d)
    M = 12 * d
    k0 = np.maximum(0, -((issue_arr[rows] - M) // 6) - 1)
    cnt = term_arr[rows] // 6 - k0
    start = np.cumsum(cnt) - cnt
    pos = flow_pos(d)
    return k0[pos] + (np.arange(len(pos)) - start[pos])


def flow_tau(d):
    rows = live(d)
    pos = flow_pos(d)
    fm = issue_arr[rows][pos] + 6 * (flow_k(d) + 1)
    days = civil(base_year + fm // 12, fm % 12 + 1, day_arr[rows][pos]) - base_days
    return days / 365.25 - valtime_arr[d]


def flow_pv(d):
    rows = live(d)
    pos = flow_pos(d)
    x = flow_tau(d)
    L = curve[12 * d]
    j = np.clip(np.searchsorted(knots_arr, x, side='right') - 1, 0, len(knots_arr) - 2)
    lnp = L[j] + (x - knots_arr[j]) * (L[j + 1] - L[j]) / (knots_arr[j + 1] - knots_arr[j])
    amt = coupon_arr[rows][pos] / 2.0 + (flow_k(d) == term_arr[rows][pos] // 6 - 1)
    return amt * np.exp(lnp - zspread_arr[rows][pos] * x)


def value(d):
    """Value per unit at date d over the rows created by d (length n_created(12d))."""
    out = np.zeros(n_created(12 * d))
    out[live(d)] = np.bincount(flow_pos(d), weights=flow_pv(d), minlength=len(live(d)))
    return out


def risk(d, j):
    out = np.zeros(n_created(12 * d))
    if j == 13:
        return out
    x = flow_tau(d)
    if j == 12:
        w = 1.0
    else:
        w = np.interp(x, keys_arr, np.eye(12)[j])
    out[live(d)] = np.bincount(flow_pos(d), weights=flow_pv(d) * np.expm1(-bp * w * x),
                               minlength=len(live(d)))
    return out


def V():
    out = np.zeros((len(issue_arr), 50))
    for d in range(50):
        v = value(d)
        out[:len(v), d] = v
    return out


def K():
    out = np.zeros((len(issue_arr), 50, 14))
    for d in range(50):
        for j in range(14):
            r = risk(d, j)
            out[:len(r), d, j] = r
    return out


def vk_at(e):
    """(V[:, e], K[:, e, :]) over the rows created by e (dead rows included in the length)."""
    return value(e), np.stack([risk(e, j) for j in range(14)], axis=1)


def cohort_vk(c, e):
    """Value and risk of cohort c's rows at date e, from its own slice (no Cell reuse)."""
    lo = int(np.searchsorted(cohort_arr, c, side='left'))
    hi = int(np.searchsorted(cohort_arr, c, side='right'))
    M = 12 * e
    iss, term = issue_arr[lo:hi], term_arr[lo:hi]
    rows = np.nonzero((iss <= M) & (iss + term >= M))[0]
    k0 = np.maximum(0, -((iss[rows] - M) // 6) - 1)
    cnt = term[rows] // 6 - k0
    pos = np.repeat(np.arange(len(rows)), cnt)
    start = np.cumsum(cnt) - cnt
    k = k0[pos] + (np.arange(len(pos)) - start[pos])
    fm = iss[rows][pos] + 6 * (k + 1)
    x = (civil(base_year + fm // 12, fm % 12 + 1, day_arr[lo:hi][rows][pos]) - base_days) / 365.25 \
        - valtime_arr[e]
    L = curve[M]
    jj = np.clip(np.searchsorted(knots_arr, x, side='right') - 1, 0, len(knots_arr) - 2)
    lnp = L[jj] + (x - knots_arr[jj]) * (L[jj + 1] - L[jj]) / (knots_arr[jj + 1] - knots_arr[jj])
    amt = coupon_arr[lo:hi][rows][pos] / 2.0 + (k == term[rows][pos] // 6 - 1)
    pv = amt * np.exp(lnp - zspread_arr[lo:hi][rows][pos] * x)
    v = np.zeros(hi - lo)
    v[rows] = np.bincount(pos, weights=pv, minlength=len(rows))
    kk = np.zeros((hi - lo, 14))
    for j in range(13):
        w = 1.0 if j == 12 else np.interp(x, keys_arr, np.eye(12)[j])
        kk[rows, j] = np.bincount(pos, weights=pv * np.expm1(-bp * w * x), minlength=len(rows))
    return v, kk
