"""The runner's f32 precision test (backends/precision/precision_check.py), as run_platforms.precision_tests runs it,
on the loop f32 outputs of a state of the speed copy: against the same state's f64 outputs and against the reference
interpreter's f64. Uses the outputs the checks left in ~/ddiag/speed-out/<state>/<model>-<book>-1-<prec>.
Usage: prec.py STATE [STATE...]"""
import json, os, sys, shutil, subprocess, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare as CM
sys.path.insert(0, os.path.join(CM.BACK, "runner"))
import run_platforms as RP
SO = os.path.expanduser("~/ddiag/speed-out")
W = os.path.expanduser("~/ddiag/prec")
res = []
for st in sys.argv[1:]:
    for m in ("myga", "ulsg", "va", "dv01"):
        s = RP.sched(m); nested = "levels" in s
        books = ["shipped", "twins1050"] if nested else ["shipped", "timing"]
        refd = RP.reference_outputs(m, books, W)
        for b in (books if nested else ["shipped"]):
            dirs = {}
            for prec in ("f64", "f32"):
                d = os.path.join(W, st, m, prec, b if nested else ""); os.makedirs(d, exist_ok=True)
                for bk in ([b] if nested else books):
                    for f in glob.glob(f"{SO}/{st}/{m}-{bk}-1-{prec}/*.bin"): shutil.copy(f, d)
                dirs[prec] = d
            for against, ref in (("own", dirs["f64"]), ("reference", os.path.join(refd, b) if nested else refd)):
                j = os.path.join(dirs["f32"], f"precision_check_{against}.json")
                p = subprocess.run([sys.executable, os.path.join(CM.BACK, "precision", "precision_check.py"), m, ref, dirs["f32"], "--json", j],
                                   capture_output=True, text=True)
                pc = json.load(open(j)) if os.path.isfile(j) else {"pass": False}
                worst = max([v["worst"] / v["limit"] for v in pc.get("tests", {}).values() if isinstance(v, dict) and "worst" in v and v.get("limit")] or [float("nan")])
                res.append({"state": st, "model": m, "book": b, "against": against, "pass": pc.get("pass"), "worst_over_limit": worst})
                print(f"{st} {m} {b} f32 vs {against} f64: {'PASS' if pc.get('pass') else 'FAIL'} worst/limit {worst:.3f}"
                      + ("" if pc.get("pass") else "\n" + p.stdout[-800:]), flush=True)
json.dump(res, open(os.path.join(W, "precision.json"), "w"), indent=1)
