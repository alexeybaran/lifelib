"""Re-execute PoC 4 hybrids and prepared C++ separately from paired timings."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from bench import processor_lock
from controls import LANGUAGES, PRODUCTS, ROOT, TRIAL, append, invoke, last_json, oracle, original_loop, verify_values


def poc4(out, language, model, case, workers, rotation):
    n = PRODUCTS[model][0]
    folder = out / "profile/poc4-hybrid" / language / model / case / f"w{workers}-{rotation}"
    total = folder / "totals.bin"
    env = dict(os.environ, POC4_OUT=str(out / "poc4"), POC4_BOOKS=str(out / "books"),
               STUDY_JULIA=os.environ.get("STUDY_JULIA") or subprocess.check_output(["which", "julia"], text=True).strip())
    if language == "cs" and not (out / f"poc4/cs/artifacts/cpu/{case.removesuffix('-2')}/Policy.dll").is_file():
        build = folder.parent / "build"
        invoke(["bash", "cs/replay.sh", case.removesuffix("-2")], build, env=env, cwd=TRIAL)
    command = ["bash", f"{language}/replay.sh", "timing", case, "cpu", str(n), str(workers), total]
    stamp = invoke(command, folder, env=env, cwd=TRIAL)
    worker = last_json(folder / "stdout.log")
    if worker["flags"]:
        raise ValueError(f"PoC 4 hybrid returned flags: {worker}")
    seconds, = worker["runs_s"]
    variant = "amount2" if case == "amount2-2" else "base"
    columns = 22 if variant == "amount2" else PRODUCTS[model][3]
    expected, _, _ = oracle(out, model, variant, columns)
    checked = verify_values(total, expected, n)
    return dict(policies=n, seconds=seconds, worker=worker, **stamp, **checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", choices=("poc4", "cpp", "julia-stock"), required=True)
    parser.add_argument("--product", choices=PRODUCTS, action="append")
    parser.add_argument("--language", choices=LANGUAGES, action="append")
    parser.add_argument("--workers", type=int, choices=(1, 4), action="append")
    parser.add_argument("--rotations", type=int, default=5)
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "receipts").mkdir(parents=True, exist_ok=True)
    if args.rotations < 1:
        parser.error("--rotations must be positive")
    # PoC 4 is invoked from the trial tree and must be the pinned source.
    pins = dict(line.split("=", 1) for line in (TRIAL.parent / "native-performance-recovery/pins.env").read_text().splitlines())
    subprocess.run(["git", "-C", ROOT, "diff", "--exit-code", pins["P4"], "--", TRIAL], check=True)
    routes = (args.language or LANGUAGES) if args.source == "poc4" else ["cpp" if args.source == "cpp" else "julia"]
    success = True
    with processor_lock(out):
        for model in args.product or PRODUCTS:
            cases = [PRODUCTS[model][2]]
            if model == "va" and args.source != "julia-stock":
                cases.append("amount2-2")
            for case in cases:
                for rotation in range(args.rotations):
                    for workers in args.workers or (1, 4):
                        for route in routes:
                            row = dict(source=args.source, model=model, mode="hybrid" if args.source == "poc4" else "cpu",
                                       case=case, platform=route, workers=workers, rotation=rotation)
                            try:
                                if args.source == "poc4":
                                    row.update(poc4(out, route, model, case, workers, rotation))
                                else:
                                    variant = "amount2" if case == "amount2-2" else "base"
                                    folder = out / "profile" / args.source / model / case / f"w{workers}-{rotation}"
                                    row.update(original_loop(out, route, model, workers, "timing", folder,
                                                             variant=variant, sorted_dispatch=args.source == "julia-stock"))
                                row["passed"] = True
                            except (OSError, KeyError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                                row.update(passed=False, error=str(error))
                                success = False
                            append(out / "receipts/baselines.jsonl", row)
                            print(json.dumps({key: row.get(key) for key in ("source", "case", "platform", "workers", "passed", "error", "seconds")}))
    return int(not success)


if __name__ == "__main__":
    sys.exit(main())
