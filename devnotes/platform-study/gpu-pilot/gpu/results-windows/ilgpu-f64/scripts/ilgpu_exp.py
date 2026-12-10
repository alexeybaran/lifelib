"""Route b (ILGPU) experiments: build a patched copy of one model and precision, time it with the route b driver,
check the totals with the runner's own check. Experiments only: nothing in the repository's sources is changed.

A variant is a list of patches (file, old, new[, count]): exact text replacements in copies of Model.g.cs (the
generated model), PyG.cs, Kernel.cs and Program.cs (the hand-written ILGPU runtime and host). Each variant's
patch is written as a unified diff to ilgpu-f64/patches/, its result appended to ilgpu-f64/experiments.jsonl.
"""
import difflib, json, os, re, shutil, subprocess, sys, time
import numpy as np

PILOT = r"C:\claude\lifelib\devnotes\platform-study\gpu-pilot"
GPU = os.path.join(PILOT, "gpu")
sys.path.insert(0, GPU)
sys.path.insert(0, PILOT)
from gpu_build import generate_ilgpu                       # noqa: E402
from gpu_routes import Inputs                              # noqa: E402
from pilot import cs                                       # noqa: E402
from pilot.models import spec                              # noqa: E402
from run_gpu_pilot import check                            # noqa: E402

OUT = os.path.join(GPU, "results-windows", "ilgpu-f64")
EXP = os.path.join(GPU, "build-run", "exp")
SRC = {"PyG.cs": os.path.join(GPU, "ilgpu", "PyG.cs"), "Kernel.cs": os.path.join(GPU, "ilgpu", "Kernel.cs"),
       "Program.cs": os.path.join(GPU, "ilgpu", "Program.cs")}
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <OutputType>Exe</OutputType>
    <Nullable>disable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <InvariantGlobalization>true</InvariantGlobalization>
    <Optimize>true</Optimize>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <AssemblyName>PilotGpu</AssemblyName>
    <NoWarn>CS8981;CS0162;CS0164;CS0219;CS0168;IDE0059;CS0108;CS8632;CS0649</NoWarn>
    <DefineConstants>$(DefineConstants);@DEFINES@</DefineConstants>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="ILGPU" Version="1.5.3" />
    <PackageReference Include="ILGPU.Algorithms" Version="1.5.3" />
    <Compile Include="@ROOT@/dotnet/Runtime/Data.cs" />
@EXTRA@  </ItemGroup>
</Project>
"""


def make(model, prec, name, patches, extra_files=None):
    d0, _ = generate_ilgpu(model, prec, os.path.join(GPU, "build-run", "gpu"))
    dst = os.path.join(EXP, model, prec, name)
    os.makedirs(dst, exist_ok=True)
    texts = {"Model.g.cs": open(os.path.join(d0, "Model.g.cs")).read()}
    for k, p in SRC.items():
        texts[k] = open(p).read()
    for k, v in (extra_files or {}).items():
        texts[k] = v
    orig = dict(texts)
    applied = []
    for pt in patches:
        f, old, new = pt[0], pt[1], pt[2]
        regex = len(pt) > 3 and pt[3] == "re"
        n = len(re.findall(old, texts[f])) if regex else texts[f].count(old)
        if n == 0:
            raise RuntimeError(f"patch not found in {f}: {old[:80]!r}")
        texts[f] = re.sub(old, new, texts[f]) if regex else texts[f].replace(old, new)
        applied.append({"file": f, "replacements": n})
    diff = []
    for f in texts:
        if texts[f] != orig.get(f, ""):
            diff += difflib.unified_diff(orig.get(f, "").splitlines(True), texts[f].splitlines(True),
                                         f"a/{f}", f"b/{f}")
    os.makedirs(os.path.join(OUT, "patches"), exist_ok=True)
    if diff:
        open(os.path.join(OUT, "patches", f"{model}_{prec}_{name}.diff"), "w", newline="\n").writelines(diff)
    extra = ""                           # every .cs in the folder is compiled by the SDK's default globbing
    for f, t in texts.items():
        p = os.path.join(dst, f)
        if not os.path.exists(p) or open(p).read() != t:
            open(p, "w", newline="\n").write(t)
    proj = (CSPROJ.replace("@ROOT@", PILOT.replace("\\", "/"))
            .replace("@DEFINES@", "REAL_FLOAT" if prec == "float" else "").replace("@EXTRA@", extra))
    pj = os.path.join(dst, "PilotGpu.csproj")
    if not os.path.exists(pj) or open(pj).read() != proj:
        open(pj, "w", newline="\n").write(proj)
    t0 = time.perf_counter()
    cs.build_form(dst, clean=False)
    return dst, applied, time.perf_counter() - t0


def run(model, prec, name, patches=(), N=100000, chunk=65536, reps=3, extra_files=None, extra_args=()):
    dst, applied, build_s = make(model, prec, name, list(patches), extra_files)
    sp = spec(model)
    inp = Inputs(sp.input_dir)
    os.makedirs(os.path.join(OUT, "tmp"), exist_ok=True)
    tf = os.path.join(OUT, "tmp", f"{model}_{prec}_{name}_{N}.bin")
    dll = os.path.join(dst, "bin", "Release", "net10.0", "PilotGpu.dll")
    cmd = [cs.dotnet_exe(), dll, "--inputs", inp.dir, "--book", str(N), "--device", "cuda", "--reps", str(reps),
           "--totals", tf, "--chunk", str(chunk)] + list(extra_args)
    p = subprocess.run(cmd, capture_output=True, text=True, env=cs.env())
    rr = [json.loads(l[8:]) for l in p.stdout.splitlines() if l.startswith("RESULT: ")]
    rec = {"model": model, "precision": prec, "variant": name, "N": N, "chunk_arg": chunk, "patches": applied,
           "build_s": build_s}
    if not rr:
        rec["error"] = (p.stdout + p.stderr)[-2000:]
    else:
        x = rr[0]
        rec.update({k: x.get(k) for k in ("best_s", "warm_runs_s", "first_run_s", "kernel_load_s", "chunk", "errors")})
        tot = np.fromfile(tf, "<f8").reshape(len(inp.Q), inp.T)
        rec["check"] = check(tot, inp.expected_totals(N))
    with open(os.path.join(OUT, "experiments.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
    c = rec.get("check", {})
    print(f"{model} {prec} {name:28s} best {rec.get('best_s', float('nan')):8.4f} s  chunk {rec.get('chunk')}  "
          f"load {rec.get('kernel_load_s', float('nan')):.2f} s  check {'pass' if c.get('pass') else 'FAIL'} "
          f"(max rel {c.get('max_rel_diff_significant', float('nan')):.2e})  errors {rec.get('errors')}"
          + (f"  ERROR {rec['error'][-400:]}" if "error" in rec else ""), flush=True)
    return rec
