"""Calls executed per policy-month: route a's kernel source with a device counter added at the start of Month (one
policy-month), Py::Pow (every call), Py::Powc (the library pow, after Python's special cases), Py::RoundNd and
Py::DivF. Counted on each model's timing book, float64. Instrumented copy only; the timing is not used.
    python count_calls.py OUT.json"""
import json, os, re, sys
import numpy as np

PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
sys.path.insert(0, PILOT)
from gpu_build import generate
from gpu_routes import open_device, GpuModel, Inputs
from pilot.models import spec

NAMES = ["month", "Pow", "Powc", "RoundNd", "DivF", "FloorDivF"]
dev = open_device("cupy")
cp = dev.cp
out = {}
for model in ("myga", "ulsg", "va"):
    sp = spec(model)
    inp = Inputs(sp.input_dir)
    d, meta = generate(model, "double", os.path.join(PILOT, "gpu", "build-run", "gpu"))
    src = open(os.path.join(d, "kernel.cu")).read()
    src = src.replace("namespace Py {", "__device__ unsigned long long g_cnt[8];\nnamespace Py {", 1)

    def bump(pattern, k):
        global src
        m = re.search(pattern, src)
        if not m:
            raise RuntimeError(f"{model}: {pattern} not found")
        src = src[:m.end()] + f" atomicAdd(&g_cnt[{k}], 1ULL); " + src[m.end():]

    bump(r"__device__ static void Month\(const Book\* B, i64 n, State\* s, i64 t0?, real\* o\)\s*\{", 0)
    bump(r"template <class T> PILOT_DEV T Pow\(T iv, T iw, int& err\) \{", 1)
    bump(r"PILOT_DEV double Powc\(double a, double b\) \{", 2)
    bump(r"PILOT_DEV double RoundNd\(double x, i64 n, int& err\) \{", 3)
    bump(r"template <class T> PILOT_DEV T DivF\(T a, T b, int& err\) \{", 4)
    bump(r"template <class T> PILOT_DEV T FloorDivF\(T vx, T wx, int& err\) \{", 5)
    gm = GpuModel(dev, src, meta)
    g = gm.mod.get_global("g_cnt")
    cnt = cp.ndarray((8,), dtype=cp.uint64, memptr=g)
    cnt[:] = 0
    N = sp.timing_policies
    gm.upload(inp, N, True)
    tot, err, _p, x = gm.run(inp.T, 4096)
    c = cnt.get().tolist()
    pm = c[0]
    out[model] = {"policies": N, "policy_months": pm, "counts": dict(zip(NAMES, c[:len(NAMES)])),
                  "per_policy_month": {k: v / pm for k, v in zip(NAMES[1:], c[1:len(NAMES)])}}
    print(model, json.dumps(out[model]), flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
