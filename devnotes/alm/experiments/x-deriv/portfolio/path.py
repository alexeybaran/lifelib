"""One outer path for the portfolio run: monthly markets, fixings, cash rates, liabilities,
the opening book and the candidate pools (contracts only; the Cells decide).

Month t (t = 0..T-1) is calendar month epoch + t; the market of month t is observed at its
last calendar day ``as_of(t)``; ``as_of(-1)`` is the opening date.  Curves move by monthly
parallel shifts per currency (seeded random walk) plus a basis shift, the FX quote by a
log random walk; the stress month adds a jump.  A fixing dated in month u is the forward on
the market observed at ``as_of(u - 1)`` (the last observation before it): no look-ahead.
"""
import datetime
import math

import numpy as np

from xd import legbook, mkt, sched

EPOCH = (2025, 1)
JOINT = ("TARGET", "UnitedStates.Settlement")
USD, EUR = 0, 1


def month_end(t):
    y, m = EPOCH[0] + (EPOCH[1] - 1 + t) // 12, (EPOCH[1] - 1 + t) % 12 + 1
    n = datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)
    return (n - datetime.date(1899, 12, 30)).days


class Path:
    def __init__(self, T=72, seed=7, stress_month=30, stress_usd=0.015, stress_eur=0.010,
                 stress_fx=-0.08, s0=1.085):
        self.T = T
        self.stress_month = stress_month
        rng = np.random.default_rng(seed)
        self.d_usd = np.zeros(T + 1)       # index t + 1 for month t (t = -1 .. T-1)
        self.d_eur = np.zeros(T + 1)
        self.d_bas = np.zeros(T + 1)
        self.fx = np.full(T + 1, s0)
        for k in range(1, T + 1):
            t = k - 1
            j = t == stress_month
            self.d_usd[k] = self.d_usd[k - 1] + rng.normal(0, 0.0012) + (stress_usd if j else 0.0)
            self.d_eur[k] = self.d_eur[k - 1] + rng.normal(0, 0.0010) + (stress_eur if j else 0.0)
            self.d_bas[k] = self.d_bas[k - 1] + rng.normal(0, 0.0002)
            self.fx[k] = self.fx[k - 1] * math.exp(rng.normal(0, 0.02) + (stress_fx if j else 0.0))
        self._mkt = {}
        self.fixings = mkt.Fixings(sched.serial(2024, 6, 1), month_end(T + 1))
        self._fill_fixings()
        self.liab_book = self._liabilities()
        self.shocks, self.shock_labels = legbook.shocks(per_ccy=True, basis=True)
        self._spot = {}
        # Instruments are prepared before the run: BondPortfolio cannot be driven from inside
        # a formula (repro/repro_assign_in_formula.py).  Candidate schedules depend only on the
        # decision date, so they are path-determined; their rates are set in the run.
        self.opening_book = legbook.prepare(self.opening_contracts(), EPOCH)
        self.templates = {t: legbook.prepare(self.candidate_contracts(t, 0.0, [0.0] * 5), EPOCH)
                          for t in range(11, T, 12)}

    # ------------------------------------------------------------------ market
    def as_of(self, t):
        return month_end(t)

    def zeros(self, t):
        z = mkt.base_zeros()
        k = t + 1
        z[:2] += self.d_usd[k]
        z[2:] += self.d_eur[k]
        z[4] += self.d_bas[k]
        return z

    def spot_date(self, t):
        if t not in self._spot:
            self._spot[t] = sched.joint_advance(JOINT, self.as_of(t), mkt.FX_SPOT_DAYS)
        return self._spot[t]

    def market(self, t):
        if t not in self._mkt:
            self._mkt[t] = mkt.Market(self.as_of(t), self.zeros(t), [1.0, self.fx[t + 1]],
                                      self.fixings, spot_date=self.spot_date(t))
        return self._mkt[t]

    def fxv(self, t):
        """Value-today conversion per currency at as_of(t) (USD per unit)."""
        return self.market(t).fx_today

    def acc(self, t):
        """Cash accumulation over month t per currency: 1 / P(as_of(t-1), as_of(t)) on the
        currency's OIS curve (USD.OIS, EUR.ESTR); also the CSA rate of USD collateral."""
        m = self.market(t - 1)
        tau = (self.as_of(t) - self.as_of(t - 1)) / 365.0
        return np.array([1.0 / m.df(0, tau), 1.0 / m.df(2, tau)])

    def _fill_fixings(self):
        for i, ix in enumerate(mkt.INDICES):
            c = ix["curve"]
            for d in range(self.fixings.base, self.as_of(self.T - 1) + 1):
                if not sched.is_business_day(ix["cal"], d):
                    continue
                u = legbook.month_index(d, EPOCH)
                obs = max(u - 1, -1)
                m = self._raw_market(obs)
                t1 = (d + 2 - m.as_of) / 365.0
                t2 = t1 + 91 / 365.0
                self.fixings.add(i, d, (m.df(c, t1) / m.df(c, t2) - 1.0) / (91 / 360.0))

    def _raw_market(self, t):
        return mkt.Market(self.as_of(t), self.zeros(t), [1.0, self.fx[t + 1]], self.fixings)

    # ------------------------------------------------------------------ liabilities
    def _liabilities(self):
        """A run-off of monthly USD payments on the 15th (an annuity-like book), as one FIXED leg
        with positive amounts; value > 0 is an obligation (§2.1)."""
        pays = []
        y, m = 2025, 1
        for k in range(360):
            pays.append((sched.serial(y, m, 15), 0.95 * 0.9965 ** k))
            m += 1
            if m == 13:
                y, m = y + 1, 1
        L = legbook._leg("USD", "USD.OIS", [legbook._fixed_flow(d, a) for d, a in pays], deriv=False)
        return legbook.LegBook([dict(type="LIAB")], EPOCH, [L], [0, 1], [0], [1.0])

    def liab_payment(self, t):
        a = self.liab_book.a
        return float(a["cf_amt"][a["cf_month"] == t].sum())

    def liab_value_risk(self, t):
        lv, lk, pv, pk = legbook.value_risk(self.liab_book, self.market(t), self.shocks)
        return pv[0], pk[0]

    # ------------------------------------------------------------------ contracts
    def opening_contracts(self):
        eff = sched.serial(2024, 12, 27)
        usd = dict(cal="UnitedStates.Settlement", bdc="ModifiedFollowing", effective=eff)
        eur = dict(cal="TARGET", bdc="ModifiedFollowing", effective=eff)
        term = lambda y: sched.serial(2024 + y, 12, 27)
        bond = lambda y, c, zs, rank: dict(type="BOND", ccy="USD", disc="USD.OIS", tenor="6M",
                                           dc="Thirty360.BondBasis", coupon=c, zs=zs,
                                           termination=term(y), liq_rank=rank, label=f"USD bond {y}y", **usd)
        out = [bond(3, 0.040, 0.004, 3), bond(10, 0.046, 0.006, 4), bond(20, 0.049, 0.007, 5),
               dict(type="FRN", ccy="USD", disc="USD.OIS", index=0, tenor="3M", dc="Actual360",
                    spread=0.009, zs=0.008, termination=term(5), liq_rank=1, label="USD FRN 5y", **usd)]
        # asset-level FX hedge: EUR bond asset-swapped to EUR3M, then EUR3M -> USD3M by XCCY
        eb = dict(type="BOND", ccy="EUR", disc="EUR.USDcsa", tenor="1Y", dc="Thirty360.BondBasis",
                  coupon=0.032, zs=0.004, termination=term(7), **eur)
        es = dict(type="IRS", ccy="EUR", disc="EUR.USDcsa", payer=True, fixed_rate=0.032,
                  fixed_tenor="1Y", fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                  float_dc="Actual360", index=1, termination=term(7), **eur)
        xc = dict(type="XCCY",
                  rec=dict(ccy="USD", disc="USD.OIS", index=0, tenor="3M", nominal=1.085,
                           spread=0.0, termination=term(7), **usd),
                  pay=dict(ccy="EUR", disc="EUR.USDcsa", index=1, tenor="3M", nominal=1.0,
                           spread=-0.0015, termination=term(7), **eur))
        out.append(dict(type="PKG", parts=[(eb, 1.0), (es, 1.0), (xc, 1.0)], netting_set=0,
                        csa="USD", liq_rank=2, label="EUR bond 7y + EUR IRS + XCCY (synthetic USD FRN)"))
        # asset swap: USD fixed bond to floating
        ub = dict(type="BOND", ccy="USD", disc="USD.OIS", tenor="6M", dc="Thirty360.BondBasis",
                  coupon=0.043, zs=0.005, termination=term(4), **usd)
        us = dict(type="IRS", ccy="USD", disc="USD.OIS", payer=True, fixed_rate=0.043,
                  fixed_tenor="6M", fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                  float_dc="Actual360", index=0, termination=term(4), **usd)
        out.append(dict(type="PKG", parts=[(ub, 1.0), (us, 1.0)], netting_set=0, csa="USD",
                        liq_rank=3, label="USD bond 4y + payer IRS (asset swap)"))
        return out

    def opening_weights(self):
        """Opening units per package (before scaling to the target value)."""
        return np.array([20.0, 25.0, 15.0, 15.0, 20.0, 15.0])

    def candidate_contracts(self, t, bond_coupon, swap_rates):
        """Reinvestment bond (10y USD) and receiver par swaps (2/5/10/20/30y) starting at the
        spot date of as_of(t)."""
        eff = self.spot_date(t)
        d = datetime.date(1899, 12, 30) + datetime.timedelta(days=eff)
        usd = dict(cal="UnitedStates.Settlement", bdc="ModifiedFollowing", effective=eff)
        term = lambda y: sched.serial(d.year + y, d.month, min(d.day, 28))
        out = [dict(type="BOND", ccy="USD", disc="USD.OIS", tenor="6M", dc="Thirty360.BondBasis",
                    coupon=bond_coupon, zs=0.0, termination=term(10), liq_rank=4,
                    label="USD par bond 10y", **usd)]
        for y, r in zip((2, 5, 10, 20, 30), swap_rates):
            out.append(dict(type="IRS", ccy="USD", disc="USD.OIS", payer=False, fixed_rate=r,
                            fixed_tenor="6M", fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                            float_dc="Actual360", index=0, termination=term(y), netting_set=1,
                            csa="USD", liq_rank=99, label=f"receiver par IRS {y}y", **usd))
        return out
