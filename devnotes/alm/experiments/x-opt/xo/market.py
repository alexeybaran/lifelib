"""A synthetic market path in two currencies (USD reporting, EUR), monthly.

Zero rates are continuously compounded (Act/365F stands in as months/12), on a monthly tenor
grid generated on demand (owner's decision for model-generated sets).  Nelson-Siegel factors
follow AR(1) paths per currency; EURUSD follows a lognormal walk with the rate differential as
drift.  A context at as-of month ``a`` reads only the factors at ``a`` (no look-ahead).

Key-rate shocks: five keys at 2/5/10/20/30 years per currency, triangular weights
(``marketlib.shocks.keyrate_weight`` from X-MKT), continuous compounding, 1 bp.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'x-mkt'))
from marketlib.shocks import keyrate_weight, KEY_TENORS  # noqa: E402

CCYS = ('USD', 'EUR')
MAXK = 1201                      # tenor grid 0..1200 months (100 years)
BP = 1e-4


class Path:
    """One outer path.  ``ncur`` = 1 (USD only) or 2."""

    def __init__(self, ncur=2, months=1300, seed=7):
        self.ncur = ncur
        self.months = months
        rng = np.random.default_rng(seed)
        # NS factors: level, slope, curvature per currency, AR(1) monthly
        mean = np.array([[0.040, -0.020, 0.010], [0.030, -0.015, 0.008]])[:ncur]
        vol = np.array([0.0015, 0.0020, 0.0030])
        phi = 0.985
        f = np.empty((months, ncur, 3))
        f[0] = mean
        eps = rng.standard_normal((months, ncur, 3))
        for m in range(1, months):
            f[m] = mean + phi * (f[m - 1] - mean) + vol * eps[m]
        self.factors = f
        self.lam = 1.0 / 3.0                                # NS decay per year
        fx = np.ones((months, ncur))
        if ncur > 1:
            s = 1.10
            for m in range(months):
                fx[m, 1] = s
                r_usd = self.zero(m, 0, np.array([1 / 12]))[0]
                r_eur = self.zero(m, 1, np.array([1 / 12]))[0]
                s = s * np.exp((r_usd - r_eur) / 12 + 0.025 * rng.standard_normal())
        self.fx = fx                                        # reporting units per unit of ccy
        tau = np.arange(MAXK) / 12.0
        self.tau = tau
        self.krw = np.stack([keyrate_weight(tau, KEY_TENORS, j) for j in range(len(KEY_TENORS))])
        self._cache = {}

    def zero(self, a, c, tau_y):
        lv, sl, cv = self.factors[a, c]
        x = np.maximum(tau_y, 1e-9) * self.lam
        g = (1 - np.exp(-x)) / x
        return lv + sl * g + cv * (g - np.exp(-x))

    def df(self, a):
        """[C, MAXK] discount factors P(a, a + k months) on the curve observed at a."""
        out = self._cache.get(a)
        if out is None:
            out = np.empty((self.ncur, MAXK))
            for c in range(self.ncur):
                out[c] = np.exp(-self.zero(a, c, self.tau) * self.tau)
            out[:, 0] = 1.0
            self._cache[a] = out
            if len(self._cache) > 64:                       # bounded memo: contexts are cheap
                self._cache.pop(next(iter(self._cache)))
        return out

    def kr_factor(self):
        """[J, MAXK] multiplicative change of a discount factor under key bump j:
        exp(-w_j(tau) * 1bp * tau) - 1."""
        return np.expm1(-self.krw * BP * self.tau[None, :])

    def acc(self, a):
        """Cash accumulation over month a per currency: 1 / P(a, a + 1)."""
        return 1.0 / self.df(a)[:, 1]
