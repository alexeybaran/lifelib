"""Summarize results/runs/*/r*/run_summary.json into a table (min / median over runs) and check output identity."""
import json, pathlib, statistics, sys, collections
RES = pathlib.Path(__file__).resolve().parents[1] / "results" / "runs"
rows = []
shas = collections.defaultdict(dict)
for lab in sorted(RES.iterdir()):
    runs = sorted(lab.glob("r*/run_summary.json"))
    if not runs:
        rows.append((lab.name, "FAILED", (lab / "r1" / "stdout.txt").read_text()[-300:] if (lab / "r1" / "stdout.txt").exists() else ""))
        continue
    S = [json.loads(p.read_text()) for p in runs]
    us = [s["valuation"]["us_per_bond_point"] for s in S]
    usw = [s["valuation"]["us_per_bond_point_incl_writing"] for s in S]
    rss = [s["memory"]["peak"] / 2**20 for s in S]
    setup = [s["stages"]["inputs, Legs, limits"] for s in S]
    cfo = [s["stages"]["cash-flow outputs"] for s in S]
    pre = [s["stages"]["curve pre-flight"] for s in S]
    loads = [float(p.parent.joinpath("uptime_before.txt").read_text().split("load average:")[1].split(",")[0]) for p in runs]
    c = S[0]["counts"]
    rows.append((lab.name, f"{c['bonds']}x{c['scenarios']}x{c['times']} items={c['items']} flows={c['flows']} L{S[0]['output_level']}",
                 f"n={len(S)} us/bp min {min(us):.1f} med {statistics.median(us):.1f} | incl.write {min(usw):.1f} | setup(inputs,Legs) {min(setup):.2f}s cf-out {min(cfo):.2f}s preflight {min(pre):.2f}s | peakRSS {max(rss):.0f}MB | load1 {min(loads):.1f}-{max(loads):.1f}"))
    key = (S[0]["inputs"], S[0]["output_level"])
    for p in runs:
        f = p.parent / "sha256.txt"
        if f.exists():
            shas[key][f"{lab.name}/{p.parent.name}"] = f.read_text()
for r in rows:
    print(" | ".join(r))
print("\nOutput identity (byte-identical CSVs) per (inputs, level):")
for key, d in shas.items():
    vals = set(d.values())
    print(pathlib.Path(key[0]).name, "L%d" % key[1], "identical" if len(vals) == 1 else f"{len(vals)} DISTINCT", "over", len(d), "runs:", ", ".join(sorted({k.split('/')[0] for k in d})))
