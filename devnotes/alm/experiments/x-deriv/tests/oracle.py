"""H13: leg books + packages against QuantLib, at t0 and at a later date with fixings.

usage: python tests/oracle.py [--json results/oracle.json]
Prints value per unit of notional (kernel vs QuantLib), the absolute difference per unit and
the difference relative to the gross PV of the instrument's legs (sum of |leg PV|)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

import xd
from xd import legbook, mkt, sched
import cases


def later_date(book, names):
    """A later valuation date that is the fixing date of a USD3M coupon (fixing on as_of)."""
    k = list(names).index("IRS 10y receiver, dual-curve")
    leg = book.pk_leg[book.pk_lo[k] + 1]
    lo = book.a["lg_lo"][leg]
    return int(book.a["cf_fix"][lo + 5])


def run(par_coupons=True):
    con = cases.contracts()
    names = list(con)
    for c in con.values():
        c["par_coupons"] = par_coupons
    book = legbook.prepare(list(con.values()))
    t1 = later_date(book, names)
    rows = []
    for label, as_of, z in (("t0", cases.T0, cases.zeros_at(cases.T0)),
                            ("t1", t1, cases.zeros_at(t1, 0.0030, -0.0020))):
        m, spot = cases.make_market(as_of, z)
        sh, lab = legbook.shocks()
        lv, lk, pv, pk = legbook.value_risk(book, m, sh)
        qm = cases.QLMarket(m)
        if not par_coupons:
            import QuantLib as ql
            ql.IborCoupon.createIndexedCoupons()
        for p, name in enumerate(names):
            c = con[name]
            legs = book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]]
            ccys = set(int(book.a["lg_ccy"][l]) for l in legs)
            fx = m.fx_today[list(ccys)[0]] if len(ccys) == 1 else 1.0
            mine = float(lv[legs].sum()) if len(ccys) == 1 else pv[p]
            q = cases.ql_value(c, qm, cases.S_SPOT, spot)
            extra = {}
            if isinstance(q, tuple):
                q, aux = q
                if c["type"] == "FXFWD":
                    extra["fwd_ql"] = aux
                if c["type"] == "XCCY":
                    extra["par_spread_ql"] = aux
            gross = float(np.abs(lv[legs] * m.fx_today[book.a["lg_ccy"][legs]]).sum()) / fx
            nfix = int(sum(((book.a["cf_kind"][book.a["lg_lo"][l]:book.a["lg_lo"][l + 1]] == 1)
                            & (book.a["cf_fix"][book.a["lg_lo"][l]:book.a["lg_lo"][l + 1]] <= as_of)
                            & (book.a["cf_pay"][book.a["lg_lo"][l]:book.a["lg_lo"][l + 1]] > as_of)).sum()
                           for l in legs))
            rows.append(dict(date=label, as_of=sched.iso(as_of), instrument=name, kernel=mine, ql=q,
                             abs_diff=abs(mine - q), rel_gross=abs(mine - q) / gross,
                             gross=gross, fixed_coupons_live=nfix, **extra))
    return rows, book


def main():
    out = {"kernel": xd.KERNEL, "par": None, "indexed": None}
    for mode in ("par", "indexed"):
        rows, book = run(mode == "par")
        out[mode] = rows
        print(f"\n== IborCoupon {mode} coupons, kernel={xd.KERNEL}")
        print(f"{'date':4s} {'instrument':36s} {'kernel':>20s} {'QuantLib':>20s} {'|diff|/unit':>10s} {'rel gross':>10s} fixed")
        for r in rows:
            print(f"{r['date']:4s} {r['instrument']:36s} {r['kernel']:20.15f} {r['ql']:20.15f} "
                  f"{r['abs_diff']:10.2e} {r['rel_gross']:10.2e} {r['fixed_coupons_live']}")
            for k in ("fwd_kernel", "par_spread_ql"):
                if k in r:
                    pass
        worst = max(r["abs_diff"] for r in rows)
        print("worst |diff| per unit:", f"{worst:.2e}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
