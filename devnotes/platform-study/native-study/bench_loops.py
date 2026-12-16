#!/usr/bin/env python3
"""Run native and original pilot CPU loops sequentially and retain all phases."""
import argparse
import json
from pathlib import Path
import os
import platform
import shutil
import subprocess
import time
from types import SimpleNamespace

import study

PILOT = study.ROOT.parent / "gpu-pilot/backends"
BACKENDS = ("julia", "cs", "cpp", "rust", "codon", "mojo", "cs-hoist", "cs-speed")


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
    if backend in ("julia", "cs", "cs-hoist", "cs-speed"):
        build = root / backend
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
        return study.pilot("julia" if backend == "julia" else "cs", model, params, build)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=study.ROOT / "build/loop-comparison")
    parser.add_argument("--model", choices=study.MODELS, action="append")
    parser.add_argument("--platform", choices=("julia", "cs"), action="append")
    parser.add_argument("--mode", choices=("static", "loop", "recursive", "replay"), action="append")
    parser.add_argument("--pilot", choices=BACKENDS, action="append")
    parser.add_argument("--book", default="timing")
    parser.add_argument("--workers", type=int, action="append")
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--codon", type=Path)
    args = parser.parse_args()
    if args.reps <= 0 or any(w <= 0 for w in args.workers or ()):
        parser.error("--reps and --workers must be positive")
    if not (args.book in ("shipped", "timing") or (args.book.isdecimal() and int(args.book) > 0)):
        parser.error("--book must be shipped, timing or a positive policy count")
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    quota = Path("/sys/fs/cgroup/cpu.max")
    cpuinfo = Path("/proc/cpuinfo").read_text().splitlines()
    cpu = next((line.split(":", 1)[1].strip() for line in cpuinfo if line.startswith("model name")), platform.processor())
    meta = dict(system=platform.platform(), cpu=cpu, affinity=sorted(os.sched_getaffinity(0)),
                cpu_quota=quota.read_text().strip() if quota.is_file() else None,
                gpu=Path("/dev/nvidia0").exists(), methodology="bench_loops starts one engine at a time")
    (root / "environment.json").write_text(json.dumps(meta, indent=2) + "\n")
    platforms = args.platform or (() if args.pilot else ("cs", "julia"))
    workers = args.workers or (1, 2)
    builds = {}
    for model in args.model or study.MODELS:
        for w in workers:
            jobs = [(p, mode) for p in platforms for mode in args.mode or ("static",)]
            jobs += [(p, "pilot") for p in args.pilot or ()]
            for backend, mode in jobs:
                print(f"{backend} {model} {mode} {args.book} workers={w}", flush=True)
                try:
                    if mode == "pilot":
                        row = pilot(backend, model, args.book, w, args.reps, root / "pilot", args.codon, builds)
                    else:
                        row = native(backend, mode, model, args.book, w, args.reps, root / "native")
                    row.update(comparison_backend=backend, comparison_mode=mode, comparison_workers=w)
                except (AssertionError, ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as error:
                    row = dict(platform=backend, model=model, mode=mode, book=args.book, workers=w, error=str(error))
                    print(row["error"], flush=True)
                with (root / "runs.jsonl").open("a") as journal:
                    journal.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
