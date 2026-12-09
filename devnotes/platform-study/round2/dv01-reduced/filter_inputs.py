"""Pilot (reduced scope): drop from types.json, data.json/data/ and refs.json what no kept formula reads.
Usage: python filter_inputs.py DV01_DIR"""
import ast, json, os, sys
D = sys.argv[1]
f = json.load(open(f"{D}/formulas.json"))
names, data_attrs = set(), set()
for sp in ("Actual", "Valuation", "Market"):
    for src in f[sp].values():
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.Name): names.add(n.id)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data": data_attrs.add(n.attr)
t = json.load(open(f"{D}/types.json"))
for key in ("types", "argkinds", "ranges"):
    t[key] = {sp: {c: v for c, v in t[key][sp].items() if c in f[sp]} for sp in t[key]}
json.dump(t, open(f"{D}/types.json", "w"), indent=0)
meta = json.load(open(f"{D}/data.json"))
for k in list(meta):
    if k not in data_attrs:
        meta.pop(k)
        if os.path.exists(f"{D}/data/{k}.bin"): os.remove(f"{D}/data/{k}.bin")
json.dump(meta, open(f"{D}/data.json", "w"), indent=1)
r = json.load(open(f"{D}/refs.json"))
r["refs"] = {k: v for k, v in r["refs"].items() if k in names}
json.dump(r, open(f"{D}/refs.json", "w"), indent=1)
print("data kept", len(meta), "; refs kept", len(r["refs"]), "; cells", {sp: len(f[sp]) for sp in ("Actual", "Valuation", "Market")})
