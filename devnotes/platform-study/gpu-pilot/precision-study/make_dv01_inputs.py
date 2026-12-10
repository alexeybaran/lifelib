"""Build models/dv01/inputs/: the DV01 model's pilot inputs (round2/pilot-inputs/dv01, unchanged) arranged as one
prepared-inputs folder per the loop tool's conventions, for the two item levels it schedules (Actual: the policy;
Valuation: a valuation item). Adds, without changing any value:
  data/esg_P.bin      the ESG discount prices ESG.P_t_T_path(i, j, 1), float64 [41, 601] column-major (esg_P.bin)
  valuation_month, shock: integer scalars, the Valuation item's parameters (set per item at run time)
  imp_av_pp_open, imp_credit_rate_open, imp_pols_if_open: float64 [P] per policy, the three Actual values a
                      Valuation item imports at month valuation_month + 1 (filled at run time)
  results_actual.json, results_valuation.json: the levels' outputs (quantities, T) for the tool
    python3 models/dv01/make_inputs.py
"""
import json, os, shutil

HERE = '/home/user/lifelib/devnotes/platform-study/gpu-pilot/models/dv01'
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "..", "round2", "pilot-inputs", "dv01"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dv01-inputs')
os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
for f in ("formulas.json", "refs.json", "types.json", "report.json", "expected_twins1050.json", "reduce.py"):
    shutil.copy(os.path.join(SRC, f), os.path.join(OUT, f))
for f in os.listdir(os.path.join(SRC, "data")):
    shutil.copy(os.path.join(SRC, "data", f), os.path.join(OUT, "data", f))
shutil.copy(os.path.join(SRC, "esg_P.bin"), os.path.join(OUT, "data", "esg_P.bin"))
meta = json.load(open(os.path.join(SRC, "data.json")))
P = meta["policy_count"]["shape"][0]
meta["esg_P"] = {"kind": "array", "dtype": "float64", "shape": [41, 601]}
meta["valuation_month"] = {"kind": "scalar", "value": -1}
meta["shock"] = {"kind": "scalar", "value": -1}
for nm in ("imp_av_pp_open", "imp_credit_rate_open", "imp_pols_if_open"):
    meta[nm] = {"kind": "array", "dtype": "float64", "shape": [P]}
    open(os.path.join(OUT, "data", nm + ".bin"), "wb").write(b"\0" * 8 * P)
json.dump(meta, open(os.path.join(OUT, "data.json"), "w"), indent=1)
rep = json.load(open(os.path.join(SRC, "report.json")))
months = rep["months"]
common = {"points": P, "timing_policies": 1050, "months": months, "keys": rep["keys"], "scen": rep["scen"]}
json.dump({**common, "T": max(months) + 2, "quantities": ["av_pp_open", "credit_rate_open", "pols_if_open"]},
          open(os.path.join(OUT, "results.json"), "w"), indent=1)        # for the runtime (Data reads its points)
json.dump({**common, "T": max(months) + 2, "quantities": ["av_pp_open", "credit_rate_open", "pols_if_open"]},
          open(os.path.join(OUT, "results_actual.json"), "w"), indent=1)
json.dump({**common, "T": 600, "quantities": ["net_cf", "pv_acc"]},
          open(os.path.join(OUT, "results_valuation.json"), "w"), indent=1)
print(f"{OUT}: P = {P}, closes {months}, keys {len(rep['keys'])}")
