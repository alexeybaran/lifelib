"""Route a's PTX through NVRTC (cuda-bindings), with the runner's options, for the comparison with route b's PTX.
    python route_a_ptx.py MODEL PREC OUT.ptx"""
import os, sys
PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
sys.path.insert(0, os.path.join(PILOT, "gpu"))
from gpu_build import generate
from gpu_routes import NVRTC_OPTIONS
from cuda.bindings import nvrtc

model, prec, out = sys.argv[1], sys.argv[2], sys.argv[3]
d, meta = generate(model, prec, os.path.join(PILOT, "gpu", "build-run", "gpu"))
src = open(os.path.join(d, "kernel.cu")).read()
err, prog = nvrtc.nvrtcCreateProgram(src.encode(), b"kernel.cu", 0, [], [])
opts = [o.encode() for o in NVRTC_OPTIONS + ["-DPILOT_BLOCK=128", "--gpu-architecture=compute_86"]]
err, = nvrtc.nvrtcCompileProgram(prog, len(opts), opts)
if int(err) != 0:
    err, n = nvrtc.nvrtcGetProgramLogSize(prog); log = b" " * n; nvrtc.nvrtcGetProgramLog(prog, log)
    raise RuntimeError(log.decode())
err, n = nvrtc.nvrtcGetPTXSize(prog)
buf = b" " * n
err, = nvrtc.nvrtcGetPTX(prog, buf)
open(out, "wb").write(buf.rstrip(b"\0"))
print(out, n)
