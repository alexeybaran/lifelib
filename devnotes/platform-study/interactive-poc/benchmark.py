#!/usr/bin/env python3
"""Run the pilot workload matrix and retain command timings, metrics and logs."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time

from poc import MODELS, PILOT, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build/benchmark")
    parser.add_argument("--model", action="append", choices=MODELS)
    parser.add_argument("--platform", action="append", choices=("julia", "codon"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--full", action="store_true", help="Include the larger pilot CPU and GPU books.")
    parser.add_argument("--lifecycle", action="store_true", help="Also run both interactive edit demonstrations.")
    parser.add_argument("--gpu", action="store_true", help="Include the native GPU commands.")
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    records = args.out / "metrics.jsonl"
    machine = dict(system=platform.platform(), cpu_count=os.cpu_count(),
                   affinity_count=len(os.sched_getaffinity(0)), python=platform.python_version())
    if shutil.which("nvidia-smi"):
        info = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                              capture_output=True, text=True)
        machine["gpu"] = info.stdout.strip()
    (args.out / "machine.json").write_text(json.dumps(machine, indent=2) + "\n")

    failures = 0

    def trial(arguments, *, reps=3, directory=None):
        nonlocal failures
        directory = directory or args.out
        cmd = [sys.executable, str(ROOT / "poc.py"), "--out", str(directory), *arguments]
        tag = "-".join(arg.strip("-") for arg in arguments)
        env = dict(os.environ, PILOT_REPS=str(reps))
        start = time.perf_counter()
        try:
            result = subprocess.run(cmd, text=True, capture_output=True, env=env, timeout=300)
            stdout, stderr, status = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as error:
            stdout = (error.stdout or b"").decode(errors="replace")
            stderr = (error.stderr or b"").decode(errors="replace") + "\n300-second timeout"
            status = 124
        log = args.out / f"{tag}.log"
        log.write_text(stdout + stderr)
        metrics = []
        for line in stdout.splitlines():
            if line.startswith("{"):
                item = json.loads(line)
                if item.get("runs_s"):
                    item["median_s"] = statistics.median(item["runs_s"])
                metrics.append(item)
        record = dict(arguments=arguments, elapsed_s=time.perf_counter() - start,
                      exit_code=status, metrics=metrics, log=log.name)
        with records.open("a") as stream:
            stream.write(json.dumps(record) + "\n")
        print(f"{tag}: {'PASS' if status == 0 else 'FAILED'} ({record['elapsed_s']:.2f} s)", flush=True)
        failures += bool(status)
        return status == 0

    for language in args.platform or ("julia", "codon"):
        for model in args.model or tuple(MODELS):
            if args.lifecycle:
                trial(["demo", language, model])
                trial(["optimized-demo", language, model])
            trial(["recursive", language, model, "--book", "shipped"])
            for workers in sorted({1, args.workers} if args.full else {1}):
                if args.full:
                    trial(["recursive", language, model, "--book", "timing", "--workers", str(workers)])
            for precision in ("f64", "f32"):
                options = ["--precision", precision]
                built = trial(["build", language, model, *options])
                if built:
                    for book in ("shipped", "timing"):
                        trial(["artifact", language, model, *options, "--book", book])
                    if args.full:
                        trial(["artifact", language, model, *options, "--book", "100000",
                               "--workers", str(args.workers)], reps=1)
                if args.gpu:
                    if not trial(["gpu-build", language, model, *options]):
                        continue
                    target = args.out / "gpu"
                    trial(["gpu", language, model, *options], directory=target)
                    if args.full:
                        for book in ("100000", "1000000"):
                            trial(["gpu", language, model, *options, "--book", book],
                                  reps=1, directory=target)
            d = args.out / language / model
            if (d / "f64/discrete_shipped.bin").is_file() and (d / "f32/discrete_shipped.bin").is_file():
                check = PILOT / "backends/precision/precision_check.py"
                # Save the actual discrete layout used by the new lowering.
                command = [sys.executable, str(check), model, str(d / "f64"), str(d / "f32"),
                           "--json", str(d / "precision.json")]
                schedule_file = d / "f64/schedule-metadata.json"
                if schedule_file.is_file():
                    command += ["--schedule", str(schedule_file)]
                failures += subprocess.run(command, check=False).returncode != 0
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
