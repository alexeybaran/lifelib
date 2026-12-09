"""Round 2 change test: compare the compiled (modelx-cython) VA model with the live-modelx dump, cell by cell, for
the cells the change added or altered and for net_cf; and time net_cf. Usage: python check_compiled.py BUILD_DIR DUMP_DIR"""
import json, sys, time
import numpy as np
sys.setrecursionlimit(20000); sys.path.insert(0, sys.argv[1]); dump = sys.argv[2]
from VA_US_SEC_nomx_cy import mx_model as model
P = model.Projection; n = len(model.Data.model_point_table())
cells = ["net_cf", "charge_income", "charge_pp_due", "maint_fee_pp_due", "fee_eeb_pp_due", "fee_eeb_pp", "fees_eeb", "av_pp", "charge_scale"]
tot = eq = 0
for c in cells:
    try: r = np.fromfile(f"{dump}/ref/{c}.bin").reshape(-1, 5)
    except FileNotFoundError: print("  no live reference for", c); continue
    for i in range(n):
        sp = P[i]; rows = r[r[:, 0] == i]; f = getattr(sp, c)
        v = np.array([f(int(t)) for t in rows[:, 1]])
        tot += len(v); eq += int((v == rows[:, 4]).sum())
    for i in range(n): del P[i]
print(f"compiled against live modelx: {eq} of {tot} values of {len(cells)} cells bit-equal")
