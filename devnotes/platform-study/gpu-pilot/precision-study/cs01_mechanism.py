"""CS01 by bump and revalue in the report: why all-single fails at 1 bp. Decomposes the error of the base PV used by
cs01 (shipped book, close -1): the float32 accumulator inside the loop against the same float32 terms summed in
float64 in the report.   python3 cs01_mechanism.py -> out/cs01_mechanism.json"""
import json, os, sys, pickle
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import runlib as R, xinterp as X
out = {}
for model in ("dv01", "dv01_25bp"):
    S, idir = R.load_schedule(model)
    r = {}
    for prec in ("f64", "f32"):
        res = R.run_dv01(S, idir, {"prec": prec}, book="shipped", closes=[-1])
        V = R.make(S["levels"][0]["schedule"], idir, {"prec": prec})
        st = X.XPolicy(); st.err = 0; st.tr = None; st.comp = {}
        price = V.c_keyed["mkt_price"]
        cf = res["cf"][0]; bpe = res["bpe"]
        rep_base = -sum(cf[j] * float(price(st, 0, {"as_of": 0, "sh": -1, "maturity_month": j + 1})) for j in range(bpe))
        r[prec] = {"loop_base": float(res["liability_pv"][:, 0, 0].sum()), "report_base": rep_base,
                   "gross": float(np.abs(res["liability_pv"][:, 0, 0]).sum()),
                   "cs01_total": float(res["cs01"][0].sum()), "dv01_total": float(res["dv01"][0].sum())}
    a, b = r["f32"], r["f64"]
    out[model] = {"runs": r,
                  "book_pv_rel_err_f32": abs(a["loop_base"] - b["loop_base"]) / abs(b["loop_base"]),
                  "loop_minus_report_base_f32_rel_to_pv": abs(a["loop_base"] - a["report_base"]) / abs(b["loop_base"]),
                  "loop_minus_report_base_f64_rel_to_pv": abs(b["loop_base"] - b["report_base"]) / abs(b["loop_base"]),
                  "cs01_over_pv": b["cs01_total"] / abs(b["loop_base"]), "dv01_over_pv": b["dv01_total"] / abs(b["loop_base"]),
                  "cs01_total_rel_err_f32": abs(a["cs01_total"] - b["cs01_total"]) / abs(b["cs01_total"]),
                  "policies_gross_over_book_pv": b["gross"] / abs(b["loop_base"])}
json.dump(out, open(os.path.join(HERE, "out", "cs01_mechanism.json"), "w"), indent=1)
print(json.dumps({k: {a: b for a, b in v.items() if a != "runs"} for k, v in out.items()}, indent=1))

# decomposition of the total CS01 error at 1 bp (shipped, close -1) into its sources
S, idir = R.load_schedule("dv01")
runs, prices = {}, {}
for prec in ("f64", "f32"):
    runs[prec] = R.run_dv01(S, idir, {"prec": prec}, book="shipped", closes=[-1])
    V = R.make(S["levels"][0]["schedule"], idir, {"prec": prec})
    st = X.XPolicy(); st.err = 0; st.tr = None; st.comp = {}
    pr = V.c_keyed["mkt_price"]; bpe = runs[prec]["bpe"]
    prices[prec] = np.array([[float(pr(st, 0, {"as_of": 0, "sh": k, "maturity_month": j + 1})) for j in range(bpe)]
                             for k in range(-1, 12)])
cf = {p: np.array(runs[p]["cf"][0][:bpe]) for p in runs}
base = {p: runs[p]["liability_pv"][:, 0, 0].sum() for p in runs}
def cs(b, c, P): return sum(b + float(np.dot(c, P[k])) for k in range(1, 13))
ref = cs(base["f64"], cf["f64"], prices["f64"])
dec = {"total_cs01_f64": ref,
       "all_f32": cs(base["f32"], cf["f32"], prices["f32"]) / ref - 1,
       "only_base_f32 (loop accumulator + cash flows of base)": cs(base["f32"], cf["f64"], prices["f64"]) / ref - 1,
       "only_cash_flows_f32": cs(base["f64"], cf["f32"], prices["f64"]) / ref - 1,
       "only_prices_f32": cs(base["f64"], cf["f64"], prices["f32"]) / ref - 1,
       "base_and_cash_flows_f32 (prices f64)": cs(base["f32"], cf["f32"], prices["f64"]) / ref - 1,
       "report_base_consistent (sum cf*(Pk-Pb)), all f32": sum(float(np.dot(cf["f32"], prices["f32"][k] - prices["f32"][0])) for k in range(1, 13)) / ref - 1,
       "base price f32 vs f64, rel max": float(np.abs(prices["f32"][0] / prices["f64"][0] - 1).max()),
       "shocked price f32 vs f64, rel max": float(np.abs(prices["f32"][1:] / prices["f64"][1:] - 1).max()),
       "price difference Pk-Pb f32, rel err median": float(np.median(np.abs((prices["f32"][1:] - prices["f32"][0]) / (prices["f64"][1:] - prices["f64"][0]) - 1)[prices["f64"][1:] != prices["f64"][0]]))}
out["cs01_1bp_decomposition"] = dec
json.dump(out, open(os.path.join(HERE, "out", "cs01_mechanism.json"), "w"), indent=1)
print(json.dumps(dec, indent=1))
