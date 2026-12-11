import json, os, re, sys
import numpy as np
R = os.path.expanduser("~/ctest/results/C/myga")
BK = os.path.expanduser("~/ctest/lifelib/devnotes/platform-study/gpu-pilot/backends")
s = json.load(open(f"{BK}/schedule/myga.json"))
print("schedule keys:", list(s))
print("error fields in spec:", [l for l in open(f"{BK}/BACKEND-SPEC.md") if "err_cell" in l or "cell_id" in l][:8])
for k in ("cell_ids", "cells_by_id", "err_cells"):
    if k in s: print(k, str(s[k])[:300])
mc = [c["name"] for c in s["month"]["cells"]]
print("month cell 0:", mc[0], "| expense_year_load at", mc.index("expense_year_load") if "expense_year_load" in mc else None)
print("constants 0:", s["constants"][0]["name"] if s.get("constants") else None)
for f in sorted(os.listdir(R)):
    if f.endswith(".json") and f[-7:-5] in ("64", "32") and ("lr" in f or "gr" in f):
        d = json.load(open(f"{R}/{f}"))
        js = d.get("json") or {}
        e = {k: v for k, v in js.items() if "err" in k.lower() or "flag" in k.lower()}
        print(f"== {f}: {json.dumps(e)[:700]}")
        txt = (d.get("stderr") or "") + (d.get("stdout_tail") or "")
        lines = [l for l in txt.splitlines() if re.search(r"err|flag|div|polic", l, re.I) and not l.startswith("{")]
        for l in lines[:6]: print("   msg:", l[:300])
# outputs of the failing policies (interpreter)
P, T = s["inputs"]["points"], s["inputs"]["T"]; Q = s["quantities"]
a = np.fromfile(f"{R}/interp-shipped/myga_results.bin").reshape(P, len(Q), T)
names = [q if isinstance(q, str) else q.get("name") for q in Q]
for p in (8, 9):
    e = a[p, names.index("expenses")]; n = a[p, names.index("net_cf")]
    print(f"policy {p}: expenses first months {e[:4]}, nonfinite {int((~np.isfinite(e)).sum())}; net_cf {n[:3]}; all-zero quantities {[names[q] for q in range(len(Q)) if not a[p,q].any()][:20]}")
b = np.fromfile(os.path.expanduser("~/ctest/results/A/myga/interp-shipped/myga_results.bin")).reshape(P, len(Q), T)
diffp = [p for p in range(P) if not np.array_equal(a[p], b[p])]
print("policies whose outputs differ between A and C:", diffp)
