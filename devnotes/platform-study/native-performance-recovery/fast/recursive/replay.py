"""Build native expense edits into the pinned, tuned VA recursive drivers."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
POC5 = HERE.parents[1]
sys.path.insert(0, str(POC5))
from controls import STUDY, PINS, append, digest, invoke, julia_inputs, oracle, toolkit, verify_values


def stage_book(folder, policies):
    raw = STUDY / "round2/va-inputs"
    folder.mkdir(exist_ok=True)
    for name in ("data", "data.json", "refs.json"):
        candidate = folder / name
        if not candidate.is_symlink():
            candidate.symlink_to(raw / name, target_is_directory=name == "data")
    report = json.loads((raw / "results.json").read_text())
    outputs = ["lapse_wd_factor", "bonus_pp"]
    report["quantities"].extend(outputs)
    report["calls"].update({name: [name] for name in outputs})
    report["timing_policies"] = policies
    (folder / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return folder


def build(args, folder, tree, env):
    if args.language == "cs":
        path = "pilot/dotnet/src/Models/Va/VaTuned.g.cs"
    else:
        path = "pilot/julia/model/va.jl"
    stock = folder / Path(path).name
    with stock.open("wb") as stream:
        subprocess.run(["git", "-C", os.environ["KIT"], "show", f"{PINS['KIT_REVISION']}:{path}"], stdout=stream, check=True)
    overlay = tree / path
    if args.language == "cs":
        authored = POC5 / "cs/models/va.cs"
        edited = args.source.resolve() if args.source else folder / "authored-edit.cs"
        if not args.source:
            patch = POC5 / "fast/cs/model" / f"{args.revision}.patch"
            invoke(["patch", "--quiet", "--output", edited, authored, patch], folder / "author", env=env)
        project = HERE / "cs/Overlay.csproj"
        artifacts = folder / "overlay-artifacts"
        invoke(["dotnet", "build", project, "-c", "Release", "--artifacts-path", artifacts, "--disable-build-servers"], folder / "tool", env=env)
        tool = artifacts / "bin/Overlay/release/Overlay.dll"
        invoke(["dotnet", tool, stock, authored, edited, overlay], folder / "rewrite", env=env)
        pilot = tree / "pilot/dotnet"
        invoke(["dotnet", "build", pilot / "src/Pilot/Pilot.csproj", "-c", "Release", "--disable-build-servers"],
               folder / "build", env=env, cwd=pilot)
    else:
        source = STUDY / "native-study/julia/models/va.jl"
        edited = args.source.resolve() if args.source else POC5 / f"fast/jl/models/{args.revision}.jl"
        invoke(["julia", "--startup-file=no", HERE / "overlay.jl", stock, source, edited, overlay], folder / "rewrite", env=env)
    return stock, overlay


def run(args):
    out = args.out.resolve()
    folder = out / "fast/recursive" / args.language / args.revision
    folder.mkdir(parents=True, exist_ok=True)
    receipts = out / "receipts"
    receipts.mkdir(exist_ok=True)
    book = stage_book(folder / "book", args.policies)
    tree = toolkit(folder)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("PILOT_", "POC4_GOLD", "POC5_GOLD"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS=str(args.workers))
    stock, overlay = build(args, folder, tree, env)
    attempt = folder / "runs" / f"{args.book}-w{args.workers}-{time.time_ns()}"
    destination = attempt / "output"
    destination.mkdir(parents=True, exist_ok=True)
    label = "shipped" if args.book == "shipped" else f"timing{args.policies}"
    if args.language == "cs":
        pilot = tree / "pilot/dotnet"
        spec = attempt / "spec.json"
        subprocess.run([sys.executable, pilot / "gen/make_spec.py", "va", book / "results.json", spec], check=True)
        env.pop("DOTNET_TieredCompilation", None)
        env.update(PILOT_VARIANT="tuned-pgo", DOTNET_gcServer="1", PILOT_VA_SPEC=str(spec))
        binary = pilot / "src/Pilot/bin/Release/net10.0/Pilot.dll"
        command = ["dotnet", binary, "va", book, destination, label, str(args.workers)]
        identity = digest(binary)
    else:
        pilot = tree / "pilot/julia"
        inputs, unused = julia_inputs(book, overlay, attempt / "inputs")
        if unused:
            (attempt / "unused-reference-placeholders.json").write_text(json.dumps(unused, indent=2) + "\n")
        env["PILOT_VA_INPUTS"] = str(inputs)
        command = ["julia", "--startup-file=no", f"--threads={args.workers}", "-O3", f"--project={pilot}",
                   pilot / "src/va_main.jl", inputs, destination, label, str(args.workers)]
        identity = digest(overlay)
    journal = receipts / "fast-recursive.jsonl"
    if args.book == "timing":
        earlier = [json.loads(line) for line in journal.read_text().splitlines()] if journal.exists() else []
        if not any(row["language"] == args.language and row["revision"] == args.revision and row["book"] == "shipped"
                   and row["artifact_sha256"] == identity for row in earlier):
            raise ValueError("Run the shipped check against this generated artifact before timing")
    process = invoke(command, attempt, env=env)
    worker = json.loads((destination / "timing_va.json").read_text())
    if worker["book"] != label or worker["threads"] != args.workers or worker["warm_run_s"] <= 0:
        raise ValueError(f"Unexpected tuned driver timing receipt: {worker}")
    output = destination / ("va_results.bin" if args.book == "shipped" else "va_totals.bin")
    expected, _, case = oracle(out, "va", args.revision, 22)
    checked = verify_values(output, expected, None if args.book == "shipped" else args.policies)
    result = dict(language=args.language, revision=args.revision, case=case, book=args.book, workers=args.workers,
                  original_source_sha256=digest(stock), generated_source_sha256=digest(overlay), artifact_sha256=identity,
                  scope="prepared recursive driver with a native expense-region overlay", report="22 continuous fields",
                  process=process, worker=worker, **checked)
    append(journal, result)
    print(json.dumps(result, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=("cs", "jl"), required=True)
    parser.add_argument("--revision", choices=("amount2", "new1"), required=True)
    parser.add_argument("--source", type=Path, help="optional native but compatible model edit for this oracle case")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--book", choices=("shipped", "timing"), default="shipped")
    parser.add_argument("--workers", type=int, choices=(1, 4), default=1)
    parser.add_argument("--policies", type=int, default=6647)
    args = parser.parse_args()
    if args.policies <= 0:
        parser.error("--policies must be positive")
    run(args)


if __name__ == "__main__":
    main()
