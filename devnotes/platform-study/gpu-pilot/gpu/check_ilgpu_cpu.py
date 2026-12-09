"""Route b checked without a GPU: every model and precision built for ILGPU and run on ILGPU's CPU accelerator
(shaped like the GPU: warps of 32, groups of 128): the shipped book per policy, and a 256-policy book (two groups,
so the reduction over groups is exercised) as totals, against the references. Writes gpu/ilgpu_cpu_check.json.

    python gpu/check_ilgpu_cpu.py"""
import json, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
from gpu_build import generate_ilgpu
from gpu_routes import Inputs
from pilot.models import spec


def dotnet():
    for c in (os.environ.get("PILOT_DOTNET"), os.path.join(os.environ.get("DOTNET_ROOT", ""), "dotnet")):
        if c and os.path.isfile(c):
            return c
    return "dotnet"


def check(a, ref):
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    sig = np.abs(ref) >= 1e-3 * max(1.0, float(np.abs(ref).max()))
    rel = err / np.where(ref == 0, 1, np.abs(ref))
    return {"values": int(a.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
            "max_rel_diff": float(rel.max()), "max_rel_diff_significant": float(rel[sig].max()) if sig.any() else 0.0}


def main():
    out = {}
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
    for m in ("myga", "ulsg", "va"):
        sp = spec(m)
        inp = Inputs(sp.input_dir)
        for prec in ("double", "float"):
            key = f"{m}/{prec}"
            r = {}
            try:
                d, g = generate_ilgpu(m, prec, os.path.join(HERE, "build"))
                t0 = time.perf_counter()
                p = subprocess.run([dotnet(), "build", "-c", "Release", "-nologo", "-v", "q"], cwd=d, env=env,
                                   capture_output=True, text=True)
                r["build_s"] = time.perf_counter() - t0
                if p.returncode != 0:
                    raise RuntimeError(p.stdout[-3000:])
                dll = os.path.join(d, "bin", "Release", "net10.0", "PilotGpu.dll")
                pp, tf = os.path.join(d, "pp.bin"), os.path.join(d, "tot.bin")
                for book, extra in (("shipped", ["--perpol", pp]), ("256", ["--totals", tf, "--modular", "1"])):
                    q = subprocess.run([dotnet(), dll, "--inputs", sp.input_dir, "--book", book, "--device", "cpu",
                                        "--reps", "0", "--chunk", "128"] + extra, env=env, capture_output=True, text=True)
                    res = [json.loads(l[8:]) for l in q.stdout.splitlines() if l.startswith("RESULT: ")]
                    if not res:
                        raise RuntimeError((q.stdout + q.stderr)[-3000:])
                    r[book] = {"run_s": res[0]["first_run_s"], "errors": res[0]["errors"]}
                    if book == "shipped":
                        a = np.fromfile(pp, "<f8").reshape(inp.P, len(inp.Q), inp.T)
                        r[book].update(check(a, inp.ref_shipped))
                    else:
                        a = np.fromfile(tf, "<f8").reshape(len(inp.Q), inp.T)
                        r[book].update(check(a, inp.expected_totals(256)))
            except Exception as e:
                r["error"] = f"{type(e).__name__}: {str(e)[-1500:]}"
            out[key] = r
            print(key, json.dumps(r)[:600], flush=True)
            json.dump(out, open(os.path.join(HERE, "ilgpu_cpu_check.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
