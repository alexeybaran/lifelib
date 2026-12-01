"""Stateless NumPy kernels of the X-SBA slice (no caches; the model owns every value).

* :func:`unit_economics` -- pass 1 on one path: ``R[u, i]`` expected receipts per unit in month
  u and ``V[u, i]`` value per unit at the end of month u (after month u's receipts), for the
  book bonds and the reinvestment bucket (one par bond issued per month).  Funding-independent.
* :func:`opening` and :func:`trade` -- the predefined strategies of the inner portfolio run.

Path construction (R1 S2): forward-implied future spot curves plus the prescribed additive shift
(``sbadata.discount_matrix``).  Sale values carry the D&D survival haircut (R1 S3).

Strategy codes: 0 certified (fixed-priority sales, proportional cost, funding-independent cash
target ``buffer``; surplus above ``buffer + band`` goes to the bucket), 1 positively homogeneous
(opening = b x fixed mix, pro-rata sales, no buffer), 2 certified with lot sizes (opening,
sales and purchases in whole lots of ``lot`` face; the deliberately non-monotone case together
with ``band > 0``).  Overlay ``rebal_band > 0``: annual duration rebalancing back to
``dur_target`` (pro-rata sale, proceeds into the 36m or 240m bucket).  ``step``: trades and the
no-borrowing test only every ``step`` months (cash carried in between).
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
    return len(p['reinv_terms']) * p['T']


def n_instruments(p):
    return p['n_bonds'] + bucket_count(p)


def bucket_col(p, j, m):
    """Column of the tenor-j reinvestment bond issued in month m (1..T)."""
    return p['n_bonds'] + j * p['T'] + (m - 1)


def _static(p, book):
    """Maturity, spread, D&D rate, start month of every instrument (book then buckets)."""
    T, terms = p['T'], p['reinv_terms']
    issue = np.tile(np.arange(1, T + 1), len(terms))
    term = np.repeat(np.asarray(terms), T)
    mat = np.concatenate([book['maturity'], issue + term]).astype(np.int64)
    spr = np.concatenate([book['spread'], np.full(len(issue), p['reinv_spread'])])
    start = np.concatenate([np.zeros(p['n_bonds'], dtype=np.int64), issue])
    return mat, spr, p['default_cost_ratio'] * spr, start


def sale_order(p, book):
    """Fixed sale priority over all instruments: earliest maturity first (book and buckets)."""
    mat, _, _, _ = _static(p, book)
    return np.argsort(mat, kind='stable')


def _book_flows(p, book, H):
    n = p['n_bonds']
    C = np.zeros((H + 1, n))
    mat, cpn = book['maturity'], book['coupon']
    for i in range(n):
        C[np.arange(mat[i], 0, -6), i] = cpn[i] / 2.0
        C[mat[i], i] += 1.0
    return C


def values_at0(p, book):
    """t0 market value per unit of the book bonds (no D&D haircut at t0; same on every path,
    because every prescribed shift is zero at year 0)."""
    H = p['mat_max']
    D0 = sbadata.discount_matrix(dict(p, T=0), 0, H)[0]
    C = _book_flows(p, book, H)
    m = np.arange(H + 1, dtype=float)
    return (D0[:, None] * np.exp(-np.outer(m, book['spread']) / 12.0) * C).sum(axis=0)


def unit_economics(p, book, k):
    """``(R, V, PVtau)`` on path k.

    * ``R[u, i]``: expected receipts per unit in month u = contractual flow x D&D survival.
    * ``V[u, i]``: sale value per unit at the end of month u (after its receipts): the
      no-default price of the remaining contractual flows on the path-k spot curve observed at
      u plus the instrument's spread, times the D&D survival to u (R1: haircut on sale proceeds,
      not on t0 value or purchase price).  Zero before a reinvestment bond is issued.
    * ``PVtau[j, i]``: sum of tau x PV (years x value) at u = j * rebal_every, for durations.

    Reinvestment bonds: one par bond per tenor bucket and issue month; par = no-default price 1.
    """
    T, terms = p['T'], p['reinv_terms']
    H = T + max(terms)
    n = p['n_bonds']
    N = n_instruments(p)
    D = sbadata.discount_matrix(p, k, H)                          # (T+1, H+1)
    mat, spr, dc, start = _static(p, book)
    C = np.zeros((H + 1, N))
    C[:, :n] = _book_flows(p, book, H)
    sb = p['reinv_spread']
    for j, TB in enumerate(terms):
        off = np.arange(6, TB + 1, 6)
        for m in range(1, T + 1):
            df = D[m, m + off] * np.exp(-sb * off / 12.0)
            c2 = (1.0 - df[-1]) / df.sum()                       # par: no-default price 1
            col = bucket_col(p, j, m)
            C[m + off, col] = c2
            C[m + TB, col] += 1.0
    mm = np.arange(H + 1, dtype=float)
    uu = np.arange(T + 1, dtype=float)
    surv_m = np.exp(-np.maximum(mm[:, None] - start[None, :], 0) * dc[None, :] / 12.0)
    R = np.ascontiguousarray(C[:T + 1] * surv_m[:T + 1])
    Q = C * np.exp(-np.outer(mm, spr) / 12.0)
    grow = np.exp(np.outer(uu, spr) / 12.0)
    V = (D @ Q) * grow * surv_m[:T + 1]
    V[uu[:, None] < start[None, :]] = 0.0
    every = p['rebal_every']
    rows = np.arange(0, T + 1, every)
    tau = np.maximum(mm[None, :] - rows[:, None], 0) / 12.0
    PVt = ((D[rows] * tau) @ Q) * grow[rows] * surv_m[rows]
    PVt[rows[:, None] < start[None, :]] = 0.0
    return track(R), track(V), track(PVt)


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


def is_test_month(p, u):
    return u % p['step'] == 0 or u == p['T']


def trade(p, strat, q_prev, pre, v_u, u, order, pvtau=None):
    """Month-u trades: returns ``(qty after trades, cash delta)``.

    ``pre`` is the cash before trades.  Sales receive (1 - c) V; purchases pay (1 + c) V.  When
    all holdings are not enough, everything is sold and the remaining deficit is borrowed.
    Trades happen only in test months (every ``step`` months and at T); between them cash is
    carried, negative included.  With ``rebal_band > 0`` the duration overlay runs after the
    cash trades every ``rebal_every`` months.
    """
    if not is_test_month(p, u):
        return q_prev, 0.0
    q, delta = _cash_trade(p, strat, q_prev, pre, v_u, u, order)
    if p['rebal_band'] > 0 and u % p['rebal_every'] == 0 and pvtau is not None:
        q = _rebalance(p, q, v_u, pvtau[u // p['rebal_every']], u)
    return track(q), delta


def _rebalance(p, q, v_u, pvt_u, u):
    """Pro-rata sale of a slice of the portfolio, proceeds into the short (36m) or long (240m)
    bucket bond issued at u, so that the duration returns to ``dur_target`` (R1: sales required
    to keep the allocation within duration limits).  Cash-neutral; costs on both legs."""
    mv = float(q @ v_u)
    if mv <= 0.0:
        return q
    dp = float(q @ pvt_u) / mv
    tgt, band = p['dur_target'], p['rebal_band']
    if abs(dp - tgt) <= band:
        return q
    c = p['cost']
    kap = (1.0 - c) / (1.0 + c)
    j = len(p['reinv_terms']) - 1 if dp < tgt else 0
    col = bucket_col(p, j, u)
    db = float(pvt_u[col] / v_u[col])
    den = kap * (db - tgt) + (tgt - dp)
    if den == 0.0:
        return q
    x = (tgt - dp) * mv / den                     # market value sold pro rata
    x = min(max(x, 0.0), mv)
    q = q * (1.0 - x / mv)
    q[col] += kap * x / v_u[col]
    return q


def _cash_trade(p, strat, q_prev, pre, v_u, u, order):
    c = p['cost']
    n = p['n_bonds']
    q = q_prev.copy()
    if strat == HOMOGENEOUS:
        if pre < 0.0:
            mvh = (1.0 - c) * float(q @ v_u)
            if mvh <= 0.0:
                return q, 0.0
            if -pre >= mvh:                          # not enough: sell all, borrow the rest
                q[:] = 0.0
                return q, mvh
            q *= (1.0 + pre / mvh)
            return q, -pre                    # cash restored to exactly zero
        if pre > 0.0:
            col = bucket_col(p, p['reinv_default'], u)
            q[col] += pre / ((1.0 + c) * v_u[col])
            return q, -pre
        return q, 0.0
    lot = p['lot'] if strat == LOTS else 0.0
    target = p['buffer']
    if pre < target:
        need = target - pre
        h = q[order] * v_u[order] * (1.0 - c)
        cum = np.cumsum(h)
        j = int(np.searchsorted(cum, need, side='left'))
        if j >= len(order):                                    # sell everything
            q[order] = 0.0
            return q, float(cum[-1])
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
            return q, float((cum[j - 1] if j else 0.0) + units * (1.0 - c) * v_u[i])
        return q, float(need)                 # cash restored to exactly the target
    if pre > target + p['band']:
        a = pre - target
        col = bucket_col(p, p['reinv_default'], u)
        units = a / ((1.0 + c) * v_u[col])
        if lot > 0:
            units = np.floor(units / lot) * lot
            q[col] += units
            return q, -units * (1.0 + c) * v_u[col]
        q[col] += units
        return q, -a                          # cash left at exactly the target
    return q, 0.0
