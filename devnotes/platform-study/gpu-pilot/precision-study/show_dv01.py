"""Print DV01 experiment results (owner's new target: total DV01 and total CS01 at the first close, 0.5%)."""
import json, sys, os
H = os.path.dirname(os.path.abspath(__file__))
for g in sys.argv[1:]:
    r = json.load(open(os.path.join(H, "out", f"exp_{g}.json")))
    print(f"== {g}: {'variant':34s} {'book':9s} {'DV01 tot rel':>12s} {'CS01 tot rel':>12s} {'CS01 refm rel':>13s} {'score':>6s} {'KRD worst/tot':>13s} {'cs01 key worst':>14s}")
    for nm, x in sorted(r.items(), key=lambda kv: kv[1].get("score", 9)):
        if "error" in x: print(nm, "ERROR"); continue
        for b, y in x["books"].items():
            p, c = y["plain"], y["cs01_reformulated"]
            print(f"   {nm:34s} {b:9s} {p['total_dv01_rel']:12.2e} {p['total_cs01_rel']:12.2e} {c['total_cs01_rel']:13.2e} {p['score']:6.3f} {p['krd_worst_of_total']:13.2e} {p['cs01_key_worst_rel']:14.2e}")
