"""Representation (b): all loans of one view as NumPy vectors, one Cell value per month.

Vec[view, dummy] is collected over dummy on the one-element domain (0,) so that its per-month
arrays are released after the outputs (pool rows, and loan states on the path view) are copied.
Each loan starts at s0 = max(view's close, a_start): a_start is 0 for the cut-off pool and the
purchase month for loans a revolving pool buys (NewVec); entries before s0 are padding (zero).
Rows are aggregated by a_coh into ncoh cohorts.
"""


def v0():
    return Views.vdate(view)


def s0():
    return np.maximum(a_start, v0())


def uniform():
    """Every loan starts at the view's close (the cut-off pool): the start masks are skipped."""
    return bool((a_start <= v0()).all())


def cpn0():
    return a_cpn0


def st0():
    """[n, nstate] state at each loan's start: fresh (tape / purchase) or from the path's states."""
    n = a_bal0.shape[0]
    fresh = np.zeros((n, nstate))
    fresh[:, 0] = a_bal0
    fresh[:, 1] = cpn0()
    if view % vpp == 0:
        return fresh
    hist = VHist.states(view // vpp)[:, Views.date(view), :]
    return np.where((a_start > v0())[:, None], fresh, hist)


def sev():
    return np.clip(sev_a + sev_b * (a_ltv - 0.5), sev_min, sev_max)


def hazard():
    x = a_ltv / ltv_ref
    return cdr_base * np.exp(-(a_fico - fico_ref) / fico_scale) * x * x


def rate(w):
    if w <= v0():
        return st0()[:, 1]
    reset = (a_kind == 1) & ((a_age0 + w - 1) % a_rfreq == 0)
    flt = np.minimum(np.maximum(Mkt.idx(view, w - 1) + a_margin, a_floor), a_cap)
    r = np.where(a_kind == 1, np.where(reset, flt, rate(w - 1)), cpn0())
    return r if uniform() else np.where(w <= s0(), st0()[:, 1], r)


def alive(w):
    if uniform():
        return (bal(w - 1) > 0.0) & (a_age0 + w - 1 < a_term)
    return (bal(w - 1) > 0.0) & (a_age0 + w - 1 < a_term) & (w > s0())


def inc(w):
    return rate(w) - Mkt.mr(view, w - 1)


def cum(w):
    if w <= v0():
        return st0()[:, 2]
    c = cum(w - 1) + np.where(alive(w), np.maximum(inc(w), 0.0) / 12.0, 0.0)
    return c if uniform() else np.where(w <= s0(), st0()[:, 2], c)


def smm(w):
    seas = np.minimum((a_age0 + w) / ramp, 1.0)
    cpr = turnover * seas + refi_max / (1.0 + np.exp(-(inc(w) - refi_mid) / refi_slope)) * np.exp(-cum(w - 1) / burn)
    return -np.expm1(np.log1p(-np.minimum(cpr, cpr_cap)) / 12.0)


def mdr(w):
    a = a_age0 + w
    f = np.where(a < 30, a / 30.0, np.maximum(1.0 - 0.6 * (a - 30) / 90.0, 0.4))
    f = np.where((a_io > 0) & (a_io < a) & (a <= a_io + io_shock_m), f * io_shock, f)
    return -np.expm1(np.log1p(-np.minimum(hazard() * f, 0.5)) / 12.0)


def dflt(w):
    """Expected default in month w > v0 (0 before a loan's start)."""
    return np.where(alive(w), bal(w - 1) * mdr(w), 0.0)


def dlag(w):
    """Default of month w - lag (w > v0): projected after the loan's start, else pending in its state."""
    m = w - lag
    if uniform():
        if m > v0():
            return dflt(m)
        return st0()[:, 3 + m - v0() + lag - 1]
    s = s0()
    k = m - s + lag - 1
    ok = (k >= 0) & (k < lag)
    pend = st0()[np.arange(a_bal0.shape[0]), 3 + np.clip(k, 0, lag - 1)]
    held = np.where(ok, pend, 0.0)
    if m <= v0():
        return held
    return np.where(m > s, dflt(m), held)


def frac(w):
    ap = a_age0 + w - 1
    n_rem = np.maximum(a_term - ap, 1)
    r = rate(w) / 12.0
    safe = np.where(r == 0.0, 1.0, r)
    amort = np.where(r == 0.0, 1.0 / n_rem, r / np.expm1(n_rem * np.log1p(safe)))
    return np.where(ap + 1 <= a_io, 0.0, np.where(n_rem == 1, 1.0, amort))


def perf(w):
    return np.where(alive(w), bal(w - 1) - dflt(w), 0.0)


def bal(w):
    if w == v0():
        return np.where(s0() == w, st0()[:, 0], 0.0)
    p = perf(w)
    sched = p * frac(w)
    b = np.where(alive(w), p - sched - (p - sched) * smm(w), 0.0)
    return b if uniform() else np.where(s0() == w, st0()[:, 0], b)


def rows():
    """[6, 361] pool sums (ni, pr, rc, bl, ls, df); [ncoh, 6, 361] with several cohorts."""
    out = np.zeros((ncoh, 6, nw))
    if ncoh == 1:
        agg = lambda x: x.sum()
    else:
        agg = lambda x: np.bincount(a_coh, weights=x, minlength=ncoh)
    v = v0()
    s = sev()
    out[:, 3, v] = agg(bal(v))
    for w in range(v + 1, nw):
        p = perf(w)
        b = bal(w)
        dl = dlag(w)
        out[:, 0, w] = agg(p * rate(w) / 12.0 - p * a_sfee / 12.0)
        out[:, 1, w] = agg(p - b if uniform() else np.where(alive(w), p - b, 0.0))
        out[:, 2, w] = agg(dl * (1.0 - s))
        out[:, 3, w] = agg(b)
        out[:, 4, w] = agg(dl * s)
        out[:, 5, w] = agg(dflt(w))
    return out[0] if ncoh == 1 else out


def states():
    """[n, ndates, nstate] loan states at the valuation dates (path view only)."""
    n = a_bal0.shape[0]
    out = np.zeros((n, len(vdate_arr), nstate))
    for q in range(len(vdate_arr)):
        v = int(vdate_arr[q])
        out[:, q, 0] = bal(v)
        out[:, q, 1] = rate(v)
        out[:, q, 2] = cum(v)
        for k in range(lag):
            out[:, q, 3 + k] = dlag(v + 1 + k)
    return out
