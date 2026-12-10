"""Print Part 1 tables from out/part1_<model>.json (sorted by injected error)."""
import json, sys, os
m = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
r = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"part1_{m}.json")))
f = lambda x, k: f"{x[k]:.1e}" if x else "-"
if m.startswith("dv01"):
    print("liability_pv:", r["liability_pv"])
    rows = sorted(r["cells"].items(), key=lambda kv: -(kv[1]["diff_total"] or {}).get("rel_median", 0) if kv[1]["diff_total"] else 0)
    print(f"{'variable':28s} {'inj lvl med':>11s} {'tot lvl med':>11s} {'tot lvl max':>11s} {'lvl/diff':>9s} {'diff inj med':>12s} {'diff tot med':>12s} {'diff tot p90':>12s} {'shared':>7s}")
    for nm, c in rows[:n]:
        print(f"{nm:28s} {f(c['level_injected'],'rel_median'):>11s} {f(c['level_total'],'rel_median'):>11s} {f(c['level_total'],'rel_max'):>11s} "
              f"{(c['level_over_diff_median'] or 0):9.0f} {f(c['diff_injected'],'rel_median'):>12s} {f(c['diff_total'],'rel_median'):>12s} {f(c['diff_total'],'rel_p90'):>12s} {c['bitwise_shared_f32']:7.2f}")
else:
    rows = list(r["cells"].items()) + [("fn:" + k, v) for k, v in r["functions"].items()]
    rows.sort(key=lambda kv: -((kv[1]["injected"] or {}).get("rel_median", 0)))
    print(f"{'variable':28s} {'inj med':>8s} {'inj max':>8s} {'tot med':>8s} {'tot p90':>8s} {'tot max':>8s} {'tot/ofmax':>9s} {'tot@end':>8s} {'book tot':>8s}")
    for nm, c in rows[:n]:
        print(f"{nm:28s} {f(c['injected'],'rel_median'):>8s} {f(c['injected'],'rel_max'):>8s} {f(c['total'],'rel_median'):>8s} {f(c['total'],'rel_p90'):>8s} {f(c['total'],'rel_max'):>8s} {f(c['total'],'of_policy_max'):>9s} {f(c['total'],'rel_at_last_month_max'):>8s} {c.get('book_total_rel_max', float('nan')):8.1e}")
