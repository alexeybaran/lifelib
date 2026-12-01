"""Stateless NumPy kernels of the X-SBA slice (no caches; the model owns every value).

* :func:`unit_economics` -- pass 1 on one path: ``R[u, i]`` expected receipts per unit in month
  u and ``V[u, i]`` value per unit at the end of month u (after month u's receipts), for the
  book bonds and the reinvestment bucket (one par bond issued per month).  Funding-independent.
* :func:`opening` and :func:`trade` -- the predefined strategies of the inner portfolio run.

Strategy codes: 0 certified (fixed-priority sales, proportional cost, funding-independent cash
target ``buffer``; surplus above ``buffer + band`` goes to the bucket), 1 positively homogeneous
(opening = b x fixed mix, pro-rata sales, no buffer), 2 certified with lot sizes (opening,
sales and purchases in whole lots of ``lot`` face; the deliberately non-monotone case together
with ``band > 0``).
"""
import weakref

import numpy as np

import sbadata

CERTIFIED, HOMOGENEOUS, LOTS = 0, 1, 2

# Optional bookkeeping for the memory experiments: weak references to the big arrays made.
TRACK = False
_ALIVE = []


def track(a):
    if TRACK:
        _ALIVE.append(weakref.ref(a))
    return a


def alive():
    """(count, bytes) of tracked arrays still alive."""
    n = b = 0
    for r in _ALIVE:
        a = r()
        if a is not None:
            n += 1
            b += a.nbytes
    return n, b


def reset_tracking():
    _ALIVE.clear()


# ------------------------------------------------------------------------------- pass 1

def bucket_count(p):
    return p['T']


def n_instruments(p):
    return p['n_bonds'] + bucket_count(p)


def sale_order(p, book):
    """Fixed sale priority over all instruments: earliest maturity first (book and bucket)."""
    mat = np.concatenate([book['maturity'],
                          np.arange(1, p['T'] + 1) + p['reinv_term']]).astype(np.int64)
    return np.argsort(mat, kind='stable')


def unit_economics(p, book, r):
    """``(R, V)``, each (T+1, N) float64, on the path with monthly short rate ``r``.

    Values discount expected receipts at the path's short rate plus the instrument's spread
    (perfect-foresight curve of a deterministic path).  The bucket bond issued in month m pays
    the par coupon of month m, so ``V[m, bucket m] == 1``.
    """
    T, TB = p['T'], p['reinv_term']
    n, nb = p['n_bonds'], bucket_count(p)
    H = T + TB                                     # extended horizon for bucket flows
    rr = np.empty(H + 1)
    rr[:T + 1] = r
    rr[T + 1:] = r[T]
    L = np.concatenate([[0.0], np.cumsum(rr[1:] / 12.0)])       # log discount to month m
    N = n + nb
    Rx = np.zeros((H + 1, N))
    # book: semiannual coupons back from maturity, principal at maturity, expected-loss haircut
    mat, cpn, spr = book['maturity'], book['coupon'], book['spread']
    dc = p['default_cost_ratio'] * spr
    for i in range(n):
        months = np.arange(mat[i], 0, -6)
        Rx[months, i] = cpn[i] / 2.0
        Rx[mat[i], i] += 1.0
    m_all = np.arange(H + 1, dtype=float)
    Rx[:, :n] *= np.exp(-np.outer(m_all, dc) / 12.0)
    # bucket: par bond issued at month m (column n + m - 1)
    sb = p['reinv_spread']
    dcb = p['default_cost_ratio'] * sb
    k = np.arange(1, TB // 6 + 1) * 6                         # coupon offsets
    for m in range(1, nb + 1):
        months = m + k
        hc = np.exp(-dcb * k / 12.0)
        df = np.exp(-(L[months] - L[m]) - sb * k / 12.0)
        c2 = (1.0 - hc[-1] * df[-1]) / float((hc * df).sum())   # coupon per half-year
        col = n + m - 1
        Rx[months, col] = c2 * hc
        Rx[m + TB, col] += hc[-1]
    # values: V[u, i] = sum_{m > u} R[m, i] exp(-(L[m] - L[u]) - s_i (m - u) / 12)
    s_all = np.concatenate([spr, np.full(nb, sb)])
    expo = L[:, None] + m_all[:, None] * s_all[None, :] / 12.0   # (H+1, N)
    E = Rx * np.exp(-expo)
    S = np.cumsum(E[::-1], axis=0)[::-1]                         # S[u] = sum_{m >= u} E[m]
    V = np.zeros((T + 1, N))
    V[:T + 1] = (S[1:T + 2]) * np.exp(expo[:T + 1])
    R = np.ascontiguousarray(Rx[:T + 1])
    return track(R), track(V)


def values_at0(p, book, r):
    """Unit values of the book bonds at t0 on the path with short rate ``r`` (row 0 of V)."""
    R, V = unit_economics(dict(p, n_bonds=p['n_bonds']), book, r)
    return V[0, :p['n_bonds']].copy()


def liabilities(p, r, r0):
    """Liability outflow per month on a path (funding-independent, mildly path-dependent)."""
    T = p['T']
    out = sbadata.liab_scale(p) * sbadata.liab_shape(T) * (1.0 + p['liab_beta'] * (r - r0))
    out[0] = 0.0
    return out


# ------------------------------------------------------------------------------- strategy

def opening(p, strat, b, book, v0):
    """Opening (qty[N], cash) for funding b (market value at t0 on the base curve)."""
    n = p['n_bonds']
    N = n_instruments(p)
    q = np.zeros(N)
    qa = book['q_avail']
    if strat == HOMOGENEOUS:
        q[:n] = b * qa / float(qa @ v0)
        return track(q), 0.0
    order = book['alloc_order']
    mv = qa[order] * v0[order]
    cum = np.cumsum(mv)
    j = int(np.searchsorted(cum, b, side='left'))
    if j >= n:                                    # the whole book and the rest in cash
        q[:n] = qa
        return track(q), float(b - cum[-1])
    q[order[:j]] = qa[order[:j]]
    rest = b - (cum[j - 1] if j else 0.0)
    units = rest / v0[order[j]]
    if strat == LOTS and p['lot'] > 0:
        units = np.floor(units / p['lot']) * p['lot']
        q[order[:j]] = np.floor(qa[order[:j]] / p['lot']) * p['lot']
    q[order[j]] = units
    return track(q), float(b - q[:n] @ v0)


def trade(p, strat, q_prev, pre, v_u, u, order):
    """Month-u trades: returns ``(qty after trades, cash delta)``.

    ``pre`` is the cash before trades.  Sales receive (1 - c) V; purchases pay (1 + c) V.  When
    all holdings are not enough, everything is sold and the remaining deficit is borrowed.
    """
    c = p['cost']
    n = p['n_bonds']
    q = q_prev.copy()
    if strat == HOMOGENEOUS:
        if pre < 0.0:
            mvh = (1.0 - c) * float(q @ v_u)
            if mvh <= 0.0:
                return track(q), 0.0
            if -pre >= mvh:                          # not enough: sell all, borrow the rest
                q[:] = 0.0
                return track(q), mvh
            q *= (1.0 + pre / mvh)
            return track(q), -pre                    # cash restored to exactly zero
        if pre > 0.0:
            col = n + u - 1
            q[col] += pre / ((1.0 + c) * v_u[col])
            return track(q), -pre
        return track(q), 0.0
    lot = p['lot'] if strat == LOTS else 0.0
    target = p['buffer']
    if pre < target:
        need = target - pre
        h = q[order] * v_u[order] * (1.0 - c)
        cum = np.cumsum(h)
        j = int(np.searchsorted(cum, need, side='left'))
        if j >= len(order):                                    # sell everything
            q[order] = 0.0
            return track(q), float(cum[-1])
        q[order[:j]] = 0.0
        rest = need - (cum[j - 1] if j else 0.0)
        i = order[j]
        units = rest / ((1.0 - c) * v_u[i])
        if lot > 0:
            units = min(q[i], np.ceil(units / lot) * lot)
        q[i] -= units
        if q[i] < 0.0:
            q[i] = 0.0
        if lot > 0:
            return track(q), float((cum[j - 1] if j else 0.0) + units * (1.0 - c) * v_u[i])
        return track(q), float(need)                 # cash restored to exactly the target
    if pre > target + p['band']:
        a = pre - target
        col = n + u - 1
        units = a / ((1.0 + c) * v_u[col])
        if lot > 0:
            units = np.floor(units / lot) * lot
            q[col] += units
            return track(q), -units * (1.0 + c) * v_u[col]
        q[col] += units
        return track(q), -a                          # cash left at exactly the target
    return track(q), 0.0
