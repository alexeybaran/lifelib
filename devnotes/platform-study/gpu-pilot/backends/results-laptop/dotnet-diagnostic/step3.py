"""Step 3 of the .NET diagnostic: the call-form variants of the copy backends/dotnet-diag against its current build
(base: the main back end's code). Shipped book: the runner's f64 checks and a byte comparison of every output with
base. Timing: 1 worker, 5 rounds, each round every variant once per model (order rotated), best of 5.
Usage: step3.py OUTDIR"""
import json, os, subprocess, sys, time, hashlib, glob
BACK = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends")
sys.path.insert(0, os.path.join(BACK, "runner"))
import run_platforms as RP          # noqa: E402
C = os.path.join(BACK, "dotnet-diag")
OUT = sys.argv[1]
VARIANTS = ["base", "powdirect", "fnptr", "powfinite"]
MODELS = [("myga", "timing"), ("ulsg", "timing"), ("va", "timing"), ("dv01", "twins1050")]
ENV = dict(os.environ, DOTNET_ROOT=f"{C}/.toolchain/dotnet", PATH=f"{C}/.toolchain/dotnet:" + os.environ["PATH"],
           DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
def run(v, m, book, out, reps):
    dll = f"{C}/build-{v}/{m}/loop-f64/bin/Release/net10.0/Backend.dll"
    ind = open(f"{C}/build-{v}/{m}/inputs_dir").read().strip()
    os.makedirs(out, exist_ok=True)
    p = subprocess.run(["dotnet", dll, ind, book, "1", out, m], env=dict(ENV, PILOT_REPS=str(reps)), capture_output=True, text=True)
    return json.loads(p.stdout.strip().splitlines()[-1])
def digests(d):
    return {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in sorted(glob.glob(f"{d}/*.bin"))}
res = {"shipped": {}, "timing": {}, "identical": {}}
# 1. shipped (and DV01 twins1050) outputs: checks and bytes
for m, book in MODELS:
    s = RP.sched(m)
    books = ["shipped", "twins1050"] if m == "dv01" else ["shipped", "timing"]
    for b in books:
        dg = {}
        for v in VARIANTS:
            o = os.path.join(OUT, "outputs", v, m, b)
            r = run(v, m, b, o, 0)
            if m == "dv01":
                c = RP.verify_dv01(s, b, o, "f64")
            else:
                c = RP.verify(s, RP.Refs(s), b, o)
            res["shipped"][f"{v} {m} {b}"] = {"ok": r.get("ok"), "pass": c.get("pass"), "errors": r.get("errors"),
                                               "detail": {k: c[k] for k in ("bit_equal", "values", "max_err_over_tolerance") if k in c}}
            dg[v] = digests(o)
        res["identical"][f"{m} {b}"] = {v: dg[v] == dg["base"] for v in VARIANTS}
        print(m, b, {v: (res["shipped"][f"{v} {m} {b}"]["pass"], res["identical"][f"{m} {b}"][v]) for v in VARIANTS}, flush=True)
# 2. timing, interleaved
for rnd in range(5):
    for m, book in MODELS:
        order = VARIANTS[rnd % 4:] + VARIANTS[:rnd % 4]
        for v in order:
            r = run(v, m, book, os.path.join(OUT, "timing-out", v, m), 1)
            res["timing"].setdefault(f"{m} {book}", {}).setdefault(v, []).append(r["best_s"])
            print(f"round {rnd + 1} {m} {v} {r['best_s']:.4f}", flush=True)
json.dump(res, open(os.path.join(OUT, "step3.json"), "w"), indent=1)
print("\n| model | book | " + " | ".join(f"{v} best s" for v in VARIANTS) + " | " + " | ".join(f"{v} vs base" for v in VARIANTS[1:]) + " |")
for k, t in res["timing"].items():
    b = min(t["base"])
    print(f"| {k.replace(' ', ' | ')} | " + " | ".join(f"{min(t[v]):.4f}" for v in VARIANTS) + " | " +
          " | ".join(f"{(min(t[v]) / b - 1) * 100:+.1f}%" for v in VARIANTS[1:]) + " |")
