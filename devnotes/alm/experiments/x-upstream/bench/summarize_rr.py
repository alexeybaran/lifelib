"""Summarize the interleaved round-robin runs (results/runs/rr_<build>_<cfg>_round<k>) and the full-grid runs."""
import json, pathlib, statistics, collections, re
RES = pathlib.Path(__file__).resolve().parents[1] / "results" / "runs"
g = collections.defaultdict(list)
for d in sorted(RES.glob("rr_*")) + sorted(RES.glob("full_*")):
    f = d / "r1" / "run_summary.json"
    m = re.match(r"rr_(\w+?)_(b\d+_l\d)_round\d+", d.name) or re.match(r"full_(\w+?)_(b\d+_t121_l1)", d.name)
    if not f.exists():
        g[(m.group(2), m.group(1))].append(None); continue
    s = json.loads(f.read_text())
    load = float((d / "r1" / "uptime_before.txt").read_text().split("load average:")[1].split(",")[0])
    g[(m.group(2), m.group(1))].append((s["valuation"]["us_per_bond_point"], s["valuation"]["us_per_bond_point_incl_writing"],
                                      s["memory"]["peak"] / 2**20, s["stages"]["inputs, Legs, limits"],
                                      s["stages"]["curve pre-flight"], s["total_seconds"], load, s["counts"]))
out = {}
for (cfg, b), v in sorted(g.items()):
    ok = [x for x in v if x]
    if not ok:
        print(cfg, b, "FAILED"); continue
    us = [x[0] for x in ok]
    row = dict(n=len(ok), failed=len(v) - len(ok), us_min=min(us), us_med=statistics.median(us),
               us_incl_write_min=min(x[1] for x in ok), peak_rss_mb=max(x[2] for x in ok),
               legs_s_min=min(x[3] for x in ok), preflight_s_min=min(x[4] for x in ok), total_s_min=min(x[5] for x in ok),
               load_min=min(x[6] for x in ok), load_max=max(x[6] for x in ok), counts=ok[0][7])
    out[f"{cfg}/{b}"] = row
    print(f"{cfg:16s} {b:7s} n={row['n']} us/bp min {row['us_min']:.1f} med {row['us_med']:.1f} incl.write {row['us_incl_write_min']:.1f} "
          f"RSS {row['peak_rss_mb']:.0f}MB legs {row['legs_s_min']:.2f}s preflight {row['preflight_s_min']:.2f}s total {row['total_s_min']:.1f}s load {row['load_min']:.1f}-{row['load_max']:.1f}")
(RES.parent / "roundrobin_summary.json").write_text(json.dumps(out, indent=1))
