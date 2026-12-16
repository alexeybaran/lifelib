"""Exploratory paired timing of the authored overlay and the manual tuned control."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from controls import append, original_recursive


def compare(out, candidate, language, workers, pairs):
    completed = True
    journal = out / "receipts/fast-recursive-pairs.jsonl"
    with (out / "fast-measure.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:4]))
        for index in range(pairs):
            order = ("control", "candidate") if index % 2 == 0 else ("candidate", "control")
            folder = out / "fast/recursive-pairs" / language / f"w{workers}-{time.time_ns()}"
            folder.mkdir(parents=True)
            row = dict(language=language, workers=workers, pair=index, order=order, inference="exploratory")
            for side in order:
                try:
                    if side == "control":
                        row[side] = original_recursive(out, language, "va", workers, "timing", folder / side, variant="amount2")
                    else:
                        command = [sys.executable, HERE / "replay.py", "--language", language, "--revision", "amount2",
                                   "--book", "timing", "--workers", str(workers), "--out", candidate]
                        with (folder / "candidate.stdout").open("w") as stdout, (folder / "candidate.stderr").open("w") as stderr:
                            subprocess.run(command, stdout=stdout, stderr=stderr, check=True)
                        result = json.loads((folder / "candidate.stdout").read_text().splitlines()[-1])
                        row[side] = dict(seconds=result["worker"]["warm_run_s"], receipt=result)
                except (KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                    row[side] = dict(error=str(error), logs=str(folder))
            row["valid"] = all("seconds" in row[side] for side in order)
            if row["valid"]:
                row["recovery"] = row["control"]["seconds"] / row["candidate"]["seconds"]
            append(journal, row)
            print(json.dumps({key: value for key, value in row.items() if key not in order}), flush=True)
            completed &= row["valid"]
    return completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--language", choices=("cs", "jl"), required=True)
    parser.add_argument("--workers", choices=(1, 4), type=int, default=1)
    parser.add_argument("--pairs", type=int, default=1)
    args = parser.parse_args()
    if args.pairs <= 0:
        parser.error("--pairs must be positive")
    return int(not compare(args.out.resolve(), args.candidate.resolve(), args.language, args.workers, args.pairs))


if __name__ == "__main__":
    sys.exit(main())
