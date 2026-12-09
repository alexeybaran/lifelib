"""Round 2: the pilot's change task C1 on the DV01 model, and its reference result.

The change (a monthly rider charge on the account value, inside the account-value roll-forward), applied to the
formulas of BOTH Actual and Valuation:
  + Reference  rider_charge_rate = 0.003
  + Cell       rider_charge_pp(t) = 0.0 if not is_active(t) else rider_charge_rate / 12.0 * av_pp_at(t, BEF_INV)
  + Cell       rider_charges(t)   = 0.0 if not is_active(t) else rider_charge_pp(t) * pols_if(t)
  ~ av_pp(t)          the charge is deducted before interest:  (opening + prem_to_av_pp(t) - wd_pp(t) - rider_charge_pp(t)) * (1.0 + credit_rate_mth(t))
  ~ contract_net_cf(t) (the contract's net cash flow, which net_cf returns): + rider_charges(t)
The reference report is computed by the round-2 Julia translation of the changed formulas (gen_dv01.py); that
translation equals live modelx bit for bit on the unchanged model (3.4 million values), but the changed model was
not run in live modelx here. PILOT-EVALUATION.md has the evaluator confirm it with live modelx.
Usage: python make_change_reference.py PACK_DIR WORK_DIR JULIA_EXE"""
import json, os, shutil, subprocess, sys
import numpy as np
PACK, WORK, JULIA = sys.argv[1:4]; HERE = os.path.dirname(os.path.abspath(__file__))
shutil.rmtree(WORK, ignore_errors=True); shutil.copytree(PACK, WORK)
F = json.load(open(WORK + "/formulas.json")); T = json.load(open(WORK + "/types.json")); R = json.load(open(WORK + "/refs.json"))
R["refs"]["rider_charge_rate"] = dict(kind="float", value=(0.003).hex())
NEW = {"rider_charge_pp": "def rider_charge_pp(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_rate / 12.0 * av_pp_at(t, BEF_INV)\n",
       "rider_charges": "def rider_charges(t):\n    if not is_active(t):\n        return 0.0\n    return rider_charge_pp(t) * pols_if(t)\n"}
for sp in ("Actual", "Valuation"):
    a = "(opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))"; assert F[sp]["av_pp"].count(a) == 1
    F[sp]["av_pp"] = F[sp]["av_pp"].replace(a, "(opening + prem_to_av_pp(t) - wd_pp(t) - rider_charge_pp(t)) * (1.0 + credit_rate_mth(t))")
    b = "- premium_taxes(t)"; assert F[sp]["contract_net_cf"].count(b) == 1
    F[sp]["contract_net_cf"] = F[sp]["contract_net_cf"].replace(b, "- premium_taxes(t) + rider_charges(t)")
    for c, src in NEW.items():
        F[sp][c] = src; T["types"][sp][c] = ["float"]; T["argkinds"][sp][c] = ["int"]; T["ranges"][sp][c] = T["ranges"][sp]["av_pp"]
for f, o in (("formulas.json", F), ("types.json", T), ("refs.json", R)): json.dump(o, open(f"{WORK}/{f}", "w"), indent=1)
subprocess.run([sys.executable, HERE + "/gen_dv01.py", WORK, WORK + "/formulas.json", WORK + "/changed.jl"], check=True, stdout=subprocess.DEVNULL)
env = dict(os.environ, DV01_OUT=WORK + "/out")
subprocess.run([JULIA, "-t", "1", HERE + "/run_dv01.jl", WORK + "/changed.jl", WORK, "nocheck", "1"], check=True, env=env, stdout=subprocess.DEVNULL)
dv = np.fromfile(WORK + "/out.dv01.bin").reshape(3, 12); cs = np.fromfile(WORK + "/out.cs01.bin").reshape(3, 12)
base = json.load(open(PACK + "/report.json"))
out = dict(change="see PILOT-BRIEF.md task C1", provenance="round-2 Julia translation of the changed formulas; not run in live modelx",
           dv01=dv.tolist(), cs01=cs.tolist(), dv01_hex=[[x.hex() for x in r] for r in dv], cs01_hex=[[x.hex() for x in r] for r in cs],
           dv01_total=float(dv.sum()), cs01_total=float(cs.sum()), unchanged_dv01_total=base["dv01_total"])
json.dump(out, open(PACK + "/expected_change_C1.json", "w"), indent=1)
print("changed model: dv01_total", out["dv01_total"], "cs01_total", out["cs01_total"], "(unchanged", base["dv01_total"], ")")
