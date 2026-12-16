"""Paired fresh-process trials and resumable analysis for PoC 5."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
from statistics import median
import subprocess
import sys
import time

import numpy as np

from controls import (HERE, LANGUAGES, PRODUCTS, ROOT, STUDY, append, digest, invoke, last_json,
                      oracle, original_loop, original_recursive, verify_values)

THRESHOLD = 0.90
ORDER_SEED = 5104
BOOTSTRAP_SEED = 5105
PAIR_COUNTS = {"screening": 5, "confirmation": 20}


def cells(args):
    for language in args.language or LANGUAGES:
        for mode in args.mode or ("recursive", "cpu"):
            for model in args.product or PRODUCTS:
                for workers in args.workers or (1, 4):
                    for variant in args.variant or ("base",):
                        if variant == "base" or model == "va":
                            yield language, mode, model, workers, variant


def key(cell):
    language, mode, model, workers, variant = cell
    return f"{language}-{mode}-{model}-w{workers}-{variant}"


def source_identity(language):
    paths = [HERE / name for name in ("bench.py", "controls.py", "measure.py", "pins.env", "FREEZE.md")]
    paths += [path for path in (HERE / language).rglob("*") if path.suffix in (".cs", ".csproj", ".jl", ".json", ".sh", ".toml", ".diff", ".patch")
              and not {"obj", "bin", "build"}.intersection(path.relative_to(HERE / language).parts)]
    reused = [STUDY / root for root in ("native-study/cs", "native-study/julia", "native-study/fixtures",
                                       "end-to-end-trial/cs", "end-to-end-trial/jl", "authoring-trial/edits")]
    paths += [path for source in reused for path in source.rglob("*") if path.suffix in (".cs", ".csproj", ".jl", ".json")
              and not {"obj", "bin", "build"}.intersection(path.relative_to(source).parts)]
    return {str(path.relative_to(ROOT)): digest(path) for path in sorted(set(paths)) if path.is_file()}


def host_identity():
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name"))
    return dict(cpu=cpu, affinity=sorted(os.sched_getaffinity(0)), kernel=os.uname().release,
                quota=Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
                boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip())


def run_manifest(folder, cell, phase, resume):
    folder.mkdir(parents=True, exist_ok=True)
    rounds = PAIR_COUNTS[phase]
    orders = ["AB"] * (rounds // 2) + ["BA"] * (rounds - rounds // 2)
    seed = int.from_bytes(hashlib.sha256(key(cell).encode()).digest()[:4], "little") ^ ORDER_SEED
    random.Random(seed).shuffle(orders)
    manifest = dict(cell=list(cell), phase=phase, orders=orders, seed=seed, sources=source_identity(cell[0]), host=host_identity())
    path = folder / "manifest.json"
    if path.exists():
        if not resume:
            raise ValueError(f"{path} already exists. Use --resume on the same revision and host.")
        if json.loads(path.read_text()) != manifest:
            raise ValueError(f"Current plan, source or host differs from frozen {path}")
    else:
        path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def candidate_env(out, folder):
    return dict(os.environ, POC5_HOME=str(out), POC5_BOOKS=str(out / "books"), POC4_BOOKS=str(out / "books"),
                POC5_OUT=str(folder / "build"), TMPDIR=str(out / "tmp"))


def isolated_launch(language, mode, source, artifact, result, workers, arguments, extra, build):
    runtime = Path(shutil.which("dotnet" if language == "cs" else "julia") or "").resolve()
    sdk = runtime.parent if language == "cs" else runtime.parents[1]
    settings = {"HOME": "/result", "TMPDIR": "/tmp", "PATH": "/sdk:/sdk/bin:/usr/bin", "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": str(workers), "POC5_OUT": "/artifact", "POC4_BOOKS": "/source/books",
                "POC5_BOOKS": "/source/books", "STUDY_JULIA": "/sdk/bin/julia", "DOTNET_NOLOGO": "1",
                "DOTNET_CLI_TELEMETRY_OPTOUT": "1", **extra}
    args = ["bwrap", "--unshare-net", "--unshare-pid", "--die-with-parent", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--ro-bind", "/etc", "/etc", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--ro-bind", sdk, "/sdk", "--ro-bind", source, "/source",
            "--bind" if build else "--ro-bind", artifact, "/artifact", "--bind", result, "/result", "--chdir", "/result"]
    if language == "cs":
        if mode == "recursive":
            settings["DOTNET_gcServer"] = "1"
        else:
            settings.update(DOTNET_TC_QuickJitForLoops="0", DOTNET_TieredPGO="1")
    for name, value in settings.items():
        args.extend(["--setenv", name, value])
    return [*args, "/usr/bin/bash", f"/source/study/{HERE.name}/{language}/replay.sh", *arguments]


def prepare_candidate(out, cell, folder, isolated):
    language, mode, model, _, variant = cell
    _, _, base, columns = PRODUCTS[model]
    label = base if variant == "base" else "amount2-2"
    if variant == "amount2":
        columns = 22
    env = candidate_env(out, folder)
    launcher = ["bash", HERE / language / "replay.sh"]
    if isolated:
        sys.path.insert(0, str(HERE / "eval"))
        from verify_isolation import stage

        if not (folder / f"input/study/{HERE.name}/{language}/replay.sh").is_file():
            stage(language, label, folder / "input", out, None)
        (folder / "build").mkdir(exist_ok=True)
    if language == "cs":
        revision = label.removesuffix("-2") if model == "va" else label
        schema = "benchmark22" if columns == 22 else "benchmark"
        env.update(CS_MODE=mode, CS_REPORT=schema)
        for name in ("CS_BOOK", "CS_EDIT", "CS_REUSE", "CS_ISOLATE"):
            env.pop(name, None)
        report = folder / "build/cs" / mode / f"{label}-{schema}"
        artifact = folder / "build/cs/artifacts" / mode / f"{revision}-{schema}"
        command = [*launcher, revision]
        if isolated:
            command = isolated_launch(language, mode, folder / "input", folder / "build", folder, 1, [revision],
                                      {"CS_MODE": mode, "CS_REPORT": schema}, True)
        stamp = invoke(command, folder, env=env)
        identity = dict(image=digest(artifact / "Policy.dll"), plan=digest(artifact / "plan.json"))
    else:
        report, artifact = folder / "report", folder / "artifact"
        env["POC5_JULIA_ARTIFACTS"] = str(artifact)
        command = [*launcher, "verify-bench", label, mode, report, str(columns)]
        if isolated:
            command = isolated_launch(language, mode, folder / "input", folder / "build", folder, 1,
                                      ["verify-bench", label, mode, "/result/report", str(columns)],
                                      {"POC5_JULIA_ARTIFACTS": "/result/artifact"}, True)
        stamp = invoke(command, folder, env=env)
        identity = dict(artifact_sha256=(artifact / "artifact.sha256").read_text().strip())
    expected, _, case = oracle(out, model, variant, columns)
    checked = verify_values(report / "values.bin", expected)
    with np.load(out / "gold" / f"{case}.npz") as gold:
        for field in ("ids", "flags"):
            actual = np.fromfile(report / f"{field}.bin", "<i8")
            if not np.array_equal(actual, gold[field]):
                raise ValueError(f"Timed report graph failed shipped {field} check")
    if (report / "discrete.bin").stat().st_size != 0:
        raise ValueError("Benchmark artifact includes diagnostic work")
    return dict(identity=identity, shipped=checked, invocation=stamp)


def candidate(out, cell, folder, validated):
    language, mode, model, workers, variant = cell
    policies, _, base, columns = PRODUCTS[model]
    label = base if variant == "base" else "amount2-2"
    if variant == "amount2":
        columns = 22
    total = folder / "totals.bin"
    env = candidate_env(out, validated)
    env["OMP_NUM_THREADS"] = str(workers)
    launcher = ["bash", HERE / language / "replay.sh"]
    if language == "cs":
        if mode == "recursive":
            env.pop("DOTNET_TieredCompilation", None)
            env["DOTNET_gcServer"] = "1"
        else:
            env["DOTNET_TC_QuickJitForLoops"] = "0"
            env["DOTNET_TieredPGO"] = "1"
        command = [*launcher, "timing", label, mode, str(policies), str(workers), total]
    else:
        command = [*launcher, "timing", label, mode, str(workers), str(policies), total, str(columns)]
    if (validated / "input").is_dir():
        folder.mkdir(parents=True, exist_ok=True)
        if language == "cs":
            arguments = ["timing", label, mode, str(policies), str(workers), "/result/totals.bin"]
        else:
            arguments = ["timing", label, mode, str(workers), str(policies), "/result/totals.bin", str(columns)]
        command = isolated_launch(language, mode, validated / "input", validated / "build", folder, workers, arguments, {}, False)
    stamp = invoke(command, folder, env=env)
    worker = last_json(folder / "stdout.log")
    passes = worker["runs_s"]
    if len(passes) != (3 if mode == "recursive" else 1) or not all(math.isfinite(x) and x > 0 for x in passes):
        raise ValueError(f"Wrong candidate warm-pass boundary for {mode}: {passes}")
    if worker["flags"] or worker.get("policies", worker.get("n")) != policies or worker.get("workers", worker.get("threads")) != workers:
        raise ValueError(f"Wrong candidate timing report: {worker}")
    if worker.get("columns") != columns:
        raise ValueError(f"Candidate did not attest that it computed exactly {columns} columns")
    checked_identity = json.loads((validated / "checked.json").read_text())["identity"]
    if {field: worker.get(field, "").lower() for field in checked_identity} != checked_identity:
        raise ValueError(f"Candidate timing artifact differs from checked shipped worker {checked_identity}")
    expected, _, _ = oracle(out, model, variant, columns)
    checked = verify_values(total, expected, policies)
    worker_hash = worker.get("output_sha256", worker.get("output", "")).lower()
    if worker_hash != checked["output_sha256"]:
        raise ValueError("Candidate timing output digest did not match written aggregate")
    return dict(seconds=min(passes), policies=policies, worker=worker, **stamp, **checked)


def control(out, cell, folder):
    language, mode, model, workers, variant = cell
    if mode == "recursive":
        return original_recursive(out, language, model, workers, "timing", folder, variant=variant)
    return original_loop(out, LANGUAGES[language], model, workers, "timing", folder, variant=variant)


def read_rows(journal):
    if not journal.is_file():
        return []
    lines = journal.read_text().splitlines()
    rows = []
    for index, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if index != len(lines) - 1:
                raise
            raise ValueError(f"Interrupted journal append in {journal}. Preserve the file and restore its last complete line.")
    return rows


@contextmanager
def processor_lock(out):
    before = os.sched_getaffinity(0)
    with (out / "benchmark.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.sched_setaffinity(0, set(sorted(before)[:4]))
        try:
            yield
        finally:
            os.sched_setaffinity(0, before)


def run_cell(args, cell):
    folder = args.out / "bench" / args.phase / key(cell)
    manifest = run_manifest(folder, cell, args.phase, args.resume)
    journal = folder / "pairs.jsonl"
    rows = read_rows(journal)
    done = {row["pair"] for row in rows if row.get("valid")}
    validated = folder / "checked-candidate"
    receipt = validated / "checked.json"
    if not receipt.is_file():
        checked = prepare_candidate(args.out, cell, validated, args.phase == "confirmation")
        receipt.write_text(json.dumps(checked, indent=2, sort_keys=True) + "\n")
    collected = 0
    for pair, order in enumerate(manifest["orders"]):
        if pair in done:
            continue
        if args.max_new_pairs is not None and collected >= args.max_new_pairs:
            break
        # A previous interrupted attempt can have per-process logs without a pair row.
        base = folder / f"pair-{pair:02d}"
        base.mkdir(exist_ok=True)
        attempt = len(list(base.glob("attempt-*")))
        paths = base / f"attempt-{attempt:02d}"
        paths.mkdir()
        row = dict(pair=pair, order=order, attempt=attempt, manifest_sha256=digest(folder / "manifest.json"))
        for side in order:
            name, task = ("control", control) if side == "A" else ("candidate", candidate)
            try:
                args_for_side = (args.out, cell, paths / name)
                row[name] = task(*args_for_side) if side == "A" else task(*args_for_side, validated)
            except (KeyError, OSError, RuntimeError, TypeError, ValueError, subprocess.SubprocessError) as error:
                row[name] = {"error": str(error)}
        if source_identity(cell[0]) != manifest["sources"]:
            row["error"] = "Source changed during the paired run"
        row["valid"] = "error" not in row and all("seconds" in row[side] for side in ("control", "candidate"))
        append(journal, row)
        print(key(cell), pair, order, "collected" if row["valid"] else "failed", flush=True)
        if not row["valid"]:
            return False
        collected += 1
    return len(done) + collected == len(manifest["orders"])


def summarize_rows(rows, confidence, manifest_digest):
    valid = sorted((row for row in rows if row.get("valid") and row.get("manifest_sha256") == manifest_digest),
                   key=lambda row: row["pair"])
    if len({row["pair"] for row in valid}) != len(valid):
        raise ValueError("Duplicate valid observations for a paired rotation")
    result = dict(valid_pairs=len(valid), attempts=len(rows), status="unmeasured" if not rows else "invalid")
    if not valid:
        return result
    control_sec, candidate_sec = (np.array([row[side]["seconds"] for row in valid]) for side in ("control", "candidate"))
    ratios = control_sec / candidate_sec
    control_rates = np.array([row["control"]["policies"] for row in valid]) / control_sec
    candidate_rates = np.array([row["candidate"]["policies"] for row in valid]) / candidate_sec
    draws = np.random.default_rng(BOOTSTRAP_SEED).integers(0, len(ratios), (10000, len(ratios)))
    low, high = map(float, np.quantile(np.median(ratios[draws], axis=1), [.025, .975]))
    result.update(median_ratio=float(np.median(ratios)), ratio_iqr=list(map(float, np.quantile(ratios, [.25, .75]))),
                  median_control_policies_s=float(np.median(control_rates)), median_candidate_policies_s=float(np.median(candidate_rates)),
                  ci95=[low, high], at_or_above_target=int((ratios >= THRESHOLD).sum()), bootstrap_seed=BOOTSTRAP_SEED,
                  order_medians={order: median(values) for order in ("AB", "BA")
                                 if (values := [float(ratio) for ratio, row in zip(ratios, valid) if row["order"] == order])})
    if len(ratios) >= 2:
        middle = len(ratios) // 2
        result["time_order_medians"] = [float(np.median(ratios[:middle])), float(np.median(ratios[middle:]))]
    result["status"] = "provisional"
    if confidence and len(ratios) == PAIR_COUNTS["confirmation"]:
        result["status"] = "confirmed" if low >= THRESHOLD else "below target" if high < THRESHOLD else "inconclusive"
    return result


def summary(args):
    path = args.out / "bench" / args.phase
    complete = True
    for cell in cells(args):
        folder = path / key(cell)
        rows = read_rows(folder / "pairs.jsonl")
        manifest_path = folder / "manifest.json"
        manifest_sha = digest(manifest_path) if manifest_path.is_file() else None
        # Verification independently attests that the same frozen candidate and timed work were checked.
        attestation = folder / "eligibility.json"
        qualified = (attestation.is_file() and manifest_sha is not None
                     and json.loads(attestation.read_text()).get("verified_manifest_sha256") == manifest_sha)
        result = summarize_rows(rows, args.phase == "confirmation" and qualified, manifest_sha)
        print(json.dumps(dict(cell=key(cell), **result), sort_keys=True))
        complete &= result["valid_pairs"] == PAIR_COUNTS[args.phase] and (args.phase != "confirmation" or qualified)
    return complete


def qualify(args):
    sys.path.insert(0, str(HERE / "eval"))
    from verify import PUBLIC, snapshot
    from regressions import EXTRA

    if not args.verification:
        raise ValueError("Qualification requires independently written --verification JSONL")
    reports = [row for path in args.verification for row in read_rows(path)]
    complete = True
    for cell in cells(args):
        language, mode, _, _, _ = cell
        folder = args.out / "bench" / args.phase / key(cell)
        manifest_path = folder / "manifest.json"
        if not manifest_path.is_file() or not (folder / "checked-candidate/checked.json").is_file():
            print(f"Missing frozen campaign or benchmark artifact check for {key(cell)}", file=sys.stderr)
            complete = False
            continue
        manifest = json.loads(manifest_path.read_text())
        current = snapshot(language)
        checked = {r["key"] for r in reports if r.get("status") == "pass" and r.get("language") == language
                   and r.get("mode") == mode and r.get("reviewer_snapshot") == current}
        missing = sorted(set((*PUBLIC, *EXTRA)) - checked)
        if missing or manifest["sources"] != source_identity(language):
            print(f"Qualification failed for {key(cell)}. Unverified cases {missing}. Check the frozen source manifest.", file=sys.stderr)
            complete = False
            continue
        if mode == "cpu":
            # The full oracle suite must have run with every authored demand entry poisoned.
            poison = {r["key"] for r in reports if r.get("status") == "pass" and r.get("language") == language
                      and r.get("mode") == mode and r.get("poisoned_demand") is True
                      and r.get("reviewer_snapshot") == current}
            if set((*PUBLIC, *EXTRA)) - poison:
                print(f"Missing matching poisoned-demand suite for {key(cell)}", file=sys.stderr)
                complete = False
                continue
        evidence = {str(path): digest(path) for path in args.verification}
        (folder / "eligibility.json").write_text(json.dumps(dict(verified_manifest_sha256=digest(manifest_path),
                                                                 verification_sha256=evidence), indent=2) + "\n")
    return complete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "summarize", "qualify"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--phase", choices=PAIR_COUNTS, default="confirmation")
    parser.add_argument("--language", choices=LANGUAGES, action="append")
    parser.add_argument("--product", choices=PRODUCTS, action="append")
    parser.add_argument("--mode", choices=("recursive", "cpu"), action="append")
    parser.add_argument("--workers", type=int, choices=(1, 4), action="append")
    parser.add_argument("--variant", choices=("base", "amount2"), action="append")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-new-pairs", type=int, help="Checkpoint after this many additional pairs per cell")
    parser.add_argument("--verification", type=Path, action="append")
    args = parser.parse_args()
    if args.max_new_pairs is not None and args.max_new_pairs <= 0:
        parser.error("--max-new-pairs must be positive")
    args.out = args.out.resolve()
    (args.out / "tmp").mkdir(parents=True, exist_ok=True)
    if args.action == "summarize":
        return int(not summary(args))
    if args.action == "qualify":
        return int(not qualify(args))
    ok = True
    with processor_lock(args.out):
        for cell in cells(args):
            try:
                ok &= run_cell(args, cell)
            except (KeyError, OSError, RuntimeError, ValueError) as error:
                print(key(cell), error, file=sys.stderr)
                ok = False
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
