"""The whole pilot in one command, per model (MYGA, ULSG, VA): build (generate + compile, strict checks), correctness
of every back end against the model's references (with its own checker), the formula-change demonstration (MYGA),
and the benchmark on the model's timing book (recursive and loop, 1 thread and all cores). Writes
OUT/pilot_results.json, OUT/pilot_table.md (one table per model and a summary across them), OUT/pilot_log.txt.
Fails soft: a step that fails is recorded with its error text and the rest still runs.

    python -m pilot.run_all [--out results] [--models myga,ulsg,va] [--compiler cl|gcc|clang]
                            [--second-compiler clang] [--reps 5] [--min-sample-s 0.5]

The GPU part is parked (see README.md): --gpu-route cupy|driver|sim runs it, default none."""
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


def measure_sub(sp, build, backend, threads, a, book="repeated", route=None, block=128):
    cmd = [sys.executable, "-m", "pilot.harness", "measure", "--model", sp.name, "--build", build, "--backend",
           backend, "--threads", str(threads), "--reps", str(a.reps), "--book", book, "--block", str(block),
           "--min-sample-s", str(a.min_sample_s)]
    if route:
        cmd += ["--route", route]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    res = None
    for ln in p.stdout.splitlines():
        if ln.startswith("RESULT: "):
            res = json.loads(ln[8:])
    if res is None:
        res = {"model": sp.name, "backend": backend, "threads": threads, "book": book,
               "error": f"no result (exit {p.returncode})", "stderr": p.stderr[-3000:]}
    if "error" in res:
        log(f"bench {sp.name} {backend} x{threads}: ERROR {res['error']}\n{res.get('traceback', res.get('stderr', ''))}")
    else:
        log(f"bench {sp.name} {backend} {res['size']} policies x{threads}: first {res['first_run_s']:.3f} s, best "
            f"{res['best_s']:.4f} s of {res['reps']} samples x {res['runs_per_sample']} runs, "
            f"{res['policies_per_s']:.0f} pol/s, {res['ns_per_nominal_cell_value']:.3f} ns/cell, "
            f"rss {res['peak_rss_mb']:.0f} MB, check {'pass' if res['check_vs_reference']['pass'] else 'FAIL'} "
            f"({time.perf_counter() - t0:.0f} s)")
    return res


def benchmark(sp, build, a, gpu_route, ncpu):
    rows = []
    thr = [1] + ([ncpu] if ncpu > 1 else [])
    for be in ("recursive", "loop_cpu"):
        for th in thr:
            rows.append(measure_sub(sp, build, be, th, a))
    if gpu_route:
        rows.append(measure_sub(sp, build, "loop_gpu", 1, a, route=gpu_route))
    return rows


def model_table(name, r):
    """Tables for one model."""
    L = [f"## {name.upper()}", ""]
    b = r.get("build") or {}
    if "error" in b:
        L += [f"Build FAILED: {b['error']}", ""]
        return L
    st = b.get("stats", {})
    sch = r.get("schedule") or {}
    L += [f"Cells {st.get('cells')} ({sch.get('adjusted', 0)} adjusted, {sch.get('added', 0)} added), "
          f"instances after specialisation {st.get('instances')}: {st.get('constants_per_policy')} constant per "
          f"policy, {st.get('assignments_per_month')} assigned per month, {st.get('pure_functions')} pure "
          f"functions evaluated on demand, {st.get('keyed_functions')} keyed functions. Carried state: "
          f"{sch.get('state_cells')} Cells, {sch.get('state_slots')} slots ({sch.get('state_bytes')} bytes per policy). "
          f"Generated: kernel body {b.get('lines', {}).get('kernel_body.h')} lines, recursive "
          f"{b.get('lines', {}).get('recursive.h')} lines.", "",
          "| build step | seconds |", "|---|---|",
          f"| schedule (parse, analyse, order) | {b['schedule_s']:.3f} |",
          f"| emit C (loop kernel body + recursive baseline) | {b['emit_s']:.3f} |"]
    for k, v in b.get("backends", {}).items():
        L.append(f"| compile {k} ({b['compiler']}) | {v['compile_s']:.2f} |")
    L.append("")
    v = r.get("verify") or {}
    if v:
        L += ["| correctness (model's checker; tolerance 1e-6 + 1e-10 x abs(ref)) | shipped book, per policy: bit-equal / values | timing book totals: bit-equal / values |",
              "|---|---|---|"]
        for k, x in v.items():
            if k == "perturbed":
                continue
            if "error" in x:
                L.append(f"| {k} | ERROR: {x['error']} | |")
                continue
            sh = x.get("shipped")
            s1 = (f"{'PASS' if sh["checker"]['pass'] else 'FAIL'} ({sh['bit_equal']:,} / {sh['values']:,})"
                  if sh else "(run at 1 thread)")
            tm = x["timing"]
            L.append(f"| {k} | {s1} | {'PASS' if tm["checker"]['pass'] else 'FAIL'} ({tm['bit_equal']:,} / "
                     f"{tm['values']:,}; max abs diff {tm['max_abs_diff']:.1e}) |")
        p = v.get("perturbed", {})
        if p and "book" in p:
            L += ["", f"Perturbed book (reference: the recursive form): per policy on {p['book']['per_policy_check']:,} "
                  f"policies, totals on {p['book']['totals_check']:,}; horizons {p['book']['horizon_range']}."]
            for k, x in p.items():
                if k == "book":
                    continue
                if "error" in x:
                    L.append(f"- {k}: ERROR {x['error']}")
                else:
                    L.append(f"- {k}: per policy {'pass' if x['per_policy']['pass'] else 'FAIL'} "
                             f"({x['per_policy']['bit_equal']:,} / {x['per_policy']['values']:,} bit-equal), totals "
                             f"{'pass' if x['totals']['pass'] else 'FAIL'} ({x['totals']['bit_equal']:,} / "
                             f"{x['totals']['values']:,}), error counts equal: {x['errors_match']}")
        L.append("")
    rows = r.get("benchmark") or []
    if rows:
        L += ["| timing book | back end | threads | load s | first run s | best s (samples x runs) | policies/s | "
              "ns / nominal Cell value | loop speed-up | peak host MB |", "|---|---|---|---|---|---|---|---|---|---|"]
        ref = {x["threads"]: x["best_s"] for x in rows if x.get("backend") == "recursive" and "best_s" in x}
        for x in rows:
            if "error" in x:
                L.append(f"| | {x.get('backend')} | {x.get('threads')} | ERROR: {x['error']} ||||||")
                continue
            sp_ = f"{ref[x['threads']] / x['best_s']:.2f}" if x["threads"] in ref and x["backend"] != "recursive" else ""
            L.append(f"| {x['size']:,} | {x['backend']} | {x['threads']} | {x['load_inputs_s']:.3f} | "
                     f"{x['first_run_s']:.3f} | {x['best_s']:.4f} ({x['reps']} x {x['runs_per_sample']}) | "
                     f"{x['policies_per_s']:,.0f} | {x['ns_per_nominal_cell_value']:.3f} | {sp_} | {x['peak_rss_mb']:.0f} |")
        L.append("")
    cd = r.get("change_demo") or {}
    if "edit_s" in cd:
        L += [f"Formula change ({cd['change']['cell']}: `{cd['change']['before']}` -> `{cd['change']['after']}`): "
              f"edit {cd['edit_s']:.3f} s, regenerate {cd['regenerate_s']:.2f} s, compile "
              + ", ".join(f"{k} {w:.2f} s" for k, w in cd["compile_s"].items())
              + f", re-run the timing book loop_cpu {cd['rerun_loop_cpu_s']:.2f} s (recursive "
              f"{cd['rerun_recursive_s']:.2f} s). Generated kernel: {cd['generated_diff_lines']} lines changed. Loop "
              f"against recursive after the change: {cd['loop_vs_recursive_after_change']['bit_equal']:,} of "
              f"{cd['loop_vs_recursive_after_change']['values']:,} totals bit-equal; "
              f"{cd['moved_vs_original_reference']['values_changed']:,} totals moved.", ""]
    return L


def summary_table(res):
    L = ["## Summary across the models (timing books, this machine)", "",
         "| model | Cells (adjusted) | per month / constants | carried state, bytes per policy | generated loop lines | "
         "generate s | compile loop / recursive s | recursive 1 thread s | loop 1 thread s | ratio 1 thread | "
         "recursive all cores s | loop all cores s | ratio all cores | loop ns / Cell value (1 thread) | peak MB loop / recursive |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in res.get("models", {}).items():
        b, rows, sch = r.get("build") or {}, r.get("benchmark") or [], r.get("schedule") or {}
        if "stats" not in b:
            L.append(f"| {name} | build failed |||||||||||||| ")
            continue
        g = {(x["backend"], x["threads"]): x for x in rows if "best_s" in x}
        th = sorted({x["threads"] for x in rows if "best_s" in x})
        hi = th[-1] if th else 1
        def bs(k, t):
            return f"{g[(k, t)]['best_s']:.3f}" if (k, t) in g else ""
        def ratio(t):
            return f"{g[('recursive', t)]['best_s'] / g[('loop_cpu', t)]['best_s']:.2f}" if ("recursive", t) in g and ("loop_cpu", t) in g else ""
        st = b["stats"]
        L.append(f"| {name} | {st['cells']} ({sch.get('adjusted', 0)}) | {st['assignments_per_month']} / "
                 f"{st['constants_per_policy']} | {sch.get('state_bytes')} | {b['lines'].get('kernel_body.h')} | "
                 f"{b['generate_s']:.2f} | {b['backends'].get('loop_cpu', {}).get('compile_s', 0):.2f} / "
                 f"{b['backends'].get('recursive', {}).get('compile_s', 0):.2f} | {bs('recursive', 1)} | {bs('loop_cpu', 1)} | "
                 f"{ratio(1)} | {bs('recursive', hi)} | {bs('loop_cpu', hi)} | {ratio(hi)} | "
                 + (f"{g[('loop_cpu', 1)]['ns_per_nominal_cell_value']:.3f}" if ("loop_cpu", 1) in g else "")
                 + " | " + (f"{g[('loop_cpu', 1)]['peak_rss_mb']:.0f} / {g[('recursive', 1)]['peak_rss_mb']:.0f}"
                            if ("loop_cpu", 1) in g and ("recursive", 1) in g else "") + " |")
    return L


def table(res):
    env = res.get("environment", {})
    L = ["# Loop pilot: results", "",
         f"Machine: {env.get('cpu_model')}, {env.get('logical_cpus')} logical CPUs"
         f"{', ' + str(env.get('physical_cores')) + ' physical cores' if env.get('physical_cores') else ''}; "
         f"{env.get('os')}; Python {env.get('versions', {}).get('python')}; compiler "
         f"{next(iter(res.get('models', {}).values()), {}).get('build', {}).get('compiler_version')}; run {env.get('date_utc')}.",
         "",
         "Times are of one run over the book, inputs loaded and library built; best of the timed samples, a sample "
         "repeating a short run until it lasts at least the minimum sample time, divided by the count. ns / nominal "
         "Cell value = best time / (Cells in the model's formulas x policy-months): the nominal count (the loop form "
         "computes fewer values: see REPORT.md). Loop speed-up = recursive time / loop time, same threads.", ""]
    L += summary_table(res) + [""]
    for name, r in res.get("models", {}).items():
        L += model_table(name, r)
    return "\n".join(L) + "\n"


def schedule_facts(build):
    """Carried state and adjustments, from the generated schedule.json."""
    m = json.load(open(os.path.join(build, "generated", "schedule.json")))
    rows = [c for c in m["constructs"] if c.get("history")]
    slots = sum(c["history"] for c in rows)
    return {"state_cells": len(rows), "state_slots": slots,
            "state_bytes": sum(c["history"] * (1 if c["type"] == "b" else 8) for c in rows),
            "adjusted": len([c for c in m.get("adjusted_cells", []) if c in m.get("original_cells", m.get("adjusted_cells"))]),
            "adjusted_cells": m.get("adjusted_cells", [])}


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
    from pilot.models import spec, MODELS
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--compiler", default=None)
    ap.add_argument("--second-compiler", default=None, help="also build and verify with this compiler")
    ap.add_argument("--gpu-route", default="none", help="parked: cupy | driver | sim | auto")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--min-sample-s", type=float, default=0.5)
    ap.add_argument("--skip-bench", action="store_true")
    ap.add_argument("--setup-log", default=None)
    ap.add_argument("--setup-json", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    LOG = os.path.join(a.out, "pilot_log.txt")
    open(LOG, "w").close()
    res = {"args": {k: v for k, v in vars(a).items()}, "models": {}}
    if a.setup_log and os.path.isfile(a.setup_log):
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("=== set-up ===\n" + open(a.setup_log, encoding="utf-8-sig", errors="replace").read() + "\n=== pilot ===\n")
    if a.setup_json and os.path.isfile(a.setup_json):
        try:
            res["setup"] = json.load(open(a.setup_json, encoding="utf-8-sig"))
        except Exception as e:
            res["setup"] = {"error": f"unreadable: {e}"}
    t_all = time.perf_counter()
    log(f"loop pilot: models {a.models}; out {a.out}")
    env = step("environment", environment, res)
    log(json.dumps(env, indent=1))
    from pilot.build import build_all
    from pilot.harness import verify
    ncpu = os.cpu_count() or 1
    for name in [m for m in a.models.split(",") if m]:
        sp = spec(name)
        r = res["models"].setdefault(name, {})
        bdir = os.path.join(a.build, name)
        odir = os.path.join(a.out, name)
        log(f"===== {name}: {sp.cfg.get('_comment', '')}")
        b = step(f"{name}: build", lambda: build_all(bdir, a.compiler, cfg_path=sp.cfg_path, strict=True), r)
        r["build"] = r.pop(f"{name}: build")
        if not b or "error" in r["build"]:
            log(f"{name}: build failed; next model")
            continue
        r["schedule"] = schedule_facts(bdir)
        if sp.adjustments:
            orig = set(json.load(open(os.path.join(sp.input_dir, "formulas.json")))[sp.cfg["space"]])
            adj = set(sp.adjustments["cells"])
            r["schedule"]["adjusted"] = len(adj & orig)
            r["schedule"]["added"] = len(adj - orig)
        log(f"{name}: generate {b['generate_s']:.2f} s; " + "; ".join(
            f"{k} compile {v['compile_s']:.2f} s, strict {'ok' if v['strict']['ok'] else 'FAILED'} "
            f"({v['strict']['warnings']} warnings)" for k, v in b["backends"].items()) + f"; {b['stats']}")
        for k, v in b["backends"].items():
            if not v["strict"]["ok"] or v["strict"]["warnings"]:
                log(f"strict check {k}:\n{v['strict']['messages']}")
        names = ["recursive", "loop_cpu"]
        if a.second_compiler:
            b2dir = bdir + "_" + a.second_compiler
            b2 = step(f"{name}: build ({a.second_compiler})", lambda: build_all(b2dir, a.second_compiler, cfg_path=sp.cfg_path,
                                                                                 which=("loop_cpu", "recursive"), strict=True), r)
            if b2 and "error" not in b2:
                step(f"{name}: verify ({a.second_compiler})", lambda: verify(sp, b2dir, names, os.path.join(odir, "check_" + a.second_compiler),
                                                                             log=log, perturbed_tot=sp.timing_policies), r)
        groute = None
        if a.gpu_route != "none":
            routes = {"auto": ["cupy", "driver"]}.get(a.gpu_route, [a.gpu_route])
            gs = step(f"{name}: gpu_setup (parked)", lambda: gpu_setup(bdir, routes), r)
            groute = gs["route"] if gs else None
            names = names + (["loop_gpu"] if groute and groute != "sim" else ["loop_gpu_sim"])
        r["verify"] = step(f"{name}: verify", lambda: verify(sp, bdir, names, os.path.join(odir, "check"), route=groute,
                                                             log=log, perturbed_tot=sp.timing_policies), r)
        r.pop(f"{name}: verify", None)
        if name == "myga":
            from pilot import change_demo
            r["change_demo"] = step(f"{name}: change_demo", lambda: {k: v for k, v in change_demo.run(
                os.path.join(bdir, "change_demo"), a.compiler, log=log).items() if k != "generated_diff"}, r)
            r.pop(f"{name}: change_demo", None)
        if not a.skip_bench:
            r["benchmark"] = step(f"{name}: benchmark", lambda: benchmark(sp, bdir, a, groute, ncpu), r)
            r.pop(f"{name}: benchmark", None)
        with open(os.path.join(a.out, "pilot_results.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
    res["total_s"] = time.perf_counter() - t_all
    with open(os.path.join(a.out, "pilot_results.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    with open(os.path.join(a.out, "pilot_table.md"), "w", encoding="utf-8") as f:
        f.write(table(res))
    log(f"done in {res['total_s']:.0f} s: {a.out}/pilot_results.json, pilot_table.md, pilot_log.txt")
    scrub_files([os.path.join(a.out, f) for f in ("pilot_results.json", "pilot_table.md", "pilot_log.txt")] +
                ([a.setup_log] if a.setup_log else []) + ([a.setup_json] if a.setup_json else []))


if __name__ == "__main__":
    main()
