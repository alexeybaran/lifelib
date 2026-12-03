"""Per-model final table: values, check, three ir figures and two ratios. Translate-only models (identical generated
sources on ea86cae) take their d4f15ac/e23959e work dirs."""
import json, sys
from pathlib import Path
H = Path(__import__("os").environ["SECH_WORK"])
TO = {"MYGA_US_SEC", "VUL_US_SEC", "IP_UK_SEC", "Term_US_SEC"}
pp = lambda f: (lambda d: (d["a"]["per_projection"] + d["b"]["per_projection"]) / 2)(json.loads(Path(f).read_text()))
out = {}
for M in sys.argv[1:]:
    relbase = "tc" if M in TO else "tc2"
    hb = next(d for d in ("tc3", "tc2", "tc") if (H/d/"w"/M/"ir.json").exists() and (H/d/f"{M}.values.json").exists())
    vals, chk, hi, rel = H/hb/f"{M}.values.json", H/hb/"w"/M/"check.json", H/hb/"w"/M/"ir.json", H/relbase/"rel"/M/"ir.json"
    r = {"route": "translate-only" if hb == "tc" else "full", "dir": hb}
    try:
        v = json.loads(vals.read_text()); r["values"] = [v["bit_identical"], v["compared"], v["ok"]]
    except Exception as e: r["values"] = f"ERR {e}"
    try:
        c = json.loads(chk.read_text()); r["check"] = [c["translate_warnings"], c["strict_exit"], c["compiled_equals_live"], c["pandas_calls_in_loop"]]
    except Exception as e: r["check"] = f"ERR {e}"
    try:
        t, rl, rf = pp(hi), pp(rel), pp(H/f"w/{M}.released.reference/ir.json")
        r["ir"] = {"tables_ea": t, "released_ea": rl, "released_eb": rf, "a": t/rf, "b": t/rl}
    except Exception as e: r["ir"] = f"ERR {e}"
    out[M] = r
    i = r["ir"]
    print(M, r["route"], r["values"], r["check"], f"{i['tables_ea']:,.0f} {i['released_ea']:,.0f} {i['released_eb']:,.0f} a {i['a']:.4f} b {i['b']:.4f}" if isinstance(i, dict) else i)
if len(sys.argv) > 1:
    Path(H/"final/table.json").write_text(json.dumps(out, indent=1))
