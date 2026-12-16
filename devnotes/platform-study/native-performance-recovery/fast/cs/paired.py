"""Diagnostic matched comparisons of the C# prepared-kernel edit bridge."""

import argparse
import hashlib
import json
import os
import resource
import time
from pathlib import Path
import subprocess
import sys

import numpy as np


def final_json(path):
    return json.loads(path.read_text().splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--case", default="amount2-2")
    parser.add_argument("--workers", type=int, action="append", choices=(1, 4))
    parser.add_argument("--direct-timing", action="store_true",
                        help="Measure the exact authenticated Backend.dll through the original driver command")
    args = parser.parse_args()
    args.out.mkdir()
    study = args.root / "devnotes/platform-study"
    recovery = study / "native-performance-recovery"
    sys.path.insert(0, str(recovery))
    from controls import verify_values
    raw = study / "round2/va-inputs"
    with np.load(args.gold / (args.case + ".npz")) as truth:
        expected = truth["values"]
        expected_discrete = truth["discrete"].ravel()

    for arm in ("control", "candidate"):
        report = run(args, arm, "shipped", 1, args.out / f"shipped-{arm}")
        checked = verify_values(Path(report["file"]), expected)
        if not np.array_equal(np.fromfile(report["discrete"], "<i8"), expected_discrete):
            raise ValueError(f"{arm} discrete mismatch")
        (args.out / f"shipped-{arm}.json").write_text(json.dumps({**report, **checked}) + "\n")

    with (args.out / "pairs.jsonl").open("a", buffering=1) as journal:
        for workers in args.workers or (1, 4):
            for pair in range(args.pairs):
                folder = args.out / f"w{workers}-{pair+1:02d}"
                order = ("control", "candidate") if pair % 2 == 0 else ("candidate", "control")
                row = dict(workers=workers, pair=pair + 1, order=order, case=args.case)
                for arm in order:
                    report = run(args, arm, "timing", workers, folder / arm)
                    checked = verify_values(Path(report["file"]), expected, 6647)
                    row[arm] = {**report, **checked}
                actual = row["candidate"]["receipt"]["runs_s"][0]
                original = row["control"]["receipt"]["runs_s"][0]
                row.update(candidate_seconds=actual, control_seconds=original, ratio=original / actual)
                print(json.dumps(row), file=journal)
                print(json.dumps({k: row[k] for k in ("workers", "pair", "candidate_seconds", "control_seconds", "ratio")}), flush=True)

def run(args, arm, book, workers, out):
    out.mkdir(parents=True)
    raw = args.root / "devnotes/platform-study/round2/va-inputs"
    stage = out / "files"
    env = dict(os.environ, PILOT_REPS="1", PILOT_CPU_SORT="0", OMP_NUM_THREADS=str(workers),
               OPENBLAS_NUM_THREADS="1", TMPDIR=str(out))
    direct = arm == "control" or args.direct_timing and book == "timing"
    image_path = args.control if arm == "control" else args.candidate / "worker/bin/Release/net10.0/Backend.dll"
    image = hash_file(image_path)
    if direct:
        if arm == "candidate":
            with (out / "artifact-check.log").open("w") as checks:
                subprocess.run(["sha256sum", "-c", "identity.sha256"], cwd=args.candidate, stdout=checks, check=True)
        command = ["dotnet", image_path, raw, book, str(workers), stage, "va"]
    else:
        script = args.root / "devnotes/platform-study/native-performance-recovery/fast/cs/replay.sh"
        command = ["bash", script, "run", args.candidate, book, str(workers), stage, raw]
    affinity = sorted(os.sched_getaffinity(0))[:workers]
    if len(affinity) != workers:
        raise ValueError("Insufficient CPUs")
    command = ["taskset", "-c", ",".join(map(str, affinity)), *map(str, command)]
    (out / "command.json").write_text(json.dumps(command) + "\n")
    cpu_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    load_before = os.getloadavg()
    started = time.monotonic()
    with (out / "stdout.log").open("w") as stdout, (out / "stderr.log").open("w") as stderr:
        subprocess.run(command, env=env, stdout=stdout, stderr=stderr, check=True)
    wall = time.monotonic() - started
    cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = final_json(out / "stdout.log")
    if len(receipt["runs_s"]) != 1 or receipt["errors"]["flags"] or receipt["errors"]["policies"]:
        raise ValueError(f"Bad run {out}")
    if receipt["policies"] != (23 if book == "shipped" else 6647) or receipt["workers"] != workers:
        raise ValueError(f"Wrong run boundary {out}")
    if not direct:
        if receipt["image"] != image or receipt["columns"] != 22:
            raise ValueError(f"Wrong candidate worker {out}")
        result = stage / "values.bin"
        discrete = stage / "discrete.bin"
    else:
        result = Path(receipt["out"])
        discrete = stage / "discrete_shipped.bin"
    return dict(image=image, file=str(result), discrete=str(discrete), affinity=affinity, receipt=receipt,
                load_before=load_before, load_after=os.getloadavg(), wall_s=wall,
                process_cpu_s=(cpu_after.ru_utime+cpu_after.ru_stime)-(cpu_before.ru_utime+cpu_before.ru_stime))


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    main()
