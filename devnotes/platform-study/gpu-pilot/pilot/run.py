"""The loop pilot in one command, per model (MYGA, ULSG, VA), on the C# route:

  1. generate both forms (loop and recursive) from the same schedule, timed;
  2. clean build of each form (dotnet build -c Release), timed, with the peak memory of the build;
  3. correctness: each form on the shipped book (per policy) and the timing book (totals), 1 thread and all cores,
     checked by the model's own checker (check_myga.py, check_unseen.py, check_va.py);
  4. the formula-change cycle: edit one formula, regenerate, rebuild (incremental), re-run the timing book, verify
     (loop and recursive agree; the results moved), each step timed;
  5. benchmark on the model's timing book: form x threads (1, all) x the JIT's dynamic PGO (on, off);
  6. the JIT's treatment of the largest generated methods (tier, IL size).
Writes OUT/pilot_results.json, OUT/pilot_table.md, OUT/pilot_log.txt and OUT/<model>/schedule_report.md.

    python3 pilot/run.py [--out results] [--build build] [--models myga,ulsg,va] [--reps 5] [--min-sample-s 0.5]"""
import datetime, json, os, platform, re, subprocess, sys, time, traceback
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from pilot import cs
from pilot.models import spec, MODELS

LOG = None


def log(msg):
    line = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    if LOG:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def tolerance_check(a, ref):
    a, ref = np.asarray(a), np.asarray(ref)
    err = np.abs(a - ref)
    ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
    return {"values": int(ref.size), "within_tolerance": int(ok.sum()), "bit_equal": int((a == ref).sum()),
            "max_abs_diff": float(np.nanmax(err)) if err.size else 0.0, "pass": bool(ok.all())}


def environment():
    def cpu():
        try:
            for ln in open("/proc/cpuinfo"):
                if ln.startswith("model name"):
                    return ln.split(":", 1)[1].strip()
        except Exception:
            pass
        return platform.processor()
    e = {"date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
         "os": platform.platform(), "cpu_model": cpu(), "logical_cpus": os.cpu_count(),
         "python": sys.version.split()[0], "numpy": np.__version__}
    try:
        e["load_average_at_start"] = list(os.getloadavg())
    except Exception:
        pass
    p = subprocess.run([cs.dotnet_exe(), "--version"], capture_output=True, text=True, env=cs.env())
    e["dotnet_sdk"] = p.stdout.strip()
    p = subprocess.run([cs.dotnet_exe(), "--list-runtimes"], capture_output=True, text=True, env=cs.env())
    e["dotnet_runtimes"] = [ln.split(" [")[0] for ln in p.stdout.splitlines()]
    return e


def check(sp, out_dir, kind):
    p = subprocess.run([sys.executable, sp.checker, kind, out_dir, sp.input_dir], capture_output=True, text=True)
    return {"pass": p.returncode == 0, "output": (p.stdout + p.stderr).strip().splitlines()[-3:]}


def verify(sp, bdir, odir, ncpu):
    res = {}
    for form in cs.FORMS:
        for th in sorted({1, ncpu}):
            key = f"{form}_{th}thread{'s' if th > 1 else ''}"
            d = os.path.join(odir, "check", key)
            os.makedirs(d, exist_ok=True)
            r = {"threads": th}
            try:
                if th == 1:
                    x = cs.run(os.path.join(bdir, form), sp.input_dir, "shipped", 1, reps=1, min_sample_s=0,
                               perpol=os.path.join(d, sp.shipped_out))
                    a = np.fromfile(os.path.join(d, sp.shipped_out), "<f8")
                    ref = np.fromfile(os.path.join(sp.input_dir, "results_shipped.bin"), "<f8")
                    r["shipped"] = {**tolerance_check(a, ref), "checker": check(sp, d, "shipped"), "errors": x["errors"]}
                x = cs.run(os.path.join(bdir, form), sp.input_dir, "timing", th, reps=1, min_sample_s=0,
                           totals=os.path.join(d, sp.timing_out))
                a = np.fromfile(os.path.join(d, sp.timing_out), "<f8")
                ref = np.fromfile(os.path.join(sp.input_dir, "expected_timing.bin"), "<f8")
                r["timing"] = {**tolerance_check(a, ref), "checker": check(sp, d, "timing"), "errors": x["errors"]}
                log(f"verify {sp.name} {key}: shipped "
                    + (f"{r['shipped']['bit_equal']:,} of {r['shipped']['values']:,} bit-equal "
                       f"({'PASS' if r['shipped']['checker']['pass'] else 'FAIL'})" if "shipped" in r else "-")
                    + f"; timing {r['timing']['bit_equal']:,} of {r['timing']['values']:,} bit-equal "
                      f"({'PASS' if r['timing']['checker']['pass'] else 'FAIL'}); errors {x['errors']}")
            except Exception as e:
                r = {"error": f"{type(e).__name__}: {e}"}
                log(f"verify {sp.name} {key}: ERROR {e}")
            res[key] = r
    return res


def change_cycle(sp, bdir, odir):
    """Edit one formula (as the model's configuration declares), regenerate, rebuild incrementally, re-run, verify."""
    ch = sp.cfg.get("change")
    if not ch:
        return None
    work = os.path.join(bdir, "_changed")
    os.makedirs(work, exist_ok=True)
    out = {"cell": ch["cell"], "before": ch["old"].strip(), "after": ch["new"].strip()}
    t0 = time.perf_counter()
    f = json.load(open(os.path.join(sp.input_dir, "formulas.json")))[sp.cfg["space"]]
    adj = {"cells": dict((sp.adjustments or {}).get("cells", {})), "refs": dict((sp.adjustments or {}).get("refs", {}))}
    src = adj["cells"].get(ch["cell"], f[ch["cell"]])
    assert ch["old"] in src, f"{ch['cell']}: the text to change is not in the formula"
    adj["cells"][ch["cell"]] = src.replace(ch["old"], ch["new"])
    json.dump(adj, open(os.path.join(work, "adjustments.json"), "w"), indent=1)
    cfg = dict(sp.cfg, model_dir=sp.input_dir, adjustments="adjustments.json")
    json.dump(cfg, open(os.path.join(work, "model_config.json"), "w"), indent=1)
    out["edit_s"] = time.perf_counter() - t0
    g = cs.generate(bdir, os.path.join(work, "model_config.json"))          # regenerate in place
    out["regenerate_s"] = g["schedule_s"] + g["emit_loop_s"] + g["emit_recursive_s"]
    tots = {}
    for form in cs.FORMS:
        b = cs.build_form(os.path.join(bdir, form), clean=False)
        out[f"build_{form}_s"], out[f"build_{form}_peak_rss_mb"] = b["build_s"], b["peak_rss_mb"]
        p = os.path.join(work, f"totals_{form}.bin")
        x = cs.run(os.path.join(bdir, form), sp.input_dir, "timing", 1, reps=1, min_sample_s=0, totals=p)
        out[f"rerun_{form}_process_s"] = x["process_wall_s"]
        tots[form] = np.fromfile(p, "<f8")
    ref = np.fromfile(os.path.join(sp.input_dir, "expected_timing.bin"), "<f8")
    out["loop_vs_recursive"] = tolerance_check(tots["loop"], tots["recursive"])
    out["totals_moved"] = int((tots["loop"] != ref).sum())
    out["cycle_loop_s"] = out["edit_s"] + out["regenerate_s"] + out["build_loop_s"] + out["rerun_loop_process_s"]
    out["cycle_recursive_s"] = (out["edit_s"] + out["regenerate_s"] + out["build_recursive_s"]
                                + out["rerun_recursive_process_s"])
    # restore the unchanged model (regenerate and rebuild), so later steps use it
    cs.generate(bdir, sp.cfg_path)
    for form in cs.FORMS:
        cs.build_form(os.path.join(bdir, form), clean=False)
    log(f"change {sp.name} ({ch['cell']}): edit {out['edit_s']:.3f} s, regenerate {out['regenerate_s']:.2f} s, "
        f"rebuild loop {out['build_loop_s']:.2f} s / recursive {out['build_recursive_s']:.2f} s, re-run loop "
        f"{out['rerun_loop_process_s']:.2f} s / recursive {out['rerun_recursive_process_s']:.2f} s; loop vs "
        f"recursive {out['loop_vs_recursive']['bit_equal']:,} of {out['loop_vs_recursive']['values']:,} bit-equal; "
        f"{out['totals_moved']:,} totals moved; cycle loop {out['cycle_loop_s']:.1f} s, recursive "
        f"{out['cycle_recursive_s']:.1f} s")
    return out


def jit_check(sp, bdir):
    """Tier and IL size of the generated methods the JIT compiled last (DOTNET_JitDisasmSummary)."""
    out = {}
    for form in cs.FORMS:
        f = os.path.join(bdir, f"jit_{form}.txt")
        e = cs.env(True)
        e.update({"DOTNET_JitStdOutFile": f, "DOTNET_JitDisasmSummary": "1"})
        subprocess.run([cs.dotnet_exe(), cs.driver_dll(os.path.join(bdir, form)), "--inputs", sp.input_dir, "--book",
                        "timing", "--reps", "1", "--min-sample-s", "0"], env=e, capture_output=True)
        last = {}
        for ln in open(f, errors="replace"):
            m = re.search(r"JIT compiled Pilot\.Generated\.Gen[:+](\S+?)\(.*\[(.+?), IL size=(\d+), code size=(\d+)", ln)
            if m:
                last[m.group(1)] = {"tier": m.group(2), "il": int(m.group(3)), "code": int(m.group(4))}
        big = sorted(last.items(), key=lambda kv: -kv[1]["il"])[:3]
        out[form] = {"methods_compiled": len(last), "largest": dict(big),
                     "minopts": [k for k, v in last.items() if "MinOpt" in v["tier"]]}
    return out


def bench(sp, bdir, a, ncpu):
    rows = []
    for pgo in (True, False):
        for form in cs.FORMS:
            for th in sorted({1, ncpu}):
                try:
                    x = cs.run(os.path.join(bdir, form), sp.input_dir, "timing", th, reps=a.reps,
                               min_sample_s=a.min_sample_s, pgo=pgo, pin_cpu=2 if th == 1 else None)
                    x["pgo"] = pgo
                    x["ns_per_nominal_cell_value"] = x["best_s"] * 1e9 / (sp.nominal_cells * x["policy_months"])
                    rows.append(x)
                    log(f"bench {sp.name} {form} x{th} pgo {'on' if pgo else 'off'}: first {x['first_run_s']:.3f} s, "
                        f"best {x['best_s']:.4f} s ({a.reps} samples x {x['runs_per_sample']}), "
                        f"{x['ns_per_nominal_cell_value']:.3f} ns/cell, working set {x['peak_working_set_mb']:.0f} MB, "
                        f"allocated per warm run {x['bytes_allocated_per_warm_run']} B")
                except Exception as e:
                    rows.append({"form": form, "threads": th, "pgo": pgo, "error": f"{type(e).__name__}: {e}"})
                    log(f"bench {sp.name} {form} x{th}: ERROR {e}")
    return rows


# ------------------------------------------------------------------------------------------------ tables
def fmt_table(res):
    env = res["environment"]
    L = ["# Loop pilot (C# route): results", "",
         f"Machine: {env['cpu_model']}, {env['logical_cpus']} logical CPUs; {env['os']}; .NET SDK "
         f"{env['dotnet_sdk']}; Python {env['python']}; run {env['date_utc']}; load average at start "
         f"{env.get('load_average_at_start')}.", "",
         "Both forms are generated by the same tool from the same formulas and built with the same settings "
         "(Release, optimised, JIT, server GC; one project per model and form). Times are of one run over the "
         "model's timing book in a warm process: best of the timed samples, each sample repeating the run until it "
         "lasts at least the minimum sample time, divided by the count; 1-thread runs pinned to one CPU. "
         "ns / Cell value = best time / (Cells in the model's formulas x policy-months), the nominal count. "
         "Dynamic PGO is the JIT's run-time profile-guided optimisation (DOTNET_TieredPGO), on by default.", ""]
    L += ["## Summary across the models", "",
          "| model | Cells: as written / adjusted / added | policies | loop / recursive, 1 thread, PGO on (s) | ratio | "
          "loop / recursive, all cores, PGO on (s) | ratio | ratio 1 thread / all cores, PGO off | "
          "loop ns per Cell value (1 thread, PGO on) | generate s | clean build loop / recursive s | "
          "formula change: edit to verified result, loop / recursive s |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in res["models"].items():
        if "benchmark" not in r:
            L.append(f"| {name} | {r.get('error', 'incomplete')} |||||||||||")
            continue
        g = {(x["form"], x["threads"], x["pgo"]): x["best_s"] for x in r["benchmark"] if "best_s" in x}
        ths = sorted({k[1] for k in g})
        hi = ths[-1]
        def pair(t, pgo):
            return f"{g[('loop', t, pgo)]:.3f} / {g[('recursive', t, pgo)]:.3f}"
        def ratio(t, pgo):
            return g[("recursive", t, pgo)] / g[("loop", t, pgo)]
        ns = next(x["ns_per_nominal_cell_value"] for x in r["benchmark"]
                  if x.get("form") == "loop" and x.get("threads") == 1 and x.get("pgo") and "best_s" in x)
        cyc = r.get("change") or {}
        cb = r["build"]
        L.append(f"| {name} | {r['cells']['as_written']} / {r['cells']['adjusted']} / {r['cells']['added']} | "
                 f"{r['benchmark'][0]['policies']:,} | {pair(1, True)} | {ratio(1, True):.2f} | {pair(hi, True)} | "
                 f"{ratio(hi, True):.2f} | {ratio(1, False):.2f} / {ratio(hi, False):.2f} | {ns:.3f} | "
                 f"{r['generate']['total_s']:.2f} | {cb['loop']['build_s']:.1f} / {cb['recursive']['build_s']:.1f} | "
                 + (f"{cyc['cycle_loop_s']:.1f} / {cyc['cycle_recursive_s']:.1f}" if cyc else "") + " |")
    L.append("")
    for name, r in res["models"].items():
        L += [f"## {name.upper()}", ""]
        if "generate" not in r:
            L += [f"Not run: {r.get('error')}", ""]
            continue
        gnr, st = r["generate"], r["generate"]["stats"]
        L += [f"Schedule: {st['instances']} instances from {st['cells']} Cells; {st['constants_per_policy']} constant "
              f"per policy; {st['assignments_per_month']} assigned per month; {st['pure_functions']} pure functions "
              f"evaluated on demand; {st['keyed_functions']} keyed functions; carried state {r['state']['cells']} "
              f"Cells, {r['state']['slots']} slots ({r['state']['bytes']} bytes per policy).", "",
              "| build cost | loop | recursive |", "|---|---|---|",
              f"| generated C# lines (methods) | {gnr['lines']['loop']:,} ({gnr['methods']['loop']}) | "
              f"{gnr['lines']['recursive']:,} ({gnr['methods']['recursive']}) |",
              f"| generate s (schedule {gnr['schedule_s']:.2f} s, shared) | {gnr['emit_loop_s']:.3f} | {gnr['emit_recursive_s']:.3f} |",
              f"| clean build s | {r['build']['loop']['build_s']:.2f} | {r['build']['recursive']['build_s']:.2f} |",
              f"| clean build peak memory MB | {r['build']['loop']['peak_rss_mb']:.0f} | {r['build']['recursive']['peak_rss_mb']:.0f} |"]
        cyc = r.get("change")
        if cyc:
            L += [f"| after changing one formula: rebuild s | {cyc['build_loop_s']:.2f} | {cyc['build_recursive_s']:.2f} |",
                  f"| rebuild peak memory MB | {cyc['build_loop_peak_rss_mb']:.0f} | {cyc['build_recursive_peak_rss_mb']:.0f} |",
                  f"| edit to verified result s (edit {cyc['edit_s']:.3f} + regenerate {cyc['regenerate_s']:.2f} + rebuild + re-run) | "
                  f"{cyc['cycle_loop_s']:.1f} | {cyc['cycle_recursive_s']:.1f} |"]
        jc = r.get("jit", {})
        if jc:
            L.append("| largest methods: IL bytes, JIT tier | " + " | ".join(
                "; ".join(f"{k} {v['il']:,} {v['tier']}" for k, v in jc[f]["largest"].items()) +
                (f"; MinOpts: {jc[f]['minopts']}" if jc[f]["minopts"] else "") for f in cs.FORMS) + " |")
        L.append("")
        if cyc:
            L += [f"Formula change: `{cyc['before']}` -> `{cyc['after']}` in `{cyc['cell']}`. After it, loop and recursive "
                  f"agree on {cyc['loop_vs_recursive']['bit_equal']:,} of {cyc['loop_vs_recursive']['values']:,} totals "
                  f"bit for bit ({'within tolerance' if cyc['loop_vs_recursive']['pass'] else 'NOT within tolerance'}); "
                  f"{cyc['totals_moved']:,} totals differ from the unchanged model.", ""]
        L += ["| correctness (the model's checker) | shipped book, per policy: bit-equal / values | timing book totals: bit-equal / values |",
              "|---|---|---|"]
        for k, x in r["verify"].items():
            if "error" in x:
                L.append(f"| {k} | ERROR {x['error']} | |")
                continue
            sh = x.get("shipped")
            L.append(f"| {k} | " + (f"{'PASS' if sh['checker']['pass'] else 'FAIL'} {sh['bit_equal']:,} / {sh['values']:,}" if sh else "")
                     + f" | {'PASS' if x['timing']['checker']['pass'] else 'FAIL'} {x['timing']['bit_equal']:,} / "
                       f"{x['timing']['values']:,} (max abs diff {x['timing']['max_abs_diff']:.1e}) |")
        if not r.get("benchmark"):
            L.append("")
            continue
        L += ["", "| timing book | form | threads | dynamic PGO | first run s | best s (samples x runs) | policies/s | "
              "ns / Cell value | loop speed-up | peak working set MB | bytes allocated per warm run |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        g = {(x["form"], x["threads"], x["pgo"]): x["best_s"] for x in r["benchmark"] if "best_s" in x}
        for x in r["benchmark"]:
            if "error" in x:
                L.append(f"| | {x['form']} | {x['threads']} | {x['pgo']} | ERROR {x['error']} ||||||")
                continue
            sp_ = (f"{g[('recursive', x['threads'], x['pgo'])] / x['best_s']:.2f}"
                   if x["form"] == "loop" and ("recursive", x["threads"], x["pgo"]) in g else "")
            L.append(f"| {x['policies']:,} | {x['form']} | {x['threads']} | {'on' if x['pgo'] else 'off'} | "
                     f"{x['first_run_s']:.3f} | {x['best_s']:.4f} ({len(x['warm_runs_s'])} x {x['runs_per_sample']}) | "
                     f"{x['policies'] / x['best_s']:,.0f} | {x['ns_per_nominal_cell_value']:.3f} | {sp_} | "
                     f"{x['peak_working_set_mb']:.0f} | {x['bytes_allocated_per_warm_run']:,} |")
        L.append("")
    return "\n".join(L) + "\n"


def state_facts(meta):
    rows = [c for c in meta["constructs"] if c.get("history")]
    return {"cells": len(rows), "slots": sum(c["history"] for c in rows),
            "bytes": sum(c["history"] * (1 if c["type"] == "b" else 8) for c in rows)}


def main():
    global LOG
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--min-sample-s", type=float, default=0.5)
    ap.add_argument("--skip-bench", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    LOG = os.path.join(a.out, "pilot_log.txt")
    open(LOG, "w").close()
    t_all = time.perf_counter()
    res = {"environment": environment(), "models": {}}
    log(json.dumps(res["environment"]))
    ncpu = os.cpu_count() or 1
    for name in [m for m in a.models.split(",") if m]:
        r = res["models"].setdefault(name, {})
        try:
            sp = spec(name)
            bdir, odir = os.path.join(a.build, name), os.path.join(a.out, name)
            os.makedirs(odir, exist_ok=True)
            log(f"===== {name}")
            g = cs.generate(bdir, sp.cfg_path)
            g["total_s"] = g["schedule_s"] + g["emit_loop_s"] + g["emit_recursive_s"]
            r["generate"] = {k: v for k, v in g.items() if k != "constructs"}
            r["state"] = state_facts(g)
            orig = set(json.load(open(os.path.join(sp.input_dir, "formulas.json")))[sp.cfg["space"]])
            adj = set((sp.adjustments or {}).get("cells", {}))
            r["cells"] = {"as_written": len(orig - adj), "adjusted": len(adj & orig), "added": len(adj - orig),
                          "adjusted_names": sorted(adj & orig), "added_names": sorted(adj - orig)}
            import shutil
            shutil.copy(os.path.join(bdir, "schedule_report.md"), os.path.join(odir, "schedule_report.md"))
            log(f"{name}: generated in {g['total_s']:.2f} s: {g['stats']}; lines {g['lines']}")
            r["build"] = {}
            for form in cs.FORMS:
                b = cs.build_form(os.path.join(bdir, form), clean=True)
                r["build"][form] = {k: v for k, v in b.items() if k != "messages"}
                log(f"{name}: clean build {form} {b['build_s']:.2f} s, peak {b['peak_rss_mb']:.0f} MB")
            r["verify"] = verify(sp, bdir, odir, ncpu)
            r["change"] = change_cycle(sp, bdir, odir)
            r["jit"] = jit_check(sp, bdir)
            log(f"{name}: JIT {json.dumps(r['jit'])}")
            if not a.skip_bench:
                r["benchmark"] = bench(sp, bdir, a, ncpu)
        except Exception as e:
            r["error"] = f"{type(e).__name__}: {e}"
            r["traceback"] = traceback.format_exc()
            log(f"{name}: ERROR {e}\n{traceback.format_exc()}")
        with open(os.path.join(a.out, "pilot_results.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
    res["total_s"] = time.perf_counter() - t_all
    with open(os.path.join(a.out, "pilot_results.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    try:
        with open(os.path.join(a.out, "pilot_table.md"), "w", encoding="utf-8") as f:
            f.write(fmt_table(res))
    except Exception as e:
        log(f"table: ERROR {e}\n{traceback.format_exc()}")
    log(f"done in {res['total_s']:.0f} s")


if __name__ == "__main__":
    main()
