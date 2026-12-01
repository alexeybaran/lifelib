"""The oracle cases: one market at t0, one at a later date with fixings observed, contracts,
and the QuantLib (1.44, PyPI) instruments that value them independently.

QuantLib builds its own schedules (ql.Schedule), coupons (ql.IborLeg / FloatingRateBond /
VanillaSwap / ConstNotionalCrossCurrencyBasisSwap / FxForward) and fixing dates; it shares
with the kernel only the contract terms, the curve nodes (dates, discount factors), the FX
spot quote and the fixing history.
"""
import math

import numpy as np
import QuantLib as ql

from xd import legbook, mkt, sched

T0 = sched.serial(2025, 1, 15)
EFF = sched.serial(2025, 1, 17)
JOINT = ("TARGET", "UnitedStates.Settlement")
S_SPOT = 1.0850        # EURUSD quote (USD per EUR) for the spot date


def qd(s):
    return ql.Date(int(s))


def zeros_at(as_of, shift_usd=0.0, shift_eur=0.0):
    z = mkt.base_zeros()
    z[:2] += shift_usd
    z[2:] += shift_eur
    return z


def fixing_rate(index, d):
    return (0.041 + 0.003 * math.sin(d / 57.0)) if index == 0 else (0.026 + 0.002 * math.cos(d / 43.0))


def make_market(as_of, zeros, last_fixing=None):
    """Market at as_of: curves, the EURUSD quote for the spot date, and a fixing on every business day of each index calendar up to
    as_of (``last_fixing`` caps the history, default as_of)."""
    fx = mkt.Fixings(sched.serial(2024, 6, 1), sched.serial(2080, 1, 1))
    end = as_of if last_fixing is None else last_fixing
    for i, ix in enumerate(mkt.INDICES):
        for d in range(fx.base, end + 1):
            if sched.is_business_day(ix["cal"], d):
                fx.add(i, d, fixing_rate(i, d))
    spot = sched.joint_advance(JOINT, as_of, mkt.FX_SPOT_DAYS)
    return mkt.Market(as_of, zeros, [1.0, S_SPOT], fx, spot_date=spot), spot


# ----------------------------------------------------------------------------- QuantLib side

CAL = {"TARGET": ql.TARGET(), "UnitedStates.Settlement": ql.UnitedStates(ql.UnitedStates.Settlement)}
DC = {"Actual360": ql.Actual360(), "Actual365Fixed": ql.Actual365Fixed(),
      "Thirty360.BondBasis": ql.Thirty360(ql.Thirty360.BondBasis)}
BDC = {"ModifiedFollowing": ql.ModifiedFollowing, "Following": ql.Following}


class QLMarket:
    def __init__(self, m, shift=None):
        """QuantLib curves on the market's nodes; ``shift`` = {curve: (key_times, spreads)}
        applies a PiecewiseZeroSpreadedTermStructure (linear, flat outside) to that curve, or
        {curve: float} a parallel ZeroSpreadedTermStructure."""
        ql.Settings.instance().evaluationDate = qd(m.as_of)
        ql.IborCoupon.createAtParCoupons()
        dates = [qd(m.as_of + int(g)) for g in mkt.GRID_DAYS]
        self.h = []
        for c in range(len(mkt.CURVES)):
            curve = ql.DiscountCurve(dates, [float(x) for x in m.dfs[c]], ql.Actual365Fixed())
            curve.enableExtrapolation()
            h = ql.YieldTermStructureHandle(curve)
            s = (shift or {}).get(c)
            if isinstance(s, tuple):
                kd = [qd(m.as_of + int(round(k * 365))) for k in s[0]]
                sp = ql.PiecewiseZeroSpreadedTermStructure(
                    h, [ql.QuoteHandle(ql.SimpleQuote(x)) for x in s[1]], kd)
                sp.enableExtrapolation()
                h = ql.YieldTermStructureHandle(sp)
            elif s is not None:
                sp = ql.ZeroSpreadedTermStructure(h, ql.QuoteHandle(ql.SimpleQuote(s)),
                                                  ql.Continuous, ql.NoFrequency, ql.Actual365Fixed())
                sp.enableExtrapolation()
                h = ql.YieldTermStructureHandle(sp)
            self.h.append(h)
        self.idx = []
        for i, ix in enumerate(mkt.INDICES):
            ccy = ql.USDCurrency() if ix["ccy"] == 0 else ql.EURCurrency()
            index = ql.IborIndex(ix["name"] + "x", ql.Period(ix["months"], ql.Months),
                                 ix["fixing_days"], ccy, CAL[ix["cal"]], BDC[ix["bdc"]],
                                 ix["eom"], DC[ix["dc"]], self.h[ix["curve"]])
            index.clearFixings()
            tab = m.fixings.table[i]
            for k in np.nonzero(~np.isnan(tab))[0]:
                d = m.fixings.base + int(k)
                if d <= m.as_of and index.isValidFixingDate(qd(d)):
                    index.addFixing(qd(d), float(tab[k]), True)
            self.idx.append(index)

    def disc(self, curve, zs=0.0):
        h = self.h[mkt.CURVES.index(curve)]
        if zs:
            t = ql.ZeroSpreadedTermStructure(h, ql.QuoteHandle(ql.SimpleQuote(zs)), ql.Continuous,
                                             ql.NoFrequency, ql.Actual365Fixed())
            t.enableExtrapolation()
            return ql.YieldTermStructureHandle(t)
        return h


def schedule(c, tenor):
    return ql.Schedule(qd(c["effective"]), qd(c["termination"]), ql.Period(tenor),
                       CAL[c["cal"]], BDC[c["bdc"]], BDC[c["bdc"]], ql.DateGeneration.Backward,
                       bool(c.get("eom", 0)))


def ql_value(c, qm, spot_quote, spot_date):
    """QuantLib value per unit of notional, in USD."""
    t = c["type"]
    if t == "FRN":
        b = ql.FloatingRateBond(0, 100.0, schedule(c, c["tenor"]), qm.idx[c["index"]],
                                DC[c["dc"]], BDC[c["bdc"]], mkt.INDICES[c["index"]]["fixing_days"],
                                [c.get("gear", 1.0)], [c["spread"]], [], [], False, 100.0,
                                qd(c["effective"]))
        b.setPricingEngine(ql.DiscountingBondEngine(qm.disc(c["disc"], c.get("zs", 0.0))))
        return b.NPV() / 100.0
    if t == "IRS":
        typ = ql.Swap.Payer if c["payer"] else ql.Swap.Receiver
        lag = c.get("payment_lag", 0)
        fs, vs = schedule(c, c["fixed_tenor"]), schedule(c, c["float_tenor"])
        if lag == 0:
            sw = ql.VanillaSwap(typ, 1.0, fs, c["fixed_rate"], DC[c["fixed_dc"]], vs,
                                qm.idx[c["index"]], c.get("spread", 0.0), DC[c["float_dc"]])
        else:
            fl = ql.FixedRateLeg(fs, DC[c["fixed_dc"]], [1.0], [c["fixed_rate"]], BDC[c["bdc"]],
                                 paymentCalendar=CAL[c["cal"]], paymentLag=lag)
            vl = ql.IborLeg([1.0], vs, qm.idx[c["index"]], DC[c["float_dc"]], BDC[c["bdc"]],
                            spreads=[c.get("spread", 0.0)], paymentCalendar=CAL[c["cal"]],
                            paymentLag=lag)
            sw = ql.Swap([fl, vl], [c["payer"], not c["payer"]])
        sw.setPricingEngine(ql.DiscountingSwapEngine(qm.disc(c["disc"])))
        return sw.NPV()
    if t == "FXFWD":
        # EUR received, USD paid: source = EUR, target = USD, spot = USD per EUR
        assert c["rec_ccy"] == "EUR" and c["pay_ccy"] == "USD"
        f = ql.FxForward(c["rec_amt"], ql.EURCurrency(), c["pay_amt"], ql.USDCurrency(),
                         qd(c["date"]), False, mkt.FX_SPOT_DAYS,
                         ql.JointCalendar(CAL["TARGET"], CAL["UnitedStates.Settlement"]))
        f.setPricingEngine(ql.DiscountingFxForwardEngine(qm.disc(c["rec_disc"]),
                                                         qm.disc(c["pay_disc"]),
                                                         ql.QuoteHandle(ql.SimpleQuote(spot_quote))))
        f.NPV()
        return f.npvTargetCurrency(), f.fairForwardRate()
    if t == "FXSWAP":
        tot = 0.0
        for d, a, b in ((c["near"], c["a_near"], c["b_near"]), (c["far"], c["a_far"], c["b_far"])):
            if d <= ql.Settings.instance().evaluationDate.serialNumber():
                continue
            if a > 0:
                f = ql.FxForward(a, ql.EURCurrency(), -b, ql.USDCurrency(), qd(d), False,
                                 mkt.FX_SPOT_DAYS, ql.JointCalendar(CAL["TARGET"], CAL["UnitedStates.Settlement"]))
            else:
                f = ql.FxForward(-a, ql.EURCurrency(), b, ql.USDCurrency(), qd(d), True,
                                 mkt.FX_SPOT_DAYS, ql.JointCalendar(CAL["TARGET"], CAL["UnitedStates.Settlement"]))
            f.setPricingEngine(ql.DiscountingFxForwardEngine(qm.disc(c["a_disc"]), qm.disc(c["b_disc"]),
                                                             ql.QuoteHandle(ql.SimpleQuote(spot_quote))))
            f.NPV()
            tot += f.npvTargetCurrency()
        return tot
    if t == "XCCY":
        r, p = c["rec"], c["pay"]
        ccy = {"USD": ql.USDCurrency(), "EUR": ql.EURCurrency()}
        sw = ql.ConstNotionalCrossCurrencyBasisSwap(
            p["nominal"], ccy[p["ccy"]], schedule(p, p["tenor"]), qm.idx[p["index"]],
            p.get("spread", 0.0), 1.0,
            r["nominal"], ccy[r["ccy"]], schedule(r, r["tenor"]), qm.idx[r["index"]],
            r.get("spread", 0.0), 1.0)
        assert r["ccy"] == "EUR" and p["ccy"] == "USD"
        eng = ql.DiscountingConstNotionalCrossCurrencySwapEngine(
            ql.USDCurrency(), qm.disc(p["disc"]), ql.EURCurrency(), qm.disc(r["disc"]),
            ql.QuoteHandle(ql.SimpleQuote(spot_quote)), None, ql.Date(), ql.Date(), qd(spot_date))
        sw.setPricingEngine(eng)
        return sw.NPV(), sw.fairRecSpread()
    raise ValueError(t)


# ----------------------------------------------------------------------------- contracts

def contracts():
    term5, term7, term10 = (sched.serial(2030, 1, 17), sched.serial(2032, 1, 17),
                            sched.serial(2035, 1, 17))
    usd = dict(cal="UnitedStates.Settlement", bdc="ModifiedFollowing", effective=EFF)
    out = {
        "FRN 5y USD3M+120bp, z 80bp": dict(type="FRN", ccy="USD", disc="USD.OIS", index=0,
                                            tenor="3M", dc="Actual360", spread=0.012, zs=0.008,
                                            termination=term5, **usd),
        "IRS 10y payer, single-curve": dict(type="IRS", ccy="USD", disc="USD.TERM3M", payer=True,
                                            fixed_rate=0.0435, fixed_tenor="6M",
                                            fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                            float_dc="Actual360", index=0, termination=term10, **usd),
        "IRS 10y receiver, dual-curve": dict(type="IRS", ccy="USD", disc="USD.OIS", payer=False,
                                             fixed_rate=0.0435, fixed_tenor="6M",
                                             fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                             float_dc="Actual360", index=0, spread=0.001,
                                             termination=term10, **usd),
        "IRS 7y payer, dual, pay lag 2": dict(type="IRS", ccy="USD", disc="USD.OIS", payer=True,
                                              fixed_rate=0.041, fixed_tenor="1Y",
                                              fixed_dc="Actual360", float_tenor="3M",
                                              float_dc="Actual360", index=0, payment_lag=2,
                                              termination=term7, **usd),
        "IRS 5y EUR receiver, dual (ESTR)": dict(type="IRS", ccy="EUR", disc="EUR.ESTR", payer=False,
                                                 fixed_rate=0.0275, fixed_tenor="1Y",
                                                 fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                                 float_dc="Actual360", index=1, termination=term5,
                                                 cal="TARGET", bdc="ModifiedFollowing", effective=EFF),
    }
    for basis in (False, True):
        out[f"FX fwd 2y EURUSD, {'with' if basis else 'no'} basis"] = dict(
            type="FXFWD", rec_ccy="EUR", rec_amt=1.0, pay_ccy="USD", pay_amt=1.105,
            rec_disc="EUR.USDcsa" if basis else "EUR.ESTR", pay_disc="USD.OIS",
            date=sched.serial(2027, 1, 19))
    out["FX swap 6m/2y EURUSD, basis"] = dict(
        type="FXSWAP", a_ccy="EUR", a_disc="EUR.USDcsa", b_ccy="USD", b_disc="USD.OIS",
        near=sched.serial(2025, 7, 17), far=sched.serial(2027, 1, 19),
        a_near=1.0, b_near=-1.092, a_far=-1.0, b_far=1.128)
    xc = dict(type="XCCY")
    xc["rec"] = dict(ccy="EUR", disc="EUR.USDcsa", index=1, tenor="3M", nominal=1.0,
                     spread=-0.0015, cal="TARGET", bdc="ModifiedFollowing", effective=EFF,
                     termination=term7)
    xc["pay"] = dict(ccy="USD", disc="USD.OIS", index=0, tenor="3M", nominal=S_SPOT,
                     spread=0.0, cal="UnitedStates.Settlement", bdc="ModifiedFollowing",
                     effective=EFF, termination=term7)
    out["XCCY 7y EUR3M-15bp vs USD3M"] = xc
    return out
