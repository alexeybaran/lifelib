"""Check-time comparison: data-prep's fields against the old prepared inputs folder the schedule names.
    python3 tools/cmp_data.py MODEL PREPARED_DIR [OLD_DIR]      (dv01: OLD_DIR defaults to models/dv01/inputs)"""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m, new = sys.argv[1], sys.argv[2]
S = json.load(open(os.path.join(HERE, "..", "schedule", f"{m}.json")))
old = sys.argv[3] if len(sys.argv) > 3 else os.path.normpath(os.path.join(HERE, "..", "schedule", S["inputs"]["dir"]))
fields = {f["name"]: f for f in S["inputs"]["fields"]}
for lv in S.get("levels", []):
    fields.update({f["name"]: f for f in lv["schedule"]["inputs"]["fields"]})
meta = json.load(open(os.path.join(old, "data.json")))
kv = dict(l.split() for l in open(os.path.join(new, "data.kv")) if l.strip())
n = same = bits = 0
worst = 0.0
bad = []
for nm, f in sorted(fields.items()):
    if f["role"] not in ("scalar", "policy", "table"):
        continue
    n += 1
    dt = "<i8" if f["dtype"] == "i64" else "<f8"
    if f["role"] == "scalar":
        a, b = int(kv["data_" + nm]), int(meta[nm]["value"])
        d = abs(a - b)
        bits += a == b
    else:
        po = os.path.join(old, "data", nm + ".bin")
        if not os.path.exists(po):
            po = os.path.join(old, nm + ".bin")
        a = np.fromfile(os.path.join(new, "data", nm + ".bin"), dt)
        b = np.fromfile(po, "<i8" if meta[nm]["dtype"] == "int64" else "<f8")
        if a.size != b.size:
            bad.append(f"{nm}: size {a.size} against {b.size}")
            continue
        x, y = a.astype("f8"), b.astype("f8")
        both_nan = np.isnan(x) & np.isnan(y)
        diff = np.where(both_nan, 0.0, np.abs(x - y))
        d = float(np.nan_to_num(diff, nan=np.inf).max()) if a.size else 0.0
        if d == 0 and a.tobytes() == b.astype(a.dtype).tobytes():
            bits += 1
    worst = max(worst, d)
    if d == 0:
        same += 1
    else:
        bad.append(f"{nm}: max abs difference {d:.3e}")
print(json.dumps({"model": m, "fields": n, "identical": same, "bit_identical": bits, "max_abs_difference": worst, "differing": bad}))
