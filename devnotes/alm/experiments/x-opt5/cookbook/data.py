"""A small, fully visible market for the cookbook: a few bonds, a held book, liabilities.

Everything is a plain array; each mandate turns what it needs into ``Index`` sets.  Codes:
currency 0 USD, 1 EUR; rating 0 AAA .. 3 BBB; sector 0 govt, 1 financials, 2 industrials;
key rates 2y/5y/10y/20y/30y; ladder buckets years 1..5."""
from types import SimpleNamespace

import numpy as np

CCY = ('USD', 'EUR')
RATING = ('AAA', 'AA', 'A', 'BBB')
SECTOR = ('govt', 'fin', 'ind')
KEYS = ('2y', '5y', '10y', '20y', '30y')
NAMES = dict(ccy=CCY, rating=RATING, sector=SECTOR, key=KEYS)


def bonds(n=12, seed=0):
    """Candidate bonds (per unit of 100 face): price, yield, duration, key-rate DV01s, cash
    flows by year 1-5, attributes."""
    rng = np.random.default_rng(seed)
    tenor = rng.integers(1, 31, n)
    ccy = rng.integers(0, 2, n)
    rating = rng.integers(0, 4, n)
    sector = np.where(rating == 0, 0, rng.integers(1, 3, n))
    yld = 0.03 + 0.004 * rating + 0.0005 * tenor + 0.003 * ccy + rng.uniform(0, .002, n)
    cpn = np.round(yld * 100, 1)
    price = 100 * (1 + (cpn / 100 - yld) * np.minimum(tenor, 10) * 0.8)
    dur = np.minimum(tenor, 1 + 0.75 * tenor)
    kr = np.zeros((n, 5))
    kt = np.array([2, 5, 10, 20, 30])
    for i, t in enumerate(tenor):
        j = np.searchsorted(kt, t)
        if j == 0 or j == 5:
            kr[i, min(j, 4)] = dur[i] * price[i] / 1e4
        else:
            w = (t - kt[j - 1]) / (kt[j] - kt[j - 1])
            kr[i, j - 1], kr[i, j] = (1 - w) * dur[i] * price[i] / 1e4, w * dur[i] * price[i] / 1e4
    cf = np.zeros((n, 5))
    for i, t in enumerate(tenor):
        cf[i, :min(t, 5)] = cpn[i]
        if t <= 5:
            cf[i, t - 1] += 100
    return SimpleNamespace(n=n, tenor=tenor, ccy=ccy, rating=rating, sector=sector,
                           issuer=rng.integers(0, max(n // 2, 1), n), yld=yld, price=price,
                           dur=dur, kr=kr, cf=cf, cost=0.001 * price * (1 + rating / 2),
                           carry=yld * price, hash=(np.arange(n) * 0.6180339887) % 1)


def book(b, frac=0.5, seed=1):
    """Held units of some of the bonds (the same instruments: rows of ``b``)."""
    rng = np.random.default_rng(seed)
    q = np.where(rng.uniform(size=b.n) < frac, rng.uniform(1, 5, b.n).round(1), 0.0)
    return q


def liabilities(b=None, q=None, seed=2):
    """Outflows by year; key-rate DV01s near the held book's (so that matching is possible
    within a modest turnover)."""
    rng = np.random.default_rng(seed)
    out = np.array([300.0, 280.0, 260.0, 250.0, 240.0])
    base = np.array([0.6, 1.2, 1.8, 1.1, 0.5]) if b is None else q @ b.kr
    kr = base * np.array([1.06, 0.95, 1.10, 1.04, 0.92]) * (1 + 0.02 * rng.uniform(size=5))
    return SimpleNamespace(outflows=out, kr=kr)
