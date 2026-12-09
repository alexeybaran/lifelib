"""Task E: the per-bond arithmetic of the Portfolio Space, in direct style (plain functions, no recursion).

The Portfolio Cells (Portfolio.py) call these once per month. A port may write them in any form
(loops, arrays, in-place updates); sums may be added in any order (brief section 7b).

Holdings: a tuple ``(cpn, mat, units, held)`` over bond slots ``i = 0 .. n_open + G*T - 1``:
- slots ``0 .. n_open - 1`` are the opening bonds, in the row order of opening_portfolio.csv;
- slot ``n_open + G*t + g`` is the new bond of reinvestment class ``g`` bought in month ``t``
  (filled only if month t reinvests);
- ``cpn[i]`` annual coupon rate (paid ``cpn/2`` every 6 months), ``mat[i]`` maturity time in months
  from the valuation date, ``units[i]`` face amount held (one unit = face 1);
- ``held``: the slots with nonzero units, in increasing slot order.

A bond with coupon ``c`` maturing at ``M`` pays ``c/2`` at each time ``M, M-6, M-12, ...`` and
1 at ``M``. Only payments at times > 0 are ever reached.
"""


def flow(c, M, tau):
    """Payment per unit of face at time ``tau`` (> 0)."""
    if tau > M or (M - tau) % 6 != 0:
        return 0.0
    v = 0.5 * c
    if tau == M:
        v = v + 1.0
    return v


def unit_value(c, M, tau, P):
    """Value per unit of face at time ``tau`` of the payments at times > ``tau``.

    ``P[k]`` is the scenario's ``disc(tau, k)``. Zero for a bond with ``M <= tau``.
    """
    v = 0.0
    m = M
    while m > tau:
        v += 0.5 * c * P[m - tau]
        m -= 6
    if M > tau:
        v += P[M - tau]
    return v


def opening(coupon, maturity, face_weight, scale, n_slots):
    """Holdings at time 0: opening bond ``i`` holds ``face_weight[i] * scale`` units."""
    n_open = len(coupon)
    cpn = [0.0] * n_slots
    mat = [0] * n_slots
    units = [0.0] * n_slots
    for i in range(n_open):
        cpn[i] = coupon[i]
        mat[i] = maturity[i]
        units[i] = face_weight[i] * scale
    held = [i for i in range(n_open) if units[i] != 0.0]
    return (cpn, mat, units, held)


def receipts(h, tau):
    """Coupons and redemptions received at time ``tau`` on the holdings ``h``."""
    cpn, mat, units, held = h
    s = 0.0
    for i in held:
        s += units[i] * flow(cpn[i], mat[i], tau)
    return s


def market_value(h, tau, P):
    """Market value at time ``tau`` of the holdings ``h`` (payments after ``tau``; matured bonds are worth 0)."""
    cpn, mat, units, held = h
    s = 0.0
    for i in held:
        s += units[i] * unit_value(cpn[i], mat[i], tau, P)
    return s


def trade(h, t, sell_frac, reinvest, new_cpn, reinv_weight, reinv_term_months, n_open):
    """Holdings after month ``t`` (at time ``tau = t + 1``).

    1. Every bond that matured at or before ``tau`` leaves (its last payment was a receipt of the month).
    2. If ``sell_frac > 0``: every bond still held keeps ``units * (1 - sell_frac)`` (pro rata to
       market value; ``sell_frac = 1`` sells everything).
    3. If ``reinvest > 0``: for each class ``g``, the new bond in slot ``n_open + G*t + g`` is bought at
       par, ``reinv_weight[g] * reinvest`` units, coupon ``new_cpn[g]``, maturity ``tau + reinv_term_months[g]``.
    """
    tau = t + 1
    cpn, mat, units = list(h[0]), list(h[1]), list(h[2])
    held = []
    for i in h[3]:
        if mat[i] <= tau:
            units[i] = 0.0
            continue
        if sell_frac > 0.0:
            units[i] = units[i] * (1.0 - sell_frac)
        if units[i] != 0.0:
            held.append(i)
    if reinvest > 0.0:
        G = len(reinv_weight)
        for g in range(G):
            i = n_open + G * t + g
            cpn[i] = new_cpn[g]
            mat[i] = tau + reinv_term_months[g]
            units[i] = reinv_weight[g] * reinvest
            if units[i] != 0.0:
                held.append(i)
    return (cpn, mat, units, held)


def book_yield(h):
    """Face-weighted coupon rate of the bonds held, ``sum(units * cpn) / sum(units)``; None if none held."""
    cpn, mat, units, held = h
    num = 0.0
    den = 0.0
    for i in held:
        num += units[i] * cpn[i]
        den += units[i]
    if den > 0.0:
        return num / den
    return None
