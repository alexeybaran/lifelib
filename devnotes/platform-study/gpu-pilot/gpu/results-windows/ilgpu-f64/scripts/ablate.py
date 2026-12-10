"""Route b ablations and harness checks (experiments; results are wrong while a part is ablated).
    python ablate.py MODEL VARIANT[,VARIANT...] [PRECS] [CHUNK]"""
import os, sys
from ilgpu_exp import run, GPU

# libdevice and NVVM from NVIDIA's pip wheel nvidia-nvvm 13.5.79 in the venv (no CUDA Toolkit)
_NV = os.path.join(GPU, ".venv", "Lib", "site-packages", "nvidia", "cu13")
os.environ.setdefault("PILOT_NVVM", os.path.join(_NV, "bin", "x86_64", "nvvm64_40_0.dll"))
os.environ.setdefault("PILOT_LIBDEVICE", os.path.join(_NV, "nvvm", "libdevice", "libdevice.10.bc"))

POW_D = ("PyG.cs", "static real Powc(real a, real b) => Math.Pow(a, b);", "static real Powc(real a, real b) => a * b;")
POW_F = ("PyG.cs", "static real Powc(real a, real b) => MathF.Pow(a, b);", "static real Powc(real a, real b) => a * b;")
ROUND = ("PyG.cs", "        double p = MulRn(x, P);\n",
         "        return (real)x;   // ABLATION: exact round replaced by a plain cast\n        double p = MulRn(x, P);\n")
RED = [("Kernel.cs", "        for (long t0 = 0; t0 < Lmax + GenG.DMAX; ++t0)",
        "        double sink = 0.0;   // ABLATION: no on-device reduction\n        for (long t0 = 0; t0 < Lmax + GenG.DMAX; ++t0)"),
       ("Kernel.cs", "                for (int d = 16; d > 0; d >>= 1) v += Warp.ShuffleDown(v, d);\n"
                     "                if (lane == 0) sh[q * WARPS + warp] = v;\n", "                sink += v;\n"),
       ("Kernel.cs", """            Group.Barrier();
            if (tid < GenG.NQ)
            {
                long tq = t0 - GenG.QDelay(tid);
                if (tq >= 0 && tq < T)
                {
                    double acc = 0.0;
                    for (int w = 0; w < WARPS; ++w) acc += sh[tid * WARPS + w];
                    partials[pbase + (long)tid * T + tq] = acc;
                }
            }
            Group.Barrier();
        }
""", """        }
        if (sink == -1.2345e300) partials[0] = sink;   // keeps the month's results live
""")]
CTX = "Context.Create(b => b.Cuda().Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms())"
CTX_PTX = "Context.Create(b => b.Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms())"


def ctx(math="Default", inlining=None, libdevice=False):
    """Program.cs: the CUDA context with other ILGPU settings; libdevice from PILOT_NVVM and PILOT_LIBDEVICE."""
    extra = (f".Inlining(InliningMode.{inlining})" if inlining else "")
    ld = ('; var nv = Environment.GetEnvironmentVariable("PILOT_NVVM"); '
          'if (!string.IsNullOrEmpty(nv)) c.LibDevice(nv, Environment.GetEnvironmentVariable("PILOT_LIBDEVICE"));'
          if libdevice else ";")
    new = (f"Context.Create(b => {{ var c = b.Cuda().Math(MathMode.{math}).Optimize(OptimizationLevel.O2){extra}"
           f".EnableAlgorithms(){ld} }})")
    new_ptx = (f"Context.Create(b => {{ var c = b.Math(MathMode.{math}).Optimize(OptimizationLevel.O2){extra}"
               f".EnableAlgorithms(){ld} }})")
    return [("Program.cs", CTX, new), ("Program.cs", CTX_PTX, new_ptx)]


# Fix (allowed by the person): Python's exact round(x, n) replaced by ILGPU's native rounding of the scaled value
# (Math.Round: round half to even, of the correctly rounded product x * 10^n).
NATIVE_ROUND = ("PyG.cs", "        double p = MulRn(x, P);\n",
                "        return (real)(Math.Round(x * P) / P);   // FIX: native rounding of the scaled value\n"
                "        double p = MulRn(x, P);\n")

# Experiment: write the PTX that the CUDA accelerator itself compiles (with its context's settings, libdevice included)
PTX_ACC = ("Program.cs", '        o["device_memory_mb"] = acc.MemorySize / 1048576.0;\n',
           '        o["device_memory_mb"] = acc.MemorySize / 1048576.0;\n'
           '        if (a.TryGetValue("ptxacc", out var pdir))\n'
           '        {\n'
           '            Directory.CreateDirectory(pdir);\n'
           '            var be = (ILGPU.Backends.Backend)typeof(Accelerator).GetProperty(\"Backend\", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).GetValue(acc);\n'
           '            var mi = typeof(Kernels).GetMethod("MainKernel");\n'
           '            var ck = (ILGPU.Backends.PTX.PTXCompiledKernel)be.Compile(\n'
           '                ILGPU.Backends.EntryPoints.EntryPointDescription.FromExplicitlyGroupedKernel(mi), KernelSpecialization.Empty);\n'
           '            File.WriteAllText(Path.Combine(pdir, "MainKernel.ptx"), ck.PTXAssembly);\n'
           '        }\n')


# Fix (c): pow not recomputed every month where its arguments are schedule constants (k_ fields, set once per policy)
# or change only yearly (inflation (1.025) ** (t // 12)). Same Py.Pow, same arguments: bit-identical results.
STATE_X = ("Model.g.cs", "    public struct State\n    {\n",
           "    public struct State\n    {\n        public real x_gmir_pow; public int x_gmir_ok; public real x_infl; public long x_infl_year; public int x_infl_ok;   // FIX (c)\n")
GMIR = ("Model.g.cs",
        "c_prem_accum_gmir_pp = (((l_opening + l_premium) - c_wd_pp) * Py.Pow(((real)(1.0) + s.k_gmir), (real)(0.08333333333333333), ref s.err));",
        "if (s.x_gmir_ok == 0) { s.x_gmir_pow = Py.Pow(((real)(1.0) + s.k_gmir), (real)(0.08333333333333333), ref s.err); s.x_gmir_ok = 1; }   // FIX (c)\n"
        "                c_prem_accum_gmir_pp = (((l_opening + l_premium) - c_wd_pp) * s.x_gmir_pow);")
INFL = ("Model.g.cs",
        "c_inflation_factor = Py.Pow((real)(1.025), (real)(Py.FloorDivI(t, 12L, ref s.err)), ref s.err);",
        "{ long yr = Py.FloorDivI(t, 12L, ref s.err); if (s.x_infl_ok == 0 || s.x_infl_year != yr) { s.x_infl = Py.Pow((real)(1.025), (real)(yr), ref s.err); s.x_infl_year = yr; s.x_infl_ok = 1; } c_inflation_factor = s.x_infl; }   // FIX (c)")

VARIANTS = {
    "hoist_myga": [STATE_X, GMIR, INFL],
    "hoist_ulsg": [STATE_X, INFL],
    "libdevice_hoist_myga": ctx(libdevice=True) + [STATE_X, GMIR, INFL],
    "libdevice_hoist_ulsg": ctx(libdevice=True) + [STATE_X, INFL],
    "libdevice_ptxacc": ctx(libdevice=True) + [PTX_ACC],
    "copy_ptxacc": [PTX_ACC],
    "libdevice": ctx(libdevice=True),
    "inline_aggressive": ctx(inlining="Aggressive"),
    "math_fast": ctx(math="Fast"),
    "libdevice_inline_aggressive": ctx(inlining="Aggressive", libdevice=True),
    "native_round": [NATIVE_ROUND],
    "libdevice_native_round": ctx(libdevice=True) + [NATIVE_ROUND],
    "copy": [],
    "nopow": [POW_D, POW_F],
    "noround": [ROUND],
    "noreduce": RED,
    "nopow_noreduce": [POW_D, POW_F] + RED,
}

if __name__ == "__main__":
    model, names = sys.argv[1], sys.argv[2].split(",")
    precs = sys.argv[3].split(",") if len(sys.argv) > 3 else ["double", "float"]
    chunk = int(sys.argv[4]) if len(sys.argv) > 4 else 65536
    for prec in precs:
        for nm in names:
            run(model, prec, nm + ("" if chunk == 65536 else f"_chunk{chunk}"), VARIANTS[nm], chunk=chunk)
