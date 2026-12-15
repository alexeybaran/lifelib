#!/usr/bin/env python3
"""Drive the native Julia and C# engines against the published pilot fixtures."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PILOT_JULIA = ROOT.parent / "gpu-pilot/backends/julia"
MODELS = {"myga": "myga", "ulsg": "unseen", "va": "va"}


def inputs(model):
    return ROOT.parent / "round2" / f"{MODELS[model]}-inputs"


def process(lang, action, workers=1):
    env = os.environ.copy()
    if lang == "julia":
        compiler = env.get("STUDY_JULIA") or shutil.which("julia") or str(PILOT_JULIA / ".toolchain/julia-1.13.4/bin/julia")
        env.setdefault("JULIA_DEPOT_PATH", str(PILOT_JULIA / ".depot"))
        opt = env.get("STUDY_JULIA_OPT", "3")
        if opt not in ("0", "1", "2", "3"):
            raise ValueError("STUDY_JULIA_OPT must be between 0 and 3")
        return [compiler, "--startup-file=no", f"--threads={workers}", f"-O{opt}",
                f"--project={PILOT_JULIA}", str(ROOT / "julia/run.jl"), action], env
    compiler = env.get("STUDY_DOTNET") or shutil.which("dotnet")
    if not compiler:
        raise ValueError("Set STUDY_DOTNET to the .NET 10 SDK's dotnet executable")
    gpu = action in ("gpu", "gpu-build", "gpu-check-cpu")
    binary = ROOT / ("cs/gpu/bin/Release/net10.0/GpuStudy.dll" if gpu else "cs/bin/Release/net10.0/NativeStudy.dll")
    if not binary.is_file():
        raise ValueError(f"Build {'cs/gpu/GpuStudy.csproj' if gpu else 'cs/NativeStudy.csproj'} with dotnet build -c Release")
    env.setdefault("DOTNET_TieredCompilation", "0")
    return [compiler, str(binary), action], env


def request(lang, model, base, mode, book, workers, reps):
    run_dir = base / lang / model / mode
    run_dir.mkdir(parents=True, exist_ok=True)
    suffix = "results" if book == "shipped" else "totals"
    prefix = f"{MODELS[model]}_{suffix}" if book in ("shipped", "timing") else f"totals_{book}"
    source = ROOT / lang / "models" / (model + (".cs" if lang == "cs" else ".jl"))
    return dict(inputs=str(inputs(model)), supplement=str(ROOT / "fixtures" / (model + ".json")),
                source=str(source), output=str(run_dir / (prefix + ".bin")),
                artifact=str(run_dir / ("Product.dll" if lang == "cs" else "image")),
                mode=mode, book=book, workers=workers, reps=reps)


def verify(model, req):
    if req["book"] not in ("shipped", "timing"):
        import numpy as np
        n = int(req["book"])
        spec = json.loads((inputs(model) / "results.json").read_text())
        pts, qty, months = spec["points"], len(spec["quantities"]), spec["T"]
        shipped = np.fromfile(inputs(model) / "results_shipped.bin", dtype="<f8").reshape(pts, qty, months)
        multiples, remainder = divmod(n, pts)
        expected = multiples * shipped.sum(axis=0) + shipped[:remainder].sum(axis=0)
        actual = np.fromfile(req["output"], dtype="<f8").reshape(qty, months)
        np.testing.assert_allclose(actual, expected, atol=1e-6, rtol=1e-10)
        print(f"aggregate {model} {n}: PASS ({actual.size} values)")
        return
    checker = inputs(model) / f"check_{MODELS[model]}.py"
    subprocess.run([sys.executable, str(checker), req["book"], str(Path(req["output"]).parent),
                    str(inputs(model))], check=True)


def call(lang, action, req):
    if lang == "cs" and action in ("gpu", "gpu-build", "gpu-check-cpu"):
        req = dict(req, deviceKernel=str(ROOT / "cs/gpu/DeviceKernel.cs.txt"))
    cmd, env = process(lang, action, req["workers"])
    if lang == "julia" and action in ("build", "artifact"):
        env["JULIA_DEPOT_PATH"] = str(Path(req["artifact"]) / "depot") + os.pathsep + env["JULIA_DEPOT_PATH"]
        if action == "artifact":
            cmd[1:1] = ["--compiled-modules=existing", "--pkgimages=existing"]
    start = time.perf_counter()
    result = subprocess.run(cmd, input=json.dumps(req) + "\n", text=True, capture_output=True, env=env)
    wall = time.perf_counter() - start
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    run = next((x for x in rows if x.get("step") == "run"), None)
    if run:
        run["MedianSeconds"] = statistics.median(run["WarmSeconds"])
    if action == "artifact" and lang == "julia":
        revision = json.loads((Path(req["artifact"]) / "manifest.json").read_text())["source_sha256"]
    elif action == "artifact":
        revision = None
    else:
        revision = sha256(Path(req["source"]).read_bytes()).hexdigest()
    return dict(platform=lang, action=action, request=req, wall_s=wall, metrics=rows, source_sha256=revision)


@contextmanager
def session(lang, req):
    cmd, env = process(lang, "session", req["workers"])
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, env=env) as child:
        def receive():
            line = child.stdout.readline()
            if not line:
                raise RuntimeError(f"{lang} session ended with exit {child.poll()}")
            message = json.loads(line)
            if "error" in message:
                raise RuntimeError(message["error"])
            return message

        def send(**args):
            child.stdin.write(json.dumps(args) + "\n")
            child.stdin.flush()
            return receive()

        child.stdin.write(json.dumps(req) + "\n")
        child.stdin.flush()
        try:
            yield receive(), send, receive
        finally:
            child.stdin.close()


def edited_formula(lang, source, additional_dependency):
    lines = source.splitlines(keepends=True)
    active = False
    for i, line in enumerate(lines):
        if lang == "julia" and "@cell function" in line:
            active = "function expenses(" in line
        if lang == "cs" and "[Cell(" in line:
            active = '[Cell("expenses")]' in line
        if active and line.lstrip().startswith("return ") and line.strip().rstrip(";") != "return 0.0":
            expression = line.strip()[7:].rstrip(";")
            dependency = " + 0.001 * " + ("Premiums(month)" if lang == "cs" else "premiums(t)")
            tail = ";" if lang == "cs" else ""
            lines[i] = f"{line.split('return ', 1)[0]}return ({expression}) * 1.01"
            lines[i] += (dependency if additional_dependency else "") + tail + "\n"
            return "".join(lines)
    raise ValueError("Could not locate the native expenses formula")


AUDITS = {
    "myga": ("check_av_roll_fwd", "check_pols_roll_fwd"),
    "ulsg": ("check_av_roll_fwd", "check_sg_roll_fwd", "check_margin"),
    "va": ("check_av_roll_fwd", "check_pols_roll_fwd", "check_charge_split"),
}


def audit(lang, model, req):
    rows = json.loads((inputs(model) / "results.json").read_text())["points"]
    with session(lang, req) as (info, send, _):
        checks = [{"policy": row, "cell": name, "passed": bool(send(command="cell", policy=row, cell=name, args=[])["value"])}
                  for row in range(rows) for name in AUDITS[model]]
    failures = [row for row in checks if not row["passed"]]
    print(json.dumps({"audits": len(checks), "failures": failures}))
    if failures:
        raise AssertionError(f"{lang} {model} accounting reconciliation: {failures}")
    return dict(platform=lang, model=model, action="audit", metrics=[info, {"step": "audit", "checks": checks}])


def demo(lang, model, req):
    import numpy as np
    book = inputs(model)
    r = json.loads((book / "results.json").read_text())
    names = r["quantities"]
    reference = np.fromfile(book / "results_shipped.bin", dtype="<f8").reshape(r["points"], len(names), r["T"])
    shape = np.abs(reference[:, names.index("expenses"), :] * reference[:, names.index("premiums"), :])
    row, month = map(int, np.unravel_index(shape.argmax(), shape.shape))
    original = Path(req["source"]).read_text()
    maintenance = float.fromhex(json.loads((book / "refs.json").read_text())["refs"]["expense_maint"]["value"])
    metrics = []
    with session(lang, req) as (info, send, receive):
        metrics.append(info)

        def query(name, stage):
            result = send(command="cell", policy=row, cell=name, args=[month])
            metrics.append(dict(result, phase=stage, cell=name))
            return result["value"]

        def project(stage):
            result = send(command="project", policy=row, cell="net_cf", month=month)
            metrics.append(dict(result, phase=stage))
            return result

        net = query("net_cf", "initial")
        assert query("net_cf", "cache_hit") == net
        assert project("initial")["value"] == net
        assert project("warm")["plan_reused"]
        expense = query("expenses", "initial")
        premium = query("premiums", "initial")
        metrics.append(send(command="assumption", name="expense_maint", value=maintenance * 1.1))
        changed = query("expenses", "assumption")
        assert changed != expense
        assert math.isclose(query("net_cf", "assumption"), net + expense - changed, rel_tol=1e-10, abs_tol=1e-6)
        result = project("assumption")
        assert result["plan_reused"] and math.isclose(result["value"], net + expense - changed, rel_tol=1e-10, abs_tol=1e-6)
        metrics.append(send(command="assumption", name="expense_maint", value=maintenance))
        for dependency in (False, True):
            start = time.perf_counter()
            result = send(command="reload", source=edited_formula(lang, original, dependency))
            metrics.append(result)
            if lang == "cs":
                metrics.append(receive())
            result = query("net_cf", "formula_dependency" if dependency else "formula")
            expected = net - 0.01 * expense - (0.001 * premium if dependency else 0)
            assert math.isclose(result, expected, rel_tol=1e-10, abs_tol=1e-6)
            metrics.append(dict(step="edit_to_result", dependency=dependency, seconds=time.perf_counter() - start))
            projection_start = time.perf_counter()
            result = project("formula_dependency" if dependency else "formula")
            assert math.isclose(result["value"], expected, rel_tol=1e-10, abs_tol=1e-6)
            assert result["plan_reused"] is not dependency, (result, metrics[-5:])
            metrics.append(dict(step="edited_projection", dependency=dependency, seconds=time.perf_counter() - projection_start))
        metrics.append(send(command="reload", source=original))
        if lang == "cs":
            metrics.append(receive())
        assert query("net_cf", "restored") == net
        assert project("restored")["value"] == net
    print(json.dumps(metrics, indent=2))
    return dict(platform=lang, model=model, action="demo", metrics=metrics)


def pilot(lang, model, args, base):
    """Rerun the original exported-schedule loop on the same book and machine."""
    out = base / lang / model / f"w{args.workers}"
    out.mkdir(parents=True, exist_ok=True)
    backend = ROOT.parent / "gpu-pilot/backends" / ("dotnet" if lang == "cs" else "julia")
    env = os.environ.copy()
    env.update(PILOT_BUILD_DIR=str(base / lang / "toolchain"), PILOT_REPS=str(args.reps),
               PILOT_HOIST="1" if args.pilot_hoist else "0", PILOT_CPU_SORT="0", PILOT_PIN="0",
               DOTNET_TieredCompilation="0")
    arguments = ["loop-run", model, args.book, str(args.workers), "f64", str(out)]
    if lang == "julia":
        native, julia_env = process("julia", "run", args.workers)
        env.update(JULIA_DEPOT_PATH=julia_env["JULIA_DEPOT_PATH"], PILOT_DATA=str(inputs(model)))
        command = native[:native.index(str(ROOT / "julia/run.jl"))] + [str(backend / "src/cli.jl")] + arguments
    else:
        dotnet = env.get("STUDY_DOTNET") or shutil.which("dotnet")
        if dotnet is None:
            raise ValueError("Set STUDY_DOTNET to the .NET 10 SDK")
        env["PATH"] = str(Path(dotnet).resolve().parent) + os.pathsep + env["PATH"]
        prepared = Path(env["PILOT_BUILD_DIR"]) / model / "prepared_dir"
        prepared.parent.mkdir(parents=True, exist_ok=True)
        prepared.write_text(str(inputs(model)) + "\n")
        command = ["bash", str(backend / "run.sh")] + arguments
    start = time.perf_counter()
    run = subprocess.run(command, capture_output=True, text=True, env=env)
    wall = time.perf_counter() - start
    print(run.stderr, file=sys.stderr, end="")
    print(run.stdout, end="", flush=True)
    run.check_returncode()
    result = json.loads(run.stdout.splitlines()[-1])
    if result.get("ok") is False or result["errors"]["policies"]:
        raise ValueError(f"Pilot failed: {result}")
    verify(model, {"book":args.book, "output":result["out"]})
    return dict(platform=lang, model=model, action="pilot", book=args.book, hoist=args.pilot_hoist,
                wall_s=wall, metrics=[result])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "build", "artifact", "demo", "audit", "session", "benchmark", "pilot", "gpu-build", "gpu", "gpu-check-cpu"))
    parser.add_argument("--platform", choices=("julia", "cs"), action="append")
    parser.add_argument("--model", choices=MODELS, action="append")
    parser.add_argument("--precision", choices=("f32", "f64"), default="f64")
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    parser.add_argument("--mode", choices=("recursive", "replay"), default="replay")
    parser.add_argument("--book", default="shipped")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--dictionary-cache", action="store_true", help="Use the original dictionary cache")
    parser.add_argument("--pilot-hoist", action="store_true", help="Enable runtime math memoization in the original pilot")
    parser.add_argument("--full", action="store_true", help="Also run the full timing book with one and the requested worker counts")
    args = parser.parse_args()
    base = args.out.resolve()
    base.mkdir(parents=True, exist_ok=True)
    if args.reps <= 0 or args.workers <= 0:
        parser.error("--reps and --workers must be positive")
    if args.book not in ("shipped", "timing") and (not args.book.isdecimal() or int(args.book) < 1):
        parser.error("--book must be shipped, timing or a positive policy count")
    journal = base / "metrics.jsonl"

    def record(entry):
        with journal.open("a") as out:
            out.write(json.dumps(entry) + "\n")

    if args.action == "benchmark":
        cpu_quota = Path("/sys/fs/cgroup/cpu.max")
        (base / "environment.json").write_text(json.dumps({
            "platform": platform.platform(), "architecture": platform.machine(),
            "affinity": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
            "cpu_quota": cpu_quota.read_text().strip() if cpu_quota.exists() else None,
            "gpu_device": Path("/dev/nvidia0").exists(),
        }, indent=2))
    for lang in args.platform or ("julia", "cs"):
        for model in args.model or MODELS:
            req = request(lang, model, base, args.mode, args.book, args.workers, args.reps)
            req["denseCache"] = not args.dictionary_cache
            req["precision"] = args.precision
            if args.action == "pilot":
                record(pilot(lang, model, args, base))
            elif args.action == "demo":
                record(demo(lang, model, req))
            elif args.action == "audit":
                record(audit(lang, model, req))
            elif args.action == "session":
                with session(lang, req) as (info, send, receive):
                    print(json.dumps(info), flush=True)
                    for line in sys.stdin:
                        value = json.loads(line)
                        print(json.dumps(send(**value)), flush=True)
                        if lang == "cs" and value["command"] == "reload":
                            print(json.dumps(receive()), flush=True)
                return
            elif args.action == "benchmark":
                for mode in ("recursive", "replay"):
                    books = [(args.book, 1)]
                    if mode == "replay" and args.workers > 1:
                        books.append((args.book, args.workers))
                    if args.full:
                        books += [("timing", n) for n in sorted({1, args.workers}) if ("timing", n) not in books]
                    for book, workers in books:
                        req = request(lang, model, base, mode, book, workers, args.reps)
                        req["denseCache"] = not args.dictionary_cache
                        result = call(lang, "run", req)
                        verify(model, req)
                        record(result)
            else:
                result = call(lang, args.action, req)
                if args.action not in ("build", "gpu-build") and args.precision == "f64":
                    verify(model, req)
                record(result)


if __name__ == "__main__":
    main()
