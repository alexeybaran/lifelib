"""Synthetic decision data at W1 size: about 5,000 held lots and 1,000 candidates, with the
attributes the constraints of an ALM mandate read (class, rating, currency, issuer, sector,
key-rate DV01s, expected cash flows by year).  Synthetic: the figures are plausible, not
calibrated; every problem built from them is a stand-in for the real decision data of the
skeleton (X1/X2 inputs), which this container does not have.

``decision(seed, t)`` gives the data of decision ``t`` of a run: the same instruments, prices
and liabilities moved a little from decision t-1 (for warm starts between decisions).
"""
from types import SimpleNamespace

import numpy as np

CLS = ('govt', 'corp', 'covered', 'abs')
RATING = ('AAA', 'AA', 'A', 'BBB', 'BB', 'B')
CCY = ('EUR', 'USD', 'GBP')
SECTOR = ('sov', 'bank', 'ins', 'util', 'ind', 'cons', 'tech', 're')
NK = 10
KEYS = ('1y', '2y', '3y', '5y', '7y', '10y', '15y', '20y', '30y', '40y')
KT = np.array([1, 2, 3, 5, 7, 10, 15, 20, 30, 40], float)
NY = 40                                   # yearly cash-flow buckets
NAMES = dict(cls=CLS, rating=RATING, ccy=CCY, sector=SECTOR, key=KEYS,
             year=tuple(f'y{i + 1}' for i in range(NY)))
FX = np.array([1.0, 0.92, 1.17])          # base (EUR) per unit of currency


def _instruments(rng, n, n_issuers=400):
    cls = rng.choice(4, n, p=[0.35, 0.40, 0.15, 0.10])
    rating = np.where(cls == 0, rng.choice(3, n, p=[.5, .35, .15]),
                      np.where(cls == 2, rng.choice(2, n, p=[.8, .2]),
                               rng.choice(6, n, p=[.05, .15, .35, .35, .06, .04])))
    ccy = rng.choice(3, n, p=[0.6, 0.3, 0.1])
    issuer = np.where(cls == 0, ccy * 3 + rng.integers(0, 3, n),       # 9 sovereigns
                      9 + rng.integers(0, n_issuers - 9, n))
    sector = np.where(cls == 0, 0, 1 + issuer % 7)
    tenor = np.where(cls == 3, rng.integers(2, 12, n), rng.integers(1, 41, n)).astype(float)
    yld = 0.025 + 0.004 * rating + 0.0004 * tenor + 0.002 * (cls == 3) \
        + 0.003 * (ccy == 1) + rng.uniform(0, 0.002, n)
    cpn = np.round(yld * 100 + rng.normal(0, 0.5, n), 2).clip(0)
    years = np.arange(1, NY + 1)
    alive = years[None, :] <= tenor[:, None]
    cf = cpn[:, None] * alive
    cf[np.arange(n), tenor.astype(int) - 1] += 100.0
    disc = (1 + yld[:, None]) ** -years[None, :]
    price = (cf * disc).sum(1)
    dur = (cf * disc * years[None, :]).sum(1) / price
    dv01 = dur / (1 + yld) * price * 1e-4
    # key-rate split of DV01 by linear interpolation on the cash flows' times
    kr = np.zeros((n, NK))
    w = cf * disc * years[None, :] / (1 + yld[:, None]) * 1e-4
    j = np.clip(np.searchsorted(KT, years, side='left'), 1, NK - 1)
    a = np.clip((years - KT[j - 1]) / (KT[j] - KT[j - 1]), 0, 1)
    for col in range(NY):
        kr[:, j[col] - 1] += (1 - a[col]) * w[:, col]
        kr[:, j[col]] += a[col] * w[:, col]
    cost = price * (0.0005 + 0.0005 * rating + 0.001 * (cls == 3))
    return dict(cls=cls, rating=rating, ccy=ccy, issuer=issuer, sector=sector, tenor=tenor,
                yld=yld, cpn=cpn, price=price, dur=dur, dv01=dv01, kr=kr, cf=cf, cost=cost,
                carry=yld * price, fx=FX[ccy])


def universe(seed=0, n_held=5000, n_cand=1000):
    rng = np.random.default_rng(seed)
    held = _instruments(rng, n_held)
    held['q'] = rng.lognormal(np.log(80), 0.8, n_held).round(2)       # units of 100 face
    cand = _instruments(rng, n_cand)
    hv = held['q'] * held['price'] * held['fx']
    total = float(hv.sum())
    cash0 = np.array([0.02, 0.01, 0.005]) * total / FX
    # liabilities: cash flows by year, key rates near the book's, scaled to 92% of assets
    lcf = (held['q'][:, None] * held['cf'] * held['fx'][:, None]).sum(0) * 0.92
    lcf = lcf * (1 + 0.15 * np.sin(np.arange(NY) / 4.0))
    lkr = (held['q'][:, None] * held['kr'] * held['fx'][:, None]).sum(0) * 0.92 \
        * (1 + 0.1 * np.cos(np.arange(NK)))
    hash_h = (np.arange(n_held) * 0.6180339887) % 1
    hash_c = (np.arange(n_cand) * 0.7548776662) % 1
    return SimpleNamespace(held=held, cand=cand, cash0=cash0, total=total, lcf=lcf, lkr=lkr,
                           ldv01=float(lkr.sum()), n_held=n_held, n_cand=n_cand,
                           hash_h=hash_h, hash_c=hash_c, seed=seed)


def decision(U, t, seed=None):
    """Data of decision t: prices and liabilities moved by a small random walk; held units
    unchanged in structure (the plan of decision t-1 is not applied: the sequence measures
    warm starts on the same structure with changed data)."""
    if t == 0:
        return U
    rng = np.random.default_rng((U.seed if seed is None else seed) * 1000 + t)
    out = SimpleNamespace(**vars(U))
    held, cand = dict(U.held), dict(U.cand)
    for d in (held, cand):
        n = len(d['price'])
        f = np.exp(rng.normal(0, 0.004 * np.sqrt(t), n))
        d['price'] = d['price'] * f
        d['carry'] = d['yld'] * d['price']
        d['cost'] = d['cost'] * f
        d['kr'] = d['kr'] * f[:, None]
    out.held, out.cand = held, cand
    out.lcf = U.lcf * np.exp(rng.normal(0, 0.01, NY))
    out.lkr = U.lkr * np.exp(rng.normal(0, 0.01, NK))
    out.ldv01 = float(out.lkr.sum())
    return out


def stacked(U):
    """Held lots and candidates as one table (rows 0..n_held-1 held, then candidates): the
    'post-trade position' of a row is q + buy - sell, with q = 0 and sell <= 0 for candidates."""
    h, c = U.held, U.cand
    out = {}
    for k in h:
        if k == 'q':
            continue
        out[k] = np.concatenate([h[k], c[k]])
    out['q'] = np.concatenate([h['q'], np.zeros(U.n_cand)])
    out['held'] = np.concatenate([np.ones(U.n_held), np.zeros(U.n_cand)]).astype(int)
    out['hash'] = np.concatenate([U.hash_h, U.hash_c])
    return out
