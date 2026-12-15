#!/usr/bin/env python3
"""Run the interactive Julia and Codon actuarial experiments."""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PILOT = ROOT.parent / "gpu-pilot"
TOOLKIT = Path(os.environ.get("POC_TOOLKIT", ROOT.parents[3] / "modelx-benchmark-toolkit"))
JULIA_BACKEND = PILOT / "backends/julia"
CODON_BACKEND = PILOT / "backends/codon"
MODELS = {"myga": "myga", "ulsg": "unseen", "va": "va"}


def inputs(model: str) -> Path:
    return ROOT.parent / "round2" / f"{MODELS[model]}-inputs"


def julia_command(workers: int) -> list[str]:
    path = JULIA_BACKEND / ".toolchain/julia-1.13.4/bin/julia"
    return [
        os.environ.get("POC_JULIA", str(path)), "--startup-file=no",
        f"--project={JULIA_BACKEND}", "-O3", f"--threads={workers}",
    ]


def julia_env() -> dict[str, str]:
    return dict(os.environ, JULIA_DEPOT_PATH=os.environ.get(
        "JULIA_DEPOT_PATH", str(JULIA_BACKEND / ".depot")
    ))


def codon_command() -> Path:
    path = Path(os.environ.get(
        "POC_CODON", CODON_BACKEND / ".toolchain/codon-0.20.8-linux-x86_64/bin/codon",
    )).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Codon compiler missing at {path}. Set POC_CODON to the Codon executable.")
    return path


def native_source(platform: str, model: str) -> Path:
    dir_path = ROOT / platform / "models"
    return dir_path / (f"{model}.jl" if platform == "julia" else f"{model}/Projection.codon")


def load_codon_generator():
    path = TOOLKIT / "pilot/codon/tools/gen_model.py"
    if not path.is_file():
        raise ValueError(f"Missing pinned benchmark toolkit at {TOOLKIT}. Set POC_TOOLKIT.")
    spec = importlib.util.spec_from_file_location("pilot_gen_model", path)
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    return gen


def codon_recursive_source(model: str, source: str) -> str:
    gen = load_codon_generator()
    space = gen.Space("Projection")
    for node in ast.parse(source, filename=str(native_source("codon", model))).body:
        if isinstance(node, ast.FunctionDef):
            space.order.append(node.name)
            space.cells[node.name] = node
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == "_params":
                space.params = list(ast.literal_eval(node.value))
    if space.params != ["idx"]:
        raise ValueError("This prototype expects one Projection indexed by idx")
    gen.load_model = lambda _: ({"Projection": space}, {})
    os.environ["GEN_NO_CHEAP"] = "1"
    os.environ["GEN_NO_HOIST"] = "1"
    return gen.Gen(str(inputs(model)), "array", []).generate()


def codon_calls(model: str) -> str:
    data = json.loads((inputs(model) / "results.json").read_text())
    lines = ["", f"NQ = {len(data['quantities'])}",
             "def eval_calls(it: Projection, t: int, buf: Ptr[float], o: int, step: int):"]
    for i, quantity in enumerate(data["quantities"]):
        name, *arguments = data.get("calls", {}).get(quantity, [quantity])
        args = ", ".join(["t", *(f"ref_{arg}" if isinstance(arg, str) else str(arg) for arg in arguments)])
        lines.append(f"    buf[o + {i} * step] = float(it.{name}({args}))")
    lines += ["", "def series_len(it: Projection) -> int:", "    return it.proj_len()", ""]
    return "\n".join(lines)


def codon_driver() -> str:
    source = (TOOLKIT / "pilot/codon/src/myga_driver.codon").read_text()
    return source.replace("from CALLS_MODULE import *\n", "")


def verify(model: str, book: str, out: Path, precision: str = "f64") -> None:
    if precision == "f64" and book in ("shipped", "timing"):
        subprocess.run([
            sys.executable, str(inputs(model) / f"check_{MODELS[model]}.py"),
            book, str(out), str(inputs(model)),
        ], check=True)


def execute(cmd: list[str], env=None) -> float:
    start = time.perf_counter()
    subprocess.run(cmd, check=True, env=env)
    return time.perf_counter() - start


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    subs = parser.add_subparsers(dest="action", required=True)
    for name in ("demo", "optimized-demo", "recursive", "check-cells", "build", "artifact", "loop", "loop-jit", "gpu", "gpu-build", "gpu-check-cpu"):
        sub = subs.add_parser(name)
        sub.add_argument("platform", choices=("julia", "codon"))
        sub.add_argument("model", choices=MODELS)
        if name in ("recursive", "artifact", "loop", "loop-jit", "gpu"):
            sub.add_argument("--book", default="shipped")
            sub.add_argument("--workers", type=int, default=1)
        if name in ("build", "artifact", "loop", "loop-jit", "gpu", "gpu-build", "gpu-check-cpu"):
            sub.add_argument("--precision", choices=("f32", "f64"), default="f64")
        if name in ("artifact", "loop", "loop-jit", "gpu"):
            sub.add_argument("--expense-maint", type=float)
        if name == "demo":
            sub.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    args.out = args.out.resolve()
    if getattr(args, "workers", 1) < 1:
        parser.error("--workers must be positive")
    book = getattr(args, "book", "shipped")
    if book not in ("shipped", "timing"):
        number = book[6:] if args.action == "recursive" and book.startswith("timing") else book
        if not number.isdecimal() or int(number) < 1:
            parser.error("--book must be shipped, timing or a positive policy count")
        if args.action == "recursive":
            args.book = "timing" + number
    try:
        from workflow import run
        run(args)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            sys.stderr.write(error.stderr if isinstance(error.stderr, str) else error.stderr.decode(errors="replace"))
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
