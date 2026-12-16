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
from types import SimpleNamespace
from tempfile import TemporaryDirectory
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
    data = Path(req.get("inputs", inputs(model)))
    if req["book"] not in ("shipped", "timing"):
        import numpy as np
        n = int(req["book"])
        spec = json.loads((data / "results.json").read_text())
        pts, qty, months = spec["points"], len(spec["quantities"]), spec["T"]
        shipped = np.fromfile(data / "results_shipped.bin", dtype="<f8").reshape(pts, qty, months)
        multiples, remainder = divmod(n, pts)
        expected = multiples * shipped.sum(axis=0) + shipped[:remainder].sum(axis=0)
        actual = np.fromfile(req["output"], dtype="<f8").reshape(qty, months)
        np.testing.assert_allclose(actual, expected, atol=1e-6, rtol=1e-10)
        print(f"aggregate {model} {n}: PASS ({actual.size} values)")
        return
    checker = inputs(model) / f"check_{MODELS[model]}.py"
    subprocess.run([sys.executable, str(checker), req["book"], str(Path(req["output"]).parent),
                    str(data)], check=True)


def call(lang, action, req):
    runtime_request = req
    if action in ("gpu", "gpu-build", "gpu-check-cpu"):
        mode = "static" if req["mode"] in ("fast", "static") else "replay"
        runtime_request = dict(req, mode=mode)
        if lang == "cs":
            driver = "MonthKernel.cs.txt" if mode == "static" else "DeviceKernel.cs.txt"
            runtime_request["deviceKernel"] = str(ROOT / "cs/gpu" / driver)
    cmd, env = process(lang, action, req["workers"])
    if lang == "julia" and action in ("build", "artifact"):
        env["JULIA_DEPOT_PATH"] = str(Path(req["artifact"]) / "depot") + os.pathsep + env["JULIA_DEPOT_PATH"]
        if action == "artifact":
            cmd[1:1] = ["--compiled-modules=existing", "--pkgimages=existing"]
    source = None if action == "artifact" else Path(req["source"])
    source_before = sha256(source.read_bytes()).hexdigest() if source is not None else None
    start = time.perf_counter()
    result = subprocess.run(cmd, input=json.dumps(runtime_request) + "\n", text=True, capture_output=True, env=env)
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
        revision = next((row["Revision"] for row in rows if row.get("step") == "compile" and "Revision" in row), source_before)
        if revision != sha256(source.read_bytes()).hexdigest():
            raise RuntimeError(f"Model source changed during {lang} {action}; repeat the measurement on the current revision")
    return dict(platform=lang, action=action, request=req, actual_mode=runtime_request["mode"], wall_s=wall, metrics=rows, source_sha256=revision)


@contextmanager
def session(lang, req, *, strict=True):
    cmd, env = process(lang, "session", req["workers"])
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, env=env) as child:
        def receive():
            line = child.stdout.readline()
            if not line:
                raise RuntimeError(f"{lang} session ended with exit {child.poll()}")
            message = json.loads(line)
            if strict and "error" in message:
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
        assert math.isclose(project("initial")["value"], net, rel_tol=1e-10, abs_tol=1e-6)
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
            if req["mode"] == "fast" or (req["mode"] == "native-recursive" and lang == "cs"):
                assert not result["plan_reused"], (result, metrics[-5:])
            elif lang != "cs" or req["mode"] not in ("loop", "static"):
                assert result["plan_reused"] is not dependency, (result, metrics[-5:])
            metrics.append(dict(step="edited_projection", dependency=dependency, seconds=time.perf_counter() - projection_start))
        if req["mode"] in ("loop", "static", "fast", "native-recursive"):
            if lang == "cs":
                signature = original.replace("InflationFactor(long month)", "InflationFactor(long month, long variant)")
                signature = signature.replace("InflationFactor(month)", "InflationFactor(month, 1)")
            else:
                signature = original.replace("function inflation_factor(t)", "function inflation_factor(t, variant)")
                signature = signature.replace("inflation_factor(t)", "inflation_factor(t, 1)")
            if signature == original:
                raise ValueError("Could not change the native inflation Cell signature")
            start = time.perf_counter()
            metrics.append(send(command="reload", source=signature))
            if lang == "cs":
                metrics.append(receive())
            assert math.isclose(query("net_cf", "signature"), net, rel_tol=1e-10, abs_tol=1e-6)
            metrics.append(dict(step="edit_to_result", change="signature", seconds=time.perf_counter() - start))
            result = project("signature")
            assert not result["plan_reused"] and math.isclose(result["value"], net, rel_tol=1e-10, abs_tol=1e-6)
        metrics.append(send(command="reload", source=original))
        if lang == "cs":
            metrics.append(receive())
        assert query("net_cf", "restored") == net
        assert math.isclose(project("restored")["value"], net, rel_tol=1e-10, abs_tol=1e-6)
    print(json.dumps(metrics, indent=2))
    return dict(platform=lang, model=model, action="demo", metrics=metrics)


def pilot(lang, model, args, base):
    """Rerun the original exported-schedule loop on the same book and machine."""
    data = getattr(args, "inputs", None) or inputs(model)
    out = base / lang / model / f"w{args.workers}"
    out.mkdir(parents=True, exist_ok=True)
    backend = getattr(args, "pilot_backend", ROOT.parent / "gpu-pilot/backends" / ("dotnet" if lang == "cs" else "julia"))
    env = os.environ.copy()
    env.update(PILOT_BUILD_DIR=str(base / lang / "toolchain"), PILOT_REPS=str(args.reps),
               PILOT_HOIST="1" if args.pilot_hoist else "0", PILOT_CPU_SORT="0", PILOT_PIN="0",
               DOTNET_TieredCompilation="0")
    env["PILOT_SPEED"] = getattr(args, "pilot_speed", "")
    phases = {}
    arguments = ["loop-run", model, args.book, str(args.workers), "f64", str(out)]
    if lang == "julia":
        native, julia_env = process("julia", "run", args.workers)
        env.update(JULIA_DEPOT_PATH=julia_env["JULIA_DEPOT_PATH"], PILOT_DATA=str(data))
        if getattr(args, "pilot_in_memory", False):
            env["PILOT_IN_MEMORY"] = "1"
        command = native[:native.index(str(ROOT / "julia/run.jl"))] + [str(backend / "src/cli.jl")] + arguments
    else:
        dotnet = env.get("STUDY_DOTNET") or shutil.which("dotnet")
        if dotnet is None:
            raise ValueError("Set STUDY_DOTNET to the .NET 10 SDK")
        env["PATH"] = str(Path(dotnet).resolve().parent) + os.pathsep + env["PATH"]
        prepared = Path(env["PILOT_BUILD_DIR"]) / model / "prepared_dir"
        prepared.parent.mkdir(parents=True, exist_ok=True)
        prepared.write_text(str(data) + "\n")
        script = ["bash", str(backend / "run.sh")]
        command = script + arguments
        if getattr(args, "pilot_roslyn", False):
            runtime = "loop-f64/bin/Release/net10.0/Backend.runtimeconfig.json"
            reference = args.pilot_reference / model / runtime
            if reference.is_file():
                phases["bootstrap_reused"] = True
            else:
                bootstrap = subprocess.run(script + ["loop-build", model, "f64"], env=env, text=True, capture_output=True)
                if bootstrap.returncode:
                    raise RuntimeError(bootstrap.stderr or bootstrap.stdout)
                phases["bootstrap"] = json.loads(bootstrap.stdout.splitlines()[-1])
                reference = Path(env["PILOT_BUILD_DIR"]) / model / runtime
            bridge, _ = process("cs", "pilot-compile")
            artifact = out / "Backend.dll"
            emit = subprocess.run(bridge + [str(backend / "gen/Gen/bin/Release/net10.0/Gen.dll"),
                                  str(backend.parent / "schedule" / f"{model}.json"), str(backend / "src"),
                                  str(artifact)], env=env, text=True, capture_output=True)
            if emit.returncode:
                raise RuntimeError(emit.stderr or emit.stdout)
            phases["roslyn"] = json.loads(emit.stdout)
            config = out / "Backend.runtimeconfig.json"
            shutil.copyfile(reference, config)
            command = [dotnet, "exec", "--runtimeconfig", str(config), str(artifact), str(data),
                       args.book, str(args.workers), str(out), model]
    start = time.perf_counter()
    run = subprocess.run(command, capture_output=True, text=True, env=env)
    wall = time.perf_counter() - start
    print(run.stderr, file=sys.stderr, end="")
    print(run.stdout, end="", flush=True)
    run.check_returncode()
    result = json.loads(run.stdout.splitlines()[-1])
    if result.get("ok") is False or result["errors"]["policies"]:
        raise ValueError(f"Pilot failed: {result}")
    verify(model, {"book":args.book, "inputs":str(data), "output":result["out"]})
    return dict(platform=lang, model=model, action="pilot", book=args.book, hoist=args.pilot_hoist,
                wall_s=wall, build_phases=phases, metrics=[result])


def precision(lang, model, base, request_template, action):
    mode, reps = request_template["mode"], request_template["reps"]
    data = Path(request_template["inputs"])
    import numpy as np
    backend = ROOT.parent / "gpu-pilot/backends"
    spec = json.loads((data / "results.json").read_text())
    pilot_spec = json.loads((backend / "schedule" / f"{model}.json").read_text())
    if spec["quantities"] != [q["name"] for q in pilot_spec["quantities"]]:
        raise ValueError("precision requires the original quantity names and order")
    discrete = [c["name"] for c in pilot_spec["month"]["cells"] if c["type"] in ("i64", "bool")]
    n, months, quantities = spec["points"], spec["T"], len(spec["quantities"])
    reference_run = pilot(lang, model, SimpleNamespace(book="shipped", workers=1, reps=1, pilot_hoist=False, inputs=data),
                          base / "precision-reference")
    original_directory = Path(reference_run["metrics"][-1]["out"]).parent
    original_state = np.fromfile(original_directory / "discrete_shipped.bin", dtype="<i8").reshape(n, len(discrete), months)
    checked = []
    with TemporaryDirectory(prefix=f"native-{model}-") as temporary:
        fixture = Path(temporary)
        for path in data.iterdir():
            if path.name != "results.json":
                (fixture / path.name).symlink_to(path)
        (fixture / "results.json").write_text(json.dumps(dict(spec, quantities=spec["quantities"] + discrete)))
        for real in ("f64", "f32"):
            folder = base / real
            req = request(lang, model, folder, mode, "shipped", 1, reps)
            req.update(inputs=str(data), supplement=request_template["supplement"],
                       gpuChunk=request_template["gpuChunk"])
            combined = Path(req["output"])
            combined.unlink(missing_ok=True)
            run = call(lang, action, dict(req, inputs=str(fixture), precision=real))
            run["request"]["inputs"] = str(data)
            actual = np.fromfile(combined, dtype="<f8").reshape(n, quantities + len(discrete), months)
            if not np.isfinite(actual).all():
                raise ValueError(f"{lang} {model} {real} produced non-finite output")
            state = actual[:, quantities:, :]
            if (state != np.trunc(state)).any():
                raise ValueError(f"{lang} {model} {real} changed an integer or Boolean Cell to a fractional value")
            state.astype("<i8").tofile(combined.parent / "discrete_shipped.bin")
            actual[:, :quantities, :].tofile(combined)
            if real == "f64":
                verify(model, req)
                np.testing.assert_array_equal(state, original_state, err_msg=f"{lang} {model} FP64 discrete Cells vs. original pilot")
            run["discrete_cells"] = discrete
            checked.append(run)
    reference, candidate = [base / real / lang / model / mode for real in ("f64", "f32")]
    report = candidate / "precision.json"
    schedule = candidate / "precision-schema.json"
    schedule.write_text(json.dumps(dict(inputs=dict(points=n, T=months), quantities=pilot_spec["quantities"],
                                        check=pilot_spec["check"], month=dict(cells=[
                                            dict(name=c["name"], type=c["type"])
                                            for c in pilot_spec["month"]["cells"]]))))
    subprocess.run([sys.executable, str(backend / "precision/precision_check.py"), model,
                    str(reference), str(candidate), "--schedule", str(schedule), "--json", str(report)], check=True)
    return dict(platform=lang, model=model, action="precision", metrics=checked, reference=reference_run,
                original_discrete_values=original_state.size, outcome=json.loads(report.read_text()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "build", "artifact", "demo", "audit", "session", "benchmark", "pilot", "gpu-build", "gpu", "gpu-check-cpu", "precision"))
    parser.add_argument("--platform", choices=("julia", "cs"), action="append")
    parser.add_argument("--model", choices=MODELS, action="append")
    parser.add_argument("--cuda", action="store_true", help="Use CUDA hardware when running the precision suite")
    parser.add_argument("--precision", choices=("f32", "f64"), default="f64")
    parser.add_argument("--gpu-chunk", type=int, help="Policies per launch in static device mode")
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    parser.add_argument("--mode", choices=("recursive", "native-recursive", "replay", "loop", "static", "fast"), default="fast")
    parser.add_argument("--book", default="shipped")
    parser.add_argument("--inputs", type=Path, help="Use a different book for a single-model run, device/precision trial or artefact load")
    parser.add_argument("--supplement", type=Path, help="Supplement for --inputs, if the model needs one")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--profile", action="store_true", help="Sample one additional warm Julia pass")
    parser.add_argument("--dictionary-cache", action="store_true", help="Use the original dictionary cache")
    parser.add_argument("--pilot-hoist", action="store_true", help="Enable runtime math memoization in the original pilot")
    parser.add_argument("--full", action="store_true", help="Also run the full timing book with one and the requested worker counts")
    args = parser.parse_args()
    base = args.out.resolve()
    base.mkdir(parents=True, exist_ok=True)
    if args.gpu_chunk is None:
        args.gpu_chunk = 256
    elif args.mode not in ("static", "fast") or args.action not in ("gpu", "gpu-check-cpu", "precision"):
        parser.error("--gpu-chunk requires a static device run or precision check")
    if args.reps <= 0 or args.workers <= 0 or args.gpu_chunk <= 0:
        parser.error("--reps, --workers and --gpu-chunk must be positive")
    if args.precision == "f32" and args.action not in ("gpu-build", "gpu-check-cpu", "gpu", "precision"):
        parser.error("FP32 is available in the device and precision actions")
    if args.book not in ("shipped", "timing") and (not args.book.isdecimal() or int(args.book) < 1):
        parser.error("--book must be shipped, timing or a positive policy count")
    if args.inputs and (args.action not in ("run", "artifact", "gpu", "gpu-build", "gpu-check-cpu", "precision") or len(args.model or ()) != 1):
        parser.error("--inputs requires run, artifact or a device/precision action and one --model")
    if args.supplement and not args.inputs:
        parser.error("--supplement requires --inputs")
    if args.action == "precision" and args.book != "shipped":
        parser.error("precision compares shipped outputs only")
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
            req["gpuChunk"] = args.gpu_chunk
            req["profile"] = args.profile
            if args.inputs:
                req["probeInputs"], req["probeSupplement"] = req["inputs"], req["supplement"]
                req["inputs"] = str(args.inputs.resolve())
                req["supplement"] = str(args.supplement.resolve()) if args.supplement else None
            if args.action == "precision":
                record(precision(lang, model, base, req, "gpu" if args.cuda else "gpu-check-cpu"))
            elif args.action == "pilot":
                record(pilot(lang, model, args, base))
            elif args.action == "demo":
                record(demo(lang, model, req))
            elif args.action == "audit":
                record(audit(lang, model, req))
            elif args.action == "session":
                with session(lang, req, strict=False) as (info, send, receive):
                    print(json.dumps(info), flush=True)
                    for line in sys.stdin:
                        value = json.loads(line)
                        reply = send(**value)
                        print(json.dumps(reply), flush=True)
                        if lang == "cs" and value["command"] == "reload" and "error" not in reply:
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
                if args.action not in ("build", "gpu-build") and args.precision == "f64" and not args.inputs:
                    verify(model, req)
                record(result)


if __name__ == "__main__":
    main()
