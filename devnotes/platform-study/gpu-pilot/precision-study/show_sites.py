"""Rank single-site experiments: only variable X computed in float32 (its own body: inputs rounded to float32, every
operation float32), everything else float64. The score is the largest worst/limit of the model's tests."""
import json, sys, os
H = os.path.dirname(os.path.abspath(__file__))
g = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 15
r = json.load(open(os.path.join(H, "out", f"exp_{g}.json")))
rows = sorted(((k[7:], v) for k, v in r.items() if "error" not in v), key=lambda kv: -kv[1]["score"])
for nm, v in rows[:n]:
    if "books" in v:
        b = v["books"]["shipped"]["plain"]; c = v["books"]["shipped"]["cs01_reformulated"]
        print(f"{nm:28s} score {v['score']:.3g}  DV01 tot {b['total_dv01_rel']:.2e}  CS01 tot {b['total_cs01_rel']:.2e}  CS01 refm {c['total_cs01_rel']:.2e}")
    else:
        print(f"{nm:28s} score {v['score']:.3g}  binding {v['binding']}  at {v['tests'][v['binding']]['at']}")
