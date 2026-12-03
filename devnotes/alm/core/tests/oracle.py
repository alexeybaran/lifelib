"""Oracle parity of every instrument family (QuantLib 1.44) on the integrated market, at t0 and
at a later node with fixings observed, plus the risk-route check (analytic kernel columns
against revaluation on shocked contexts, and QuantLib on the shocked nodes).

QuantLib builds its own schedules, coupons and fixing dates; it shares with the kernel only
contract terms, curve nodes (dates, continuous zero rates; ZeroCurve, Linear), the FX quote
and the fixing table.  usage: python tests/oracle.py [--json out.json]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (str(HERE.parent), str(HERE)):
    if _p not in sys.path:
        sys.path.append(_p)
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402
import QuantLib as ql  # noqa: E402

from almcore import marketlib as mkl, scenariolib as scl  # noqa: E402
from almcore.assetlib import books, risk, sched  # noqa: E402
import oracle_set as os_  # noqa: E402

LATER = 25            # node 25 = 2027-01-31
EFF = sched.serial(2025, 1, 17)
CAL = {"TARGET": ql.TARGET(), "UnitedStates.Settlement": ql.UnitedStates(ql.UnitedStates.Settlement)}
DC = {"Actual360": ql.Actual360(), "Actual365Fixed": ql.Actual365Fixed(),
      "Thirty360.BondBasis": ql.Thirty360(ql.Thirty360.BondBasis)}
BDC = {"ModifiedFollowing": ql.ModifiedFollowing, "Following": ql.Following}
ROLE = {r.name: i for i, r in enumerate(os_.ROLES)}


def qd(s):
    return ql.Date(int(s))


def contracts():
    term = lambda y: sched.serial(2025 + y, 1, 17)  # noqa: E731
    usd = dict(cal="UnitedStates.Settlement", bdc="ModifiedFollowing", effective=EFF)
    eur = dict(cal="TARGET", bdc="ModifiedFollowing", effective=EFF)
    bond = dict(type="BOND", ccy="USD", disc="USD.OIS", tenor="6M", dc="Thirty360.BondBasis",
                coupon=0.045, zs=0.006, termination=term(10), **usd)
    out = {
        "BOND 10y USD, z 60bp": bond,
        "BOND 7y USD on A.CORP spread role": dict(type="BOND", ccy="USD", disc="A.CORP.USD",
                                                   tenor="6M", dc="Thirty360.BondBasis",
                                                   coupon=0.05, zs=0.0, termination=term(7), **usd),
        "BOND 7y EUR (USD CSA curve), z 40bp": dict(type="BOND", ccy="EUR", disc="EUR.USDcsa",
                                                    tenor="1Y", dc="Thirty360.BondBasis",
                                                    coupon=0.032, zs=0.004, termination=term(7), **eur),
        "FRN 5y USD3M+120bp, z 80bp": dict(type="FRN", ccy="USD", disc="USD.OIS", index="USD3M",
                                            tenor="3M", dc="Actual360", spread=0.012, zs=0.008,
                                            termination=term(5), **usd),
        "IRS 10y payer, single-curve": dict(type="IRS", ccy="USD", disc="USD.IDX3M", payer=True,
                                            fixed_rate=0.0435, fixed_tenor="6M",
                                            fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                            float_dc="Actual360", index="USD3M", termination=term(10), **usd),
        "IRS 10y receiver, dual-curve": dict(type="IRS", ccy="USD", disc="USD.OIS", payer=False,
                                             fixed_rate=0.0435, fixed_tenor="6M",
                                             fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                             float_dc="Actual360", index="USD3M", spread=0.001,
                                             termination=term(10), **usd),
        "IRS 7y payer, pay lag 2": dict(type="IRS", ccy="USD", disc="USD.OIS", payer=True,
                                        fixed_rate=0.041, fixed_tenor="1Y", fixed_dc="Actual360",
                                        float_tenor="3M", float_dc="Actual360", index="USD3M",
                                        payment_lag=2, termination=term(7), **usd),
        "IRS 5y EUR receiver": dict(type="IRS", ccy="EUR", disc="EUR.OIS", payer=False,
                                    fixed_rate=0.0275, fixed_tenor="1Y",
                                    fixed_dc="Thirty360.BondBasis", float_tenor="3M",
                                    float_dc="Actual360", index="EUR3M", termination=term(5), **eur),
        "FX fwd 3y EURUSD, basis": dict(type="FXFWD", rec_ccy="EUR", rec_amt=1.0, pay_ccy="USD",
                                        pay_amt=1.105, rec_disc="EUR.USDcsa", pay_disc="USD.OIS",
                                        date=sched.serial(2028, 1, 19)),
    }
    xc = dict(type="XCCY")
    xc["rec"] = dict(ccy="EUR", disc="EUR.USDcsa", index="EUR3M", tenor="3M", nominal=1.0,
                     spread=-0.0015, termination=term(7), **eur)
    xc["pay"] = dict(ccy="USD", disc="USD.OIS", index="USD3M", tenor="3M", nominal=os_.S_SPOT,
                     spread=0.0, termination=term(7), **usd)
    out["XCCY 7y EUR3M-15bp vs USD3M"] = xc
    sw = dict(type="IRS", ccy="USD", disc="USD.OIS", payer=True, fixed_rate=0.045,
              fixed_tenor="6M", fixed_dc="Thirty360.BondBasis", float_tenor="3M",
              float_dc="Actual360", index="USD3M", termination=term(10), **usd)
    out["PKG asset swap: BOND 10y + payer IRS"] = dict(type="PKG", parts=[(bond, 1.0), (sw, 1.0)],
                                                       netting_set="CPTY1")
    eb = out["BOND 7y EUR (USD CSA curve), z 40bp"]
    es = dict(type="IRS", ccy="EUR", disc="EUR.USDcsa", payer=True, fixed_rate=0.032,
              fixed_tenor="1Y", fixed_dc="Thirty360.BondBasis", float_tenor="3M",
              float_dc="Actual360", index="EUR3M", termination=term(7), **eur)
    out["PKG hedged EUR bond: BOND + EUR IRS + XCCY"] = dict(
        type="PKG", parts=[(eb, 1.0), (es, 1.0), (xc, 1.0)], netting_set="CPTY1")
    return out


class QLMarket:
    def __init__(self, ctx, info):
        ql.Settings.instance().evaluationDate = qd(ctx.date)
        ql.IborCoupon.createAtParCoupons()
        dates = [qd(ctx.date + int(g)) for g in os_.GRID_DAYS]
        z = np.asarray(ctx.zero)
        self.h = {}
        for c, r in enumerate(info.roles):
            if r.kind == 'spread':
                continue
            curve = ql.ZeroCurve(dates, [float(x) for x in z[c]], ql.Actual365Fixed(),
                                 ql.NullCalendar(), ql.Linear(), ql.Continuous)
            curve.enableExtrapolation()
            self.h[r.name] = ql.YieldTermStructureHandle(curve)
        for c, r in enumerate(info.roles):
            if r.kind == 'spread':
                sp = ql.PiecewiseZeroSpreadedTermStructure(
                    self.h[r.base], [ql.QuoteHandle(ql.SimpleQuote(float(x))) for x in z[c]],
                    dates, ql.Continuous, ql.NoFrequency, ql.Actual365Fixed())
                sp.enableExtrapolation()
                self.h[r.name] = ql.YieldTermStructureHandle(sp)
        self.idx = {}
        fix = ctx.fix
        for i, ix in enumerate(os_.INDICES):
            ccy = ql.USDCurrency() if ix.ccy == 'USD' else ql.EURCurrency()
            index = ql.IborIndex(ix.name + "x", ql.Period(ix.months, ql.Months), ix.fixing_days,
                                 ccy, CAL[ix.cal], BDC[ix.bdc], ix.eom, DC[ix.dc],
                                 self.h[ix.role])
            index.clearFixings()
            for k in range(ctx.fix_n):
                d = ctx.fix_base + k
                if index.isValidFixingDate(qd(d)):
                    index.addFixing(qd(d), float(fix[i, k]), True)
            self.idx[ix.name] = index
        self.spot = ctx.date + ctx.spot_day
        self.quote = float(np.asarray(ctx.fxq)[1])

    def disc(self, name, zs=0.0):
        h = self.h[name]
        if zs:
            t = ql.ZeroSpreadedTermStructure(h, ql.QuoteHandle(ql.SimpleQuote(zs)), ql.Continuous,
                                             ql.NoFrequency, ql.Actual365Fixed())
            t.enableExtrapolation()
            return ql.YieldTermStructureHandle(t)
        return h

    def to_usd(self, disc):
        """Value today in USD of 1 EUR today on curve ``disc`` (spot parity)."""
        sd = qd(self.spot)
        return self.quote * self.h['USD.OIS'].discount(sd) / self.h[disc].discount(sd)


def schedule(c, tenor):
    return ql.Schedule(qd(c["effective"]), qd(c["termination"]), ql.Period(tenor),
                       CAL[c["cal"]], BDC[c["bdc"]], BDC[c["bdc"]], ql.DateGeneration.Backward,
                       bool(c.get("eom", 0)))


def ql_value(c, qm):
    """QuantLib value per unit, in USD."""
    t = c["type"]
    if t == "PKG":
        return sum(r * ql_value(part, qm) for part, r in c["parts"])
    if t == "BOND":
        b = ql.FixedRateBond(0, 100.0, schedule(c, c["tenor"]), [c["coupon"]], DC[c["dc"]],
                             BDC[c["bdc"]], 100.0, qd(c["effective"]))
        b.setPricingEngine(ql.DiscountingBondEngine(qm.disc(c["disc"], c.get("zs", 0.0))))
        v = b.NPV() / 100.0
        return v if c["ccy"] == "USD" else v * qm.to_usd(c["disc"])
    if t == "FRN":
        ix = [i for i in os_.INDICES if i.name == c["index"]][0]
        b = ql.FloatingRateBond(0, 100.0, schedule(c, c["tenor"]), qm.idx[c["index"]],
                                DC[c["dc"]], BDC[c["bdc"]], ix.fixing_days, [c.get("gear", 1.0)],
                                [c["spread"]], [], [], False, 100.0, qd(c["effective"]))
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
        v = sw.NPV()
        return v if c["ccy"] == "USD" else v * qm.to_usd(c["disc"])
    if t == "FXFWD":
        f = ql.FxForward(c["rec_amt"], ql.EURCurrency(), c["pay_amt"], ql.USDCurrency(),
                         qd(c["date"]), False, 2, ql.JointCalendar(CAL["TARGET"], CAL["UnitedStates.Settlement"]))
        f.setPricingEngine(ql.DiscountingFxForwardEngine(qm.disc(c["rec_disc"]), qm.disc(c["pay_disc"]),
                                                         ql.QuoteHandle(ql.SimpleQuote(qm.quote))))
        return f.npvTargetCurrency()
    if t == "XCCY":
        r, p = c["rec"], c["pay"]
        sw = ql.ConstNotionalCrossCurrencyBasisSwap(
            p["nominal"], ql.USDCurrency(), schedule(p, p["tenor"]), qm.idx[p["index"]],
            p.get("spread", 0.0), 1.0,
            r["nominal"], ql.EURCurrency(), schedule(r, r["tenor"]), qm.idx[r["index"]],
            r.get("spread", 0.0), 1.0)
        eng = ql.DiscountingConstNotionalCrossCurrencySwapEngine(
            ql.USDCurrency(), qm.disc(p["disc"]), ql.EURCurrency(), qm.disc(r["disc"]),
            ql.QuoteHandle(ql.SimpleQuote(qm.quote)), None, ql.Date(), ql.Date(), qd(qm.spot))
        sw.setPricingEngine(eng)
        return sw.NPV()
    raise ValueError(t)


def risk_shocks(info):
    out = [mkl.Shock('keyrate', 1e-4, key=j, ccy=c) for c in ('USD', 'EUR') for j in range(5)]
    out += [mkl.Shock('parallel', 1e-4, ccy='USD'), mkl.Shock('basis', 1e-4),
            mkl.Shock('spread', 1e-4, bucket='A.CORP'), mkl.Shock('fx', 0.01, ccy='EUR')]
    return out


def run():
    sset, info, path, fix, labels = os_.setup()
    con = contracts()
    names = list(con)
    book = books.prepare(list(con.values()), labels)
    shocks = risk_shocks(info)
    rows, rrows = [], []
    for label, node in (("t0", 0), ("later", LATER)):
        ctx = mkl.make_context(info, path, node, None, fix=fix)
        u = risk.values(book, ctx)
        qm = QLMarket(ctx, info)
        for p, name in enumerate(names):
            q = ql_value(con[name], qm)
            legs = book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]]
            gross = float(np.abs(u.lv[legs]).sum())
            rows.append(dict(date=label, node_date=sched.iso(ctx.date), instrument=name,
                             kernel=float(u.pv[p]), ql=float(q), abs_diff=abs(float(u.pv[p]) - q),
                             rel_gross=abs(float(u.pv[p]) - q) / gross))
        # risk: analytic route vs shocked contexts vs QuantLib on shocked nodes
        ctxs = {j: mkl.make_context(info, path, node, s, fix=fix) for j, s in enumerate(shocks)}
        ua = risk.value_risk(book, ctx, risk.RiskPlan(shocks, info))
        uc = risk.value_risk(book, ctx, risk.RiskPlan(shocks, info, force_context=True),
                             shocked=lambda j: ctxs[j])
        for j, s in enumerate(shocks):
            qmj = QLMarket(ctxs[j], info) if j in (2, 7) else None
            for p, name in enumerate(names):
                d = abs(ua.pk[p, j] - uc.pk[p, j])
                qd_ = None
                if qmj is not None:
                    qd_ = abs((ql_value(con[name], qmj) - ql_value(con[name], qm)) - ua.pk[p, j])
                rrows.append(dict(date=label, shock=s.name() + (f'.{s.ccy}' if s.ccy else ''),
                                  instrument=name, analytic=float(ua.pk[p, j]),
                                  context=float(uc.pk[p, j]), abs_diff=float(d),
                                  ql_abs_diff=qd_))
    return rows, rrows


def main():
    import almcore.assetlib.legkern as lk
    rows, rrows = run()
    print(f"kernel module: {lk.__file__}")
    print(f"{'date':6s} {'instrument':44s} {'kernel':>19s} {'QuantLib':>19s} {'|diff|':>9s} {'rel':>9s}")
    for r in rows:
        print(f"{r['date']:6s} {r['instrument']:44s} {r['kernel']:19.15f} {r['ql']:19.15f} "
              f"{r['abs_diff']:9.2e} {r['rel_gross']:9.2e}")
    print("worst |diff| per unit (values):", f"{max(r['abs_diff'] for r in rows):.2e}")
    print("worst |analytic - context| (risk):", f"{max(r['abs_diff'] for r in rrows):.2e}")
    qq = [r['ql_abs_diff'] for r in rrows if r['ql_abs_diff'] is not None]
    print("worst |QuantLib - analytic| (risk, kr5y.USD and kr5y.EUR):", f"{max(qq):.2e}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(
            json.dumps(dict(values=rows, risk=rrows), indent=1))
    sched.save_cache()
    return rows, rrows


if __name__ == "__main__":
    main()
