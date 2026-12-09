"""The C# route: generate both forms of a model from the same schedule, build each as its own .NET project, run the
driver. Builds are measured as the .NET platform prototype measured them (its gen/build_times.py): `dotnet build -c
Release` with the compiler server and MSBuild node reuse off, one node, so that the build's time and peak memory
are those of the measured process tree (peak RSS from wait4)."""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOTNET_DIR = os.path.join(ROOT, "dotnet")
sys.path.insert(0, ROOT)
FORMS = ("loop", "recursive")
BUILD_ARGS = ["build", "-c", "Release", "-nologo", "-v", "q", "-p:UseSharedCompilation=false", "-nodeReuse:false",
              "-m:1"]


def dotnet_exe():
    for c in (os.environ.get("PILOT_DOTNET"), os.path.join(os.environ.get("DOTNET_ROOT", ""), "dotnet"),
              shutil.which("dotnet")):
        if c and os.path.isfile(c):
            return c
    raise RuntimeError("dotnet not found: set PILOT_DOTNET or DOTNET_ROOT")


def env(pgo=True):
    e = dict(os.environ)
    exe = dotnet_exe()
    e["DOTNET_ROOT"] = os.path.dirname(exe)
    e["PATH"] = os.path.dirname(exe) + os.pathsep + e.get("PATH", "")
    e.update({"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_SKIP_FIRST_TIME_EXPERIENCE": "1"})
    e["DOTNET_TieredPGO"] = "1" if pgo else "0"
    return e


def generate(out, cfg_path):
    """formulas -> schedule -> C# for both forms. Times each step."""
    from looptool.schedule import build, report_md, constructs
    from looptool.emit_cs import Gen
    cfg = json.load(open(cfg_path))
    t0 = time.perf_counter()
    S = build(cfg, os.path.dirname(os.path.abspath(cfg_path)))
    t1 = time.perf_counter()
    if S.problems:
        raise RuntimeError("not schedulable:\n" + "\n".join(f"  {p['cell']}: {p['what']}" for p in S.problems))
    g = Gen(S)
    src = {"loop": g.loop()}
    t2 = time.perf_counter()
    src["recursive"] = g.recursive()
    t3 = time.perf_counter()
    os.makedirs(out, exist_ok=True)
    tmpl = open(os.path.join(DOTNET_DIR, "Project.csproj.template")).read().replace("@DOTNET@", DOTNET_DIR)
    for form, text in src.items():
        d = os.path.join(out, form)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "Model.g.cs")
        if not os.path.exists(p) or open(p).read() != text:          # untouched files keep their time stamp
            with open(p, "w", newline="\n") as f:
                f.write(text)
        pj = os.path.join(d, "Model.csproj")
        if not os.path.exists(pj) or open(pj).read() != tmpl:
            with open(pj, "w", newline="\n") as f:
                f.write(tmpl)
    with open(os.path.join(out, "schedule_report.md"), "w", newline="\n") as f:
        f.write(report_md(S))
    meta = {"model": cfg.get("name"), "adjusted_cells": sorted(S.model.adjusted), "stats": g.stats(),
            "constructs": constructs(S), "problems": S.problems, "type_warnings": S.type_warnings,
            "schedule_s": t1 - t0, "emit_loop_s": t2 - t1, "emit_recursive_s": t3 - t2,
            "lines": {f: t.count("\n") for f, t in src.items()},
            "methods": {"loop": src["loop"].count("\n    static "), "recursive": src["recursive"].count("\n    static ")}}
    with open(os.path.join(out, "schedule.json"), "w") as f:
        json.dump(meta, f, indent=1)
    return meta


def build_form(form_dir, clean=True):
    """dotnet build of one form; returns seconds, peak RSS (MB) of the build process tree, messages."""
    if clean:
        for d in ("bin", "obj"):
            shutil.rmtree(os.path.join(form_dir, d), ignore_errors=True)
    t0 = time.perf_counter()
    p = subprocess.Popen([dotnet_exe()] + BUILD_ARGS, cwd=form_dir, env=env(), stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    out = p.stdout.read()
    if hasattr(os, "wait4"):
        _, st, ru = os.wait4(p.pid, 0)
        code, rss = os.waitstatus_to_exitcode(st), ru.ru_maxrss / 1024.0
    else:
        code, rss = p.wait(), None
    dt = time.perf_counter() - t0
    if code != 0:
        raise RuntimeError(f"dotnet build failed in {form_dir}:\n{out[-6000:]}")
    return {"build_s": dt, "peak_rss_mb": rss, "messages": out.strip()[-2000:]}


def driver_dll(form_dir):
    return os.path.join(form_dir, "bin", "Release", "net10.0", "Driver.dll")


def run(form_dir, inputs, book="timing", threads=1, reps=5, min_sample_s=0.5, perpol=None, totals=None, pgo=True,
        pin_cpu=None):
    cmd = [dotnet_exe(), driver_dll(form_dir), "--inputs", inputs, "--book", str(book), "--threads", str(threads),
           "--reps", str(reps), "--min-sample-s", str(min_sample_s)]
    if perpol:
        cmd += ["--perpol", perpol]
    if totals:
        cmd += ["--totals", totals]
    if pin_cpu is not None and shutil.which("taskset"):
        cmd = ["taskset", "-c", str(pin_cpu)] + cmd
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, env=env(pgo), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    so, se = p.communicate()
    res = None
    for ln in so.splitlines():
        if ln.startswith("RESULT: "):
            res = json.loads(ln[8:])
    if res is None:
        raise RuntimeError(f"driver failed (exit {p.returncode}): {se[-3000:]}{so[-2000:]}")
    res["process_wall_s"] = time.perf_counter() - t0
    res["pinned_cpu"] = pin_cpu if (pin_cpu is not None and shutil.which("taskset")) else None
    return res
