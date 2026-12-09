"""Run the scheduler, write the generated code, assemble the full source of each back end and compile the CPU ones.

    python -m pilot.build [--out BUILD_DIR] [--compiler gcc|clang|cl] [--config model_config.json] [--strict]

Model independent: everything model-specific comes from the configuration file and the model files it names."""
import json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNTIME = os.path.join(ROOT, "runtime")
sys.path.insert(0, ROOT)


def generate(gen_dir, cfg_path=None):
    """formulas -> schedule -> generated C. Returns timings and statistics."""
    from looptool.schedule import build, report_md, constructs
    from looptool.emit_c import Gen
    cfg_path = cfg_path or os.path.join(ROOT, "models", "myga", "model_config.json")
    cfg = json.load(open(cfg_path))
    os.makedirs(gen_dir, exist_ok=True)
    t0 = time.perf_counter()
    S = build(cfg, os.path.dirname(os.path.abspath(cfg_path)))
    t1 = time.perf_counter()
    if S.problems:
        raise SystemExit("not schedulable:\n" + "\n".join(f"  {p['cell']}: {p['what']}" for p in S.problems))
    g = Gen(S)
    body = g.kernel_body()
    rec = g.recursive()
    t2 = time.perf_counter()
    files = {"kernel_body.h": body, "recursive.h": rec, "schedule_report.md": report_md(S)}
    for k, v in files.items():
        with open(os.path.join(gen_dir, k), "w", newline="\n") as f:
            f.write(v)
    meta = {"model": cfg.get("name"), "adjusted_cells": sorted(S.model.adjusted), "stats": g.stats(), "book_layout": g.book_layout(), "quantities": S.model.quantities,
            "problems": S.problems, "type_warnings": S.type_warnings, "constructs": constructs(S),
            "cell_ids": g.ids, "T": S.model.T,
            "lines": {k: v.count("\n") for k, v in files.items() if k.endswith(".h")},
            "schedule_s": t1 - t0, "emit_s": t2 - t1}
    with open(os.path.join(gen_dir, "schedule.json"), "w", newline="\n") as f:
        json.dump(meta, f, indent=1)
    return meta


def assemble(driver, gen_dir, out_path):
    """Driver text with the run-time helpers and the generated code pasted in (one self-contained source file)."""
    src = open(os.path.join(RUNTIME, driver)).read()
    src = re.sub(r"/\*@INCLUDE ([\w.]+)@\*/", lambda m: open(os.path.join(RUNTIME, m.group(1))).read(), src)
    src = re.sub(r"/\*@GENERATED ([\w.]+)@\*/", lambda m: open(os.path.join(gen_dir, m.group(1))).read(), src)
    with open(out_path, "w", newline="\n") as f:
        f.write(src)
    return out_path


def find_compiler(pref=None):
    if pref:
        return pref
    if os.name == "nt":
        return "cl"
    return "gcc" if shutil.which("gcc") else "cc"


def compile_c(src, lib, compiler):
    """Shared library from one C file. No fused multiply-add contraction (results comparable bit for bit)."""
    if compiler == "cl":
        objdir = os.path.dirname(os.path.abspath(lib))
        # /fp:precise: no contraction by default in VS 2022 (no /fp:contract given); /std:c11: ISO C11 mode
        cmd = ["cl", "/nologo", "/std:c11", "/O2", "/fp:precise", "/LD", "/TC", src, "/Fe:" + lib,
               "/Fo:" + objdir + os.sep]
    else:
        cmd = [compiler, "-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-shared", "-fPIC", "-o", lib,
               src, "-lm"]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(lib)))
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"compile failed ({' '.join(cmd)}):\n{p.stdout}\n{p.stderr}")
    return dt, " ".join(cmd), (p.stdout + p.stderr).strip()


def strict_check(src, compiler):
    """Syntax-only pass with ISO C flags and every warning: returns (ok, messages)."""
    if compiler == "cl":
        cmd = ["cl", "/nologo", "/std:c11", "/Zs", "/W4", "/TC", src]
    else:
        cmd = [compiler, "-std=c99", "-pedantic-errors", "-Wall", "-Wextra", "-Wvla", "-Wno-unused-function",
               "-Wno-unused-parameter", "-fsyntax-only", src]
    p = subprocess.run(cmd, capture_output=True, text=True)
    msg = (p.stdout + p.stderr).strip()
    return {"command": " ".join(cmd), "ok": p.returncode == 0,
            "warnings": len(re.findall(r"warning", msg)), "messages": msg[:3000]}


def compiler_version(compiler):
    try:
        if compiler == "cl":
            p = subprocess.run(["cl"], capture_output=True, text=True)
            return (p.stderr or p.stdout).splitlines()[0].strip()
        p = subprocess.run([compiler, "--version"], capture_output=True, text=True)
        return p.stdout.splitlines()[0].strip()
    except Exception as e:
        return f"unknown ({e})"


LIBEXT = ".dll" if os.name == "nt" else ".so"
CPU_DRIVERS = {"loop_cpu": "drv_loop_cpu.c", "recursive": "drv_rec_cpu.c", "gpu_shim": "drv_gpu_shim.c"}


def build_all(out, compiler=None, which=("loop_cpu", "recursive", "gpu_shim"), cfg_path=None, strict=False):
    compiler = find_compiler(compiler)
    os.makedirs(out, exist_ok=True)
    gen_dir = os.path.join(out, "generated")
    t0 = time.perf_counter()
    meta = generate(gen_dir, cfg_path)
    tgen = time.perf_counter() - t0
    res = {"generate_s": tgen, "schedule_s": meta["schedule_s"], "emit_s": meta["emit_s"], "compiler": compiler,
           "compiler_version": compiler_version(compiler), "backends": {}, "stats": meta["stats"],
           "lines": meta["lines"], "gen_dir": gen_dir}
    for name in which:
        src = assemble(CPU_DRIVERS[name], gen_dir, os.path.join(out, name + ".c"))
        lib = os.path.join(out, name + LIBEXT)
        dt, cmd, msg = compile_c(src, lib, compiler)
        res["backends"][name] = {"compile_s": dt, "command": cmd, "lib": lib, "source_lines":
                                 open(src).read().count("\n"), "compiler_messages": msg[:2000]}
        if strict:
            res["backends"][name]["strict"] = strict_check(src, compiler)
    cu = assemble("drv_gpu.cu", gen_dir, os.path.join(out, "loop_gpu.cu"))
    res["gpu_source"] = cu
    res["gpu_source_lines"] = open(cu).read().count("\n")
    with open(os.path.join(out, "build.json"), "w") as f:
        json.dump(res, f, indent=1)
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "build"))
    ap.add_argument("--compiler", default=None)
    ap.add_argument("--config", default=None)
    ap.add_argument("--model", default=None, help="myga | ulsg | va (models/<name>/model_config.json)")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    cfgp = a.config or (os.path.join(ROOT, "models", a.model, "model_config.json") if a.model else None)
    r = build_all(a.out, a.compiler, cfg_path=cfgp, strict=a.strict)
    print(json.dumps({k: v for k, v in r.items() if k != "backends"}, indent=1))
    for k, v in r["backends"].items():
        print(k, f"compile {v['compile_s']:.2f} s", v["compiler_messages"][:500],
              ("strict: ok, %d warnings" % v["strict"]["warnings"] if v.get("strict", {}).get("ok") else
               ("strict: FAILED\n" + v["strict"]["messages"] if "strict" in v else "")))
