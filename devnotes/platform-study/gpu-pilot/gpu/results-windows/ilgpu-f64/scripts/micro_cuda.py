"""Micro-benchmarks for route a (CUDA C++ through CuPy/NVRTC, the runner's NVRTC options): the same loops as
micro/Micro.cs. One JSON line per primitive: best of 5 after a warm-up, ns per operation."""
import json, os, sys, time
import numpy as np
PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
from gpu_routes import NVRTC_OPTIONS
import cupy as cp

SRC = r"""
#define RING 16
#define K(NAME, T, BODY) extern "C" __global__ void NAME(const T* x, T* y, int n, int R) { \
    int i = blockIdx.x * blockDim.x + threadIdx.x; if (i >= n) return; T a = x[i], s = 0; BODY; y[i] = s; }
K(powD, double, for (int r = 0; r < R; r++) s += pow(a + r * 1e-7, 0.08333333333333333))
K(expD, double, for (int r = 0; r < R; r++) s += exp(a * 1e-3 + r * 1e-7))
K(logD, double, for (int r = 0; r < R; r++) s += log(a + r * 1e-7))
K(divD, double, for (int r = 0; r < R; r++) s += a / (a + r + 1.5))
K(fmaD, double, for (int r = 0; r < R; r++) s = s * 0.999999 + a)
K(ringD, double, double ring[RING]; for (int k = 0; k < RING; k++) ring[k] = a + k;
  for (int r = 0; r < R; r++) ring[r & (RING - 1)] = ring[(r + RING - 1) & (RING - 1)] * 0.999999 + a;
  for (int k = 0; k < RING; k++) s += ring[k])
K(powF, float, for (int r = 0; r < R; r++) s += powf(a + r * 1e-7f, 0.083333333f))
K(expF, float, for (int r = 0; r < R; r++) s += expf(a * 1e-3f + r * 1e-7f))
K(logF, float, for (int r = 0; r < R; r++) s += logf(a + r * 1e-7f))
K(divF, float, for (int r = 0; r < R; r++) s += a / (a + r + 1.5f))
K(fmaF, float, for (int r = 0; r < R; r++) s = s * 0.999999f + a)
K(ringF, float, float ring[RING]; for (int k = 0; k < RING; k++) ring[k] = a + k;
  for (int r = 0; r < R; r++) ring[r & (RING - 1)] = ring[(r + RING - 1) & (RING - 1)] * 0.999999f + a;
  for (int k = 0; k < RING; k++) s += ring[k])
"""
n, reps = 4194304, 5
mod = cp.RawModule(code=SRC, options=tuple(NVRTC_OPTIONS))
rng = np.random.default_rng(1)
xd = cp.asarray(0.5 + rng.random(n)); yd = cp.empty(n)
xf = xd.astype(cp.float32); yf = cp.empty(n, dtype=cp.float32)
out = []
for key, desc, R in [("pow", "pow(x, 1/12)", 16), ("exp", "exp", 16), ("log", "log", 16), ("div", "division", 64),
                     ("fma", "multiply-add (a*b+c)", 256), ("ring", "thread-local ring of 16, load+store", 256)]:
    o = {"route": "a_cuda", "op": key, "desc": desc, "n": n, "iters": R}
    for suf, x, y, pre in (("D", xd, yd, "f64"), ("F", xf, yf, "f32")):
        f = mod.get_function(key + suf)
        launch = lambda: f(((n + 127) // 128,), (128,), (x, y, np.int32(n), np.int32(R)))
        launch(); cp.cuda.runtime.deviceSynchronize()
        best = 1e9
        for _ in range(reps):
            t0 = time.perf_counter(); launch(); cp.cuda.runtime.deviceSynchronize()
            best = min(best, time.perf_counter() - t0)
        o[f"{pre}_s"] = best; o[f"{pre}_ns_per_op"] = best / (n * R) * 1e9; o[f"{pre}_sample"] = float(y[7])
    out.append(o)
    print("RESULT: " + json.dumps(o), flush=True)
