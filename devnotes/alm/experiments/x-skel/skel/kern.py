"""X-SKEL asset kernels: stateless NumPy functions on prepared fixed-rate books.

A *book* is an immutable dict of arrays (a CSR event table per unit of face):

    n            rows
    issue        creation as-of month of the book (flows strictly after it)
    maturity     [n] maturity time in months (redemption received at the end of month maturity-1)
    last         [n] last flow month = maturity - 1; rows are sorted by it (ascending), so the
                 live rows at month m are the suffix ``rows[searchsorted(last, m):]``
    coupon       [n] annual coupon rate; freq [n] months between coupons (0 = zero coupon)
    spread       [n] continuously compounded spread over the path curve, valuation only
    weight       [n] opening weights (opening book only)
    row_ptr      [n+1]; flow_time [nnz] (absolute months, received in month flow_time-1),
    flow_amt     [nnz] per unit of face

Time convention (same as dv01_sec): a flow in month m is received at the end of month m, time
m + 1; a value "as of month a" is at time a (after month a-1 has closed) and discounts a flow in
month m >= a by P(a, m + 1) * exp(-spread * (m + 1 - a) / 12).  Market(a, s, shock).price is P.

Every public function accumulates its wall time in TIMERS, so a run's split can name the time
spent inside kernels whichever runtime (live, exported, compiled) calls them.
"""
import time

import numpy as np
from scipy.optimize import nnls

TIMERS = {}


def _timed(name):
    def deco(fn):
        def wrapper(*args):
            t0 = time.perf_counter()
            try:
                return fn(*args)
            finally:
                rec = TIMERS.get(name)
                dt = time.perf_counter() - t0
                if rec is None:
                    TIMERS[name] = [dt, 1]
                else:
                    rec[0] += dt
                    rec[1] += 1
        wrapper.__name__ = fn.__name__
        wrapper.__doc__ = fn.__doc__
        return wrapper
    return deco


def reset_timers():
    TIMERS.clear()


# --------------------------------------------------------------------------- terms and books

def _prepare(issue, maturity, coupon, freq, spread, weight):
    order = np.argsort(maturity, kind='stable')
    maturity = np.asarray(maturity, dtype=np.int64)[order]
    coupon = np.asarray(coupon, dtype=float)[order]
    freq = np.asarray(freq, dtype=np.int64)[order]
    spread = np.asarray(spread, dtype=float)[order]
    weight = np.asarray(weight, dtype=float)[order]
    n = len(maturity)
    times, amts, ptr = [], [], [0]
    for i in range(n):
        m, f, c = int(maturity[i]), int(freq[i]), float(coupon[i])
        if f > 0:
            tt = np.arange(m, issue, -f)[::-1]          # coupon dates after issue, ascending
            aa = np.full(len(tt), c * f / 12.0)
            aa[-1] += 1.0
        else:
            tt = np.array([m]); aa = np.array([1.0])
        times.append(tt); amts.append(aa); ptr.append(ptr[-1] + len(tt))
    flow_time = np.concatenate(times).astype(np.int64) if n else np.zeros(0, np.int64)
    flow_amt = np.concatenate(amts) if n else np.zeros(0)
    row_ptr = np.asarray(ptr, dtype=np.int64)
    flow_row = np.repeat(np.arange(n), np.diff(row_ptr))
    return {'n': n, 'issue': int(issue), 'maturity': maturity, 'last': maturity - 1,
            'coupon': coupon, 'freq': freq, 'spread': spread, 'weight': weight,
            'row_ptr': row_ptr, 'flow_time': flow_time, 'flow_amt': flow_amt,
            'flow_row': flow_row, 'order': order}


@_timed('opening_book')
def opening_book(n, seed):
    """The opening book (cohort 0): n seasoned bonds, remaining maturity 6..360 months,
    coupons 2-6% semi-annual, spreads 0/50/100 bp, random face weights."""
    rng = np.random.default_rng(seed)
    maturity = rng.integers(6, 361, n)
    coupon = np.round(rng.uniform(0.02, 0.06, n), 4)
    spread = rng.choice(np.array([0.0, 0.005, 0.01]), n)
    weight = rng.uniform(0.5, 1.5, n)
    return _prepare(0, maturity, coupon, np.full(n, 6), spread, weight)


def _discount(df, k, spread):
    return df[k] * np.exp(-spread * (k / 12.0))


@_timed('candidates')
def candidate_pool(a, df, tenors_years, spreads, coupon_shifts):
    """The candidate pool on offer at as-of month a: for each tenor and spread, a par bond
    (coupon at par on the spread-adjusted path curve), the same with each coupon shift
    (discount/premium bonds) and a zero-coupon bond.  Terms depend only on the market."""
    mats, cpns, freqs, sprs = [], [], [], []
    for ty in tenors_years:
        n = int(12 * ty)
        k = np.arange(6, n + 1, 6)
        for sp in spreads:
            disc = _discount(df, k, sp)
            par = 2.0 * (1.0 - disc[-1]) / disc.sum()
            for c in [par] + [par + x for x in coupon_shifts]:
                if c > 0.0:
                    mats.append(a + n); cpns.append(c); freqs.append(6); sprs.append(sp)
            mats.append(a + n); cpns.append(0.0); freqs.append(0); sprs.append(sp)
    m = len(mats)
    return _prepare(a, np.array(mats), np.array(cpns), np.array(freqs), np.array(sprs),
                    np.ones(m))


@_timed('take')
def take(book, rows):
    """The sub-book of the selected rows (a new immutable book; nothing shared but terms)."""
    rows = np.asarray(rows, dtype=np.int64)
    b = _prepare(book['issue'], book['maturity'][rows], book['coupon'][rows],
                 book['freq'][rows], book['spread'][rows], book['weight'][rows])
    return b


# --------------------------------------------------------------------------- unit economics

def live_from(book, m):
    """First live row at month m (rows with last flow month >= m)."""
    return int(np.searchsorted(book['last'], m, side='left'))


@_timed('receipts')
def receipts(book):
    """Month-major dense receipts block RT[m - issue, row] per unit, months issue..last."""
    n = book['n']
    width = int(book['maturity'].max()) - book['issue'] if n else 0
    RT = np.zeros((width, n))
    col = book['flow_time'] - 1 - book['issue']
    RT[col, book['flow_row']] = book['flow_amt']
    return RT


def _flows_after(book, a):
    lo = live_from(book, a)
    f0 = int(book['row_ptr'][lo])
    ft = book['flow_time'][f0:]
    keep = ft > a
    k = np.where(keep, ft - a, 0)
    w = np.where(keep, book['flow_amt'][f0:], 0.0) * np.exp(
        -book['spread'][book['flow_row'][f0:]] * (k / 12.0))
    starts = book['row_ptr'][lo:-1] - f0
    return lo, k, w, starts


def _values(book, a, df):
    """Value per unit at as-of month a on curve df (df[k] = P(a, a+k)); zeros for matured
    rows.  Work is proportional to the live rows' flows."""
    out = np.zeros(book['n'])
    lo, k, w, starts = _flows_after(book, a)
    if lo < book['n']:
        out[lo:] = np.add.reduceat(w * df[k], starts)
    return out


def _risk(book, a, df, dfs):
    """Key-rate risk per unit [n, J]: value(shock j) - value(base), dfs[j, k] the shocked
    curves; one pass over the live flows."""
    out = np.zeros((book['n'], dfs.shape[0]))
    lo, k, w, starts = _flows_after(book, a)
    if lo < book['n']:
        out[lo:] = np.add.reduceat(w[None, :] * (dfs[:, k] - df[k][None, :]), starts,
                                   axis=1).T
    return out


values = _timed('values')(_values)            # held cohorts
risk = _timed('risk')(_risk)
pool_values = _timed('pool_values')(_values)  # candidate pool at its decision date only
pool_risk = _timed('pool_risk')(_risk)


# --------------------------------------------------------------------------- strategy helpers

@_timed('priority_sale')
def priority_sale(units, price, need):
    """Sell from the front of ``units`` (priority order) until proceeds reach ``need``.
    Returns (dq <= 0, proceeds)."""
    mv = units * price
    cum = np.cumsum(mv)
    dq = np.zeros(len(units))
    if len(cum) == 0 or need <= 0.0:
        return dq, 0.0
    if cum[-1] <= need:
        dq[:] = -units
        return dq, float(cum[-1])
    j = int(np.searchsorted(cum, need, side='left'))
    dq[:j] = -units[:j]
    before = float(cum[j - 1]) if j > 0 else 0.0
    dq[j] = -(need - before) / price[j]
    return dq, float(before + (-dq[j]) * price[j])


@_timed('select')
def select(Kc, Vc, gap, budget, tol):
    """Choose units x >= 0 of the candidates to close the key-rate gap and spend the budget:

        min || Kc^T x + gap ||^2 + w^2 (Vc.x - budget)^2,  x >= 0     (NNLS, soft budget)

    then x is rescaled so that Vc.x == budget exactly.  Kc [m, J], Vc [m], gap [J] = assets -
    liabilities.  Returns (rows, units) of the non-zero purchases (NNLS solutions are sparse)."""
    m = len(Vc)
    if budget <= 0.0 or m == 0:
        return np.zeros(0, np.int64), np.zeros(0)
    scale = max(float(np.abs(Kc).max()), 1e-300)
    wgt = 10.0 * scale / max(float(np.abs(Vc).max()), 1e-300)
    A = np.vstack([Kc.T, wgt * Vc[None, :]])
    b = np.concatenate([-gap, [wgt * budget]])
    x, _ = nnls(A, b, maxiter=50 * m)
    cost = float(Vc @ x)
    if cost <= tol * budget:
        x = np.zeros(m); x[int(np.argmax(Vc))] = 1.0; cost = float(Vc @ x)
    x = x * (budget / cost)
    rows = np.nonzero(x > tol * budget)[0]
    return rows.astype(np.int64), x[rows]
