"""The runner's f64 checks on a build of the .NET loop form: shipped and timing (DV01: shipped and twins1050), 1
worker; and, as information, whether the outputs are byte-identical to the main back end's build (REF build dir).
Usage: checks.py BUILD [REF_BUILD] [prec]"""
import json, os, sys, hashlib, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as CM                                    # noqa: E402
sys.path.insert(0, os.path.join(CM.BACK, "runner"))
import run_platforms as RP                              # noqa: E402
build = sys.argv[1]; ref = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
prec = sys.argv[3] if len(sys.argv) > 3 else "f64"
def dig(d): return {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in glob.glob(f"{d}/*.bin")}
res = {}
for m in ("myga", "ulsg", "va", "dv01"):
    s = RP.sched(m)
    for b in (["shipped", "twins1050"] if m == "dv01" else ["shipped", "timing"]):
        r = CM.run(build, m, b, 1, prec, 0)
        o = os.path.dirname(r["out"]) if "out" in r else None
        o = o or os.path.expanduser(f"~/ddiag/speed-out/{os.path.basename(build)}/{m}-{b}-1-{prec}")
        c = RP.verify_dv01(s, b, o, prec) if m == "dv01" else RP.verify(s, RP.Refs(s), b, o, prec)
        same = None
        if ref:
            CM.run(ref, m, b, 1, prec, 0)
            same = dig(o) == dig(os.path.expanduser(f"~/ddiag/speed-out/{os.path.basename(ref)}/{m}-{b}-1-{prec}"))
        k = c.get("max_rel_diff_significant") if prec != "f64" else None
        res[f"{m} {b}"] = {"ok": r.get("ok"), "pass": c.get("pass"), "errors": r.get("errors", {}).get("policies"), "identical_to_ref": same,
                           "max_err_over_tolerance": c.get("max_err_over_tolerance"), "max_rel_diff_significant": k}
        print(f"{m} {b}: ok={r.get('ok')} pass={c.get('pass')} error-policies={res[f'{m} {b}']['errors']} identical-to-main={same}"
              + (f" rel={k}" if k is not None else ""), flush=True)
json.dump(res, open(os.path.join(build, f"checks-{prec}.json"), "w"), indent=1)
