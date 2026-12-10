"""Write backends/schedule/dv01.json: the nested DV01 model as one neutral schedule (BACKEND-SPEC section 10).

The top level is the policy (the Actual Space, months 0 .. 24); `levels` holds the valuation item level (the
Valuation Space). Both come from the loop tool's schedules of models/dv01/{actual,valuation}_config.json, the same
in-memory structures that produce the C# loop and recursive forms (pilot/dv01.py).

    python3 backends/export_dv01.py [--shock-bp 25]

--shock-bp B writes schedule/dv01_{B}bp.json: the same model with the Reference shock_bp (the size of every
key-rate shock, 1 bp = 1e-4 in the pilot inputs) set to B basis points. Nothing else changes.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from looptool.export_schedule import export          # noqa: E402

MD = os.path.join(ROOT, "models", "dv01")
import argparse, tempfile                               # noqa: E402
_ap = argparse.ArgumentParser()
_ap.add_argument("--shock-bp", type=float, default=None)
_ap.add_argument("--no-stable-forms", action="store_true", help="the converter's stable forms off (looptool/stable_forms.py)")
ARGS = _ap.parse_args()
if not os.path.isfile(os.path.join(MD, "inputs", "results.json")):
    subprocess.run([sys.executable, os.path.join(MD, "make_inputs.py")], check=True)
BP = ARGS.shock_bp
NAME = "dv01" if BP is None else f"dv01_{BP:g}bp"
OUT = os.path.join(HERE, "schedule", f"{NAME}.json")


def cfg_path(level):
    """The level's configuration; for a variant, a copy beside it with shock_bp overridden."""
    p = os.path.join(MD, f"{level}_config.json")
    if BP is None:
        return p
    c = json.load(open(p))
    c["refs_override"] = {"shock_bp": {"kind": "float", "value": (BP * 1e-4).hex()}}
    q = os.path.join(MD, f".{level}_config_{NAME}.json")
    json.dump(c, open(q, "w"), indent=1)
    return q
rel = os.path.relpath(os.path.join(MD, "inputs"), os.path.dirname(OUT)).replace(os.sep, "/")
SF = False if ARGS.no_stable_forms else None
top = export(cfg_path("actual"), rel, SF)
val = export(cfg_path("valuation"), rel, SF)
rep = json.load(open(os.path.join(MD, "inputs", "report.json")))
months, keys = rep["months"], rep["keys"]
curves = [-1] + keys
for f in val["inputs"]["fields"]:
    if f["name"] in ("valuation_month", "shock"):
        f["role"] = "item_param"; f.pop("value", None)
    elif f["name"].startswith("imp_"):
        f["role"] = "import"; f.pop("shape", None)
val.pop("check", None)
top["model"] = NAME
if BP is not None:
    top["variant"] = {"shock_bp": BP * 1e-4, "basis_points": BP,
                      "changed": "only the Reference shock_bp (Market.price's bump and Market.affected's test): "
                                 f"1e-4 in the pilot inputs, {BP * 1e-4:g} here; it is a literal in mkt_price and "
                                 "mkt_affected of both levels. dv01 and cs01 stay raw differences of present values "
                                 "(not divided by the shock), as the model reports them",
                      "reference": "backends/reference/dv01_25bp_expected/ (the reference interpreter in float64; "
                                   "not from modelx)"}
top["inputs"]["timing_policies"] = 1050
top["check"] = {"script": "../reference/dv01_expected/check_outputs.py", "inputs_dir": "../../../round2/pilot-inputs",
                "tolerance_note": "the original references (round2/pilot-inputs); the checker is a copy with dv01 and cs01 "
                                  "within 1e-6 + 1e-7 relative instead of 1e-9 (the converter's stable forms and one-route "
                                  "CS01 move float64 dv01 by up to 2.8e-8 and cs01 by up to 9.6e-9 relative on twins1050)",
                "books": {"shipped": "policy n = shipped policy n (14)", "twins1050": "1,050 policies, policy n = shipped policy n mod 7"},
                "outputs": ["liability_pv.bin", "dv01.bin", "cs01.bin"]}
if BP is not None:                                      # its own references: the interpreter's, with a copy of the checker
    top["check"].update({"script": "../reference/dv01_25bp_expected/check_outputs.py",
                         "inputs_dir": "../reference/dv01_25bp_expected"}) if BP == 25 else None
top["levels"] = [{
    "name": "valuation", "scope": "policy", "params": ["valuation_month", "shock"],
    "items": [[m, k] for m in months for k in curves],
    "items_order": "close by close; within a close the base curve (shock -1) first, then the key-rate shocks 0 .. 11",
    "imports": [{"field": "imp_av_pp_open", "from_quantity": "av_pp_open"},
                {"field": "imp_credit_rate_open", "from_quantity": "credit_rate_open"},
                {"field": "imp_pols_if_open", "from_quantity": "pols_if_open"}],
    "import_month": "valuation_month + 1: the policy level's value of that quantity at that month",
    "results": {"liability_pv": "-(pv_acc at the item's last month, proj_len() - 1), or -0.0 when the item has no month "
                                "(proj_len() <= valuation_month + 1)",
                "cash_flow": "net_cf at each month of the item (used for the base curve only)"},
    "schedule": val,
}]
top["report"] = {
    "closes": months, "curves": curves, "keys": keys,
    "book_projection_end": "the largest proj_len() over the book's policies (the valuation level's horizon)",
    "liability_pv": "per policy i, close m, curve k: the valuation item (m, k)'s liability_pv",
    "base": "base[m] = sum over policies i in index order of liability_pv(i, m, -1), one accumulator from 0.0",
    "dv01": "dv01[m][k] = base[m] - (sum over i in index order of liability_pv(i, m, k), one accumulator from 0.0)",
    "cf": "cf[m][j] = sum over i of the base item (m, -1)'s net_cf at month m + 1 + j (0 past the item's months)",
    "cs01": "one route: cs01[m][k] = sum over j = 0 .. book_projection_end - m - 2, in order, of cf[m][j] * "
            "(mkt_price(m + 1, k, m + j + 2) - mkt_price(m + 1, -1, m + j + 2)), mkt_price being the valuation level's "
            "keyed function, each price in the build's precision, the difference and the sum in binary64. Equal in "
            "exact arithmetic to the model's base[m] + sum cf * mkt_price(k) (owner's decision after the precision "
            "study: no subtraction of present values from two routes)",
    "outputs": {"liability_pv.bin": "float64 [policies][closes][curves] row-major",
                "dv01.bin": "float64 [closes][keys] row-major", "cs01.bin": "float64 [closes][keys] row-major"},
    "note": "the model sums cs01's j terms with NumPy's dot (BLAS); a sequential sum is within the checker's tolerance",
}
top["source"] = ("generated by backends/export_dv01.py with looptool/export_schedule.py from models/dv01 "
                 "(the same schedules as the C# loop and recursive forms of pilot/dv01.py)")
sys.path.insert(0, os.path.join(HERE, "reference"))
from precision import annotate                          # noqa: E402
pf = os.path.join(MD, f"precision_{NAME}.json")         # the variant's proposed double set, if one is recorded
pj = json.load(open(pf)) if os.path.isfile(pf) else {"double": [], "evidence": "to be found by the platform agents"}
for S in (top, val):
    S["precision"] = {"double": pj["double"], "evidence": pj.get("evidence"), "builds": "as section 2a",
                      **{k: pj[k] for k in ("score", "margin_factor", "score_by_test", "margins", "definition") if k in pj}}
    annotate(S)
json.dump(top, open(OUT, "w", newline="\n"), indent=1)
print(f"{OUT}: policy level {top['counts']}; valuation level {val['counts']}, {len(top['levels'][0]['items'])} items per policy")
