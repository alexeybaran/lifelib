"""The whole pilot in one command: environment, build (generate + compile), GPU set-up and self-test, correctness,
benchmark; writes OUT/pilot_results.json, OUT/pilot_table.md, OUT/pilot_log.txt. Fails soft: a step that fails is
recorded with its error text and the rest still runs.

    python -m pilot.run_all [--out results] [--compiler cl|gcc|clang] [--gpu-route auto|cupy|driver|sim|none]
                            [--sizes 11200,100000,1000000] [--reps 5] [--max-rep-s 0] [--quick]"""
import datetime, json, os, platform, subprocess, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

LOG = None


def log(msg):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    if LOG:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def step(name, fn, res):
    log(f"--- {name}")
    t0 = time.perf_counter()
    try:
        r = fn()
        res[name] = r
        return r
    except Exception as e:
        res[name] = {"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()}
        log(f"{name}: ERROR {type(e).__name__}: {e}\n{traceback.format_exc()}")
        return None
    finally:
        log(f"{name}: {time.perf_counter() - t0:.1f} s")


def cpu_model():
    try:
        if os.name == "nt":
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        for ln in open("/proc/cpuinfo"):
            if ln.startswith("model name"):
                return ln.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor()


def versions():
    v = {"python": sys.version.split()[0], "python_impl": platform.python_implementation()}
    for m in ("numpy", "psutil", "cupy", "cuda.bindings", "cuda.pathfinder"):
        try:
            mod = __import__(m, fromlist=["_"])
            v[m] = getattr(mod, "__version__", "?")
        except Exception as e:
            v[m] = f"not available ({type(e).__name__})"
    try:
        from importlib import metadata
        for d in ("nvidia-cuda-nvrtc", "nvidia-cuda-runtime", "nvidia-cuda-crt", "cuda-toolkit", "cupy-cuda13x",
                  "cuda-bindings"):
            try:
                v["pkg:" + d] = metadata.version(d)
            except Exception:
                pass
    except Exception:
        pass
    return v


def environment():
    env = {"date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "os": platform.platform(), "machine": platform.machine(), "cpu_model": cpu_model(),
           "logical_cpus": os.cpu_count(), "versions": versions()}
    try:
        import psutil
        env["physical_cores"] = psutil.cpu_count(logical=False)
        env["memory_gb"] = psutil.virtual_memory().total / 2 ** 30
        f = psutil.cpu_freq()
        env["cpu_freq_mhz"] = {"current": f.current, "max": f.max} if f else None
        try:
            b = psutil.sensors_battery()
            env["on_ac_power"] = None if b is None else bool(b.power_plugged)
        except Exception:
            pass
    except Exception:
        pass
    try:
        p = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,pstate,clocks.max.sm,"
                            "power.limit", "--format=csv,noheader"], capture_output=True, text=True, timeout=30)
        env["nvidia_smi"] = (p.stdout or p.stderr).strip()
        p = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=30)
        head = [ln for ln in p.stdout.splitlines() if "CUDA Version" in ln]
        env["nvidia_smi_cuda"] = head[0].strip(" |") if head else None
    except Exception as e:
        env["nvidia_smi"] = f"not available ({type(e).__name__})"
    return env


def gpu_setup(build, routes):
    """First route that opens the device, passes the self-test and compiles the model kernel."""
    from pilot.gpu import open_device, selftest, GpuModel
    from pilot.build import LIBEXT
    out = {"tried": {}, "route": None}
    for r in routes:
        info = {}
        try:
            kw = {"shim_lib_path": os.path.join(build, "gpu_shim" + LIBEXT)} if r == "sim" else {}
            t0 = time.perf_counter()
            dev = open_device(r, **kw)
            info["open_s"] = time.perf_counter() - t0
            info["device"] = dev.info()
            log(f"gpu route {r}: {info['device']}")
            if r != "sim":
                info["selftest"] = selftest(dev)
                log(f"gpu route {r}: self-test {info['selftest']}")
                if not info["selftest"]["ok"]:
                    raise RuntimeError("self-test failed")
            nq = json.load(open(os.path.join(build, "generated", "schedule.json")))["stats"]
            src = open(os.path.join(build, "loop_gpu.cu")).read()
            gm = GpuModel(dev, src, len(json.load(open(os.path.join(build, "generated", "schedule.json")))
                                         ["quantities"]))
            info["model_kernel_compile_s"] = gm.compile_s
            log(f"gpu route {r}: model kernel compiled in {gm.compile_s:.2f} s")
            out["tried"][r] = info
            out["route"] = r
            dev.release()
            return out
        except Exception as e:
            info["error"] = f"{type(e).__name__}: {e}"
            info["traceback"] = traceback.format_exc()
            out["tried"][r] = info
            log(f"gpu route {r}: FAILED {type(e).__name__}: {e}")
    return out


def measure_sub(build, backend, size, threads, a, book="repeated", route=None, block=128):
    cmd = [sys.executable, "-m", "pilot.harness", "measure", "--build", build, "--backend", backend, "--size",
           str(size), "--threads", str(threads), "--reps", str(a.reps), "--book", book, "--block", str(block)]
    if a.max_rep_s:
        cmd += ["--max-rep-s", str(a.max_rep_s)]
    if route:
        cmd += ["--route", route]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    res = None
    for ln in p.stdout.splitlines():
        if ln.startswith("RESULT: "):
            res = json.loads(ln[8:])
    if res is None:
        res = {"backend": backend, "size": size, "threads": threads, "book": book,
               "error": f"no result (exit {p.returncode})", "stderr": p.stderr[-3000:]}
    if "error" in res:
        log(f"bench {backend} {book} {size} x{threads}: ERROR {res['error']}\n{res.get('traceback', res.get('stderr', ''))}")
    else:
        g = res.get("gpu", {})
        log(f"bench {backend} {book} {size} x{threads}{' block ' + str(block) if backend == 'loop_gpu' else ''}: "
            f"first {res['first_run_s']:.3f} s, best {res['best_s']:.3f} s of {res['reps']}, "
            f"{res['policies_per_s']:.0f} pol/s, {res['ns_per_nominal_cell_value']:.3f} ns/cell, "
            f"rss {res['peak_rss_mb']:.0f} MB" + (f", device {g.get('device_alloc_mb', 0):.0f} MB allocated, "
                                                   f"{g.get('device_used_mb', 0):.0f} MB used" if g else "") +
            (f", check {'pass' if res['check_vs_reference']['pass'] else 'FAIL'}" if 'check_vs_reference' in res else "")
            + f" ({time.perf_counter() - t0:.0f} s)")
    return res


def benchmark(build, a, gpu_route, ncpu):
    rows = []
    thr = [1] + ([ncpu] if ncpu > 1 else [])
    for size in a.sizes:
        for be in ("recursive", "loop_cpu"):
            for th in thr:
                rows.append(measure_sub(build, be, size, th, a))
        if gpu_route:
            rows.append(measure_sub(build, "loop_gpu", size, 1, a, route=gpu_route))
    if a.perturbed_size:
        n = a.perturbed_size
        for be in ("recursive", "loop_cpu"):
            rows.append(measure_sub(build, be, n, ncpu, a, book="perturbed"))
        if gpu_route:
            rows.append(measure_sub(build, "loop_gpu", n, 1, a, book="perturbed", route=gpu_route))
    if gpu_route and gpu_route != "sim" and a.block_sweep:
        big = max(a.sizes)
        for blk in a.block_sweep:
            r = measure_sub(build, "loop_gpu", big, 1, a, route=gpu_route, block=blk)
            r["block_sweep"] = True
            rows.append(r)
    return rows


def table(res):
    L = ["# Loop-GPU pilot: results", ""]
    env = res.get("environment", {})
    L += [f"Machine: {env.get('cpu_model')}, {env.get('logical_cpus')} logical CPUs"
          f"{', ' + str(env.get('physical_cores')) + ' physical cores' if env.get('physical_cores') else ''}; "
          f"{env.get('os')}; Python {env.get('versions', {}).get('python')}; run {env.get('date_utc')}.", ""]
    gs = res.get("gpu_setup") or {}
    if gs.get("route"):
        d = gs["tried"][gs["route"]]["device"]
        L.append(f"GPU: {d.get('gpu')} (compute capability {d.get('compute_capability')}, "
                 f"{d.get('device_memory_mb', 0):.0f} MB), route `{gs['route']}`, NVRTC {d.get('nvrtc_version')}, "
                 f"driver CUDA {d.get('driver_cuda_version')}. nvidia-smi: {env.get('nvidia_smi')}")
    else:
        L.append("GPU: not used. " + "; ".join(f"{k}: {v.get('error', '')}" for k, v in gs.get("tried", {}).items()))
    L.append("")
    b = res.get("build") or {}
    if "backends" in b:
        L += ["## Build cost (the loop route's generate and compile steps)", "",
              "| step | seconds |", "|---|---|",
              f"| schedule (parse, analyse, order) | {b['schedule_s']:.3f} |",
              f"| emit C (kernel body + recursive baseline) | {b['emit_s']:.3f} |"]
        for k, v in b["backends"].items():
            L.append(f"| compile {k} ({b['compiler']}) | {v['compile_s']:.2f} |")
        if gs.get("route"):
            L.append(f"| NVRTC compile of the CUDA kernel (route {gs['route']}) | "
                     f"{gs['tried'][gs['route']].get('model_kernel_compile_s', float('nan')):.2f} |")
        L.append("")
    v = res.get("verify") or {}
    if v:
        L += ["## Correctness (check_myga.py tolerance: 1e-6 + 1e-10 x |reference|)", "",
              "| back end | 14 shipped policies, per policy (bit-equal / values) | 11,200-policy totals (bit-equal / values) |",
              "|---|---|---|"]
        for k, r in v.items():
            if k == "perturbed":
                continue
            if "error" in r:
                L.append(f"| {k} | ERROR: {r['error']} | |")
                continue
            sh = r.get("shipped")
            s1 = (f"{'PASS' if sh['check_myga']['pass'] else 'FAIL'} ({sh['bit_equal']} / {sh['values']})" if sh else "(run at 1 thread)")
            tm = r["timing"]
            L.append(f"| {k} | {s1} | {'PASS' if tm['check_myga']['pass'] else 'FAIL'} ({tm['bit_equal']} / {tm['values']}, "
                     f"max abs diff {tm['max_abs_diff']:.2e}) |")
        p = v.get("perturbed", {})
        if p and "book" in p:
            L += ["", f"Perturbed book (reference: the recursive form): per policy on {p['book']['per_policy_check']} "
                  f"policies, totals on {p['book']['totals_check']}; horizons {p['book']['horizon_range']}; "
                  f"policies with an error in the reference: {p['book']['policies_with_error_in_reference']}.", "",
                  "| back end | per policy (bit-equal / values) | totals (bit-equal / values) | error counts match |",
                  "|---|---|---|---|"]
            for k, r in p.items():
                if k == "book":
                    continue
                if "error" in r:
                    L.append(f"| {k} | ERROR: {r['error']} | | |")
                    continue
                L.append(f"| {k} | {'pass' if r['per_policy']['pass'] else 'FAIL'} ({r['per_policy']['bit_equal']} / "
                         f"{r['per_policy']['values']}) | {'pass' if r['totals']['pass'] else 'FAIL'} "
                         f"({r['totals']['bit_equal']} / {r['totals']['values']}) | {r['errors_match']} |")
        L.append("")
    cd = res.get("change_demo") or {}
    if "edit_s" in cd:
        L += ["## Formula change (relationship style kept): av_pp gets a charge of 2.5 per month", "",
              "| step | seconds |", "|---|---|", f"| edit one line of the av_pp formula | {cd['edit_s']:.3f} |",
              f"| regenerate (schedule + emit) | {cd['regenerate_s']:.2f} |"]
        for k, v in cd["compile_s"].items():
            L.append(f"| compile {k} | {v:.2f} |")
        L += [f"| re-run the 11,200-policy book, loop_cpu 1 thread | {cd['rerun_loop_cpu_s']:.2f} |",
              f"| re-run, recursive 1 thread | {cd['rerun_recursive_s']:.2f} |", "",
              f"Generated kernel: {cd['generated_diff_lines']} lines changed (the formula comment and the one "
              f"assignment). Loop against recursive after the change: {cd['loop_vs_recursive_after_change']['bit_equal']}"
              f" of {cd['loop_vs_recursive_after_change']['values']} totals bit-equal; "
              f"{cd['moved_vs_original_reference']['values_changed']} totals differ from the unchanged model.", ""]
    rows = res.get("benchmark") or []
    if rows:
        L += ["## Benchmark", "",
              "Time of one run over the book (inputs loaded, library built). best = best of the warm runs; "
              "ns/cell = best time / (Cells in formulas x policy-months), the nominal count (the loop form "
              "computes fewer values; see REPORT.md). Speed-up: recursive time / this time, same book and threads.", "",
              "| book | policies | back end | threads | load s | first run s | best s (reps) | policies/s | ns/cell | "
              "speed-up | peak host MB | device MB (alloc / used) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        ref = {(r["book"], r["size"], r["threads"]): r["best_s"] for r in rows
               if r.get("backend") == "recursive" and "best_s" in r}
        ref1 = {(r["book"], r["size"]): r["best_s"] for r in rows
                if r.get("backend") == "recursive" and "best_s" in r and r["threads"] == 1}
        for r in rows:
            if "error" in r:
                L.append(f"| {r.get('book')} | {r.get('size')} | {r.get('backend')} | {r.get('threads')} | ERROR: "
                         f"{r['error']} |||||||")
                continue
            be = r["backend"] + (f" (block {r['block']})" if r["backend"] == "loop_gpu" else "")
            if r["backend"] == "loop_gpu":
                base = ref.get((r["book"], r["size"], max([k[2] for k in ref if k[:2] == (r["book"], r["size"])] or [1])))
                sp = (f"{base / r['best_s']:.1f} vs all-core recursive" if base else "")
                if (r["book"], r["size"]) in ref1:
                    sp += f"; {ref1[(r['book'], r['size'])] / r['best_s']:.1f} vs 1-thread"
            else:
                base = ref.get((r["book"], r["size"], r["threads"]))
                sp = f"{base / r['best_s']:.2f}" if base else ""
            g = r.get("gpu", {})
            dev = f"{g['device_alloc_mb']:.0f} / {g['device_used_mb']:.0f}" if g else ""
            L.append(f"| {r['book']} | {r['size']:,} | {be} | {r['threads'] if r['backend'] != 'loop_gpu' else 'GPU'} | "
                     f"{r['load_inputs_s']:.3f} | {r['first_run_s']:.3f} | {r['best_s']:.3f} ({r['reps']}) | "
                     f"{r['policies_per_s']:,.0f} | {r['ns_per_nominal_cell_value']:.3f} | {sp} | "
                     f"{r['peak_rss_mb']:.0f} | {dev} |")
        L.append("")
        bad = [r for r in rows if "check_vs_reference" in r and not r["check_vs_reference"]["pass"]]
        L.append("Every repeated-book run's totals were checked against the exact totals of the references: " +
                 ("all within tolerance." if not bad else f"{len(bad)} FAILED."))
    return "\n".join(L) + "\n"


def scrub_text(text):
    """Remove what could identify the person or machine: this folder's path, the home folder, the user and
    computer names (CPU/GPU models and versions stay)."""
    pairs = [(ROOT, "<pilot>"), (os.path.expanduser("~"), "<home>")]
    for k in ("USERNAME", "USER", "COMPUTERNAME", "HOSTNAME", "USERDOMAIN"):
        v = os.environ.get(k)
        if v and len(v) >= 3:
            pairs.append((v, f"<{k.lower()}>"))
    try:
        import socket
        h = socket.gethostname()
        if h and len(h) >= 3:
            pairs.append((h, "<hostname>"))
    except Exception:
        pass
    for old, new in pairs:
        if not old:
            continue
        for variant in {old, old.replace("\\", "/"), old.replace("/", "\\"), old.replace("\\", "\\\\")}:
            text = text.replace(variant, new)
    import re
    return re.sub(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\"'\s]+", r"\1<user>", text)


def scrub_files(paths):
    for p in paths:
        if os.path.isfile(p):
            t = open(p, encoding="utf-8-sig", errors="replace").read()
            with open(p, "w", encoding="utf-8") as f:
                f.write(scrub_text(t))


def main():
    global LOG
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--compiler", default=None)
    ap.add_argument("--second-compiler", default=None, help="also build and verify with this compiler")
    ap.add_argument("--gpu-route", default="auto")
    ap.add_argument("--sizes", default="11200,100000,1000000")
    ap.add_argument("--perturbed-size", type=int, default=100000)
    ap.add_argument("--block-sweep", default="64,256")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--max-rep-s", type=float, default=0.0)
    ap.add_argument("--quick", action="store_true", help="sizes 11200 and 100000, 3 reps, no block sweep")
    ap.add_argument("--skip-bench", action="store_true")
    ap.add_argument("--setup-log", default=None, help="log of the set-up script, copied into pilot_log.txt")
    ap.add_argument("--setup-json", default=None, help="set-up record of the set-up script, kept in the results")
    a = ap.parse_args()
    a.sizes = [int(x) for x in a.sizes.split(",") if x]
    a.block_sweep = [int(x) for x in a.block_sweep.split(",") if x]
    if a.quick:
        a.sizes, a.reps, a.block_sweep = [s for s in a.sizes if s <= 100000], 3, []
    os.makedirs(a.out, exist_ok=True)
    LOG = os.path.join(a.out, "pilot_log.txt")
    open(LOG, "w").close()
    res = {"args": {k: v for k, v in vars(a).items()}}
    t_all = time.perf_counter()
    if a.setup_log and os.path.isfile(a.setup_log):
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("=== set-up (run_pilot.ps1) ===\n" + open(a.setup_log, encoding="utf-8-sig", errors="replace").read()
                    + "\n=== pilot ===\n")
    if a.setup_json and os.path.isfile(a.setup_json):
        try:
            res["setup"] = json.load(open(a.setup_json, encoding="utf-8-sig"))
        except Exception as e:
            res["setup"] = {"error": f"unreadable: {e}"}
    log(f"loop-GPU pilot: out {a.out}")
    env = step("environment", environment, res)
    log(json.dumps(env, indent=1))
    from pilot.build import build_all
    b = step("build", lambda: build_all(a.build, a.compiler, strict=True), res)
    if b:
        log(f"build: generate {b['generate_s']:.2f} s; " + "; ".join(
            f"{k} compile {v['compile_s']:.2f} s, strict {'ok' if v['strict']['ok'] else 'FAILED'} "
            f"({v['strict']['warnings']} warnings)" for k, v in b["backends"].items()))
        for k, v in b["backends"].items():
            if not v["strict"]["ok"] or v["strict"]["warnings"]:
                log(f"strict check {k}:\n{v['strict']['messages']}")
    if not b:
        log("build failed: nothing else can run (the C compiler builds the CPU back ends and the helper library "
            "that gives the policies' horizons; see the build error above)")
    else:
        if a.second_compiler:
            b2dir = a.build + "_" + a.second_compiler
            b2 = step("build_second_compiler", lambda: build_all(b2dir, a.second_compiler, strict=True), res)
            if b2:
                from pilot.harness import verify
                step("verify_second_compiler", lambda: verify(b2dir, ["recursive", "loop_cpu", "loop_gpu_sim"],
                                                              os.path.join(a.out, "check_" + a.second_compiler),
                                                              log=log, perturbed_tot=20000), res)
        routes = {"auto": ["cupy", "driver"], "none": []}.get(a.gpu_route, [a.gpu_route])
        gs = step("gpu_setup", lambda: gpu_setup(a.build, routes), res) if routes else {"tried": {}, "route": None}
        res["gpu_setup"] = gs
        groute = gs["route"] if gs else None
        if routes and not groute:
            log("GPU route could not be set up: the CPU back ends still run; see gpu_setup in the results")
        from pilot.harness import verify
        names = ["recursive", "loop_cpu", "loop_gpu_sim"] + (["loop_gpu"] if groute and groute != "sim" else [])
        step("verify", lambda: verify(a.build, names, os.path.join(a.out, "check"), route=groute, log=log), res)
        from pilot import change_demo
        step("change_demo", lambda: {k: v for k, v in change_demo.run(os.path.join(a.build, "change_demo"),
                                                                      a.compiler, log=log).items()
                                     if k != "generated_diff"}, res)
        if not a.skip_bench:
            step("benchmark", lambda: benchmark(a.build, a, groute, os.cpu_count() or 1), res)
    res["total_s"] = time.perf_counter() - t_all
    with open(os.path.join(a.out, "pilot_results.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    with open(os.path.join(a.out, "pilot_table.md"), "w", encoding="utf-8") as f:
        f.write(table(res))
    log(f"done in {res['total_s']:.0f} s: {a.out}/pilot_results.json, pilot_table.md, pilot_log.txt")
    scrub_files([os.path.join(a.out, f) for f in ("pilot_results.json", "pilot_table.md", "pilot_log.txt",
                                                  "pilot_setup_log.txt", "pilot_setup.json")] +
                ([a.setup_log] if a.setup_log else []) + ([a.setup_json] if a.setup_json else []))


if __name__ == "__main__":
    main()
