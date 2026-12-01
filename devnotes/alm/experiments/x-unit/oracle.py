"""Independent naive oracle: plain Python, written from the contract terms (not the CSR table),
calendar dates via datetime, interpolation via bisect, sums via math.fsum.

K is computed per flow as amt * df * expm1(shift) (exactly value(shock) - value(base) in exact
arithmetic); `check_difference` also computes the naive full revaluation difference as a
cross-check of that identity (agreement limited by cancellation, ~1e-9 relative).
"""
import bisect
import math
from datetime import date

import numpy as np

import book as B


def _lnp(Lrow, x, tau):
    j = bisect.bisect_right(x, tau) - 1
    j = min(max(j, 0), len(x) - 2)
    return Lrow[j] + (tau - x[j]) * (Lrow[j + 1] - Lrow[j]) / (x[j + 1] - x[j])


def _weight(j, tau, keys):
    kj = keys[j]
    if tau <= kj:
        if j == 0:
            return 1.0
        lo = keys[j - 1]
        return (tau - lo) / (kj - lo) if tau > lo else 0.0
    if j == len(keys) - 1:
        return 1.0
    hi = keys[j + 1]
    return (hi - tau) / (hi - kj) if tau < hi else 0.0


def _flows(issue, term, day, coupon):
    """(month index, years since base, amount) of every flow of one bond, from its terms."""
    out = []
    n = term // 6
    for k in range(n):
        m = issue + 6 * (k + 1)
        y, mo = B.BASE_YEAR + m // 12, m % 12 + 1
        t = (date(y, mo, day) - B.BASE).days / B.DPY
        out.append((m, t, coupon / 2.0 + (1.0 if k == n - 1 else 0.0)))
    return out


def run(c, mkt, shocks=True):
    n = len(c['issue'])
    L = mkt['curve']
    x = list(mkt['knots'])
    keys = list(mkt['keys'])
    R = np.zeros((n, B.MONTHS))
    V = np.zeros((n, B.NDATES))
    K = np.zeros((n, B.NDATES, B.NSHOCK))
    for i in range(n):
        issue, term = int(c['issue'][i]), int(c['term'][i])
        z = float(c['zspread'][i])
        fl = _flows(issue, term, int(c['day'][i]), float(c['coupon'][i]))
        for m, t, a in fl:
            if 0 <= m < B.MONTHS:
                R[i, m] += a
        for d, M in enumerate(B.DEC_MONTHS):
            if issue > M or issue + term < M:
                continue
            T = (date(B.BASE_YEAR + M // 12, M % 12 + 1, 1) - B.BASE).days / B.DPY
            Lrow = list(L[M])
            pvs, taus = [], []
            for m, t, a in fl:
                if m >= M:
                    tau = t - T
                    pvs.append(a * math.exp(_lnp(Lrow, x, tau) - z * tau))
                    taus.append(tau)
            V[i, d] = math.fsum(pvs)
            if shocks:
                for j in range(B.NKEY):
                    K[i, d, j] = math.fsum(p * math.expm1(-B.BP * _weight(j, tau, keys) * tau)
                                           for p, tau in zip(pvs, taus))
                K[i, d, 12] = math.fsum(p * math.expm1(-B.BP * tau) for p, tau in zip(pvs, taus))
                K[i, d, 13] = 0.0
    return R, V, K


def check_difference(c, mkt, V, K, rows=20):
    """max relative gap between K and a naive full revaluation (value_shocked - value_base)."""
    L, x, keys = mkt['curve'], list(mkt['knots']), list(mkt['keys'])
    worst = 0.0
    for i in range(min(rows, len(c['issue']))):
        fl = _flows(int(c['issue'][i]), int(c['term'][i]), int(c['day'][i]), float(c['coupon'][i]))
        z = float(c['zspread'][i])
        for d, M in enumerate(B.DEC_MONTHS):
            if V[i, d] == 0.0:
                continue
            T = (date(B.BASE_YEAR + M // 12, M % 12 + 1, 1) - B.BASE).days / B.DPY
            for j in range(13):
                s = 0.0
                for m, t, a in fl:
                    if m >= M:
                        tau = t - T
                        shift = B.BP * (_weight(j, tau, keys) if j < 12 else 1.0) * tau
                        s += a * math.exp(_lnp(list(L[M]), x, tau) - z * tau - shift)
                diff = s - V[i, d]
                if K[i, d, j] != 0.0:
                    worst = max(worst, abs(diff - K[i, d, j]) / abs(K[i, d, j]))
    return worst


def compare(name, got, ref, rtol=1e-12):
    """Elementwise relative error; where ref is 0 the value must be 0 exactly."""
    got, ref = np.asarray(got), np.asarray(ref)
    if got.shape != ref.shape:
        return {'name': name, 'ok': False, 'error': f'shape {got.shape} != {ref.shape}'}
    nz = ref != 0.0
    rel = np.abs(got[nz] - ref[nz]) / np.abs(ref[nz])
    zero_bad = int(np.count_nonzero(got[~nz]))
    worst = float(rel.max()) if rel.size else 0.0
    return {'name': name, 'max_rel': worst, 'nonzero': int(nz.sum()), 'zero_mismatch': zero_bad,
            'ok': bool(worst <= rtol and zero_bad == 0)}
