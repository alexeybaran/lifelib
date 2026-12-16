#!/usr/bin/env python3
"""Run native and original pilot CPU loops sequentially and retain all phases."""
import argparse
import json
from pathlib import Path
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace

import study

PILOT = study.ROOT.parent / "gpu-pilot/backends"
BACKENDS = ("julia", "cs", "cpp", "rust", "codon", "mojo", "cs-hoist", "cs-speed", "cs-roslyn", "julia-memory")


def run_command(args, env):
    start = time.perf_counter()
    run = subprocess.run(args, text=True, capture_output=True, env=env, timeout=900)
    elapsed = time.perf_counter() - start
    lines = [line for line in run.stdout.splitlines() if line.startswith("{")]
    result = json.loads(lines[-1]) if lines else {}
    if run.returncode or not result or result.get("ok") is False:
        raise RuntimeError(result.get("error") or run.stderr[-2500:] or run.stdout[-2500:])
    return result, elapsed


def pilot(backend, model, book, workers, reps, root, codon, builds):
    params = SimpleNamespace(book=book, workers=workers, reps=reps, pilot_hoist=backend in ("cs-hoist", "cs-speed"))
    if backend in ("julia", "cs", "cs-hoist", "cs-speed", "cs-roslyn", "julia-memory"):
        build = root / backend
        params.pilot_roslyn = backend == "cs-roslyn"
        params.pilot_in_memory = backend == "julia-memory"
        params.pilot_reference = root / "cs/cs/toolchain"
        if backend == "cs-speed":
            copied = build / "source/dotnet-speed"
            patch = PILOT / "results-laptop/dotnet-speed/dotnet-speed.diff"
            if not (copied / "ready").is_file():
                if copied.exists():
                    shutil.rmtree(copied)
                copied.mkdir(parents=True)
                schedule = copied.parent / "schedule"
                if not schedule.is_symlink():
                    schedule.symlink_to(PILOT / "schedule", target_is_directory=True)
                for sub in ("gen", "data", "src"):
                    shutil.copytree(PILOT / "dotnet" / sub, copied / sub, ignore=shutil.ignore_patterns("bin", "obj"))
                shutil.copyfile(PILOT / "dotnet/run.sh", copied / "run.sh")
                subprocess.run(["patch", "--quiet", "-p1", "-i", str(patch)], cwd=copied, check=True)
                (copied / "ready").touch()
            params.pilot_backend = copied
            params.pilot_speed = "cache,hist"
        return study.pilot("julia" if backend.startswith("julia") else "cs", model, params, build)
    folder = root / backend
    output = folder / model / book / str(workers)
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PILOT_BUILD_DIR=str(folder / "build"), PILOT_REPS=str(reps))
    if backend == "cpp":
        env["PILOT_DATA"] = str(study.inputs(model))
    if backend == "rust":
        frozen = folder / "build/data" / model
        frozen.parent.mkdir(parents=True, exist_ok=True)
        if not frozen.exists():
            frozen.symlink_to(study.inputs(model), target_is_directory=True)
    if backend == "mojo":
        # The Mojo reader expects scalars in a text table and accepts the
        # original column-major arrays without repacking their values.
        source = study.inputs(model)
        prepared = folder / "input" / model
        prepared.mkdir(parents=True, exist_ok=True)
        if not (prepared / "data").is_symlink():
            (prepared / "data").symlink_to(source / "data", target_is_directory=True)
        fields = json.loads((source / "data.json").read_text())
        (prepared / "data.kv").write_text("".join(f"data_{name} {field['value']}\n" for name, field in fields.items()
                                                 if field["kind"] == "scalar"))
        env["PILOT_DATA"] = str(prepared)
    if backend == "codon":
        env["PILOT_INPUTS"] = str(study.inputs(model))
        if codon is not None:
            env["PILOT_CODON"] = str(codon.resolve())
    script = ["bash", str(PILOT / backend / "run.sh")]
    build_key = (backend, model)
    reused_build = build_key in builds
    if not reused_build:
        builds[build_key] = run_command(script + ["loop-build", model, "f64"], env)
    built, build_s = builds[build_key]
    result, wall = run_command(script + ["loop-run", model, book, str(workers), "f64", str(output)], env)
    errors = result.get("errors", {})
    if isinstance(errors, dict) and errors.get("policies", 0):
        raise ValueError(f"{backend} {model} had {errors['policies']} failed policies")
    reported = result.get("out")
    filename = f"{study.MODELS[model]}_{'results' if book == 'shipped' else 'totals'}.bin"
    if book.isdecimal():
        filename = f"totals_{book}.bin"
    chosen = Path(reported) if reported else output / filename
    if not chosen.is_file():
        candidates = sorted(output.glob("*totals*bin")) if book != "shipped" else sorted(output.glob("*results*bin"))
        if len(candidates) != 1:
            raise ValueError(f"Ambiguous {backend} output in {output}")
        chosen = candidates[0]
    if book == "timing" and chosen.name != filename:
        shutil.copyfile(chosen, output / filename)
        chosen = output / filename
    study.verify(model, dict(book=book, output=str(chosen)))
    return dict(platform=backend, model=model, action="pilot", book=book, workers=workers,
                build_s=build_s, reused_build=reused_build, wall_s=wall, build=built, metrics=[result])


def native(backend, mode, model, book, workers, reps, root):
    req = study.request(backend, model, root / book / str(workers), mode, book, workers, reps)
    result = study.call(backend, "run", req)
    study.verify(model, req)
    result["model"] = model
    return result


def julia_recursive_inputs(inputs, model_source, destination):
    refs = json.loads((inputs / "refs.json").read_text())
    text = model_source.read_text()
    fields = re.search(r"(?ms)^struct Refs\s+(.*?)^end\b", text)
    if not fields:
        return inputs, []
    unused = []
    placeholders = {"Float64": {"kind": "float", "value": "0x0.0p+0"}, "Int": {"kind": "int", "value": 0}}
    for name, kind in re.findall(r"(?m)^\s*(\w+)::(\w+)", fields[1]):
        if name in refs["refs"] or name in refs.get("strings", {}):
            continue
        if len(re.findall(rf"\b{re.escape(name)}\b", text)) != 1:
            raise ValueError(f"Original Julia model requires missing reference {name}")
        if kind == "String":
            refs.setdefault("strings", {})[name] = ""
        else:
            refs["refs"][name] = placeholders[kind]
        unused.append(name)
    if not unused:
        return inputs, unused
    destination.mkdir(exist_ok=True)
    for source in inputs.iterdir():
        link = destination / source.name
        if source.name != "refs.json" and not link.exists():
            link.symlink_to(source, target_is_directory=source.is_dir())
    (destination / "refs.json").write_text(json.dumps(refs) + "\n")
    return destination, unused


def pilot_recursive(backend, model, book, workers, root, toolkit, dotnet_dir):
    if book not in ("timing", "shipped"):
        raise ValueError("The original recursive driver supports the pinned timing and shipped books")
    task = study.MODELS[model]
    inputs = study.inputs(model)
    spec = inputs / "results.json"
    label = book if book == "shipped" else f"timing{json.loads(spec.read_text())['timing_policies']}"
    folder = root / backend / model / book / str(workers)
    folder.mkdir(parents=True, exist_ok=True)
    unused_refs = []
    if backend == "cs":
        env = os.environ.copy()
        compiler = env.get("STUDY_DOTNET") or shutil.which("dotnet")
        if not compiler:
            raise ValueError("Set STUDY_DOTNET to the .NET 10 SDK")
        spec_path = folder / "spec.json"
        subprocess.run([sys.executable, str(dotnet_dir / "gen/make_spec.py"), task,
                        str(spec), str(spec_path)], check=True)
        env.pop("DOTNET_TieredCompilation", None)
        env.pop("PILOT_ONE_PASS", None)
        env.update(PILOT_VARIANT="tuned-pgo", DOTNET_gcServer="1")
        env[f"PILOT_{task.upper()}_SPEC"] = str(spec_path)
        command = [compiler, str(dotnet_dir / "src/Pilot/bin/Release/net10.0/Pilot.dll"), task,
                   str(inputs), str(folder), label, str(workers)]
    else:
        native, env = study.process(backend, "run", workers)
        project = toolkit / "pilot/julia"
        recursive_input, unused_refs = julia_recursive_inputs(inputs, project / f"model/{task}.jl", folder / "inputs")
        command = [native[0], "--startup-file=no", f"--threads={workers}", "-O3", f"--project={project}",
                   str(project / f"src/{task}_main.jl"), str(recursive_input), str(folder), label, str(workers)]
        if task == "unseen":
            command.append("tuned")
    start = time.perf_counter()
    subprocess.run(command, env=env, check=True, timeout=900)
    wall_s = time.perf_counter() - start
    metric = json.loads((folder / f"timing_{task}.json").read_text())
    metric.pop("process_s", None)
    study.verify(model, dict(book=book, output=str(folder / f"{task}_{'results' if book == 'shipped' else 'totals'}.bin")))
    return dict(platform=backend, model=model, action="pilot-recursive", book=book, workers=workers,
                wall_s=wall_s, unused_reference_placeholders=unused_refs, metrics=[metric])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=study.ROOT / "build/loop-comparison")
    parser.add_argument("--model", choices=study.MODELS, action="append")
    parser.add_argument("--platform", choices=("julia", "cs"), action="append")
    parser.add_argument("--mode", choices=("fast", "static", "loop", "recursive", "native-recursive", "replay"), action="append")
    parser.add_argument("--pilot", choices=BACKENDS, action="append")
    parser.add_argument("--pilot-recursive", choices=("cs", "julia"), action="append")
    parser.add_argument("--pilot-toolkit", type=Path, help="Checkout of modelx-benchmark-toolkit at the handover revision")
    parser.add_argument("--pilot-dotnet-dir", type=Path, help="Directory with the built original C# recursive driver")
    parser.add_argument("--require-recursive-parity", action="store_true", help="Fail when a checked recursive engine is slower or a pair did not run")
    parser.add_argument("--book", default="timing")
    parser.add_argument("--workers", type=int, action="append")
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--codon", type=Path)
    args = parser.parse_args()
    if args.reps <= 0 or any(w <= 0 for w in args.workers or ()):
        parser.error("--reps and --workers must be positive")
    if not (args.book in ("shipped", "timing") or (args.book.isdecimal() and int(args.book) > 0)):
        parser.error("--book must be shipped, timing or a positive policy count")
    if args.pilot_recursive and args.pilot_toolkit is None:
        parser.error("--pilot-recursive requires --pilot-toolkit")
    if args.require_recursive_parity and ("native-recursive" not in (args.mode or ()) or
            set(args.platform or ()) != set(args.pilot_recursive or ()) or not args.pilot_recursive):
        parser.error("Recursive parity requires --mode native-recursive and matching --platform and --pilot-recursive selectors")
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    quota = Path("/sys/fs/cgroup/cpu.max")
    cpuinfo = Path("/proc/cpuinfo").read_text().splitlines()
    cpu = next((line.split(":", 1)[1].strip() for line in cpuinfo if line.startswith("model name")), platform.processor())
    meta = dict(system=platform.platform(), cpu=cpu, affinity=sorted(os.sched_getaffinity(0)),
                cpu_quota=quota.read_text().strip() if quota.is_file() else None,
                gpu=Path("/dev/nvidia0").exists(), methodology="bench_loops starts one engine at a time")
    (root / "environment.json").write_text(json.dumps(meta, indent=2) + "\n")
    platforms = args.platform or (() if args.pilot or args.pilot_recursive else ("cs", "julia"))
    workers = args.workers or (1, 2)
    builds = {}
    recursive_checks = []
    handover_checks = []
    for model in args.model or study.MODELS:
        for w in workers:
            recursive_results = {}
            handover_results = {}
            jobs = [(p, mode) for p in platforms for mode in args.mode or ("fast",)]
            jobs += [(p, "pilot") for p in args.pilot or ()]
            jobs += [(p, "pilot-recursive") for p in args.pilot_recursive or ()]
            for backend, mode in jobs:
                print(f"{backend} {model} {mode} {args.book} workers={w}", flush=True)
                try:
                    if mode == "pilot":
                        row = pilot(backend, model, args.book, w, args.reps, root / "pilot", args.codon, builds)
                    elif mode == "pilot-recursive":
                        toolkit = args.pilot_toolkit.resolve()
                        dotnet_dir = args.pilot_dotnet_dir.resolve() if args.pilot_dotnet_dir else toolkit / "pilot/dotnet"
                        row = pilot_recursive(backend, model, args.book, w, root / "pilot-recursive", toolkit, dotnet_dir)
                    else:
                        row = native(backend, mode, model, args.book, w, args.reps, root / "native")
                    row.update(comparison_backend=backend, comparison_mode=mode, comparison_workers=w)
                except (AssertionError, ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as error:
                    row = dict(platform=backend, model=model, mode=mode, book=args.book, workers=w, error=str(error))
                    print(row["error"], flush=True)
                with (root / "runs.jsonl").open("a") as journal:
                    journal.write(json.dumps(row) + "\n")
                if mode in ("native-recursive", "pilot-recursive") and "metrics" in row:
                    metric = row["metrics"][-1]
                    seconds = min(metric["WarmSeconds"]) if mode == "native-recursive" else metric["warm_run_s"]
                    recursive_results[backend, mode] = seconds
                if mode == "pilot" and "metrics" in row:
                    handover_results[backend] = row["metrics"][-1]
            for baseline, bridge in (("cs", "cs-roslyn"), ("julia", "julia-memory")):
                if not {baseline, bridge}.issubset(args.pilot or ()):
                    continue
                original, candidate = handover_results.get(baseline), handover_results.get(bridge)
                checked = dict(platform=baseline, model=model, workers=w, book=args.book, bit_equal=False)
                if original and candidate:
                    left, right = Path(original["out"]), Path(candidate["out"])
                    equal = left.read_bytes() == right.read_bytes()
                    if args.book == "shipped":
                        discrete = "discrete_shipped.bin"
                        equal = equal and left.with_name(discrete).read_bytes() == right.with_name(discrete).read_bytes()
                    checked.update(baseline_policies_s=original["policies_per_s"],
                                   bridge_policies_s=candidate["policies_per_s"], bit_equal=equal)
                handover_checks.append(checked)
            for backend in sorted(set(platforms) & set(args.pilot_recursive or ())):
                native_s = recursive_results.get((backend, "native-recursive"))
                pilot_s = recursive_results.get((backend, "pilot-recursive"))
                ratio = pilot_s / native_s if native_s and pilot_s else None
                recursive_checks.append(dict(platform=backend, model=model, workers=w, book=args.book,
                                             native_warm_s=native_s, handover_warm_s=pilot_s,
                                             throughput_ratio=ratio, passed=ratio is not None and ratio >= 1))
    if recursive_checks:
        (root / "recursive-parity.json").write_text(json.dumps(recursive_checks, indent=2) + "\n")
        for check in recursive_checks:
            print(json.dumps(check))
    if args.require_recursive_parity and not all(check["passed"] for check in recursive_checks):
        raise SystemExit(1)
    if handover_checks:
        (root / "handover-reproduction.json").write_text(json.dumps(handover_checks, indent=2) + "\n")
        if not all(check["bit_equal"] for check in handover_checks):
            raise SystemExit("The reproduced handover output differs from the original build")


if __name__ == "__main__":
    main()
