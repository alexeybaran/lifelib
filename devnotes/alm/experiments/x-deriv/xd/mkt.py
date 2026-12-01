"""Minimal market for X-DERIV (a stand-in for X-MKT's MarketContext; swap it there).

Interface the kernels and the portfolio use, and nothing else:

* ``df(curve, tau)``      discount factor on a curve role at time tau (years, Act/365F);
* ``fwd(index, d1, d2)``  simple forward of an index for its period [d1, d2];
* ``fx(ccy)``             the FX quote for the spot date (``FX_SPOT_DAYS`` business days on
                          the joint calendar), reporting-currency units per unit of ccy;
* ``fx_today(ccy)``       the same converted to value today on USD.OIS / EUR.USDcsa;
* ``fixing(index, d)``    the fixing history (cutoff = as_of: nothing after as_of exists);
* ``kernel()``            the arrays as a ``legkern.Mkt``.

Curve roles: ``USD.OIS`` (USD flows, USD CSA), ``USD.TERM3M`` (projection of the USD 3M index),
``EUR.ESTR`` (EUR flows, EUR CSA), ``EUR.TERM3M`` (EURIBOR-like 3M projection),
``EUR.USDcsa`` (EUR flows under a USD CSA: ESTR plus the cross-currency basis; the curve the
basis shock moves).  Zero rates are continuously compounded on one grid of whole days, so
every node time is days/365 exactly and QuantLib's ``DiscountCurve`` on the same dates and
discount factors is the same curve.
"""
import math

import numpy as np

from . import legkern

GRID_DAYS = np.array([0, 7, 30, 91, 182, 273, 365, 547, 730, 1095, 1460, 1825, 2190, 2555,
                      2920, 3285, 3650, 4380, 5475, 7300, 9125, 10950, 14600, 18250, 21900])
GRID = GRID_DAYS / 365.0
CURVES = ("USD.OIS", "USD.TERM3M", "EUR.ESTR", "EUR.TERM3M", "EUR.USDcsa")
CCYS = ("USD", "EUR")
CRV_CCY = np.array([0, 0, 1, 1, 1], dtype=np.int32)
CRV_BASIS = np.array([0, 0, 0, 0, 1], dtype=np.int32)
INDICES = (
    dict(name="USD3M", curve=1, ccy=0, cal="UnitedStates.Settlement", fixing_days=2, months=3,
         dc="Actual360", bdc="ModifiedFollowing", eom=False),
    dict(name="EUR3M", curve=3, ccy=1, cal="TARGET", fixing_days=2, months=3,
         dc="Actual360", bdc="ModifiedFollowing", eom=False),
)
MEMO_DAYS = 25000                                  # per-day DF memo horizon (68 years)
REP_CURVE = 0                                      # reporting currency USD, discounted on USD.OIS
FX_CURVE = (0, 4)                                  # curve defining each currency's FX parity
KEYS = np.array([2.0, 5.0, 10.0, 20.0, 30.0])      # owner's decision: five key rates
FX_SPOT_DAYS = 2


def ns(t, b0, b1, b2, tau):
    """Nelson-Siegel zero rate (continuous)."""
    t = np.maximum(t, 1e-9)
    x = t / tau
    f = (1.0 - np.exp(-x)) / x
    return b0 + b1 * f + b2 * (f - np.exp(-x))


def base_zeros():
    """[curve, node] zero rates of the test market."""
    t = GRID
    usd = ns(t, 0.042, -0.006, 0.012, 2.0)
    eur = ns(t, 0.027, -0.004, 0.009, 2.5)
    basis = -0.0018 * (1.0 - np.exp(-t / 4.0)) - 0.0004
    return np.vstack([usd, usd + 0.0022 + 0.0006 * (1 - np.exp(-t / 3.0)),
                      eur, eur + 0.0019 + 0.0004 * (1 - np.exp(-t / 3.0)), eur + basis])


class Fixings:
    """Fixing history per index: a dense table [index, serial - base], NaN where none."""

    def __init__(self, base, end, n_index=len(INDICES)):
        self.base = int(base)
        self.table = np.full((n_index, int(end) - int(base) + 1), np.nan)

    def add(self, index, serial, rate):
        self.table[index, int(serial) - self.base] = rate

    def get(self, index, serial):
        return self.table[index, int(serial) - self.base]

    def cut(self, as_of):
        """The history as known at as_of (no fixing after as_of)."""
        out = Fixings.__new__(Fixings)
        out.base = self.base
        out.table = self.table.copy()
        k = int(as_of) - self.base + 1
        if k < out.table.shape[1]:
            out.table[:, max(k, 0):] = np.nan
        return out


class Market:
    def __init__(self, as_of, zeros, fx_spot, fixings, spot_date=None, cash_rate=None):
        self.as_of = int(as_of)
        self.zeros = np.asarray(zeros, dtype=float)
        dfs = np.exp(-self.zeros * GRID[None, :])
        dfs[:, 0] = 1.0
        self.dfs = dfs
        self.logdf = np.ascontiguousarray(np.log(dfs))
        self.slope = np.ascontiguousarray(np.diff(self.logdf, axis=1) / np.diff(GRID)[None, :])
        self.fx_spot = np.asarray(fx_spot, dtype=float)
        self.spot_date = self.as_of + 2 if spot_date is None else int(spot_date)
        self.spot_tau = (self.spot_date - self.as_of) / 365.0
        self.fixings = fixings
        self.cash_rate = cash_rate
        self._k = None

    def kernel(self):
        if self._k is None:
            self._k = legkern.Mkt(self.as_of, GRID, self.logdf, self.slope, CRV_CCY, CRV_BASIS,
                                  self.fx_spot, self.fixings.table, self.fixings.base,
                                  self.spot_tau, REP_CURVE, 0,
                                  np.full((len(CURVES), MEMO_DAYS), np.nan))
        return self._k

    def df(self, curve, tau):
        return math.exp(legkern.logdf(self.kernel(), int(curve), float(tau)))

    def df_date(self, curve, d):
        return self.df(curve, (int(d) - self.as_of) / 365.0)

    def fwd(self, index, d1, d2, yf):
        c = INDICES[index]["curve"]
        return (self.df_date(c, d1) / self.df_date(c, d2) - 1.0) / yf

    def fx(self, ccy):
        return self.fx_spot[ccy]

    @property
    def fx_today(self):
        """Value-today conversion per currency on the FX-consistent curves (USD CSA)."""
        out = self.fx_spot.copy()
        for c, crv in enumerate(FX_CURVE):
            out[c] *= self.df(REP_CURVE, self.spot_tau) / self.df(crv, self.spot_tau)
        return out

    def fixing(self, index, d):
        if int(d) > self.as_of:
            raise KeyError("fixing after as_of")
        return self.fixings.get(index, d)
