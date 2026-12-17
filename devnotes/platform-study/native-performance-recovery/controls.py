"""Build original controls in scratch and validate output against independent gold."""

import argparse
import csv
import difflib
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[1]
TRIAL = STUDY / "end-to-end-trial"
NATIVE = STUDY / "native-study"
PINS = dict(line.split("=", 1) for line in (HERE / "pins.env").read_text().splitlines())
PRODUCTS = {"va": (6647, "va", "base-2", 20), "myga": (11200, "myga", "myga-base", 16),
            "ulsg": (9000, "unseen", "ulsg-base", 15)}
LANGUAGES = {"cs": "dotnet", "jl": "julia"}


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def append(path, row):
    with path.open("a") as file:
        file.write(json.dumps(row, allow_nan=False, sort_keys=True) + "\n")
        file.flush()
        os.fsync(file.fileno())


def invoke(command, folder, *, env=None, cwd=None, timeout=900):
    folder.mkdir(parents=True, exist_ok=True)
    stamp = dict(command=list(map(str, command)), start_unix=time.time(), load=os.getloadavg(),
                 affinity=sorted(os.sched_getaffinity(0)))
    env = env or os.environ
    setting_keys = ("DOTNET_TieredCompilation", "DOTNET_TieredPGO", "DOTNET_TC_QuickJitForLoops", "DOTNET_gcServer", "JULIA_DEPOT_PATH",
                    "JULIA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "PILOT_DATA", "PILOT_VARIANT",
                    "PILOT_REPS", "PILOT_CPU_SORT", "PILOT_SORT", "PILOT_HOIST", "PILOT_PIN", "PILOT_SPEED")
    stamp["settings"] = {key: env.get(key) for key in setting_keys}
    stdout, stderr, usage = (folder / name for name in ("stdout.log", "stderr.log", "usage.txt"))
    for path in (stdout, stderr, usage):
        if path.exists():
            path.rename(path.with_name(f"{path.name}.{time.time_ns()}"))
    start = time.perf_counter()
    try:
        with stdout.open("wb") as output, stderr.open("wb") as errors:
            measured = [sys.executable, HERE / "measure.py", usage, *command]
            with subprocess.Popen(measured, cwd=cwd, env=env, stdout=output, stderr=errors, start_new_session=True) as process:
                try:
                    stamp["exit"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    raise
    except (OSError, subprocess.TimeoutExpired) as error:
        stamp["error"] = str(error)
    stamp["wall_s"] = time.perf_counter() - start
    if usage.is_file():
        stamp["usage"] = json.loads(usage.read_text())
    if stamp.get("exit") != 0:
        stamp["stderr"] = stderr.read_text(errors="replace")[-4000:] if stderr.exists() else ""
    append(folder / "invocation.jsonl", stamp)
    if stamp.get("exit") != 0:
        raise RuntimeError(f"Command failed in {folder}: {stamp.get('error', stamp.get('stderr'))}")
    return stamp


def last_json(path):
    for line in reversed(path.read_text().splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    raise ValueError(f"No JSON receipt in {path}")


def control_root(out, variant="base"):
    folder = out / "controls"
    return folder / "matched" if variant == "amount2" else folder / "loop-source/devnotes/platform-study/gpu-pilot/backends"


def stage_loop(out):
    folder = out / "controls"
    back = control_root(out)
    extracted = folder / "loop-source"
    extracted.mkdir(parents=True, exist_ok=True)
    if not back.is_dir():
        with subprocess.Popen(["git", "-C", ROOT, "archive", PINS["LOOP"],
                               "devnotes/platform-study/gpu-pilot/backends", "devnotes/platform-study/round2"],
                              stdout=subprocess.PIPE) as archive:
            subprocess.run(["tar", "-xf", "-", "-C", extracted], stdin=archive.stdout, check=True)
            if archive.wait():
                raise RuntimeError("Failed to extract prepared loop control")
    matched = control_root(out, "amount2")
    if not (matched / "schedule/va.json").exists():
        invoke([sys.executable, TRIAL / "matched.py", back, matched], folder / "build/matched-schedule")
    for platform in LANGUAGES.values():
        if not (matched / platform).exists():
            shutil.copytree(back / platform, matched / platform, ignore=shutil.ignore_patterns("build", "bin", "obj"))
    return back, matched


def build_loop(out, platform, model, variant="base"):
    back = control_root(out, variant)
    source = back / platform
    folder = out / "controls/build" / variant / platform / model
    if platform == "julia":
        invoke(["julia", "--startup-file=no", f"--project={source}", "-e",
                "using Pkg; Pkg.instantiate(;allow_autoprecomp=false); Pkg.status()"], folder)
    else:
        invoke(["bash", source / "run.sh", "loop-build", model, "f64"], folder)
        if platform == "dotnet" and variant == "amount2":
            data = STUDY / "round2" / f"{PRODUCTS[model][1]}-inputs"
            (source / f"build/{model}/prepared_dir").write_text(str(data) + "\n")


def toolkit(out, variant="base"):
    src = Path(os.environ["KIT"]).resolve()
    head = subprocess.check_output(["git", "-C", src, "rev-parse", "HEAD"], text=True).strip()
    if head != PINS["KIT_REVISION"]:
        raise ValueError(f"Expected KIT {PINS['KIT_REVISION']}, found {head}")
    path = out / "controls" / ("recursive-source" if variant == "base" else "recursive-amount2-source")
    path.mkdir(parents=True, exist_ok=True)
    if not (path / "pilot/dotnet/global.json").is_file():
        with subprocess.Popen(["git", "-C", src, "archive", head, "pilot/dotnet", "pilot/julia"], stdout=subprocess.PIPE) as archive:
            subprocess.run(["tar", "-xf", "-", "-C", path], stdin=archive.stdout, check=True)
            if archive.wait():
                raise RuntimeError("Failed to extract original recursive controls")
    return path


def edited_recursive_book(out, tree):
    """Apply one guarded fee edit to each original native recursive control."""
    work = out / "controls/recursive-amount2"
    work.mkdir(parents=True, exist_ok=True)
    body = "return (acq + per_contract + per_av) * pols_if(t)"
    patches = {
        "pilot/dotnet/src/Models/Va/VaTuned.g.cs": (body + ";", body + " + (t >= 2 ? 0.02 * premiums(t - 2) : 0.0);"),
        "pilot/julia/model/va.jl": (body, body + " + (t >= 2 ? 0.02 * premiums(t - 2) : 0.0)"),
    }
    for relative, (before, after) in patches.items():
        file = tree / relative
        patch = work / (file.name + ".patch")
        source = file.read_text()
        if source.count(after) == 1:
            if not patch.is_file():
                raise ValueError(f"Edited recursive control has no patch receipt for {file}")
            continue
        if source.count(before) != 1:
            raise ValueError(f"Expected a single expense return in {file}")
        edited = source.replace(before, after)
        diff = difflib.unified_diff(source.splitlines(True), edited.splitlines(True), "a/" + relative, "b/" + relative)
        patch.write_text("".join(diff))
        file.write_text(edited)
    book = work / "book"
    book.mkdir(exist_ok=True)
    source = STUDY / "round2/va-inputs"
    for name in ("data", "data.json", "refs.json"):
        target = book / name
        if not target.is_symlink():
            target.symlink_to(source / name, target_is_directory=name == "data")
    report = json.loads((source / "results.json").read_text())
    names = ("lapse_wd_factor", "bonus_pp")
    report["quantities"].extend(names)
    report.setdefault("calls", {}).update({name: [name] for name in names})
    (book / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return book


def julia_inputs(inputs, task_source, folder):
    sys.path.insert(0, str(NATIVE))
    from bench_loops import julia_recursive_inputs

    staged, unused_refs = julia_recursive_inputs(inputs, task_source, folder)
    if task_source.stem != "unseen":
        return staged, unused_refs
    # The toolkit's ULSG Data struct retains a declaration-only class count.
    # Reconstruct the exact metadata using the same pinned upstream table.
    schema = json.loads((inputs / "data.json").read_text())
    if "class_count" in schema:
        return staged, unused_refs
    source = task_source.read_text()
    if len(re.findall(r"\bclass_count\b", source)) != 1 or "class_count::Int" not in source:
        raise ValueError("Toolkit ULSG formula reads missing class_count metadata")
    table = ROOT / "lifelib/libraries/uslib/products/guaranteed_ul/class_factor_table.csv"
    with table.open(newline="") as file:
        class_count = sum(1 for _ in csv.DictReader(file))
    if class_count <= 0:
        raise ValueError("Pinned class-factor table has no data rows")
    folder.mkdir(parents=True, exist_ok=True)
    if staged != folder:
        for item in staged.iterdir():
            target = folder / item.name
            if item.name != "data.json" and not target.exists():
                target.symlink_to(item, target_is_directory=item.is_dir())
    replacement = folder / "data.json"
    if replacement.is_symlink():
        replacement.unlink()
    schema["class_count"] = {"kind": "scalar", "value": class_count}
    replacement.write_text(json.dumps(schema) + "\n")
    (folder / "data-repair.json").write_text(json.dumps(dict(metadata="class_count", value=class_count,
                                                            table=str(table.relative_to(ROOT)), table_sha256=digest(table),
                                                            original_schema_sha256=digest(inputs / "data.json"),
                                                            staged_schema_sha256=digest(replacement))) + "\n")
    return folder, unused_refs


def build_recursive(out, language, variant="base"):
    tree = toolkit(out, variant)
    edited = edited_recursive_book(out, tree) if variant == "amount2" else None
    folder = out / "controls/build" / variant / language / "recursive"
    folder.mkdir(parents=True, exist_ok=True)
    if language == "cs":
        driver = tree / "pilot/dotnet/src/Pilot/Pilot.csproj"
        invoke(["dotnet", "build", driver, "-c", "Release", "--disable-build-servers"], folder, cwd=driver.parents[2])
        return
    project = tree / "pilot/julia"
    env = os.environ.copy()
    placeholders = {}
    for _, task, _, _ in PRODUCTS.values():
        data = edited if edited is not None and task == "va" else STUDY / "round2" / f"{task}-inputs"
        data, unused = julia_inputs(data, project / f"model/{task}.jl", folder / task)
        env[f"PILOT_{task.upper()}_INPUTS"] = str(data)
        placeholders[task] = unused
    invoke(["julia", "--startup-file=no", "-O3", f"--project={project}", "-e",
            "using Pkg; Pkg.instantiate(;allow_autoprecomp=false); Pkg.precompile(); Pkg.status()"], folder, env=env)
    (folder / "unused-reference-placeholders.json").write_text(json.dumps(placeholders, indent=2) + "\n")


def oracle(out, model, variant, columns):
    case = PRODUCTS[model][2] if variant == "base" else variant + ("-2" if model == "va" else "")
    with np.load(out / "gold" / f"{case}.npz") as expected:
        return expected["values"][:, :columns, :], expected["discrete"], case


def verify_values(path, shipped, count=None):
    if count is None:
        expected = shipped
        tolerance = 1e-6 + 1e-10 * abs(expected)
    else:
        expected = np.zeros_like(shipped[0])
        for policy in range(count):
            expected += shipped[policy % len(shipped)]
        # Reuse the pinned independent aggregate tolerance, including original cyclic weights.
        sys.path.insert(0, str(STUDY / "gpu-pilot/backends/runner"))
        from run_platforms import Refs

        refs = Refs.__new__(Refs)
        refs.shipped = shipped
        tolerance = refs.totals_tol(count)
    if path.stat().st_size != expected.size * 8:
        raise ValueError(f"Wrong FP64 output size {path.stat().st_size}, expected {expected.size * 8}")
    actual = np.fromfile(path, "<f8").reshape(expected.shape)
    error = abs(actual - expected)
    strict = (error > 1e-6 + 1e-10 * abs(expected)) | ((expected == 0) & (actual != 0))
    exact_zero = expected == 0 if count is None else (shipped == 0).all(axis=0)
    bad = (~np.isfinite(actual)) | (error > tolerance) | (exact_zero & (actual != 0))
    if bad.any():
        index = tuple(np.argwhere(bad)[0])
        raise ValueError(f"{bad.sum()} wrong values in {path}, first at {index}: {actual[index]} vs {expected[index]}")
    return dict(values=int(actual.size), strict_errors=int(strict.sum()), max_abs_error=float(error.max()),
                output_sha256=digest(path))


def original_loop(out, platform, model, workers, book, folder, *, variant="base", sorted_dispatch=False):
    back = control_root(out, variant)
    source = back / platform
    _, task, _, columns = PRODUCTS[model]
    if variant == "amount2":
        columns = 22
    data = STUDY / "round2" / f"{task}-inputs"
    env = {key: value for key, value in os.environ.items() if not key.startswith("PILOT_")}
    env.update(PILOT_DATA=str(data), PILOT_REPS="1", OMP_NUM_THREADS=str(workers))
    if not sorted_dispatch:
        env["PILOT_CPU_SORT"] = "0"
    if platform == "julia":
        command = ["julia", "--startup-file=no", "-t", str(workers), "-O3", f"--project={source}", source / "src/cli.jl"]
    else:
        command = ["bash", source / "run.sh"]
    target = folder / "output"
    stamp = invoke([*command, "loop-run", model, book, str(workers), "f64", target], folder, env=env)
    worker = last_json(folder / "stdout.log")
    count = None if book == "shipped" else PRODUCTS[model][0] if book == "timing" else int(book)
    expected, discrete, case = oracle(out, model, variant, columns)
    error = worker["errors"]
    if (worker.get("ok") is False or worker["precision"] != "f64" or worker["workers"] != workers
            or worker["policies"] != (len(expected) if count is None else count)
            or error["flags"] or error["policies"]):
        raise ValueError(f"Unexpected control execution receipt {worker}")
    seconds, = worker["runs_s"]
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"Invalid prepared loop duration {seconds}")
    checked = verify_values(Path(worker["out"]), expected, count)
    if count is None:
        decisions = np.fromfile(target / "discrete_shipped.bin", "<i8")
        if not np.array_equal(decisions, discrete.ravel()):
            raise ValueError(f"Prepared {platform} {model} wrong shipped discrete report")
    artifact = (source / f"build/{model}/loop-f64/bin/Release/net10.0/Backend.dll" if platform == "dotnet"
                else source / f"build/{model}/f64/bin/pilot" if platform == "cpp" else source / "src/cli.jl")
    identity = {str(artifact.relative_to(source)): digest(artifact)}
    if platform == "julia":
        identity.update({str(file.relative_to(source)): digest(file) for file in
                         [source / "Project.toml", source / "Manifest.toml", *sorted((source / "src").glob("*.jl")),
                          *sorted((source / "build" / model).rglob("*.jl"))] if file.is_file()})
    return dict(seconds=seconds, worker=worker, **checked, **stamp, case=case, identity=identity,
                schedule_sha256=digest(back / f"schedule/{model}.json"), policies=worker["policies"])


def original_recursive(out, language, model, workers, book, folder, *, variant="base"):
    tree = toolkit(out, variant)
    count, task, _, columns = PRODUCTS[model]
    raw_book = STUDY / "round2" / f"{task}-inputs"
    if variant == "amount2":
        raw_book = edited_recursive_book(out, tree)
        columns = 22
    label = book if book == "shipped" else f"timing{count}"
    result_dir = folder / "output"
    result_dir.mkdir(parents=True, exist_ok=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith("PILOT_")}
    placeholders = []
    if language == "cs":
        project = tree / "pilot/dotnet"
        binary = project / "src/Pilot/bin/Release/net10.0/Pilot.dll"
        spec = folder / "spec.json"
        subprocess.run([sys.executable, project / "gen/make_spec.py", task, raw_book / "results.json", spec], check=True)
        env.pop("DOTNET_TieredCompilation", None)
        env.update(PILOT_VARIANT="tuned-pgo", DOTNET_gcServer="1", **{f"PILOT_{task.upper()}_SPEC": str(spec)})
        command = ["dotnet", binary, task, raw_book, result_dir, label, str(workers)]
        identity_paths = [binary, binary.with_suffix(".runtimeconfig.json"), spec]
    else:
        project = tree / "pilot/julia"
        model_source = project / f"model/{task}.jl"
        inputs, placeholders = julia_inputs(raw_book, model_source, folder / "inputs")
        binary = project / f"src/{task}_main.jl"
        command = ["julia", "--startup-file=no", f"--threads={workers}", "-O3", f"--project={project}",
                   binary, inputs, result_dir, label, str(workers)]
        if task == "unseen":
            command.append("tuned")
        identity_paths = [binary, model_source, project / "Project.toml", project / "Manifest.toml"]
    stamp = invoke(command, folder, env=env)
    worker = json.loads((result_dir / f"timing_{task}.json").read_text())
    seconds = worker["warm_run_s"]
    if not math.isfinite(seconds) or seconds <= 0 or worker["threads"] != workers or worker["book"] != label:
        raise ValueError(f"Unexpected recursive execution receipt {worker}")
    expected, _, case = oracle(out, model, variant, columns)
    output = result_dir / f"{task}_{'results' if book == 'shipped' else 'totals'}.bin"
    checked = verify_values(output, expected, None if book == "shipped" else count)
    return dict(seconds=seconds, worker=worker, **checked, **stamp, case=case,
                identity={path.name: digest(path) for path in identity_paths},
                unused_reference_placeholders=placeholders, policies=len(expected) if book == "shipped" else count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--language", choices=LANGUAGES, action="append")
    parser.add_argument("--product", choices=PRODUCTS, action="append")
    parser.add_argument("--mode", choices=("recursive", "cpu"), action="append")
    parser.add_argument("--variant", choices=("base", "amount2"), action="append")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--timing-smoke", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "receipts").mkdir(parents=True, exist_ok=True)
    languages = args.language or LANGUAGES
    products = args.product or PRODUCTS
    modes = args.mode or ("cpu", "recursive")
    jobs = []
    if "cpu" in modes:
        stage_loop(out)
        platforms = [LANGUAGES[language] for language in languages]
        if not args.language:
            platforms.append("cpp")
        jobs.extend((platform, model, "cpu", "base") for platform in platforms for model in products)
        if "va" in products:
            jobs.extend((platform, "va", "cpu", "amount2") for platform in platforms)
    if "recursive" in modes:
        jobs.extend((language, model, "recursive", "base") for language in languages for model in products)
        if "va" in products:
            jobs.extend((language, "va", "recursive", "amount2") for language in languages)
    if args.variant:
        jobs = [job for job in jobs if job[3] in args.variant]
    builds = {}
    failed = False
    study_dir = out / "controls/checks"
    journal = out / "receipts/control-checks.jsonl"
    for platform, model, mode, variant in jobs:
        book = "timing" if args.timing_smoke else "shipped"
        row = dict(platform=platform, model=model, mode=mode, variant=variant, book=book, workers=1)
        folder = study_dir / book / variant / mode / platform / model
        try:
            if not args.skip_build:
                key = (platform, model, variant) if mode == "cpu" and platform != "julia" else (platform, mode, variant)
                if key not in builds:
                    if mode == "cpu":
                        build_loop(out, platform, model, variant)
                    else:
                        build_recursive(out, platform, variant)
                    builds[key] = True
            if mode == "cpu":
                row.update(original_loop(out, platform, model, 1, book, folder, variant=variant))
            else:
                row.update(original_recursive(out, platform, model, 1, book, folder, variant=variant))
            row["passed"] = True
        except (KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            row.update(passed=False, error=str(error))
            failed = True
        print(platform, model, mode, variant, "pass" if row["passed"] else row["error"], flush=True)
        append(journal, row)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
