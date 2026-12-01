"""Risk against QuantLib: value(shocked) - value(base) for every shock of the kernel's set,
each shock rebuilt in QuantLib as a curve object (PiecewiseZeroSpreadedTermStructure for key
rates: linear spread between key dates, flat outside; ZeroSpreadedTermStructure for basis and
z-spread; a bumped quote for FX), plus the XCCY par basis and a no-look-ahead check.

usage: python tests/risk_oracle.py [--json results/risk_oracle.json]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

import xd
from xd import legbook, mkt, sched
import cases
import oracle


def ql_shocked(c, m, spot, j, lab, sh_def):
    """QuantLib value of contract c with shock j applied (same units as ql_value)."""
    typ, key, ccy, size = sh_def
    shift = {}
    spot_q = cases.S_SPOT
    c = dict(c)
    if typ == legbook.SH_KR:
        spreads = [size if k == key else 0.0 for k in range(len(mkt.KEYS))]
        for crv in range(len(mkt.CURVES)):
            if ccy < 0 or mkt.CRV_CCY[crv] == ccy:
                shift[crv] = (list(mkt.KEYS), spreads)
    elif typ == legbook.SH_BASIS:
        for crv in range(len(mkt.CURVES)):
            if mkt.CRV_BASIS[crv]:
                shift[crv] = size
    elif typ == legbook.SH_SPREAD:
        if c["type"] != "FRN":
            return None
        c["zs"] = c.get("zs", 0.0) + size
    elif typ == legbook.SH_FX:
        spot_q = cases.S_SPOT * (1.0 + size)
    qm = cases.QLMarket(m, shift)
    v = cases.ql_value(c, qm, spot_q, spot)
    return v[0] if isinstance(v, tuple) else v


def run():
    con = cases.contracts()
    names = list(con)
    book = legbook.prepare(list(con.values()))
    t1 = oracle.later_date(book, names)
    sh, lab = legbook.shocks()
    defs = list(zip(np.asarray(sh.sh_type) if hasattr(sh, "sh_type") else [], [], [], []))
    # shock definitions in Python (the compiled Shocks hides its arrays)
    defs = []
    for name in lab:
        if name.startswith("KR"):
            k = [f"KR{x:g}y" for x in mkt.KEYS].index(name.split(".")[0])
            defs.append((legbook.SH_KR, k, mkt.CCYS.index(name.split(".")[1]), 1e-4))
        elif name == "basis":
            defs.append((legbook.SH_BASIS, -1, -1, 1e-4))
        elif name == "spread":
            defs.append((legbook.SH_SPREAD, -1, -1, 1e-4))
        else:
            defs.append((legbook.SH_FX, -1, mkt.CCYS.index(name.split(".")[1]), 0.01))
    rows = []
    for label, as_of, z in (("t0", cases.T0, cases.zeros_at(cases.T0)),
                            ("t1", t1, cases.zeros_at(t1, 0.0030, -0.0020))):
        m, spot = cases.make_market(as_of, z)
        lv, lk, pv, pk = legbook.value_risk(book, m, sh)
        for p, name in enumerate(names):
            c = con[name]
            legs = book.pk_leg[book.pk_lo[p]:book.pk_lo[p + 1]]
            ccys = set(int(book.a["lg_ccy"][l]) for l in legs)
            single = len(ccys) == 1
            qb = cases.ql_value(c, cases.QLMarket(m), cases.S_SPOT, spot)
            qb = qb[0] if isinstance(qb, tuple) else qb
            for j, sl in enumerate(lab):
                if single and defs[j][0] == legbook.SH_FX:
                    continue
                mine = float(lk[legs, j].sum()) if single else pk[p, j]
                qs = ql_shocked(c, m, spot, j, sl, defs[j])
                if qs is None:
                    q = 0.0
                else:
                    q = qs - qb
                rows.append(dict(date=label, instrument=name, shock=sl, kernel=mine, ql=q,
                                 abs_diff=abs(mine - q),
                                 rel_delta=abs(mine - q) / abs(q) if abs(q) > 1e-14 else 0.0))
    return rows, book, con, names, t1


def par_basis(book_c, con, name, as_of_market, spot):
    """XCCY par spread on the EUR leg: V is linear in the spread, so two kernel values fix it."""
    import copy
    c0 = copy.deepcopy(con[name])
    c1 = copy.deepcopy(c0)
    c1["rec"]["spread"] += 1e-4
    b = legbook.prepare([c0, c1])
    _, _, pv, _ = legbook.value_risk(b, as_of_market, do_risk=False)
    s = c0["rec"]["spread"] - pv[0] * 1e-4 / (pv[1] - pv[0])
    q = cases.ql_value(c0, cases.QLMarket(as_of_market), cases.S_SPOT, spot)[1]
    return s, q


def no_look_ahead(book, t1):
    """Value at t1 must not change when fixings after t1 are added to the history."""
    z = cases.zeros_at(t1, 0.0030, -0.0020)
    m_cut, spot = cases.make_market(t1, z)
    m_full, _ = cases.make_market(t1, z, last_fixing=t1 + 800)
    # the full history also carries different (bogus) values after t1
    m_full.fixings.table[:, t1 - m_full.fixings.base + 1:] += 0.05
    a = legbook.value_risk(book, m_cut)
    b = legbook.value_risk(book, m_full)
    return max(float(np.abs(x - y).max()) for x, y in zip(a, b))


def main():
    rows, book, con, names, t1 = run()
    print(f"kernel={xd.KERNEL}")
    worst = {}
    for r in rows:
        k = (r["date"], r["instrument"])
        worst[k] = max(worst.get(k, 0.0), r["abs_diff"])
    for (d, n), w in worst.items():
        nz = [r for r in rows if r["date"] == d and r["instrument"] == n and abs(r["ql"]) > 0]
        rel = max((r["rel_delta"] for r in nz), default=0.0)
        print(f"{d:3s} {n:36s} shocks={len(nz):2d} worst |diff|/unit {w:9.2e}  worst rel to delta {rel:9.2e}")
    m0, spot0 = cases.make_market(cases.T0, cases.zeros_at(cases.T0))
    s, q = par_basis(book, con, "XCCY 7y EUR3M-15bp vs USD3M", m0, spot0)
    print(f"XCCY par basis t0: kernel {s:.15f} QuantLib fairRecSpread {q:.15f} diff {abs(s - q):.2e}")
    nla = no_look_ahead(book, t1)
    print(f"no-look-ahead: max |value/risk change| with later fixings added = {nla:.1e}")
    out = dict(kernel=xd.KERNEL, rows=rows, par_basis=dict(kernel=s, ql=q), no_look_ahead=nla)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
