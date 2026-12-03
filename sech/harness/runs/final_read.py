"""A model's final acceptance on ea86cae from the work files: values, check, sites, ir with (a) vs eb7fcc4 and (b)
vs the released text on ea86cae, and the change from its e23959e (or d4f15ac) figure."""
import json, sys
from pathlib import Path
H = Path(__import__("os").environ["SECH_WORK"])
m = lambda f: (lambda d: (d["a"]["per_projection"] + d["b"]["per_projection"]) / 2)(json.loads(Path(f).read_text()))
for M in sys.argv[1:]:
    o = [M]
    try:
        v = json.loads((H / f"tc2/{M}.values.json").read_text()); o.append(f"values {v['bit_identical']}/{v['compared']} {v['ok']}")
    except Exception as e: o.append(f"values ERR {e}")
    try:
        c = json.loads((H / f"tc2/w/{M}/check.json").read_text()); o.append(f"warn {c['translate_warnings']} strict {c['strict_exit']} live {c['compiled_equals_live']} pandas {c['pandas_calls_in_loop']}")
    except Exception as e: o.append(f"check ERR {e}")
    try: o.append("sites " + (H / f"tc2/{M}.sites.log").read_text().strip().splitlines()[-1])
    except Exception as e: o.append(f"sites ERR {e}")
    try:
        t = m(H / f"tc2/w/{M}/ir.json"); rel = m(H / f"tc2/rel/{M}/ir.json"); ref = m(H / f"w/{M}.released.reference/ir.json")
        prev = H / f"to/w/{M}/ir.json"
        p = m(prev) if prev.exists() else None
        o.append(f"ir {t:,.0f} (a) {t/ref:.4f} (b) {t/rel:.4f} rel {rel:,.0f}" + (f" vs e23959e {t/p-1:+.2%}" if p else ""))
    except Exception as e: o.append(f"ir ERR {e}")
    print(" | ".join(o))
