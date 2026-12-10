"""The Rust back end's commands (BACKEND-TASK section 4), behind run.sh. Prints one JSON object on the last stdout line.

  loop-build MODEL PREC                 generate model.rs from the schedule, build the host binary (CPU loop form)
  loop-run MODEL BOOK WORKERS PREC OUT  the CPU loop form
  gpu-build MODEL PREC                  generate, build the host binary and the PTX kernel (rustc nvptx64, sm_86)
  gpu-run MODEL BOOK PREC OUT           the GPU form on device 0 (cudarc host, driver JIT of the PTX)
  gpu-check-cpu MODEL PREC              without a GPU: PTX for sm_86, ptxas if present, the kernel's driver and body
                                        run on the CPU (shipped and timing books, checked), precision test vs f64
  gpu-routes                            the GPU routes: native (Rust kernel); device maths libdevice or libm

Only the standard library is used here; numpy is needed only by the existing checkers and precision_check.py.
"""
import json, os, re, shutil, subprocess, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)
BUILD = os.environ.get("PILOT_BUILD_DIR", os.path.join(HERE, "build"))
PLATFORM = "rust"
STABLE = "1.97.0"
NIGHTLY = "nightly-2026-11-20"
# R2 (alignment round): GPU kernels with floating-point contraction ON, as a device compiler's default (nvcc
# --fmad=true): LLVM's NVPTX back end fuses a*b+c into fma only when asked (rustc sets no fast-math or contract flags),
# so the level is set explicitly; no fast-math.
PTX_RUSTFLAGS = "-C target-cpu=sm_86 -C llvm-args=-nvptx-fma-level=2"
# R1 (owner's decision: each platform at its optimal settings): the host's instruction set and floating-point
# contraction ON (LLVM's -fp-contract=fast: a*b+c may be fused into an FMA; no reassociation, no fast-math); with
# opt-level 3, fat LTO and one codegen unit (host/Cargo.toml [profile.release]).
HOST_RUSTFLAGS = os.environ.get("RB_HOST_RUSTFLAGS", "-C target-cpu=native -C llvm-args=-fp-contract=fast")
PGO_DEFAULT = False          # decided by measurement (REPORT.md, "Settings used for the benchmark")


def env():
    e = dict(os.environ)
    tc = os.path.join(HERE, ".toolchain")
    if os.path.isfile(os.path.join(tc, "cargo", "bin", "cargo")):
        e["RUSTUP_HOME"] = os.path.join(tc, "rustup")
        e["CARGO_HOME"] = os.path.join(tc, "cargo")
        e["PATH"] = os.path.join(tc, "cargo", "bin") + os.pathsep + e.get("PATH", "")
    return e


def sched(model):
    p = os.path.join(BACK, "schedule", f"{model}.json")
    s = json.load(open(p))
    s["_path"] = p
    s["_inputs"] = os.path.normpath(os.path.join(BACK, "schedule", s["inputs"]["dir"]))
    return s


def toolchain():
    e = env()
    try:
        v = subprocess.run(["rustc", f"+{STABLE}", "-V"], capture_output=True, text=True, env=e).stdout.strip()
    except Exception:
        v = "?"
    return f"{v} (host, x86-64); {NIGHTLY} nvptx64-nvidia-cuda (kernel); cudarc 0.19.10 (driver API); libm 0.2.15"


def gen(model, prec):
    s = sched(model)
    d = os.path.join(BUILD, model, prec)
    os.makedirs(d, exist_ok=True)
    t = time.perf_counter()
    cmd = [sys.executable, os.path.join(HERE, "gen.py"), s["_path"], prec, d]
    if prec == "mixed" and os.environ.get("RB_DOUBLE") is not None:      # a double set in place of the schedule's
        cmd += ["--double", os.environ["RB_DOUBLE"]]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return s, d, time.perf_counter() - t


def cargo(args, cwd, extra_env):
    e = env()
    e.update(extra_env)
    p = subprocess.run(["cargo"] + args, cwd=cwd, env=e, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("cargo failed:\n" + p.stderr[-4000:])
    return p


def pgo_on():
    """Profile-guided optimisation of the CPU loop form (rustc -C profile-generate / profile-use with the tool
    chain's llvm-profdata, rustup component llvm-tools): RB_PGO=1 turns it on, RB_PGO=0 off; default PGO_DEFAULT."""
    v = os.environ.get("RB_PGO")
    return PGO_DEFAULT if v is None else v == "1"


def build_host(model, prec, pgo=None):
    """The host binary (CPU loop form, GPU host, CPU run of the kernels). With PGO: an instrumented build, a training
    run of the CPU loop form on the shipped book only (1 worker, one pass), then the optimised build; the time
    returned covers all three."""
    s, d, gs = gen(model, prec)
    pgo = pgo_on() if pgo is None else pgo
    feats = "gpu,levels" if "levels" in s else "gpu"
    base_env = {"RB_GEN": d, "RB_CHECK": json.dumps(s["check"])}
    t = time.perf_counter()
    train_s = None
    flags = HOST_RUSTFLAGS
    if pgo:
        prof = os.path.join(BUILD, "pgo", model, prec)
        shutil.rmtree(prof, ignore_errors=True)
        os.makedirs(prof)
        cargo([f"+{STABLE}", "build", "--release", "--features", feats], os.path.join(HERE, "host"),
              dict(base_env, CARGO_TARGET_DIR=os.path.join(BUILD, "target-pgo-gen"),
                   RUSTFLAGS=f"{HOST_RUSTFLAGS} -C profile-generate={prof}"))
        t1 = time.perf_counter()
        p = subprocess.run([os.path.join(BUILD, "target-pgo-gen", "release", "rbk"), "loop", "shipped", "1",
                            os.path.join(prof, "train-out"), data_dir(model)], capture_output=True, text=True,
                           env=dict(env(), PILOT_REPS="1"))
        if p.returncode != 0:
            raise RuntimeError("PGO training run failed: " + (p.stdout + p.stderr)[-2000:])
        train_s = time.perf_counter() - t1
        sysroot = subprocess.run(["rustc", f"+{STABLE}", "--print", "sysroot"], capture_output=True, text=True,
                                 env=env()).stdout.strip()
        profdata = os.path.join(sysroot, "lib", "rustlib", "x86_64-unknown-linux-gnu", "bin", "llvm-profdata")
        raws = [os.path.join(prof, f) for f in os.listdir(prof) if f.endswith(".profraw")]
        subprocess.run([profdata, "merge", "-o", os.path.join(prof, "merged.profdata")] + raws, check=True,
                       capture_output=True)
        flags = f"{HOST_RUSTFLAGS} -C profile-use={os.path.join(prof, 'merged.profdata')}"
    cargo([f"+{STABLE}", "build", "--release", "--features", feats], os.path.join(HERE, "host"),
          dict(base_env, CARGO_TARGET_DIR=os.path.join(BUILD, "target"), RUSTFLAGS=flags))
    shutil.copy2(os.path.join(BUILD, "target", "release", "rbk"), os.path.join(d, "rbk"))
    data = data_dir(model)
    with open(os.path.join(d, "run.env"), "w") as f:                    # for run.sh's Python-free run commands
        f.write(f"RB_INPUTS='{data}'\nRB_TOOLCHAIN='{toolchain()}'\n")
    el = time.perf_counter() - t
    build_host.last = {"pgo": "on" if pgo else "off", "pgo_train_s": train_s}
    return s, d, gs, el


def data_dir(model):
    """The native data layer's output for MODEL (run.sh data-prep; Rust), made once per build folder: what loop-run,
    gpu-run and the CPU runs of the kernels read in place of the old prepared folders."""
    out = os.path.join(BUILD, "data", model)
    if not os.path.isfile(os.path.join(out, "data.json")):
        p = subprocess.run([os.path.join(HERE, "run.sh"), "data-prep", model, out], capture_output=True, text=True,
                           env=env())
        r = json.loads([l for l in p.stdout.splitlines() if l.startswith("{")][-1])
        if not r["ok"]:
            raise RuntimeError("data-prep: " + r["error"])
    return out


# device maths: libdevice (default; the bitcode from the nvidia-cuda-nvcc wheel, put there by setup.sh) or the libm
# crate's fdlibm ports (RB_GPU_MATHS=libm, the route before the speed round)
LIBDEVICE = os.path.join(HERE, ".toolchain", "libdevice", "libdevice.10.bc")


def gpu_maths():
    v = os.environ.get("RB_GPU_MATHS", "libdevice")
    if v not in ("libdevice", "libm"):
        raise RuntimeError(f"RB_GPU_MATHS={v}: libdevice or libm")
    return v


def build_ptx(model, prec, d):
    t = time.perf_counter()
    feats = ["levels"] if os.path.isfile(os.path.join(d, "level.rs")) and "levels" in sched(model) else []
    flags = PTX_RUSTFLAGS
    if gpu_maths() == "libm":
        feats.append("libm_maths")
    else:
        if not os.path.isfile(LIBDEVICE):
            raise RuntimeError(f"no libdevice at {LIBDEVICE}: run ./setup.sh (or RB_GPU_MATHS=libm for the libm route)")
        flags += f" -C link-arg={LIBDEVICE}"
    lv = ["--features", ",".join(feats)] if feats else []
    cargo([f"+{NIGHTLY}", "build", "--release", "--target", "nvptx64-nvidia-cuda", "-Z", "build-std=core"] + lv,
          os.path.join(HERE, "kernel"),
          {"RB_GEN": d, "CARGO_TARGET_DIR": os.path.join(BUILD, "target-ptx-" + gpu_maths()), "RUSTFLAGS": flags})
    shutil.copy2(os.path.join(BUILD, "target-ptx-" + gpu_maths(), "nvptx64-nvidia-cuda", "release", "rbkernel.ptx"),
                 os.path.join(d, "kernel.ptx"))
    with open(os.path.join(d, "kernel_maths"), "w") as f:      # gpu-run reports it
        f.write(gpu_maths() + "\n")
    el = time.perf_counter() - t
    with open(os.path.join(d, "kernel_build_s"), "w") as f:        # gpu-run's compile_s includes it (rule R4)
        f.write(f"{el:.6f}\n")
    return el


def binary(model, prec):
    p = os.path.join(BUILD, model, prec, "rbk")
    if not os.path.isfile(p):
        raise RuntimeError(f"not built: run ./run.sh loop-build {model} {prec} first")
    return p


def run_bin(args):
    p = subprocess.run(args, capture_output=True, text=True, env=env())
    lines = [l for l in p.stdout.splitlines() if l.startswith("{")]
    if not lines:
        raise RuntimeError((p.stdout + p.stderr)[-3000:])
    r = json.loads(lines[-1])
    if r.get("error"):
        raise RuntimeError(r["error"] + ("\n" + p.stderr[-2000:] if r["error"] == "panic" else ""))
    return r


# ------------------------------------------------------------------------------------------------ commands
def loop_build(model, prec):
    t = time.perf_counter()
    _s, _d, gs, bs = build_host(model, prec)
    return {"precision": prec, "generate_s": gs, "build_s": bs, "wall_s": time.perf_counter() - t,
            **build_host.last, "toolchain": toolchain()}


def loop_run(model, book, workers, prec, out):
    s = sched(model)
    r = run_bin([binary(model, prec), "loop", book, str(int(workers)), out, data_dir(model)])
    r["toolchain"] = toolchain()
    return r


def gpu_build(model, prec):
    _s, d, gs, bs = build_host(model, prec)
    ps = build_ptx(model, prec, d)
    return {"route": "native", "maths": gpu_maths(), "precision": prec, "generate_s": gs, "build_s": bs + ps, "build_host_s": bs,
            "build_kernel_s": ps, "toolchain": toolchain()}


def gpu_run(model, book, prec, out):
    s = sched(model)
    d = os.path.join(BUILD, model, prec)
    ptx = os.path.join(d, "kernel.ptx")
    if not os.path.isfile(ptx):
        raise RuntimeError(f"not built: run ./run.sh gpu-build {model} {prec} first")
    r = run_bin([binary(model, prec), "gpu", book, out, data_dir(model), ptx])
    r["toolchain"] = toolchain()
    return r


def ptxas():
    for p in [os.environ.get("PTXAS", ""), shutil.which("ptxas") or "",
              os.path.join(HERE, ".venv", "bin", "ptxas")]:
        if p and os.path.isfile(p):
            return p
    import glob
    g = glob.glob(os.path.join(HERE, ".venv", "lib", "python3*", "site-packages", "nvidia", "cu13", "bin", "ptxas"))
    return g[0] if g else None


def compare(ref_path, out_path):
    import array
    a, b = array.array("d"), array.array("d")
    a.frombytes(open(ref_path, "rb").read())
    b.frombytes(open(out_path, "rb").read())
    if len(a) != len(b):
        return False, f"size {len(b)} != {len(a)}"
    ok = beq = 0
    mrel = 0.0
    for x, y in zip(a, b):
        d = abs(x - y)
        if d <= 1e-6 + 1e-10 * abs(x) or x == y:
            ok += 1
        if x == y:
            beq += 1
        rel = d / (abs(x) if x != 0 else 1.0)
        mrel = max(mrel, rel)
    return ok == len(a), f"{ok}/{len(a)} within tolerance, {beq} bit-equal, max rel diff {mrel:.2e}"


def checker(s):
    """(script, inputs folder) of the model's existing checker"""
    sc = os.path.join(s["_inputs"], s["check"]["script"]) if "inputs_dir" not in s["check"] else \
        os.path.normpath(os.path.join(BACK, "schedule", s["check"]["script"]))
    idir = s["_inputs"] if "inputs_dir" not in s["check"] else \
        os.path.normpath(os.path.join(BACK, "schedule", s["check"]["inputs_dir"]))
    return sc, idir


def gpu_check_cpu_levels(model, prec, s, d, checks):
    """DV01: the two kernels' driver and bodies on the CPU, shipped and twins1050, checked; precision vs f64"""
    sc, idir = checker(s)
    for book in ("shipped", "twins1050"):
        out = os.path.join(BUILD, "check", model, prec, book)
        r = run_bin([os.path.join(d, "rbk"), "emu", book, out, data_dir(model)])
        p = subprocess.run([sys.executable, sc, book, out, idir], capture_output=True, text=True)
        lines = [l for l in p.stdout.splitlines() if l.strip() and "missing" not in l]
        checks.append({"what": f"cpu-execution-{book}", "ok": (p.returncode == 0) if prec == "f64" else True,
                       "detail": f"policy kernel + item kernel (one thread per item and policy, item-major, blocks "
                                 f"of 128) + reduce, on the CPU, GPU pow; {r['policies']} policies, chunk "
                                 f"{r['chunk']}; checker: " + " | ".join(lines)})
        dd = os.path.join(out, "dv01.bin")
        import array
        a, b = array.array("d"), array.array("d")
        a.frombytes(open(dd, "rb").read()); b.frombytes(open(os.path.join(out, "dv01_device.bin"), "rb").read())
        mr = max(abs(x - y) / max(abs(x), 1e-300) for x, y in zip(a, b))
        checks.append({"what": f"device-order-dv01-{book}", "ok": True,
                       "detail": f"dv01 from the device reductions (block-partial order) vs index order: max rel {mr:.2e}"})
        # the device-order totals judged by the precision test's thresholds, against the index-order outputs
        dev = os.path.join(out, "device-order")
        os.makedirs(dev, exist_ok=True)
        for src, dst in (("liability_pv.bin", "liability_pv.bin"), ("dv01_device.bin", "dv01.bin"),
                         ("cs01_device.bin", "cs01.bin")):
            shutil.copy2(os.path.join(out, src), os.path.join(dev, dst))
        p = subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"), model, out, dev],
                           capture_output=True, text=True)
        lines = [l for l in p.stdout.splitlines() if l.strip()]
        checks.append({"what": f"device-order-vs-precision-thresholds-{book}", "ok": p.returncode == 0,
                       "detail": " | ".join(lines)})
        if prec != "f64":
            ref = os.path.join(BUILD, "check", model, "f64", book)
            if os.path.isfile(os.path.join(ref, "dv01.bin")):
                p = subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"), model, ref,
                                    out], capture_output=True, text=True)
                lines = [l for l in p.stdout.splitlines() if l.strip()]
                checks.append({"what": f"precision-test-{book}", "ok": p.returncode == 0, "detail": " | ".join(lines)})
            else:
                checks.append({"what": f"precision-test-{book}", "ok": None, "detail": "no f64 run: not checked"})
    return {"precision": prec, "checks": checks, "ok": all(c["ok"] is not False for c in checks)}


def gpu_check_cpu(model, prec):
    s = sched(model)
    checks = []
    d = os.path.join(BUILD, model, prec)
    # 1. the kernel for the device, without the device
    try:
        _s, d, gs, bs = build_host(model, prec)
        ps = build_ptx(model, prec, d)
        ptx = os.path.join(d, "kernel.ptx")
        txt = open(ptx).read()
        fma = len(re.findall(r"\bfma\.", txt))
        f64ops = len(re.findall(r"\.f64\b", txt))
        checks.append({"what": "ptx-sm_86", "ok": ".target sm_86" in txt and ".entry rb_main" in txt,
                       "detail": f"rustc {NIGHTLY} nvptx64 -> {len(txt)} bytes of PTX in {ps:.1f} s; .target sm_86; "
                                 f"{f64ops} f64 instructions; {fma} fma (contraction on, rule R2: a multiply feeding an "
                                 f"add or subtract is LLVM fmuladd, fused by the NVPTX back end)"})
    except Exception as e:
        checks.append({"what": "ptx-sm_86", "ok": False, "detail": str(e)[-2000:]})
        return {"precision": prec, "checks": checks, "ok": False}
    pa = ptxas()
    if pa:
        p = subprocess.run([pa, "-arch=sm_86", "-v", ptx, "-o", os.path.join(d, "kernel.cubin")], capture_output=True,
                           text=True)
        info = " ".join(l.split(":", 1)[-1].strip() for l in p.stderr.splitlines()
                        if "rb_main" in l or "registers" in l or "stack frame" in l)
        ents = re.findall(r"Function properties for (rb_\w+)\s*\n\s*(.*?)\n.*?Used (\d+) registers", p.stderr, re.S)
        want = ("rb_top", "rb_item") if "levels" in s else ("rb_main",)
        det = f"ptxas {os.path.basename(os.path.dirname(os.path.dirname(pa)))}: " + (
            "; ".join(f"{e[0]}: {e[1].strip()}, {e[2]} registers" for e in ents if e[0] in want) or info[:300])
        checks.append({"what": "ptxas-sm_86", "ok": p.returncode == 0, "detail": det if p.returncode == 0 else p.stderr[-1500:]})
    else:
        checks.append({"what": "ptxas-sm_86", "ok": None, "detail": "ptxas not found (setup.sh --ptxas installs the "
                                                                   "nvidia-cuda-nvcc wheel): not checked"})
    if "levels" in s:
        return gpu_check_cpu_levels(model, prec, s, d, checks)
    # 2. the kernel's driver and body on the CPU: shipped and timing books
    out = os.path.join(BUILD, "check", model, prec)
    os.makedirs(out, exist_ok=True)
    r = run_bin([os.path.join(d, "rbk"), "emu", "shipped", out, data_dir(model)])
    ok, det = compare(os.path.join(s["_inputs"], "results_shipped.bin"), r["out"])
    checks.append({"what": "cpu-execution-shipped", "ok": ok if prec == "f64" else True,
                   "detail": f"kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book "
                             f"per policy vs references: {det}; flags {r['errors']['flags']}"})
    r2 = run_bin([os.path.join(d, "rbk"), "emu", "timing", out, data_dir(model)])
    ok2, det2 = compare(os.path.join(s["_inputs"], "expected_timing.bin"), r2["out"])
    checks.append({"what": "cpu-execution-timing", "ok": ok2 if prec == "f64" else True,
                   "detail": f"timing book ({r2['policies']} policies, chunks of {r2['chunk']}, {r2['launches']} "
                             f"launches) totals vs expected: {det2}"})
    if prec == "f64":
        for book in ("shipped", "timing"):
            p = subprocess.run([sys.executable, os.path.join(s["_inputs"], s["check"]["script"]), book, out,
                                s["_inputs"]], capture_output=True, text=True)
            last = [l for l in p.stdout.splitlines() if l.strip()][-1:] or [p.stderr[-300:]]
            checks.append({"what": f"checker-{book}", "ok": p.returncode == 0 and "PASS" in last[0],
                           "detail": last[0]})
    else:
        ref = os.path.join(BUILD, "check", model, "f64")
        if os.path.isfile(os.path.join(ref, s["check"]["timing_out"])):
            p = subprocess.run([sys.executable, os.path.join(BACK, "precision", "precision_check.py"), model, ref, out],
                               capture_output=True, text=True)
            lines = [l for l in p.stdout.splitlines() if l.strip()]
            checks.append({"what": "precision-test", "ok": p.returncode == 0, "detail": " | ".join(lines)[-1500:]})
        else:
            checks.append({"what": "precision-test", "ok": None,
                           "detail": f"no f64 reference: run ./run.sh gpu-check-cpu {model} f64 first"})
    return {"precision": prec, "checks": checks, "ok": all(c["ok"] is not False for c in checks), "out": out}


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    base = {"platform": PLATFORM, "command": cmd, "model": args[0] if args and cmd != "gpu-routes" else None}
    try:
        if cmd == "loop-build": r = loop_build(*args[:2])
        elif cmd == "loop-run": r = loop_run(*args[:5])
        elif cmd == "gpu-build": r = gpu_build(*args[:2])
        elif cmd == "gpu-run": r = gpu_run(*args[:4])
        elif cmd == "gpu-check-cpu": r = gpu_check_cpu(*args[:2])
        elif cmd == "gpu-routes": r = {"routes": ["native"], "maths": gpu_maths(), "maths_routes": ["libdevice", "libm"],
                                          "maths_switch": "RB_GPU_MATHS=libm (default libdevice)"}
        else: raise SystemExit(f"unknown command {cmd!r}")
        base.update({"ok": True, "error": None})
        base.update(r)
    except Exception as e:
        base.update({"ok": False, "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-3000:]})
    sys.stdout.write(json.dumps(base) + "\n")


if __name__ == "__main__":
    main()
