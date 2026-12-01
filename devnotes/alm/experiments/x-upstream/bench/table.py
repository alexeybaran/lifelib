"""Compact table of a rerun directory (or several): kernel comparison and run.py results."""
import json, pathlib, sys, collections, statistics

dirs = [pathlib.Path(p) for p in sys.argv[1:]]
order = ["rel", "bp", "bpboth", "base"]
k = {}
runs = collections.defaultdict(list)
for d in dirs:
    for f in d.glob("kernel_*.json"):
        k.setdefault(f.stem[7:], []).append(json.loads(f.read_text()))
    for f in d.glob("run_*.json"):
        lab = f.stem[4:].rsplit("_r", 1)[0]
        s = json.loads(f.read_text())
        runs[lab].append(s)
if k:
    print("A. npv(b) for all bonds of one (scen_id, t): compiled model vs batch kernel, same process (us per bond-point, min over repeats)")
    print(f"{'build':8s} {'bond-pts':>9s} {'bit-equal':>15s} {'model':>7s} {'kernel':>7s} {'ratio':>6s} {'k.memo':>7s} {'k.cont*':>7s} {'ns/live flow':>12s} {'load':>5s}")
    for lab in order:
        for r in k.get(lab, []):
            a = r["agreement"]
            m = r["model_npv_us_per_bp"]["min"]; kk = r["kernel_us_per_bp"]["min"]
            print(f"{lab:8s} {r['bond_points']:9d} {a['equal']:>7d}/{a['equal']+a['different']:<7d} {m:7.2f} {kk:7.2f} {m/kk:6.1f} "
                  f"{r['kernel_mode1_spread_memo_us_per_bp']['min']:7.2f} {r['kernel_mode2_cont_spread_us_per_bp']['min']:7.2f} "
                  f"{r['kernel_ns_per_live_flow']['min']:12.1f} {r['loadavg'][0]:5.1f}")
    print("  * k.cont = continuous additive spread, NOT the model's convention; max rel diff:",
          {lab: f"{k[lab][0]['agreement_other_modes']['2']['max_rel']:.2g}" for lab in order if lab in k})
if runs:
    print("\nB. run.py (upstream driver), scenario 1 only, us per bond-point of the 'valuation' stage (min over runs)")
    print(f"{'config':18s} {'n':>2s} {'bond-pts':>9s} {'us/bp':>7s} {'incl.write':>10s} {'Legs s':>7s} {'us/bond legs':>12s} {'peakRSS MB':>10s}")
    for lab in sorted(runs, key=lambda x: (x.split('_')[-1], order.index(x.split('_')[0]) if x.split('_')[0] in order else 9)):
        S = runs[lab]
        us = min(s["valuation"]["us_per_bond_point"] for s in S)
        usw = min(s["valuation"]["us_per_bond_point_incl_writing"] for s in S)
        legs = min(s["stages"]["inputs, Legs, limits"] for s in S)
        c = S[0]["counts"]
        print(f"{lab:18s} {len(S):2d} {c['bond_points']:9d} {us:7.1f} {usw:10.1f} {legs:7.2f} {1e6*legs/c['bonds']:12.0f} "
              f"{max(s['memory']['peak'] for s in S)/2**20:10.0f}")
