import os, sys, glob, hashlib, json
BACK = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends")
sys.path.insert(0, f"{BACK}/runner")
import run_platforms as RP
def dig(d): return {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in glob.glob(f"{d}/*.bin")}
res = {}
for m in ("myga", "ulsg", "va", "dv01"):
    s = RP.sched(m)
    for w in (8, 16):
        b = "twins1050" if m == "dv01" else "100000"
        o = os.path.expanduser(f"~/c1/out/s3/{m}-{b}-{w}-f64"); om = os.path.expanduser(f"~/c1/out/main/{m}-{b}-{w}-f64")
        c = RP.verify_dv01(s, b, o, "f64") if m == "dv01" else RP.verify(s, RP.Refs(s), b, o, "f64")
        same = dig(o) == dig(om)
        res[f"{m} {b} {w}w"] = {"pass": c.get("pass"), "identical_to_main": same}
        print(f"s3 {m} {b} {w} workers: pass={c.get('pass')} identical-to-main={same}")
json.dump(res, open(f"{BACK}/cpp-item1/checks-s3-scaling.json", "w"), indent=1)
