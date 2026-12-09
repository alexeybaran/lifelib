"""F6 book size: a stratified sample of W1's opening book (5,000 instruments) of n instruments.

Strata: family (bond, FRN, hedged FX bond, asset swap, IRS) x package currency x remaining
term bucket (months to the last payment: <= 24, <= 60, <= 120, <= 240, longer).  Allocation
proportional to the stratum's count (largest remainder; every family keeps at least one row, so
bonds and swaps are both present).  Within a stratum the rows are taken evenly spaced in order of
last payment (systematic sample, deterministic).  Each sampled row's opening weight is scaled by
N_k / n_k (rows in the stratum / rows sampled), so the units mix by stratum is kept; the step's
Scaled opening then scales all units so that the opening value is the run's opening amount,
exactly as for the full book, and the liabilities are the path's (unchanged).  n = 5,000 is the
book itself.

usage:  import booksample; booksample.apply(path, n)   (before the first run on the path)
        python booksample.py N    prints the strata and the sample's mix against the book
"""
import sys

import numpy as np

EDGES = (24, 60, 120, 240)


def strata(b):
    fam = np.asarray(b.pk_family)
    ccy = np.asarray(b.pk_ccy)
    ten = np.searchsorted(np.asarray(EDGES), np.asarray(b.pk_last_month), side='left')
    keys = np.array([f'{f}|{c}|{k}' for f, c, k in zip(fam, ccy, ten)])
    return keys, fam


def sample_rows(b, n):
    N = b.npkg
    if n >= N:
        return np.arange(N), np.ones(N)
    keys, fam = strata(b)
    uk, inv, cnt = np.unique(keys, return_inverse=True, return_counts=True)
    quota = cnt * n / N
    alloc = np.floor(quota).astype(int)
    rem = n - alloc.sum()
    order = np.argsort(-(quota - alloc), kind='stable')
    alloc[order[:rem]] += 1
    # every family at least one row (taken from the largest allocation of another family)
    kf = np.array([k.split('|')[0] for k in uk])
    for f in np.unique(fam):
        if alloc[kf == f].sum() == 0:
            i = np.nonzero(kf == f)[0][np.argmax(cnt[kf == f])]
            j = int(np.argmax(np.where(kf != f, alloc, -1)))
            alloc[j] -= 1
            alloc[i] += 1
    rows, scale = [], []
    last = np.asarray(b.pk_last_month)
    for k in range(len(uk)):
        if alloc[k] == 0:
            continue
        r = np.nonzero(inv == k)[0]
        r = r[np.argsort(last[r], kind='stable')]
        pick = r[np.floor((np.arange(alloc[k]) + 0.5) * len(r) / alloc[k]).astype(int)]
        rows.append(pick)
        scale.append(np.full(len(pick), len(r) / alloc[k]))
    rows = np.concatenate(rows)
    scale = np.concatenate(scale)
    o = np.argsort(rows)
    return rows[o], scale[o]


def apply(path, n):
    """Replace the path's opening book by the n-instrument sample (before opening_book())."""
    from almcore import assetlib
    u = path.cap.universe
    b = u['opening_book']
    w = np.asarray(u['opening_weights'], float)
    rows, scale = sample_rows(b, n)
    if len(rows) < b.npkg:
        u['opening_book'] = assetlib.take(b, rows)
        u['opening_weights'] = w[rows] * scale
    path._opening = None
    path._opening_R = None
    return dict(n=int(len(rows)), strata=int(len(np.unique(strata(b)[0]))))


def mix(b, w):
    fam = np.asarray(b.pk_family)
    return {f: float(w[fam == f].sum() / w.sum()) for f in np.unique(fam)}


if __name__ == '__main__':
    sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[3] / 'm2'))
    import env
    env.setup()
    import pathdata
    p = pathdata.PathData(env.CAPTURE, 0)
    b = p.cap.universe['opening_book']
    w = np.asarray(p.cap.universe['opening_weights'], float)
    n = int(sys.argv[1])
    rows, sc = sample_rows(b, n)
    keys, fam = strata(b)
    print('strata', len(np.unique(keys)), 'rows', len(rows))
    print('weight mix book  ', {k: round(v, 3) for k, v in mix(b, w).items()})
    from almcore import assetlib
    sb = assetlib.take(b, rows)
    print('weight mix sample', {k: round(v, 3) for k, v in mix(sb, w[rows] * sc).items()})
    print('families in sample', dict(zip(*np.unique(np.asarray(sb.pk_family), return_counts=True))))
