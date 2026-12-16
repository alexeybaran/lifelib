"""Fresh-process MYGA-transfer pairs using the pinned candidate workers."""

import argparse
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent / "native-performance-recovery"))
import bench

P5 = bench.HERE
from controls import PRODUCTS, append, digest, verify_values

SEED = json.loads((HERE / "freeze.json").read_text())["seed"]


def summary(pairs):
    a = np.array([[row["seconds"] for row in (pair["cs"], pair["jl"])] for pair in pairs])
    sample = np.random.default_rng(SEED).integers(len(a), size=(10000, len(a)))
    medians = np.median(a[sample], axis=1)
    ratios = medians[:, 0] / medians[:, 1]
    result = dict(n=len(a), cs_over_jl_seconds=np.median(a[:, 0]) / np.median(a[:, 1]),
                  paired95=np.quantile(ratios, [.025, .975]).tolist())
    for col, language in enumerate(("cs", "jl")):
        result[language] = dict(seconds=np.quantile(a[:, col], [0, .25, .5, .75, 1]).tolist(),
                                policies_s=pairs[0][language]["policies"] / np.median(a[:, col]))
    for key, subset in (("first_half", a[:len(a)//2]), ("second_half", a[len(a)//2:]),
                        ("cs_first", a[[p["order"][0] == "cs" for p in pairs]]),
                        ("jl_first", a[[p["order"][0] == "jl" for p in pairs]])):
        result[key] = np.median(subset[:, 0] / subset[:, 1]) if len(subset) else None
    return result


def run(out, mode, workers, args):
    bench.HERE = P5
    count = 14 if mode == "recursive" else 11200
    # In this child only. P5's oracle and both launchers consult this same registry.
    PRODUCTS["myga"] = (count, "myga", "myga-transfer", 16)
    cells = {lang: (lang, mode, "myga", workers, "base") for lang in ("cs", "jl")}
    orders = [("cs", "jl"), ("jl", "cs")] * (10 if args.confirm else 3)
    random.Random(SEED + int(args.confirm)).shuffle(orders)
    folder = out / "paired" / ("confirm" if args.confirm else "screen") / f"{mode}-w{workers}"
    folder.mkdir(parents=True, exist_ok=True)
    driver = out / "native/cs/driver"
    if not (driver / "bin/Trial.dll").exists():
        raise FileNotFoundError(driver)
    gold = out / "gold/myga-transfer.npz"
    manifest = dict(host=bench.host_identity(), gold=digest(gold), seed=SEED, harness=digest(Path(__file__)),
                    sources={lang: bench.source_identity(lang) for lang in cells},
                    driver={str(p.relative_to(driver)): digest(p) for p in sorted(driver.rglob("*")) if p.is_file()})
    with tempfile.TemporaryDirectory(dir=out / "tmp") as tmp:
        subprocess.run(["bash", HERE / "jl/stage.sh", tmp], check=True)
        bench.HERE = Path(tmp) / P5.name
        (bench.HERE / "cs").symlink_to(P5 / "cs")
        main = bench.HERE / "jl/main.jl"
        source = main.read_text()
        marker = "    planner = mode =="
        if source.count(marker) != 1:
            raise ValueError("Julia identity source changed")
        # @inbounds macro line markers survive remove_linenums!. Retain file
        # and line, removing only the fresh stage path in this source comment.
        normalize = '    native = replace(native, "#= $(pwd())/loop.jl:" => "#= loop.jl:")\n'
        main.write_text(source.replace(marker, normalize + marker))
        manifest["julia_stage"] = digest(HERE / "jl/stage.sh")
        manifest["julia_main"] = digest(bench.HERE / "jl/main.jl")
        measure(out, folder, args, cells, orders, count, driver, gold, mode, workers, manifest)


def measure(out, folder, args, cells, orders, count, driver, gold, mode, workers, manifest):
    identity = folder / "manifest.json"
    if identity.exists():
        if not args.resume or manifest != json.loads(identity.read_text()):
            raise ValueError(f"Existing or changed run at {folder}")
    else:
        identity.write_text(json.dumps(manifest, sort_keys=True))
    for language, cell in cells.items():
        validation = folder / language
        validation.mkdir(exist_ok=True)
        proof = validation / "checked.json"
        if proof.exists():
            continue
        if language == "cs":
            link = validation / "build/cs/driver"
            link.parent.mkdir(parents=True, exist_ok=True)
            if not link.exists():
                link.symlink_to(driver)
            os.environ["CS_REUSE_DRIVER"] = str(driver)
        checked = bench.prepare_candidate(out, cell, validation, False)
        proof.write_text(json.dumps(checked))
    journal = folder / "pairs.jsonl"
    pairs = list(bench.read_rows(journal)) if journal.exists() else []
    with np.load(gold) as reference:
        for i, row in enumerate(pairs):
            if row["pair"] != i or tuple(row["order"]) != orders[i] or row["manifest"] != digest(identity):
                raise ValueError("invalid or duplicate pair")
            for lang in cells:
                total = folder / str(i) / lang / "totals.bin"
                checked = verify_values(total, reference["values"], count)
                if checked["output_sha256"] != row[lang]["output_sha256"]:
                    raise ValueError("changed aggregate")
    limit = min(len(orders), len(pairs) + args.max_new_pairs)
    for i in range(len(pairs), limit):
        row = dict(pair=i, order=orders[i], manifest=digest(identity), mode=mode, workers=workers)
        for lang in orders[i]:
            row[lang] = bench.candidate(out, cells[lang], folder / str(i) / lang, folder / lang)
        append(journal, row)
        pairs.append(row)
    if len(pairs) != len(orders):
        raise SystemExit(f"Incomplete {journal} ({len(pairs)}/{len(orders)})")
    print(json.dumps(dict(mode=mode, workers=workers, **summary(pairs))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=[1, 4], action="append")
    parser.add_argument("--mode", choices=["cpu", "recursive"], default="cpu")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-new-pairs", type=int, default=20)
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "tmp").mkdir(exist_ok=True)
    for key in list(os.environ):
        if key.startswith(("CS_", "POC5_JULIA_")):
            del os.environ[key]
    os.environ.update(OPENBLAS_NUM_THREADS="1", PILOT_CPU_SORT="0",
                      POC5_JULIA_SCRATCH=str(out / "tmp"))
    with bench.processor_lock(out):
        for workers in args.workers or ([1] if args.mode == "recursive" else [1, 4]):
            run(out, args.mode, workers, args)
