"""Check-time summary of the precision tests: every test's worst value and its ratio to the limit, per model,
variant and form.   python3 tools/summarise_precision.py RESULTS_DIR  (reads precision_<form>_<model>_<prec>[_book].json)"""
import glob, json, os, sys

R = sys.argv[1]
rows = []
for f in sorted(glob.glob(os.path.join(R, "precision_*.json"))):
    name = os.path.basename(f)[len("precision_"):-5]
    d = json.load(open(f))
    worst_ratio = 0.0
    cells = []
    for k, v in d["tests"].items():
        if "limit" not in v:                                   # (iv) discrete: counts
            n = v.get("differing cell values", 0) + v.get("differing discrete quantities", 0)
            cells.append(f"{k.split(',')[0]}: {n} differ")
            continue
        w = v.get("worst", v.get("worst rel", v.get("worst (of policy max)")))
        w = float(w)
        ratio = w / v["limit"]
        worst_ratio = max(worst_ratio, ratio)
        cells.append(f"{k}: {w:.2e} ({ratio:.2f} of limit){'' if v['pass'] else ' FAIL'}")
    rows.append((name, d.get("pass"), worst_ratio, cells))
for name, ok, wr, cells in rows:
    print(f"## {name}: {'PASS' if ok else 'FAIL'}, worst ratio to limit {wr:.2f}")
    for c in cells:
        print("   ", c)
