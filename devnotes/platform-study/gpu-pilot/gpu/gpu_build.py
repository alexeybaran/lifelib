"""Generate the GPU code of each model and precision from its schedule, assemble the CUDA source the GPU compiles
(py.cuh + the generated model + kernel.cuh), and, where a C++ compiler is at hand, build the CPU shim (the same
source as plain C++) used to check the GPU code without a GPU.

    python gpu/gpu_build.py [--models myga,ulsg,va] [--precs double,float] [--out gpu/build] [--no-shim]"""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
RUNTIME = os.path.join(HERE, "runtime")


def generate(model, prec, out):
    from pilot.models import spec
    from looptool.schedule import build
    from looptool.emit_cs import Gen
    from looptool.emit_cuda import cuda
    sp = spec(model)
    t0 = time.perf_counter()
    S = build(sp.cfg, sp.base_dir)
    if S.problems:
        raise RuntimeError(f"{model}: not schedulable: {S.problems}")
    g = Gen(S)
    text, meta = cuda(g, prec)
    gen_s = time.perf_counter() - t0
    d = os.path.join(out, model, prec)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "model.cuh"), "w", newline="\n") as f:
        f.write(text)
    src = (open(os.path.join(RUNTIME, "py.cuh")).read() + "\n" + text + "\n" +
           open(os.path.join(RUNTIME, "kernel.cuh")).read())
    with open(os.path.join(d, "kernel.cu"), "w", newline="\n") as f:
        f.write(src)
    layout = [{"name": nm, "ctype": ct, "role": role, "data": dn, "per_policy_table": dn in g.data.ptables}
              for nm, ct, role, dn in g.data.fields()]
    meta.update({"model": model, "prec": prec, "generate_s": gen_s, "layout": layout,
                 "quantities": sp.results["quantities"], "T": sp.results["T"], "P": sp.results["points"],
                 "timing_policies": sp.timing_policies, "input_dir": os.path.relpath(sp.input_dir, ROOT),
                 "nominal_cells": sp.nominal_cells, "lines": text.count("\n")})
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=1)
    return d, meta


def generate_ilgpu(model, prec, out):
    """Route b: the ILGPU project of one model and precision (Model.g.cs + a project file)."""
    from pilot.models import spec
    from looptool.schedule import build
    from looptool.emit_cs import Gen
    from looptool.emit_ilgpu import ilgpu
    sp = spec(model)
    t0 = time.perf_counter()
    S = build(sp.cfg, sp.base_dir)
    text, meta = ilgpu(Gen(S), prec)
    gen_s = time.perf_counter() - t0
    d = os.path.join(out, model, prec, "ilgpu")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "Model.g.cs")
    if not os.path.exists(p) or open(p).read() != text:
        with open(p, "w", newline="\n") as f:
            f.write(text)
    tmpl = open(os.path.join(HERE, "ilgpu", "PilotGpu.csproj.template")).read()
    proj = tmpl.replace("@ROOT@", ROOT.replace("\\", "/")).replace("@DEFINES@", ";".join(
        (["REAL_FLOAT"] if prec == "float" else []) + (["PILOT_EXACT_ROUND"] if exact_round() else [])))
    pj = os.path.join(d, "PilotGpu.csproj")
    if not os.path.exists(pj) or open(pj).read() != proj:
        with open(pj, "w", newline="\n") as f:
            f.write(proj)
    return d, {"generate_s": gen_s, "lines": text.count("\n")}


def exact_round():
    """PILOT_EXACT_ROUND=1: the reference routes use Python's exact round(x, n) (the earlier laptop run's code);
    default: native rounding of the scaled value (BACKEND-SPEC section 6a)."""
    return os.environ.get("PILOT_EXACT_ROUND") == "1"


def build_shim(d, cxx=None):
    """The CPU shim: kernel.cu's model code as plain C++ (shim.cpp includes py.cuh and model.cuh)."""
    cxx = cxx or shutil.which("g++") or shutil.which("clang++")
    if not cxx:
        return None
    ext = ".dll" if os.name == "nt" else ".so"
    lib = os.path.join(d, "shim" + ext)
    cmd = [cxx, "-O2", "-std=c++17", "-ffp-contract=off", "-fno-fast-math", "-shared", "-fPIC",
           f"-I{RUNTIME}", f"-I{d}", "-o", lib, os.path.join(RUNTIME, "shim.cpp")] + \
        (["-DPILOT_EXACT_ROUND"] if exact_round() else [])
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"shim build failed:\n{p.stderr[-4000:]}")
    return {"lib": lib, "compile_s": time.perf_counter() - t0, "warnings": p.stderr.strip()[-2000:]}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="myga,ulsg,va")
    ap.add_argument("--precs", default="double,float")
    ap.add_argument("--out", default=os.path.join(HERE, "build"))
    ap.add_argument("--no-shim", action="store_true")
    a = ap.parse_args()
    for m in a.models.split(","):
        for p in a.precs.split(","):
            d, meta = generate(m, p, a.out)
            r = None if a.no_shim else build_shim(d)
            print(m, p, f"generated {meta['lines']} lines in {meta['generate_s']:.2f} s",
                  f"shim {r['compile_s']:.1f} s" if r else "(no shim)")
