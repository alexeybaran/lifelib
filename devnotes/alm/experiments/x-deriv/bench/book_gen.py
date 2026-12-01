"""Synthetic mixed books for the performance runs (seeded).

Families and shares (W2 'mixed'): 40% fixed bonds (USD/EUR, semiannual/annual, 2-30y),
20% FRN (USD3M, 2-10y), 20% IRS (USD, 2-30y, payer/receiver, dual-curve), 10% FX forwards
(EURUSD, <= 2y), 10% XCCY (EUR3M vs USD3M, 2-10y).  Instruments start between 2021 and 2026,
so at the valuation date (2026-06-30) part of the book is seasoned and carries fixed coupons.
"""
import numpy as np

from xd import sched

AS_OF = sched.serial(2026, 6, 30)
FAMILIES = ("BOND", "FRN", "IRS", "FXFWD", "XCCY")


def _dates(rng, years):
    y0 = int(rng.integers(2021, 2027))
    m0 = int(rng.integers(1, 13)) if y0 < 2026 else int(rng.integers(1, 6))
    d0 = int(rng.integers(1, 29))
    eff = sched.serial(y0, m0, d0)
    return eff, sched.serial(y0 + years, m0, d0)


def contract(fam, rng):
    usd = dict(cal="UnitedStates.Settlement", bdc="ModifiedFollowing")
    eur = dict(cal="TARGET", bdc="ModifiedFollowing")
    if fam == "BOND":
        yrs = int(rng.choice([2, 3, 5, 7, 10, 15, 20, 30]))
        eff, term = _dates(rng, yrs)
        if term <= AS_OF + 30:
            eff, term = eff + 3653, term + 3653
        e = rng.random() < 0.3
        return dict(type="BOND", ccy="EUR" if e else "USD", disc="EUR.USDcsa" if e else "USD.OIS",
                    tenor="1Y" if e else "6M", dc="Thirty360.BondBasis",
                    coupon=round(float(rng.uniform(0.01, 0.06)), 4), zs=float(rng.uniform(0, 0.02)),
                    effective=eff, termination=term, **(eur if e else usd))
    if fam == "FRN":
        yrs = int(rng.choice([2, 3, 5, 7, 10]))
        eff, term = _dates(rng, yrs)
        if term <= AS_OF + 30:
            eff, term = eff + 1826, term + 1826
        return dict(type="FRN", ccy="USD", disc="USD.OIS", index=0, tenor="3M", dc="Actual360",
                    spread=float(rng.uniform(0.002, 0.02)), zs=float(rng.uniform(0, 0.015)),
                    effective=eff, termination=term, **usd)
    if fam == "IRS":
        yrs = int(rng.choice([2, 5, 10, 20, 30]))
        eff, term = _dates(rng, yrs)
        if term <= AS_OF + 30:
            eff, term = eff + 3653, term + 3653
        return dict(type="IRS", ccy="USD", disc="USD.OIS", payer=bool(rng.random() < 0.5),
                    fixed_rate=round(float(rng.uniform(0.02, 0.05)), 4), fixed_tenor="6M",
                    fixed_dc="Thirty360.BondBasis", float_tenor="3M", float_dc="Actual360",
                    index=0, effective=eff, termination=term, **usd)
    if fam == "FXFWD":
        d = AS_OF + int(rng.integers(10, 730))
        return dict(type="FXFWD", rec_ccy="EUR", rec_amt=1.0, pay_ccy="USD",
                    pay_amt=round(float(rng.uniform(1.0, 1.2)), 4), rec_disc="EUR.USDcsa",
                    pay_disc="USD.OIS", date=d)
    if fam == "XCCY":
        yrs = int(rng.choice([2, 3, 5, 7, 10]))
        eff, term = _dates(rng, yrs)
        if term <= AS_OF + 30:
            eff, term = eff + 1826, term + 1826
        return dict(type="XCCY",
                    rec=dict(ccy="EUR", disc="EUR.USDcsa", index=1, tenor="3M", nominal=1.0,
                             spread=float(rng.uniform(-0.003, 0.0)), effective=eff,
                             termination=term, **eur),
                    pay=dict(ccy="USD", disc="USD.OIS", index=0, tenor="3M",
                             nominal=float(rng.uniform(1.0, 1.2)), spread=0.0, effective=eff,
                             termination=term, **usd))
    raise ValueError(fam)


def mixed(n, seed=1, shares=(0.4, 0.2, 0.2, 0.1, 0.1)):
    rng = np.random.default_rng(seed)
    fams = rng.choice(len(FAMILIES), size=n, p=shares)
    return [contract(FAMILIES[f], rng) for f in fams]


def family(fam, n, seed=2):
    rng = np.random.default_rng(seed)
    return [contract(fam, rng) for _ in range(n)]
