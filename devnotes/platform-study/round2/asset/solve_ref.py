"""Round 2: the reference funding solve for the pilot's asset task, with the project's plain-Python step (w6ref.run):
bisection on the opening amount b in [0.80, 1.30] x base, 40 halvings, for value after month 599 = 0.
Adds the result to OUT_DIR/meta.json. Usage: /root/.venv-alm/bin/python solve_ref.py N OUT_DIR"""
import json, sys
sys.path.insert(0, "/home/user/lifelib/devnotes/alm/experiments/m2/w6")
import numpy as np
import nenv  # noqa: F401
import ref, w6alm, w6ref
n = int(sys.argv[1]); OUT = sys.argv[2]
path, spec, S, mis, info = ref.setup(n); refs, tb = w6alm.path_arrays(path, spec, S); w6alm.fill(tb, 1)
refs["gnet"] = np.where(refs["gnet"] == (1 << 30), -1, refs["gnet"])
b0 = refs["ratio"] * refs["liab0"]; lo, hi = 0.80 * b0, 1.30 * b0; trace = []
for _ in range(40):
    mid = 0.5 * (lo + hi); v = w6ref.run(refs, tb, mid)["months"][-1]["value"]; trace.append([mid.hex(), v.hex()])
    if v < 0.0: lo = mid
    else: hi = mid
ans = 0.5 * (lo + hi)
meta = json.load(open(OUT + "/meta.json"))
meta["solve"] = dict(rule="bisection, 40 halvings, lo = 0.80*b0, hi = 1.30*b0, b0 = ratio*liab0; mid = 0.5*(lo+hi); if value(599) at mid < 0: lo = mid else hi = mid; answer 0.5*(lo+hi)",
                     answer=ans, answer_hex=ans.hex(), trace_hex=trace)
json.dump(meta, open(OUT + "/meta.json", "w"), indent=1); print("solve answer", repr(ans))
