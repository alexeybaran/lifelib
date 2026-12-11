"""The Mojo back end behind the common run.sh commands (BACKEND-TASK section 4).

  CPU loop : gen.py writes build/cpu/<model>/<prec>/model.mojo from schedule/<model>.json; drv/loop_main.mojo is
             compiled with it by `mojo build` (Mojo 1.2.0), pow = the C library's pow/powf (-D POW_LIBM).
  GPU      : the same generated module, compiled into drv/gpu_main.mojo for the host and for NVIDIA sm_86 by the
             same `mojo build --target-accelerator nvidia:sm_86` (MAX 26.7.0's max.gpu package): route "native".
             pow = pow_dd (rt/rt.mojo), an accurate pow written in Mojo, because Mojo's `**` is not accurate and
             libdevice is not linked.
  Without a GPU: gpu-check-cpu builds the PTX for sm_86 (no device), and runs the kernel's per-thread code on the CPU
             through the same blocks of 128, warp-shuffle tree and block-order reduction (drv/gpu_main.mojo emu).

Python here is build and check time only: generation (gen.py, datalayer/prep_gen.py), mojo builds, gpu-check-cpu
and gpu-routes. data-prep, loop-run and gpu-run are run.sh (shell) and Mojo binaries, with no Python.
"""
import json, os, shutil, subprocess, sys, time, traceback

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BACKENDS = os.path.dirname(HERE)
PLATFORM = "mojo"
BUILD = os.environ.get("PILOT_BUILD_DIR", os.path.join(HERE, "build"))
REPS = int(os.environ.get("PILOT_REPS", "3"))
TOOLCHAIN_DIR = os.path.join(HERE, ".toolchain")
VENV = os.environ.get("PILOT_MOJO_VENV", os.path.join(TOOLCHAIN_DIR, "venv"))
MOJO = os.path.join(VENV, "bin", "mojo")
# Settings used for the benchmark (alignment round; R1 as replaced by the owner: each platform at its best settings):
# -O3 (the highest level, also the default); the host CPU (mojo build's default target: --target-cpu and
# --target-features default to the host's; "native" is not accepted); FMA contraction on (--fp-mode contract=fast,
# Mojo's default; the only fp-mode feature, no other fast-math, and Mojo has no fast-math switch); no LTO option
# (mojo build compiles the whole program, every imported module, as one unit); no PGO. The same for the CPU loop form
# and the GPU form (kernels: contraction on, R2), except that the GPU form is now built with contraction off
# (--fp-mode contract=off; laptop fix 7, see gpu_fp).
MOJO_FLAGS = ["-O3", "--disable-warnings"]
LOOP_FP = []


def emit(d):
    sys.stdout.write(json.dumps(d) + "\n")
    sys.stdout.flush()


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def sched(model):
    path = os.path.join(BACKENDS, "schedule", f"{model}.json")
    s = json.load(open(path))
    s["_path"] = path
    s["_inputs"] = os.path.normpath(os.path.join(BACKENDS, "schedule", s["inputs"]["dir"]))
    return s


def book_n(s, book):
    if book == "shipped":
        return s["inputs"]["points"]
    if book == "timing":
        return s["inputs"]["timing_policies"]
    return int(book)


def out_file(s, book, out):
    os.makedirs(out, exist_ok=True)
    if book == "shipped":
        return os.path.join(out, s["check"]["shipped_out"])
    if book == "timing":
        return os.path.join(out, s["check"]["timing_out"])
    return os.path.join(out, f"totals_{int(book)}.bin")


def toolchain():
    try:
        v = subprocess.run([MOJO, "--version"], capture_output=True, text=True).stdout.strip()
    except Exception:
        v = "mojo ?"
    return f"{v}; MAX 26.7.0 (max.gpu); flags {' '.join(MOJO_FLAGS)}"


def env():
    e = dict(os.environ)
    e["PATH"] = os.path.join(VENV, "bin") + os.pathsep + e.get("PATH", "")
    e.setdefault("MODULAR_TELEMETRY_ENABLED", "false")
    if os.path.isdir("/usr/lib/wsl/lib"):           # WSL2: the Windows driver's libcuda and libnvidia-ml
        e["LD_LIBRARY_PATH"] = "/usr/lib/wsl/lib" + os.pathsep + e.get("LD_LIBRARY_PATH", "")
    return e


def errs(e):
    if isinstance(e, dict):
        return e
    e = [int(x) for x in e]
    return {"policies": e[0], "flags": e[1], "first_policy": e[2] if e[2] >= 0 else None, "first_cell_id": e[3] or None}


# ---------------------------------------------------------------------------------------------------- generate
def generate(model, prec, kind):
    s = sched(model)
    d = os.path.join(BUILD, kind, model, prec)
    os.makedirs(d, exist_ok=True)
    t = time.perf_counter()
    cmd = [sys.executable, os.path.join(HERE, "gen.py"), s["_path"], prec, d]
    # mixed uses the schedule's published precision.double only (coordinator's rule: no own double sets)
    if os.environ.get("PILOT_DOUBLE") is not None:          # explicit override, for experiments only
        cmd += ["--double", os.environ["PILOT_DOUBLE"]]
    subprocess.run(cmd, check=True)
    return s, d, time.perf_counter() - t


def mojo_build(src, d, out, defines=(), extra=()):
    # PILOT_DEFINES (comma list) switches the 8bd26eb changes off for comparison: RED64 (float64 per-thread values
    # and warp reductions in the f32 build, step 5a) and ROUND64 (binary64 round, step 5b). Default: both on.
    defines = list(defines) + [x for x in os.environ.get("PILOT_DEFINES", "").split(",") if x]
    cmd = [MOJO, "build"] + MOJO_FLAGS + [f"-D{x}" for x in defines] + list(extra) + \
          ["-I", os.path.join(HERE, "rt"), "-I", os.path.join(HERE, "drv"), "-I", os.path.join(HERE, "datalayer"), "-I", d,
           src, "-o", out]
    t = time.perf_counter()
    if os.path.exists(out):
        os.remove(out)
    p = subprocess.run(cmd, capture_output=True, text=True, env=env())
    if p.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("mojo build failed:\n" + (p.stdout + p.stderr)[-4000:])
    return time.perf_counter() - t


REPO = os.path.normpath(os.path.join(BACKENDS, "..", "..", "..", ".."))
PRODUCTS = {"myga": ("fixed_deferred_annuity", "MYGA_US_SEC"), "ulsg": ("guaranteed_ul", "ULSG_US_SEC"),
            "va": ("variable_annuity", "VA_US_SEC")}


def prep_build(model):
    """Build the native data preparation of MODEL (task P2's data layer): datalayer/prep_gen.py writes the Mojo
    program from the product's Data module and the schedule's input fields; mojo builds it. For dv01: MYGA's program,
    and the list of DV01 fields taken from it (equal values) or kept as shipped files."""
    t = time.perf_counter()
    key = "myga" if model.startswith("dv01") else (model if model in PRODUCTS else model.split("_")[0])
    prod, mname = PRODUCTS[key]
    mdir = os.path.join(REPO, "lifelib", "libraries", "uslib", "products", prod, mname)
    work = os.path.join(BUILD, "prep", key)
    os.makedirs(work, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(HERE, "datalayer", "prep_gen.py"), mdir,
                    os.path.join(BACKENDS, "schedule", f"{key}.json"), work, os.path.join(HERE, "datalayer", "hand", key)],
                   check=True, stdout=sys.stderr)
    exe = os.path.join(work, "prep")
    if os.path.exists(exe):
        os.remove(exe)
    p = subprocess.run([MOJO, "build", "-O3", "--disable-warnings", "-I", os.path.join(HERE, "datalayer"),
                        "-I", os.path.join(HERE, "datalayer", "hand", key), "-I", work,
                        os.path.join(work, "prep_main.mojo"), "-o", exe], capture_output=True, text=True, env=env())
    if p.returncode != 0 or not os.path.exists(exe):
        raise RuntimeError("data preparation build failed:\n" + (p.stdout + p.stderr)[-3000:])
    with open(os.path.join(work, "prep.env"), "w") as f:
        f.write(f"PREP_EXE='{exe}'\nCSV_DIR='{os.path.dirname(mdir)}'\n")
    if model.startswith("dv01"):
        dv01_sources(model, work)
    return time.perf_counter() - t


def dv01_sources(model, myga_work):
    """Which DV01 input fields the data layer gives (MYGA's prepared field with equal values), and which stay as
    the shipped files of round2/pilot-inputs/dv01: BUILD/prep/dv01/sources.txt, one `layer|shipped NAME FILE` line."""
    s = sched(model)
    fields = {f["name"]: f for f in s["inputs"]["fields"]}
    fields.update({f["name"]: f for f in s["levels"][0]["schedule"]["inputs"]["fields"]})
    tmp = os.path.join(BUILD, "prep", model, "layer_probe")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "data"))
    envs = dict(l.split("=", 1) for l in open(os.path.join(myga_work, "prep.env")).read().split())
    subprocess.run([os.path.join(myga_work, "prep"), envs["CSV_DIR"].strip("'"), tmp], check=True, capture_output=True)
    lay_meta = json.load(open(os.path.join(tmp, "data.json")))
    ship = os.path.normpath(os.path.join(REPO, "devnotes", "platform-study", "round2", "pilot-inputs", "dv01"))
    ship_meta = json.load(open(os.path.join(ship, "data.json")))
    lines = []
    for nm, f in sorted(fields.items()):
        if f["role"] not in ("scalar", "policy", "table"):
            continue
        sf = os.path.join(ship, "data", nm + ".bin") if os.path.exists(os.path.join(ship, "data", nm + ".bin")) \
            else os.path.join(ship, nm + ".bin")
        same = False
        if nm in lay_meta:
            if f["role"] == "scalar":
                same = lay_meta[nm].get("value") == ship_meta.get(nm, {}).get("value", f.get("value"))
            elif os.path.exists(sf):
                a = open(os.path.join(tmp, "data", nm + ".bin"), "rb").read()
                same = a == open(sf, "rb").read()
        if f["role"] == "scalar" and not same:
            raise RuntimeError(f"DV01 scalar {nm}: not given by the data layer")
        lines.append(f"{'layer' if same else 'shipped'} {nm} {'-' if same else sf}")
    os.makedirs(os.path.join(BUILD, "prep", model), exist_ok=True)
    open(os.path.join(BUILD, "prep", model, "sources.txt"), "w").write("\n".join(lines) + "\n")


def write_run_env(s, d):
    """What run.sh needs at run time (loop-run and gpu-run run no Python): book sizes and output names."""
    nested = bool(s.get("levels"))
    kv = {"KIND": "nested" if nested else "single", "POINTS": s["inputs"]["points"],
          "TIMING": s["inputs"]["timing_policies"], "SHIPPED_OUT": s["check"].get("shipped_out", ""),
          "TIMING_OUT": s["check"].get("timing_out", ""), "TOOLCHAIN": toolchain()}
    with open(os.path.join(d, "run.env"), "w") as f:
        for k, v in kv.items():
            f.write(f"{k}='{v}'\n")


# ---------------------------------------------------------------------------------------------------- CPU
def loop_build(model, prec):
    s, d, g = generate(model, prec, "cpu")
    pb = prep_build(model)
    write_run_env(s, d)
    drv = "dv01_loop.mojo" if s.get("levels") else "loop_main.mojo"
    b = mojo_build(os.path.join(HERE, "drv", drv), d, os.path.join(d, "loop"), defines=["POW_LIBM", "ASSERT=none"],
                   extra=LOOP_FP)
    return {"precision": prec, "generate_s": g, "build_s": b, "data_prep_build_s": pb, "toolchain": toolchain(),
            "cpu_target": host_cpu_target(), "fp": "-O3, contract=fast (FMA fusion on), no fast-math"}


def host_cpu_target():
    """What `mojo build` targets on this machine (no --target-cpu given: the host CPU): LLVM's target-cpu of a tiny
    module, cached per build folder."""
    f = os.path.join(BUILD, "host_cpu.txt")
    if os.path.exists(f):
        return open(f).read().strip()
    import tempfile, re
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, "t.mojo")
        open(src, "w").write("def main():\n    print(1)\n")
        subprocess.run([MOJO, "build", "--emit", "llvm", src, "-o", os.path.join(t, "t.ll")], capture_output=True,
                       env=env())
        txt = open(os.path.join(t, "t.ll")).read() if os.path.exists(os.path.join(t, "t.ll")) else ""
    m = re.search(r'"target-cpu"="([^"]+)"', txt)
    r = f"host CPU (mojo build default): {m.group(1) if m else 'unknown'}"
    os.makedirs(BUILD, exist_ok=True)
    open(f, "w").write(r)
    return r


def run_bin(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, env=env())
    sys.stderr.write(p.stderr[-4000:])
    rr = [json.loads(l[7:]) for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    if p.returncode != 0 or not rr:
        raise RuntimeError(f"{os.path.basename(cmd[0])} failed (exit {p.returncode}):\n" + (p.stdout + p.stderr)[-3000:])
    return rr[-1]


def loop_run(model, book, workers, prec, out):
    s = sched(model)
    d = os.path.join(BUILD, "cpu", model, prec)
    exe = os.path.join(d, "loop")
    if not os.path.exists(exe):
        raise RuntimeError(f"not built: run.sh loop-build {model} {prec}")
    N = book_n(s, book)
    path = out_file(s, book, out)
    cmd = [exe, d, str(N), str(int(workers)), str(REPS), "shipped" if book == "shipped" else "totals", path]
    if book == "shipped":
        cmd.append(os.path.join(out, "discrete_shipped.bin"))
    x = run_bin(cmd)
    best = min(x["runs_s"])
    return {"book": book, "policies": N, "workers": int(workers), "precision": prec, "warmup_s": x["warmup_s"],
            "runs_s": x["runs_s"], "best_s": best, "policies_per_s": N / best, "errors": errs(x["errors"]),
            "out": path, "task": x["task"], "worker_kind": "forked processes" if int(workers) > 1 else "none (W = 1)",
            "toolchain": toolchain()}


# ---------------------------------------------------------------------------------------------------- GPU
def gpu_build(model, prec):
    s, d, g = generate(model, prec, "gpu")
    pb = prep_build(model)
    write_run_env(s, d)
    drv = "dv01_gpu.mojo" if s.get("levels") else "gpu_main.mojo"
    b = mojo_build(os.path.join(HERE, "drv", drv), d, os.path.join(d, "gpu"), defines=gpu_defines(),
                   extra=["--target-accelerator", "nvidia:sm_86"] + gpu_fp())
    return {"route": "native", "generate_s": g, "build_s": b, "data_prep_build_s": pb,
            "toolchain": toolchain() + "; target nvidia:sm_86", "fp": gpu_fp_note()}


def gpu_fp():
    """The GPU form's declared fp setting (laptop fix 7, the coordinator's decision): --fp-mode contract=off for every
    model (kernels and their host code). With contraction on, fusion in the model code flipped round_n in ULSG policies
    0 and 4 on the device (ULSG f64 failed its checks); the setting is per platform, not per model.
    PILOT_GPU_CONTRACT=fast is the switch back to the old behaviour (Mojo's default contraction, contract=fast)."""
    return [] if os.environ.get("PILOT_GPU_CONTRACT", "off") in ("fast", "on") else ["--fp-mode", "contract=off"]


def gpu_defines():
    """Diagnostic switch: PILOT_GPU_MATHGUARD=1 keeps contraction for the model code but makes the exact products of the
    double-double / float-float maths (rt: _two_prod, _tp32) explicit mul.rn on the device (-D MATH_NOFUSE). Mojo has
    no per-function contraction control (--fp-mode is per build), so this is the per-function protection."""
    return ["MATH_NOFUSE"] if os.environ.get("PILOT_GPU_MATHGUARD", "0") == "1" else []


def gpu_fp_note():
    return ("contract=off" if gpu_fp() else "contract=fast (FMA fusion on)") + \
           (", maths guard (exact products as mul.rn)" if gpu_defines() else "") + ", no fast-math"


def gpu_mathtest(prec, mode="run"):
    """Device self-test of pow, expm1, log1p (drv/mathtest_gpu.mojo) over the four models' traced arguments and a grid
    over their ranges (tools/math_args.json), against the host C library. mode emu: the same functions on the CPU."""
    d = os.path.join(BUILD, "mathtest", prec + ("_nofma" if gpu_fp() else "_fma") + ("_guard" if gpu_defines() else ""))
    os.makedirs(d, exist_ok=True)
    args = os.path.join(d, "args.bin")
    subprocess.run([sys.executable, os.path.join(HERE, "tools", "math_args.py"), args], check=True,
                   capture_output=True)
    exe = os.path.join(d, "mathtest")
    defs = gpu_defines() + (["PREC32"] if prec == "f32" else [])
    b = mojo_build(os.path.join(HERE, "drv", "mathtest_gpu.mojo"), d, exe, defines=defs,
                   extra=["--target-accelerator", "nvidia:sm_86"] + gpu_fp())
    out = os.path.join(d, f"mathtest_{mode}.json")
    t = time.perf_counter()
    p = subprocess.run([exe, mode, args, out], capture_output=True, text=True, env=env())
    if p.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("mathtest failed:\n" + (p.stdout + p.stderr)[-3000:])
    r = json.load(open(out))
    r.update({"mode": mode, "build_s": b, "run_s": time.perf_counter() - t, "fp": gpu_fp_note()})
    return r


def gpu_exe(model, prec):
    d = os.path.join(BUILD, "gpu", model, prec)
    exe = os.path.join(d, "gpu")
    if not os.path.exists(exe):
        raise RuntimeError(f"not built: run.sh gpu-build {model} {prec}")
    return d, exe


def data_dir(model):
    """The prepared data the run commands read (PILOT_DATA, else build/data/MODEL, made by run.sh data-prep)."""
    dd = os.environ.get("PILOT_DATA") or os.path.join(BUILD, "data", model)
    if not os.path.isfile(os.path.join(dd, "data.kv")):
        p = subprocess.run([os.path.join(HERE, "run.sh"), "data-prep", model, dd], capture_output=True, text=True)
        if not json.loads(p.stdout.strip().splitlines()[-1]).get("ok"):
            raise RuntimeError("data-prep failed: " + p.stdout[-1500:])
    return dd


def gpu_run(model, book, prec, out, mode="run"):
    s = sched(model)
    d, exe = gpu_exe(model, prec)
    N = book_n(s, book)
    path = out_file(s, book, out)
    cmd = [exe, mode, data_dir(model), str(N), str(REPS), "shipped" if book == "shipped" else "totals", path,
           os.path.join(out, "discrete_shipped.bin") if book == "shipped" else "-"]
    x = run_bin(cmd)
    best = min(x["runs_s"])
    r = {"route": "native", "book": book, "policies": N, "precision": prec, "device": x.get("device"),
         "compile_s": x.get("compile_s"), "h2d_s": x.get("h2d_s"), "warmup_s": x["warmup_s"], "runs_s": x["runs_s"],
         "best_s": best, "d2h_s": x.get("d2h_s"), "peak_device_mb": x.get("peak_device_mb"), "chunk": x["chunk"],
         "launches": x["launches"], "policies_per_s": N / best, "errors": errs(x["errors"]), "out": path,
         "toolchain": toolchain() + "; target nvidia:sm_86"}
    for k in ("transfer_s", "report_s", "calib_chunk", "calib_s"):
        if k in x:
            r[k] = x[k]
    if mode == "emu":
        r["device"] = "CPU execution of the kernel code (no GPU)"
    return r


def check_shipped(s, path):
    ref = np.fromfile(os.path.join(s["_inputs"], "results_shipped.bin"), "<f8")
    a = np.fromfile(path, "<f8")
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    scale = np.abs(ref).reshape(s["inputs"]["points"], len(s["quantities"]), -1).max(axis=2, keepdims=True)
    rel = (err.reshape(scale.shape[0], scale.shape[1], -1) / np.where(scale == 0, 1.0, scale)).max()
    return bool(ok.all()), int(ok.sum()), int((a == ref).sum()), a.size, float(rel)


def nested_check_cpu(s, model, prec, checks):
    """DV01 without a GPU: PTX of the three kernels, ptxas, the kernels' code on the CPU (shipped, twins1050), checker."""
    d, exe = gpu_exe(model, prec)
    ptx = os.path.join(d, "kernels_sm86.ptx")
    p = subprocess.run([exe, "ptx", ptx], capture_output=True, text=True, env=env())
    txt = open(ptx).read() if os.path.exists(ptx) else ""
    ext = sorted(set(l.split()[-1] for l in txt.splitlines() if l.startswith(".extern")))
    checks.append({"what": "PTX for sm_86 (no device)", "ok": p.returncode == 0 and ".target sm_86" in txt and not ext,
                   "detail": f"{len(txt.splitlines())} PTX lines, entries {txt.count('.entry')}, unresolved externs "
                             f"{ext or 'none'}, fma.rn instructions {txt.count('fma.rn')}"})
    mark = "// Generated by LLVM NVPTX Back-End"
    starts = [i for i in range(len(txt)) if txt.startswith(mark, i)]
    for j, a in enumerate(starts):
        part = txt[a:starts[j + 1]] if j + 1 < len(starts) else txt[a:]
        pj = os.path.join(d, f"kernel{j}_sm86.ptx")
        open(pj, "w").write(part)
        r = ptxas_info(pj)
        r["what"] += " " + ["policy kernel", "item kernel", "reduce kernel"][j] if j < 3 else ""
        checks.append(r)
    tmp = os.path.join(BUILD, "check", model, prec)
    sdir = os.path.join(BACKENDS, "schedule")
    script = os.path.normpath(os.path.join(sdir, s["check"]["script"]))
    idir = os.path.normpath(os.path.join(sdir, s["check"]["inputs_dir"]))
    for book, n, rows in (("shipped", s["inputs"]["points"], s["inputs"]["points"]), ("twins1050", 1050, 7)):
        o = os.path.join(tmp, book)
        shutil.rmtree(o, ignore_errors=True)
        os.makedirs(o)
        try:
            x = run_bin([exe, "emu", data_dir(model), str(n), str(rows), "0", o])
            ck = subprocess.run([sys.executable, script, book, o, idir], capture_output=True, text=True)
            g = np.fromfile(os.path.join(o, "dv01_device.bin")); c = np.fromfile(os.path.join(o, "dv01.bin"))
            checks.append({"what": f"cpu-execution {book}", "ok": (ck.returncode == 0) if prec == "f64" else None,
                           "detail": f"policy, item (item-major) and reduce kernels' code on the CPU, chunk "
                                     f"{x['chunk']}, errors {x['errors']}; device-order dv01 against index-order "
                                     f"dv01: max rel {float((np.abs(g - c) / np.maximum(np.abs(c), 1e-300)).max()):.2e}; "
                                     f"checker: " + (ck.stdout + ck.stderr).strip()[-700:]})
        except Exception as e:
            checks.append({"what": f"cpu-execution {book}", "ok": False, "detail": str(e)[-1500:]})
    return {"precision": prec, "checks": checks, "out": tmp}


def gpu_check_cpu(model, prec):
    checks = []
    s = sched(model)
    d = os.path.join(BUILD, "gpu", model, prec)
    try:
        if not os.path.exists(os.path.join(d, "gpu")):
            gpu_build(model, prec)
        checks.append({"what": "build for nvidia:sm_86", "ok": True,
                       "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"})
    except Exception as e:
        checks.append({"what": "build for nvidia:sm_86", "ok": False, "detail": str(e)[-1500:]})
        return {"precision": prec, "checks": checks}
    if s.get("levels"):
        return nested_check_cpu(s, model, prec, checks)
    d, exe = gpu_exe(model, prec)
    # 1. PTX for sm_86 without a device
    try:
        ptx = os.path.join(d, "kernel_sm86.ptx")
        p = subprocess.run([exe, "ptx", ptx], capture_output=True, text=True, env=env())
        txt = open(ptx).read() if os.path.exists(ptx) else ""
        ext = sorted(set(l.split()[-1] for l in txt.splitlines() if l.startswith(".extern")))
        nfma = sum(1 for l in txt.splitlines() if "fma.rn" in l)
        ok = p.returncode == 0 and ".target sm_86" in txt and not ext
        checks.append({"what": "PTX for sm_86 (no device)", "ok": ok,
                       "detail": f"{len(txt.splitlines())} PTX lines, .target sm_86, entries "
                                 f"{txt.count('.entry')}, unresolved externs {ext or 'none'}, fma.rn instructions "
                                 f"{nfma} ({gpu_fp_note()})"})
        # the file holds two PTX modules (main kernel, reduce kernel): assemble each
        mark = "// Generated by LLVM NVPTX Back-End"
        k2 = txt.find(mark, txt.find(mark) + 1)
        parts = [txt[:k2], txt[k2:]] if k2 > 0 else [txt]
        for j, part in enumerate(parts):
            pj = os.path.join(d, ["kernel_main_sm86.ptx", "kernel_reduce_sm86.ptx"][j])
            open(pj, "w").write(part)
            asm = ptxas_info(pj)
            asm["what"] += [" main kernel", " reduce kernel"][j]
            checks.append(asm)
    except Exception as e:
        checks.append({"what": "PTX for sm_86 (no device)", "ok": False, "detail": str(e)[-1500:]})
    # 2. the kernel's code on the CPU, same blocks, same reduction order: shipped and timing books
    tmp = os.path.join(BUILD, "check", model, prec)
    shutil.rmtree(tmp, ignore_errors=True)
    for book in ("shipped", "timing"):
        try:
            r = gpu_run(model, book, prec, tmp, mode="emu")
            if book == "shipped":
                ok, nok, nbit, n, rel = check_shipped(s, r["out"])
                checks.append({"what": "cpu-execution shipped", "ok": ok if prec == "f64" else True,
                               "detail": f"kernel code on the CPU, shipped book: {nok}/{n} within tolerance, "
                                         f"{nbit} bit-equal, max diff relative to the policy's largest value "
                                         f"{rel:.2e}; errors {r['errors']}"})
            else:
                ref = np.fromfile(os.path.join(s["_inputs"], "expected_timing.bin"), "<f8")
                a = np.fromfile(r["out"], "<f8")
                e = np.abs(a - ref)
                ok = bool(((e <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)).all())
                checks.append({"what": "cpu-execution timing", "ok": ok if prec == "f64" else True,
                               "detail": f"kernel code on the CPU, timing book ({r['policies']} policies, chunk "
                                         f"{r['chunk']}, {r['launches']} launches): max rel diff "
                                         f"{float((e / np.where(ref == 0, 1, np.abs(ref))).max()):.2e}; "
                                         f"{int((a == ref).sum())}/{a.size} bit-equal"})
            for cs in ("shipped", "timing"):
                pass
        except Exception as e:
            checks.append({"what": f"cpu-execution {book}", "ok": False, "detail": str(e)[-1500:]})
    # 3. the existing checker on the CPU execution's outputs
    for book in ("shipped", "timing"):
        try:
            p = subprocess.run([sys.executable, os.path.join(s["_inputs"], s["check"]["script"]), book, tmp,
                                s["_inputs"]], capture_output=True, text=True)
            checks.append({"what": f"checker {s['check']['script']} {book} (CPU execution)",
                           "ok": (p.returncode == 0) if prec == "f64" else None,
                           "detail": (p.stdout + p.stderr).strip()[-600:]})
        except Exception as e:
            checks.append({"what": f"checker {book}", "ok": False, "detail": str(e)})
    return {"precision": prec, "checks": checks, "out": tmp}


def ptxas_info(ptx):
    """Assemble the PTX with ptxas (from the nvidia-cuda-nvcc pip wheel, if installed) for registers and spills."""
    cand = [os.environ.get("PILOT_PTXAS", ""), os.path.join(VENV, "bin", "ptxas")]
    try:
        import glob
        cand += glob.glob(os.path.join(VENV, "lib", "python3*", "site-packages", "nvidia", "cuda_nvcc", "bin", "ptxas"))
        cand += glob.glob(os.path.join(VENV, "lib", "python3*", "site-packages", "nvidia", "cu13", "bin", "ptxas"))
    except Exception:
        pass
    exe = next((c for c in cand if os.path.exists(c)), shutil.which("ptxas"))
    if not exe:
        return {"what": "ptxas sm_86 (registers, spills)", "ok": None, "detail": "ptxas not available"}
    p = subprocess.run([exe, "-arch=sm_86", "-v", ptx, "-o", ptx + ".cubin"], capture_output=True, text=True)
    info = [l.strip() for l in (p.stdout + p.stderr).splitlines() if "registers" in l or "spill" in l or "stack" in l]
    return {"what": "ptxas sm_86 (registers, spills)", "ok": p.returncode == 0,
            "detail": "; ".join(info)[-1200:] or (p.stdout + p.stderr)[-800:]}


def gpu_routes():
    return {"routes": [{"route": "native", "default": True,
                        "detail": "Mojo kernel (max.gpu, MAX 26.7.0) compiled by mojo build for nvidia:sm_86"}]}


# ---------------------------------------------------------------------------------------------------- main
def main(argv):
    cmd = argv[0] if argv else ""
    base = {"platform": PLATFORM, "command": cmd, "model": None, "ok": False, "error": None}
    try:
        if cmd == "loop-build":
            base["model"] = argv[1]
            base.update(loop_build(argv[1], argv[2]))
        elif cmd == "loop-run":
            base["model"] = argv[1]
            base.update(loop_run(argv[1], argv[2], argv[3], argv[4], argv[5]))
        elif cmd == "gpu-build":
            base["model"] = argv[1]
            base.update(gpu_build(argv[1], argv[2]))
        elif cmd == "gpu-run":
            if os.environ.get("PILOT_GPU_ROUTE", "native") != "native":
                raise ValueError("the Mojo back end has one GPU route: native")
            base["model"] = argv[1]
            base.update(gpu_run(argv[1], argv[2], argv[3], argv[4]))
        elif cmd == "gpu-check-cpu":
            base["model"] = argv[1]
            base.update(gpu_check_cpu(argv[1], argv[2]))
        elif cmd == "gpu-mathtest":
            base.update(gpu_mathtest(argv[1], argv[2] if len(argv) > 2 else "run"))
        elif cmd == "gpu-routes":
            base.update(gpu_routes())
        else:
            raise ValueError(f"unknown command {cmd!r}")
        base["ok"] = True
        if cmd == "gpu-check-cpu":
            base["ok"] = all(c["ok"] is not False for c in base["checks"])
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        base["ok"] = False
        base["error"] = f"{type(e).__name__}: {e}"[-3000:]
    emit(base)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
