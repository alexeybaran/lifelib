"""Run the scheduler, write the generated code, assemble the full sources of each back end and compile the CPU ones.

python -m pilot.build [--out BUILD_DIR] [--compiler gcc|cl]"""
import json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNTIME = os.path.join(ROOT, "runtime")
sys.path.insert(0, ROOT)


def generate(gen_dir, cfg_path=None):
    """formulas -> schedule -> generated C. Returns timings and statistics."""
    from looptool.schedule import build, report_md, constructs
    from looptool.emit_c import Gen
    cfg_path = cfg_path or os.path.join(ROOT, "model_config.json")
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
    meta = {"stats": g.stats(), "book_layout": g.book_layout(), "quantities": S.model.quantities,
            "problems": S.problems, "type_warnings": S.type_warnings, "constructs": constructs(S),
            "cell_ids": g.ids, "T": S.model.T,
            "lines": {k: v.count("\n") for k, v in files.items() if k.endswith(".h")},
            "schedule_s": t1 - t0, "emit_s": t2 - t1}
    with open(os.path.join(gen_dir, "schedule.json"), "w", newline="\n") as f:
        json.dump(meta, f, indent=1)
    return meta


def assemble(driver, gen_dir, out_path):
    src = open(os.path.join(RUNTIME, driver)).read()

    def inc(m):
        return open(os.path.join(RUNTIME, m.group(1))).read()

    def gen(m):
        return open(os.path.join(gen_dir, m.group(1))).read()
    src = re.sub(r"/\*@INCLUDE ([\w.]+)@\*/", inc, src)
    src = re.sub(r"/\*@GENERATED ([\w.]+)@\*/", gen, src)
    with open(out_path, "w", newline="\n") as f:
        f.write(src)
    return out_path


def find_compiler(pref=None):
    if pref:
        return pref
    if os.name == "nt":
        return "cl"
    return "gcc"


def compile_c(src, lib, compiler):
    if compiler == "cl":
        objdir = os.path.dirname(lib)
        cmd = ["cl", "/nologo", "/O2", "/fp:precise", "/LD", "/TC", src, "/Fe:" + lib, "/Fo:" + objdir + os.sep]
    else:
        cmd = [compiler, "-O2", "-ffp-contract=off", "-fno-fast-math", "-shared", "-fPIC", "-o", lib, src, "-lm"]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"compile failed ({' '.join(cmd)}):\n{p.stdout}\n{p.stderr}")
    return dt, " ".join(cmd), (p.stdout + p.stderr).strip()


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


def build_all(out, compiler=None, which=("loop_cpu", "recursive", "gpu_shim")):
    compiler = find_compiler(compiler)
    gen_dir = os.path.join(out, "generated")
    t0 = time.perf_counter()
    meta = generate(gen_dir)
    tgen = time.perf_counter() - t0
    res = {"generate_s": tgen, "schedule_s": meta["schedule_s"], "emit_s": meta["emit_s"], "compiler": compiler,
           "compiler_version": compiler_version(compiler), "backends": {}, "stats": meta["stats"],
           "lines": meta["lines"]}
    for name in which:
        src = assemble(CPU_DRIVERS[name], gen_dir, os.path.join(out, name + ".c"))
        lib = os.path.join(out, name + LIBEXT)
        dt, cmd, msg = compile_c(src, lib, compiler)
        res["backends"][name] = {"compile_s": dt, "command": cmd, "lib": lib, "source_lines":
                                 open(src).read().count("\n"), "compiler_messages": msg[:2000]}
    assemble("drv_gpu.cu", gen_dir, os.path.join(out, "loop_gpu.cu"))
    with open(os.path.join(out, "build.json"), "w") as f:
        json.dump(res, f, indent=1)
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "build"))
    ap.add_argument("--compiler", default=None)
    a = ap.parse_args()
    r = build_all(a.out, a.compiler)
    print(json.dumps({k: v for k, v in r.items() if k != "backends"}, indent=1))
    for k, v in r["backends"].items():
        print(k, f"compile {v['compile_s']:.2f} s", v["compiler_messages"][:500])
