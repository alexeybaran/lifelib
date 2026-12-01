"""Portfolio run (X-DERIV items 4-5): two mandates on one path with a stress month.

usage: python portfolio/run.py [--json results/portfolio.json]
Variant 'no_buffer': cash floor 0; variant 'buffer': at each decision the floor is the
linear estimate of the margin call under a +150bp parallel move (netting-set key-rate risk)."""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import numpy as np

import model
import replay
from path import Path as PathT


def summarise(name, path, s, rows, wall):
    T = path.T
    ts = path.stress_month
    st = rows[ts]
    labels = {}
    for d, b in s.books(T - 1).items():
        for p, c in enumerate(b.contracts):
            labels[f"{d}:{p}"] = c.get("label", c["type"])
    log = model.trade_log(s, path)
    rep = replay.compare(log, scale=max(abs(r["value"]) for r in rows))
    ids = dict(
        cash=max(max(abs(x) for x in r["id_cash"]) for r in rows),
        value=max(abs(r["id_value"]) for r in rows),
        parts=max(abs(r["id_parts"]) for r in rows),
        collateral=max(abs(r["id_coll"]) for r in rows))
    bal = max(abs(r["value"]) for r in rows)
    pre = rows[ts - 1]
    dec_before = max(t for t in range(ts) if (t + 1) % 12 == 0)
    out = dict(
        variant=name, months=T, wall_s=wall, identities_abs=ids,
        identities_rel_balance={k: v / bal for k, v in ids.items()},
        replay=dict((k, v) for k, v in rep.items() if k not in ("replay_cash", "model_cash")),
        stress=dict(
            month=ts, as_of=st["as_of"], margin_call=-st["vm"], vm_by_ns=st["vm_ns"],
            usd_cash_before=pre["cash_usd"], usd_liquidity_pre=st["usd_liq_pre"],
            forced_sales_units=st["sold"], sales={labels[k]: v for k, v in st["sales"].items()},
            fx_delta_before=pre["fx_delta"], fx_delta_after=st["fx_delta"],
            liability_value_change=st["liab_value"] - pre["liab_value"],
            value_change=st["value"] - pre["value"],
            buffer_floor_at_last_decision=float(s.floor(dec_before)),
            stressed_vm_estimate_at_last_decision=float(s.stressed_vm(dec_before)),
            needed_buffer=max(0.0, -st["usd_liq_pre"])),
        decisions={r["t"]: dict(floor=float(s.floor(r["t"])), bond_units=float(s.bond_units(r["t"])),
                                swap_units=[float(x) for x in s.rebalance(r["t"])["swap_units"]],
                                par=s.rebalance(r["t"])["par"], cost=float(s.rebalance(r["t"])["cost"]),
                                sales={labels[k]: v for k, v in r["sales"].items()})
                   for r in rows if r["decision"]},
        totals=dict(fx_conversions=sum(1 for r in rows if r["conv_eur"] != 0.0),
                    eur_converted=sum(-r["conv_eur"] for r in rows),
                    costs=sum(r["cost"] for r in rows),
                    months_with_sales=sum(1 for r in rows if r["sold"] > 0),
                    min_cash_usd=min(r["cash_usd"] for r in rows),
                    max_abs_fx_delta=max(abs(r["fx_delta"]) for r in rows),
                    final_value=rows[-1]["value"], final_liab=rows[-1]["liab_value"]),
        maturities={labels[f"0:{p}"]: int(np.searchsorted([path.as_of(t) for t in range(T)],
                                                         int(s.cohort(0).pk_last_pay[p])))
                    for p in range(s.cohort(0).npkg)},
        rows=rows)
    return out


def main():
    t0 = time.perf_counter()
    path = PathT(T=72)
    t_path = time.perf_counter() - t0
    res = dict(path_build_s=t_path, variants={})
    for name, bm in (("no_buffer", 0.0), ("buffer", 1.0)):
        m, s, rows, wall = model.run(path, buffer_mult=bm)
        r = summarise(name, path, s, rows, wall)
        res["variants"][name] = r
        st = r["stress"]
        print(f"== {name}: {r['months']} months, model run {wall:.2f} s (path + instrument prep {t_path:.2f} s)")
        print(f"   identities (max abs, balance ~{max(abs(x['value']) for x in rows):.0f}): " +
              ", ".join(f"{k} {v:.1e}" for k, v in r["identities_abs"].items()))
        print(f"   replay: cash {r['replay']['cash_rel']:.1e}, units {r['replay']['units_rel']:.1e}, "
              f"collateral {r['replay']['coll_rel']:.1e} -> {'ok' if r['replay']['ok'] else 'FAIL'}")
        print(f"   stress month {st['month']}: margin call {st['margin_call']:.3f} (by netting set "
              f"{[round(-x, 3) for x in st['vm_by_ns']]}), USD liquidity before sales {st['usd_liquidity_pre']:.3f}, "
              f"forced sales {st['forced_sales_units']:.3f} units: {st['sales']}")
        print(f"   buffer floor at last decision {st['buffer_floor_at_last_decision']:.3f}; stressed-VM estimate "
              f"{st['stressed_vm_estimate_at_last_decision']:.3f}; buffer needed in the stress month {st['needed_buffer']:.3f}")
        print(f"   opening packages mature in month: {r['maturities']}")
        print(f"   FX delta (1% EUR) before/after stress: {st['fx_delta_before']:.4f} / {st['fx_delta_after']:.4f}; "
              f"conversions {r['totals']['fx_conversions']}, costs {r['totals']['costs']:.3f}, "
              f"months with sales {r['totals']['months_with_sales']}, min USD cash {r['totals']['min_cash_usd']:.4f}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
