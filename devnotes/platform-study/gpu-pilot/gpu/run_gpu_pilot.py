"""The GPU pilot in one command (for the Windows laptop; runs anywhere with the tools):

    python gpu/run_gpu_pilot.py [--models myga,ulsg,va] [--sizes timing,100000,1000000] [--precs double,float]
                                [--routes cpu,cupy,ilgpu] [--reps 3] [--out gpu/results-windows] [--quick]

For each model, book size and precision it runs:
- CPU: the C# loop form on 1 thread and on all cores. The C# recursive form runs only up to 100,000 policies.
- Route a: the CUDA C++ kernel generated from the schedule, compiled at run time by NVRTC through CuPy.
- Route b: the C# kernel generated for ILGPU.
Each case gets a warm-up run and `reps` timed runs. Its totals are checked against the expected totals with the
model's tolerance (1e-6 + 1e-10 x abs(reference)). The expected totals are those of the shipped policies, each
counted as often as the book repeats it. For float32 the largest relative difference is reported. On the timing
book, route a is also checked policy by policy on the shipped book. Recorded per case: compile time,
host-to-device and device-to-host time apart from the kernel time, and peak device memory. Failures are recorded
with their error text and the run goes on. Writes OUT/results.json and OUT/results.md.
Nothing identifying is recorded beyond the CPU and GPU model, driver and versions."""
import datetime, json, os, platform, subprocess, sys, time, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

LOG = None


def log(msg):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    if LOG:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def sh(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str))
        return (p.stdout + p.stderr).strip()
    except Exception as e:
        return f"not available ({type(e).__name__})"


def machine():
    m = {"date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
         "os": platform.platform(), "python": sys.version.split()[0], "logical_cpus": os.cpu_count()}
    try:
        if os.name == "nt":
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            m["cpu_model"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        else:
            m["cpu_model"] = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except Exception:
        m["cpu_model"] = platform.processor()
    m["nvidia_smi"] = sh(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,pstate,power.limit,clocks.max.sm,"
                          "clocks.max.mem", "--format=csv,noheader"])
    head = [l for l in sh(["nvidia-smi"]).splitlines() if "CUDA Version" in l]
    m["nvidia_smi_cuda"] = head[0].strip(" |") if head else None
    if os.name == "nt":
        m["power_plan"] = sh(["powercfg", "/getactivescheme"])
    try:
        import psutil
        b = psutil.sensors_battery()
        m["on_mains"] = None if b is None else bool(b.power_plugged)
        m["physical_cores"] = psutil.cpu_count(logical=False)
        m["memory_gb"] = psutil.virtual_memory().total / 2 ** 30
    except Exception:
        pass
    for mod in ("numpy", "cupy", "cuda.bindings"):
        try:
            m[mod] = __import__(mod, fromlist=["_"]).__version__
        except Exception as e:
            m[mod] = f"not available ({type(e).__name__})"
    return m


def check(a, ref):
    a, ref = np.asarray(a), np.asarray(ref)
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    rel = err / np.where(ref == 0, 1.0, np.abs(ref))
    sig = np.abs(ref) >= 1e-3 * max(1.0, float(np.abs(ref).max()))
    return {"values": int(a.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
            "pass": bool(ok.all()), "max_abs_diff": float(err.max()), "max_rel_diff": float(rel.max()),
            "max_rel_diff_significant": float(rel[sig].max()) if sig.any() else 0.0}


def book_size(spec_, s):
    return spec_.timing_policies if s == "timing" else int(s)


# ------------------------------------------------------------------------------------------------ CPU baselines
def cpu_threads(a, ncpu):
    """--cpu-threads 1,4,8 (or "all" for every logical CPU); default: 1 and all."""
    if not a.cpu_threads:
        return sorted({1, ncpu})
    return sorted({ncpu if x.strip() == "all" else int(x) for x in a.cpu_threads.split(",") if x.strip()})


def cpu_cases(sp, N, a, res, built):
    from pilot import cs
    ncpu = os.cpu_count() or 1
    bdir = os.path.join(a.build, "cpu", sp.name)
    if sp.name not in built:
        g = cs.generate(bdir, sp.cfg_path)
        for f in cs.FORMS:
            b = cs.build_form(os.path.join(bdir, f), clean=True)
            res.setdefault("builds", {})[f"cpu/{sp.name}/{f}"] = {"generate_s": g["schedule_s"], "build_s": b["build_s"]}
        built.add(sp.name)
    from gpu_routes import Inputs
    inp = Inputs(sp.input_dir)
    exp = inp.expected_totals(N)
    out = []
    forms = ["loop"] + (["recursive"] if N <= 100000 else [])
    for form in forms:
        for th in cpu_threads(a, ncpu):
            key = {"model": sp.name, "size": N, "route": f"cpu_{form}", "threads": th, "precision": "float64"}
            try:
                tf = os.path.join(a.out, "tmp", f"cpu_{sp.name}_{form}_{N}_{th}.bin")
                os.makedirs(os.path.dirname(tf), exist_ok=True)
                x = cs.run(os.path.join(bdir, form), inp.dir, str(N), th, reps=a.reps,
                           min_sample_s=0.0 if N > 20000 else 0.5, totals=tf)
                tot = np.fromfile(tf, "<f8").reshape(len(inp.Q), inp.T)
                key.update({"best_s": x["best_s"], "first_run_s": x["first_run_s"], "load_s": x["load_inputs_s"],
                            "policies_per_s": N / x["best_s"], "peak_host_mb": x["peak_working_set_mb"],
                            "errors": x["errors"], "check": check(tot, exp)})
                log(f"{sp.name} {N:,} cpu {form} x{th}: best {x['best_s']:.3f} s, {N / x['best_s']:,.0f} pol/s, "
                    f"check {'pass' if key['check']['pass'] else 'FAIL'}")
            except Exception as e:
                key["error"] = f"{type(e).__name__}: {e}"
                log(f"{sp.name} {N:,} cpu {form} x{th}: ERROR {e}")
            out.append(key)
    return out


# ------------------------------------------------------------------------------------------------ route a
def cupy_cases(sp, N, prec, a, res, cache):
    from gpu_build import generate
    from gpu_routes import open_device, GpuModel, Inputs, calibrate_chunk
    key = {"model": sp.name, "size": N, "route": "gpu_a_cupy", "precision": "float64" if prec == "double" else "float32"}
    try:
        d, meta = generate(sp.name, prec, os.path.join(a.build, "gpu"))
        if a.device_route == "sim":                       # no GPU: the shim of this model and precision
            from gpu_build import build_shim
            dev = open_device("sim", build_shim(d)["lib"])
        else:
            if "dev" not in cache:
                cache["dev"] = open_device(a.device_route)
                res["gpu_device"] = cache["dev"].info()
                log(f"route a device: {res['gpu_device']}")
            dev = cache["dev"]
        mk = (sp.name, prec)
        if mk not in cache:
            src = open(os.path.join(d, "kernel.cu")).read()
            cache[mk] = GpuModel(dev, src, meta)
            res.setdefault("builds", {})[f"gpu_a/{sp.name}/{prec}"] = {"generate_s": meta["generate_s"],
                                                                      "nvrtc_compile_s": cache[mk].compile_s}
            log(f"{sp.name} {prec}: NVRTC compile {cache[mk].compile_s:.2f} s")
        gm = cache[mk]
        inp = Inputs(sp.input_dir)
        mem0 = dev.mem_used()
        if N == sp.timing_policies:                        # per policy, on the shipped book
            gm.upload(inp, inp.P, True)
            _t, err, pp, _x = gm.run(inp.T, 4096, perpol=True)
            key["check_shipped_per_policy"] = check(pp, inp.ref_shipped)
        key["h2d_s"] = gm.upload(inp, N, not a.modular)
        key["device_data_mb"] = gm.data_bytes / 2 ** 20
        chunk, cal = calibrate_chunk(gm, inp.T)
        runs, x = [], None
        for r in range(a.reps + 1):                        # the first is the warm-up
            tot, err, _pp, x = gm.run(inp.T, chunk)
            runs.append(x["kernel_s"])
        key.update({"chunk": chunk, "first_run_s": runs[0], "warm_runs_s": runs[1:], "best_s": min(runs[1:] or runs),
                    "d2h_s": x["d2h_s"], "launches": x["launches"], "max_launch_s": x["max_launch_s"],
                    "peak_device_alloc_mb": gm.peak_alloc / 2 ** 20,
                    "device_used_mb": (dev.mem_used() - mem0) / 2 ** 20, "errors": err.tolist(),
                    "compile_s": gm.compile_s, "check": check(tot, inp.expected_totals(N))})
        key["policies_per_s"] = N / key["best_s"]
        log(f"{sp.name} {N:,} route a {prec}: kernel best {key['best_s']:.3f} s ({key['policies_per_s']:,.0f} pol/s), "
            f"h2d {key['h2d_s']:.3f} s, d2h {key['d2h_s']:.4f} s, chunk {chunk}, device {key['peak_device_alloc_mb']:.0f} MB, "
            f"check {'pass' if key['check']['pass'] else 'not within tolerance'} (max rel {key['check']['max_rel_diff_significant']:.2e})")
    except Exception as e:
        key["error"] = f"{type(e).__name__}: {e}"
        key["traceback"] = traceback.format_exc()
        log(f"{sp.name} {N:,} route a {prec}: ERROR {e}")
    return key


# ------------------------------------------------------------------------------------------------ route b
def ilgpu_cases(sp, N, prec, a, res, cache):
    from gpu_build import generate_ilgpu
    from gpu_routes import Inputs
    from pilot import cs
    key = {"model": sp.name, "size": N, "route": "gpu_b_ilgpu", "precision": "float64" if prec == "double" else "float32"}
    try:
        mk = ("ilgpu", sp.name, prec)
        d, g = generate_ilgpu(sp.name, prec, os.path.join(a.build, "gpu"))
        if mk not in cache:
            b = cs.build_form(d, clean=False)
            cache[mk] = os.path.join(d, "bin", "Release", "net10.0", "PilotGpu.dll")
            res.setdefault("builds", {})[f"gpu_b/{sp.name}/{prec}"] = {"generate_s": g["generate_s"], "build_s": b["build_s"]}
        inp = Inputs(sp.input_dir)
        tf = os.path.join(a.out, "tmp", f"ilgpu_{sp.name}_{prec}_{N}.bin")
        os.makedirs(os.path.dirname(tf), exist_ok=True)
        cmd = [cs.dotnet_exe(), cache[mk], "--inputs", inp.dir, "--book", str(N), "--device", a.ilgpu_device,
               "--reps", str(a.reps), "--totals", tf, "--modular", "1" if a.modular else "0",
               "--chunk", str(a.ilgpu_chunk)]
        p = subprocess.run(cmd, capture_output=True, text=True, env=cs.env())
        rr = [json.loads(l[8:]) for l in p.stdout.splitlines() if l.startswith("RESULT: ")]
        if not rr:
            raise RuntimeError((p.stdout + p.stderr)[-3000:])
        x = rr[0]
        tot = np.fromfile(tf, "<f8").reshape(len(inp.Q), inp.T)
        key.update({k: x[k] for k in ("device", "upload_s", "kernel_load_s", "first_run_s", "warm_runs_s", "best_s",
                                      "d2h_s", "chunk", "device_bytes_allocated", "errors", "data_bytes")})
        key["h2d_s"], key["compile_s"] = x["upload_s"], x["kernel_load_s"]
        key["peak_device_alloc_mb"] = x["device_bytes_allocated"] / 2 ** 20
        key["policies_per_s"] = N / x["best_s"]
        key["check"] = check(tot, inp.expected_totals(N))
        log(f"{sp.name} {N:,} route b {prec}: kernel best {x['best_s']:.3f} s ({key['policies_per_s']:,.0f} pol/s), "
            f"kernel load {x['kernel_load_s']:.2f} s, check {'pass' if key['check']['pass'] else 'not within tolerance'} "
            f"(max rel {key['check']['max_rel_diff_significant']:.2e})")
    except Exception as e:
        key["error"] = f"{type(e).__name__}: {e}"
        log(f"{sp.name} {N:,} route b {prec}: ERROR {e}")
    return key


# ------------------------------------------------------------------------------------------------ table
def table(res):
    m = res["machine"]
    L = ["# GPU pilot: results", "",
         f"Machine: CPU {m.get('cpu_model')} ({m.get('logical_cpus')} logical CPUs); GPU `{m.get('nvidia_smi')}`; "
         f"{m.get('nvidia_smi_cuda')}; on mains: {m.get('on_mains')}; power plan: {m.get('power_plan', '')}; "
         f"{m.get('os')}; run {m.get('date_utc')}.", "",
         "Times are of the calculation over the whole book (route a and b: the kernels of every chunk, without "
         "the host-to-device and device-to-host transfers, given apart); best of the timed runs after a warm-up. "
         "Speed-up = all-cores CPU loop time / GPU time, same model and book. Correctness: the model's tolerance "
         "against the expected totals; for float32 the largest relative difference over values that are not "
         "near zero.", "",
         "| model | policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | "
         "GPU a policies/s | GPU b policies/s | speed-up a / b over all-cores CPU | correctness CPU / a / b |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    cases = res["cases"]
    ncpu = max([c.get("threads", 1) for c in cases if c["route"].startswith("cpu")] or [1])
    def find(**kw):
        for c in cases:
            if all(c.get(k) == v for k, v in kw.items()):
                return c
        return None
    def fmt(c, f="{:.3f}"):
        if c is None: return ""
        if "error" in c: return "ERROR"
        return f.format(c["best_s"])
    def ok(c):
        if c is None: return "-"
        if "error" in c: return "error"
        ch = c["check"]
        return "pass" if ch["pass"] else f"max rel {ch['max_rel_diff_significant']:.1e}"
    for model in sorted({c["model"] for c in cases}):
        for N in sorted({c["size"] for c in cases if c["model"] == model}):
            for prec in ("float64", "float32"):
                ga = find(model=model, size=N, route="gpu_a_cupy", precision=prec)
                gb = find(model=model, size=N, route="gpu_b_ilgpu", precision=prec)
                if ga is None and gb is None and prec == "float32":
                    continue
                c1 = find(model=model, size=N, route="cpu_loop", threads=1)
                cn = find(model=model, size=N, route="cpu_loop", threads=ncpu)
                rn = find(model=model, size=N, route="cpu_recursive", threads=ncpu)
                def sp_(g):
                    return f"{cn['best_s'] / g['best_s']:.1f}" if (g and cn and "error" not in g and "error" not in cn) else ""
                pa = "{:,.0f}".format(ga["policies_per_s"]) if ga and "error" not in ga else ""
                pb = "{:,.0f}".format(gb["policies_per_s"]) if gb and "error" not in gb else ""
                okc = ok(cn) if prec == "float64" else "-"
                L.append(f"| {model.upper()} | {N:,} | {prec} | {fmt(c1)} | {fmt(cn)} | {fmt(rn)} | {fmt(ga)} | {fmt(gb)} | "
                         f"{pa} | {pb} | {sp_(ga)} / {sp_(gb)} | {okc} / {ok(ga)} / {ok(gb)} |")
    L += ["", "## Compile, transfers and device memory", "",
          "Route a: compile = NVRTC; route b: compile = ILGPU kernel load (IL to PTX and module load).", "",
          "| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | "
          "device data MB | peak device allocation MB |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in cases:
        if c["route"] in ("gpu_a_cupy", "gpu_b_ilgpu") and "error" not in c:
            dd = c.get("device_data_mb", c.get("data_bytes", 0) / 2 ** 20)
            L.append(f"| {c['model'].upper()} | {c['size']:,} | {c['precision']} | {'a' if c['route'] == 'gpu_a_cupy' else 'b'} | "
                     f"{c['compile_s']:.2f} | {c['h2d_s']:.3f} | {c['best_s']:.3f} | {c['d2h_s']:.4f} | {c['chunk']} | "
                     f"{dd:.1f} | {c['peak_device_alloc_mb']:.0f} |")
    errs = [c for c in cases if "error" in c]
    if errs:
        L += ["", "## Errors", ""] + [f"- {c['model']} {c['size']} {c['route']} {c.get('precision', '')}: {c['error'][:500]}"
                                      for c in errs]
    return "\n".join(L) + "\n"


def main():
    global LOG
    import argparse
    from pilot.models import spec
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="myga,ulsg,va")
    ap.add_argument("--sizes", default="timing,100000,1000000")
    ap.add_argument("--precs", default="double,float")
    ap.add_argument("--routes", default="cpu,cupy,ilgpu")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--out", default=os.path.join(HERE, "results-windows"))
    ap.add_argument("--build", default=os.path.join(HERE, "build-run"))
    ap.add_argument("--device-route", default="cupy", help="route a's device: cupy, driver (cuda-bindings) or sim")
    ap.add_argument("--ilgpu-device", default="cuda", help="cuda, or cpu (ILGPU's CPU accelerator: very slow)")
    ap.add_argument("--ilgpu-chunk", type=int, default=65536)
    ap.add_argument("--modular", action="store_true", help="data rows n %% P on the device instead of one per policy")
    ap.add_argument("--cpu-threads", default="", help="CPU thread counts, e.g. 1,4,8 or 1,all (default: 1 and all)")
    ap.add_argument("--quick", action="store_true", help="the timing book only, 1 timed run")
    a = ap.parse_args()
    if a.quick:
        a.sizes, a.reps = "timing", 1
    os.makedirs(a.out, exist_ok=True)
    LOG = os.path.join(a.out, "log.txt")
    open(LOG, "w").close()
    res = {"args": vars(a), "machine": machine(), "cases": []}
    log(json.dumps(res["machine"]))
    routes = a.routes.split(",")
    cache, built = {}, set()
    t0 = time.perf_counter()
    for model in a.models.split(","):
        sp = spec(model)
        for s in a.sizes.split(","):
            N = book_size(sp, s)
            if "cpu" in routes:
                res["cases"] += cpu_cases(sp, N, a, res, built)
            for prec in a.precs.split(","):
                if "cupy" in routes:
                    res["cases"].append(cupy_cases(sp, N, prec, a, res, cache))
                if "ilgpu" in routes:
                    res["cases"].append(ilgpu_cases(sp, N, prec, a, res, cache))
            json.dump(res, open(os.path.join(a.out, "results.json"), "w"), indent=1, default=str)
    res["total_s"] = time.perf_counter() - t0
    json.dump(res, open(os.path.join(a.out, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(a.out, "results.md"), "w", encoding="utf-8").write(table(res))
    log(f"done in {res['total_s'] / 60:.1f} min: {a.out}/results.json and results.md")


if __name__ == "__main__":
    main()
