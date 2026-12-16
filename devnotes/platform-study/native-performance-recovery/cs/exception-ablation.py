"""Diagnostic-only ULSG benchmark of published schedule exception overhead."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def transform(source, phases, outputs):
    # This operation works on the exact frozen generated source, never on a model
    # or candidate schedule. Reject any unknown shape instead of guessing.
    changes = (
        (r"^private Exception\? deferredFailure; (?=private long activeMonth;)", "", 1),
        (r"(?<=;) private (?:readonly )?Exception\?(?:\[\])? error\d+(?:=new Exception\?\[\d+\])?;", "", phases),
        (r"^    deferredFailure \?\?= error\d+.*;\n", "", phases),
        (r"^    deferredFailure = null;\n", "", phases),
        (r"^    try \{ (value\d+.* = Step\d+\(.*\);) \}\n"
         r"    catch \(Exception ex\) when \(ex is ArgumentException or IndexOutOfRangeException or ArithmeticException\)\n"
         r"    \{ deferredFailure = ex; \}\n", r"    \1\n", phases),
        (r"^    error\d+.* = deferredFailure;\n", "", phases),
        (r"(?<=\{ )if \(error\d+.*? is \{ \} failure\) throw failure; ", "", outputs),
    )
    for pattern, replacement, expected in changes:
        source, count = re.subn(pattern, replacement, source, flags=re.MULTILINE)
        if count != expected:
            raise ValueError(f"Unexpected generated shape: expected {expected}, found {count} for {pattern}")
    if re.search(r"deferredFailure|\berror\d+\b|\bcatch\s*\(", source):
        raise ValueError("Unrecognised exception machinery")
    return source


def invoke(command, folder, env=None, cwd=None):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "command.json").write_text(json.dumps(list(map(str, command))) + "\n")
    started = time.monotonic()
    with (folder / "stdout.log").open("w") as out, (folder / "stderr.log").open("w") as err:
        proc = subprocess.run(command, cwd=cwd, env=env, stdout=out, stderr=err)
    (folder / "process.json").write_text(json.dumps(dict(elapsed=time.monotonic() - started, returncode=proc.returncode)) + "\n")
    proc.check_returncode()


def prepare(source, target, sdk, generated):
    target.mkdir()
    shutil.copytree(source / "driver", target / "driver")
    relative = Path("artifacts/cpu/ulsg-base-benchmark")
    artifact = target / relative
    shutil.copytree(source / relative, artifact)
    (artifact / "Generated.cs").write_text(generated)
    compiler = sdk / "sdk/10.0.405/Roslyn/bincore/csc.dll"
    references = sorted((sdk / "shared/Microsoft.NETCore.App/10.0.16").glob("*.dll"))
    references += sorted((target / "driver/bin").glob("*.dll"))
    invoke([sdk / "dotnet", compiler, "-noconfig", "-nostdlib", "-optimize+", "-deterministic",
            "-target:library", "-out:Policy.dll", *(f"-r:{path}" for path in references),
            "Formulas.cs", "Generated.cs"], target / "compile", cwd=artifact)
    identity = {field: digest(artifact / basename).upper() for field, basename in
                (("source", "Source.cs"), ("plan", "plan.json"), ("image", "Policy.dll"),
                 ("formulas", "Formulas.cs"), ("generated", "Generated.cs"))}
    (artifact / "identity.json").write_text(json.dumps(identity) + "\n")
    return identity


def verify(report, gold):
    import numpy as np

    with np.load(gold / "ulsg-base.npz") as reference:
        for field in ("ids", "flags", "values"):
            expected = reference[field]
            actual = np.fromfile(report / (field + ".bin"), dtype=expected.dtype).reshape(expected.shape)
            if not np.array_equal(actual, expected):
                raise ValueError(f"Different shipped {field}")
    if (report / "discrete.bin").stat().st_size != 0:
        raise ValueError("Timing graph computed unexpected discrete fields")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="frozen checked-candidate/build/cs")
    parser.add_argument("--out", type=Path, help="fresh diagnostic root")
    parser.add_argument("--sdk", type=Path, help="directory containing the pinned dotnet executable")
    parser.add_argument("--gold", type=Path, help="independent oracle directory")
    parser.add_argument("--pairs", type=int, default=2)
    parser.add_argument("--policies", type=int, default=9000)
    parser.add_argument("--describe", action="store_true", help="validate and count the transform without running .NET")
    args = parser.parse_args()
    source = args.source.resolve()
    frozen = source / "artifacts/cpu/ulsg-base-benchmark"
    published_identity = json.loads((frozen / "identity.json").read_text())
    for name, file in (("source", "Source.cs"), ("plan", "plan.json"), ("image", "Policy.dll"),
                       ("formulas", "Formulas.cs"), ("generated", "Generated.cs")):
        if published_identity[name].lower() != digest(frozen / file):
            raise ValueError(f"Corrupted frozen {file}")
    plan = json.loads((frozen / "plan.json").read_text())
    phases, outputs = len(plan["order"]), len(plan["outputs"])
    if phases != 94 or outputs != 15 or plan["mode"] != "scheduled":
        raise ValueError("Unexpected baseline plan")
    generated = (frozen / "Generated.cs").read_text()
    transformed = transform(generated, phases, outputs)
    facts = dict(phases=phases, outputs=outputs, original_bytes=len(generated), variant_bytes=len(transformed),
                 frozen=published_identity, disposition="diagnostic-only, speculative exceptions fail closed")
    if args.describe:
        print(json.dumps(facts, indent=2))
        return
    if args.out is None or args.pairs < 1 or args.policies < 9:
        parser.error("Provide a fresh --out, positive --pairs and --policies >= 9")
    out = args.out.resolve()
    out.mkdir()
    (out / "experiment.json").write_text(json.dumps(facts, indent=2) + "\n")
    dotnet = shutil.which("dotnet")
    if args.sdk is None and dotnet is None:
        parser.error("Set --sdk or put dotnet on PATH")
    sdk = args.sdk.resolve() if args.sdk is not None else Path(dotnet).resolve().parent
    gold = args.gold or Path(os.environ.get("POC5_HOME", ".")) / "gold"
    paths = {name: out / name for name in ("deferred", "fail-fast")}
    sources = {"deferred": generated, "fail-fast": transformed}
    for name, path in paths.items():
        facts[name] = prepare(source, path, sdk, sources[name])
        driver = path / "driver"
        env = dict(os.environ, CS_REUSE="1", CS_MODE="cpu", CS_REPORT="benchmark",
                   DOTNET_TC_QuickJitForLoops="0", DOTNET_TieredPGO="1",
                   OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        for variable in ("CS_BOOK", "CS_EDIT", "CS_CACHE", "CS_REDUCTION"):
            env.pop(variable, None)
        invoke([sdk / "dotnet", driver / "bin/Trial.dll", driver, path, "ulsg-base"], path / "checked", env)
        verify(path / "cpu/ulsg-base-benchmark", gold)
    (out / "experiment.json").write_text(json.dumps(facts, indent=2) + "\n")

    baseline_hash = None
    with (out / "timings.jsonl").open("a", buffering=1) as journal:
        for pair in range(args.pairs):
            order = tuple(paths) if pair % 2 == 0 else tuple(reversed(paths))
            for name in order:
                path = paths[name]
                driver = path / "driver"
                folder = out / f"pair-{pair + 1:02d}" / name
                total = folder / "total.bin"
                invoke([sdk / "dotnet", driver / "bin/Trial.dll", driver, path,
                        "timing", "ulsg-base", "cpu", str(args.policies), "1", total], folder, env)
                receipt, = (json.loads(row) for row in (folder / "stdout.log").read_text().splitlines())
                output = digest(total).upper()
                if receipt["image"] != facts[name]["image"] or receipt["plan"] != published_identity["plan"]:
                    raise ValueError("Executed artifact identity differs")
                if receipt["columns"] != 15 or receipt["output"] != output or receipt["flags"] != 0:
                    raise ValueError("Timing report invalid")
                if baseline_hash is None:
                    baseline_hash = output
                if baseline_hash != output:
                    raise ValueError("Timed aggregates differ between runs")
                line = dict(pair=pair + 1, arm=name, output=output, timing=receipt)
                print(json.dumps(line), file=journal)
                print(json.dumps(line), flush=True)


if __name__ == "__main__":
    main()
