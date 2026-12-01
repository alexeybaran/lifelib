"""X-UNIT workload: a sustained book of fixed-rate bullet bonds and one deterministic curve path.

Shared by every representation; nothing here is timed as pass 1 except `prepare` (the CSR flow
table that representation (a) builds once per book or cohort, timed with (a)).

Book (N even, A = N/2 "slots"): each slot holds one opening bond (cohort 0, issued before month 0,
maturing at month 12*r) and one reinvestment bond created at decision date r (cohort r, issued in
month 12*r, maturing at or after month 600).  Exactly A bonds are active (issue <= m < maturity) in
every month 0..599.  Rows are ordered by cohort (opening book first), so the rows created up to
decision date d are a prefix of the table.

Dates: base 2027-01-01, month index m -> calendar month (2027 + m // 12, m % 12 + 1).  A bond has
semi-annual flows on day `day` of months issue + 6(k+1), k = 0 .. 2*term-1; coupon c/2 per flow,
principal 1 at the last.  Time in years = days since base / 365.25.  Valuation at decision date d
is at the start (day 1) of month 12*d; flows in months >= 12*d are valued.  V[i, d] = 0 when the
bond is not yet issued (issue month > 12*d) or has no flow left.

Curve: ln P_t(tau) on 31 knots (tau = 0 and 30 tenors in whole months), observed after month t,
t = 0..599; log-linear discount factors (ln P linear in tau), linear extension beyond the last knot.
Path: base curve rolled along its own forwards each month with a small deterministic drift.

Shocks j: 0..11 key-rate +1bp on the continuously compounded zero rate, triangular weights on
KEY_MONTHS (flat beyond the first and last key); 12 parallel +1bp z-spread; 13 placeholder (0).
K[i, d, j] = value(shock j) - value(base) = sum_f amt_f * df_f * expm1(-1bp * w_j(tau_f) * tau_f).
"""
import math
from datetime import date

import numpy as np

MONTHS = 600
NDATES = 50
DEC_MONTHS = tuple(12 * d for d in range(NDATES))
BASE_YEAR = 2027
BASE = date(BASE_YEAR, 1, 1)
DPY = 365.25
TENOR_MONTHS = (1, 2, 3, 4, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120, 144, 168,
                180, 216, 240, 300, 360, 420, 480, 540, 600, 720)
NKNOT = len(TENOR_MONTHS) + 1          # 31, knot 0 is tau = 0
KEY_MONTHS = (12, 24, 36, 60, 84, 120, 180, 240, 300, 360, 480, 600)
NKEY = len(KEY_MONTHS)
NSHOCK = 14
BP = 1e-4
TERMS = (2, 3, 5, 7, 10, 12, 15, 20, 25, 30, 40, 50)
MAXFLOWS = 2 * max(TERMS)              # 100


def knots():
    return np.array([0.0] + [m / 12.0 for m in TENOR_MONTHS])


def keys():
    return np.array([m / 12.0 for m in KEY_MONTHS])


def _interp(L, x, tau):
    tau = np.asarray(tau, dtype=float)
    j = np.clip(np.searchsorted(x, tau, side='right') - 1, 0, len(x) - 2)
    return L[j] + (tau - x[j]) * (L[j + 1] - L[j]) / (x[j + 1] - x[j])


def make_curve():
    """ln P[t, knot], t = 0..599 (observed after month t), knot 0 = tau 0 (ln P = 0)."""
    x = knots()
    L = np.zeros((MONTHS, NKNOT))
    L[0] = -(0.04 - 0.02 * np.exp(-x / 3.0)) * x
    h = 1.0 / 12.0
    for t in range(MONTHS - 1):
        drift = 1e-4 * math.sin(2.0 * math.pi * t / 96.0)
        L[t + 1] = _interp(L[t], x, x + h) - _interp(L[t], x, h) - drift * x
        L[t + 1, 0] = 0.0
    return L


def month_start_time(m):
    return (date(BASE_YEAR + m // 12, m % 12 + 1, 1) - BASE).days / DPY


def val_times():
    return np.array([month_start_time(m) for m in DEC_MONTHS])


def make_contracts(n, seed=12345):
    """Contract terms of a sustained book of n bonds (n even), ordered by cohort."""
    if n % 2:
        raise ValueError('n must be even')
    a = n // 2
    rng = np.random.default_rng(seed)
    r = rng.integers(1, NDATES, size=a)                     # reinvestment date index 1..49
    terms = np.array(TERMS)
    t1 = np.array([rng.choice(terms[terms >= ri]) for ri in r])
    t2 = np.array([rng.choice(terms[terms >= NDATES - ri]) for ri in r])
    issue1 = 12 * r - 12 * t1
    issue2 = 12 * r
    def attrs(k):
        return (rng.integers(1, 29, size=k), np.round(rng.uniform(0.02, 0.06, size=k) * 800) / 800,
                np.round(rng.uniform(0.0, 0.03, size=k) * 1e4) / 1e4)
    d1, c1, z1 = attrs(a)
    d2, c2, z2 = attrs(a)
    order = np.argsort(r, kind='stable')
    out = {
        'issue': np.concatenate([issue1, issue2[order]]).astype(np.int64),
        'term': (12 * np.concatenate([t1, t2[order]])).astype(np.int64),     # months
        'day': np.concatenate([d1, d2[order]]).astype(np.int64),
        'coupon': np.concatenate([c1, c2[order]]).astype(np.float64),
        'zspread': np.concatenate([z1, z2[order]]).astype(np.float64),
        'cohort': np.concatenate([np.zeros(a, np.int64), r[order]]).astype(np.int64),
    }
    return out


def subset(c, rows):
    return {k: v[rows] for k, v in c.items()}


def active_by_month(c):
    m = np.arange(MONTHS)[:, None]
    mat = c['issue'] + c['term']
    return ((c['issue'][None, :] <= m) & (m < mat[None, :])).sum(axis=1)


def alive_at_dates(c):
    m = np.array(DEC_MONTHS)[:, None]
    mat = c['issue'] + c['term']
    return ((c['issue'][None, :] <= m) & (m <= mat[None, :])).sum(axis=1)


def days_from_civil(y, m, d):
    """Days since 1970-01-01 (proleptic Gregorian), vectorised; H. Hinnant's algorithm."""
    y = np.asarray(y, dtype=np.int64) - (np.asarray(m) <= 2)
    era = np.where(y >= 0, y, y - 399) // 400
    yoe = y - era * 400
    mp = np.where(np.asarray(m) > 2, np.asarray(m) - 3, np.asarray(m) + 9)
    doy = (153 * mp + 2) // 5 + np.asarray(d) - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


BASE_DAYS = int(days_from_civil(BASE_YEAR, 1, 1))


def prepare(c):
    """The CSR flow table of a book: flows with month >= 0 only (earlier ones are never read).

    Returns dict(row_ptr int64[n+1], f_month int32, f_time float64, f_amt float64, zspread, issue).
    Vectorised numpy; this is the 'prepared book' of representation (a)."""
    issue, nfl = c['issue'], c['term'] // 6
    n = len(issue)
    k = np.arange(MAXFLOWS)[None, :]
    month = issue[:, None] + 6 * (k + 1)
    mask = (k < nfl[:, None]) & (month >= 0)
    counts = mask.sum(axis=1)
    row_ptr = np.zeros(n + 1, np.int64)
    np.cumsum(counts, out=row_ptr[1:])
    fm = month[mask]
    rows = np.repeat(np.arange(n), counts)
    kk = np.broadcast_to(k, month.shape)[mask]
    days = days_from_civil(BASE_YEAR + fm // 12, fm % 12 + 1, c['day'][rows]) - BASE_DAYS
    amt = c['coupon'][rows] / 2.0 + (kk == nfl[rows] - 1)
    return {'row_ptr': row_ptr, 'f_month': fm.astype(np.int32), 'f_time': days / DPY,
            'f_amt': amt.astype(np.float64), 'zspread': c['zspread'].copy(),
            'issue': c['issue'].astype(np.int64)}


def market():
    return {'curve': make_curve(), 'knots': knots(), 'keys': keys(), 'val_time': val_times(),
            'dec_months': np.array(DEC_MONTHS, np.int64)}


def counts(c):
    """Workload sizes: flows in R (months 0..599), alive (instrument, date) pairs, flow-date
    visits (remaining flows summed over alive pairs), active instruments by month."""
    bk = prepare(c)
    fm = bk['f_month']
    flows_R = int(((fm >= 0) & (fm < MONTHS)).sum())
    alive = alive_at_dates(c)
    visits = 0
    rp = bk['row_ptr']
    for M in DEC_MONTHS:
        ok = (c['issue'] <= M) & (c['issue'] + c['term'] >= M)
        rows = np.nonzero(ok)[0]
        k0 = np.maximum(0, -((c['issue'][rows] - M) // 6) - 1)
        visits += int((c['term'][rows] // 6 - k0).sum())
    act = active_by_month(c)
    return {'n': len(c['issue']), 'nnz_prepared': int(rp[-1]), 'flows_R': flows_R,
            'alive_pairs': int(alive.sum()), 'flow_date_visits': visits,
            'active_min': int(act.min()), 'active_max': int(act.max()),
            'alive_at_dates_min': int(alive.min()), 'alive_at_dates_max': int(alive.max())}
