"""Generate and run the fixed monthly loop derived from the editable model."""
from __future__ import annotations

import ast
from hashlib import sha256
import math
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import platform
import time

from lowering import schedule
from poc import (CODON_BACKEND, JULIA_BACKEND, ROOT, codon_command, execute, inputs,
                 julia_command, julia_env, native_source, verify)
from workflow import emit


CODON_HELPERS = """
def poc_float(x):
    return {real}(x)

def poc_round_n(st, a, n):
    return {round_n}(st, a, n)

def poc_div(st, a, b):
    return div_checked(st, poc_float(a), poc_float(b))

def poc_fld(st, a, b):
    if isinstance(a, int) and isinstance(b, int):
        return floordiv_i(st, a, b)
    return floordiv_f(st, poc_float(a), poc_float(b))

def poc_mod(st, a, b):
    if isinstance(a, int) and isinstance(b, int):
        return mod_i(st, a, b)
    return mod_f(st, poc_float(a), poc_float(b))

def poc_pow(st, a, b):
    if isinstance(a, int) and isinstance(b, int):
        return pow_i(st, a, b)
    return pow_f(st, poc_float(a), poc_float(b))
"""


def current_formulas(platform, model, source=None):
    if source is None:
        source = native_source(platform, model).read_text()
    if platform == "codon":
        return {node.name: ast.unparse(node) for node in ast.parse(source).body
                if isinstance(node, ast.FunctionDef)}
    process = subprocess.run(julia_command(1) + [str(ROOT / "julia/analysis.jl")],
                             input=source, text=True, capture_output=True, check=True, env=julia_env())
    return json.loads(process.stdout)


def prepared_data(model, out, expense_maint=None):
    fixture = inputs(model)
    directory = out / "inputs"
    target = directory / "data"
    target.mkdir(parents=True, exist_ok=True)
    for file in (fixture / "data").glob("*.bin"):
        link = target / file.name
        if not link.exists():
            link.symlink_to(file)
    meta = json.loads((fixture / "data.json").read_text())
    points = json.loads((fixture / "results.json").read_text())["points"]
    if expense_maint is not None and not math.isfinite(expense_maint):
        raise ValueError("expense_maint must be finite")
    if expense_maint is None:
        refs = json.loads((fixture / "refs.json").read_text())["refs"]
        expense_maint = float.fromhex(refs["expense_maint"]["value"])
    (target / "expense_maint.bin").write_bytes(struct.pack("<d", expense_maint) * points)
    meta["expense_maint"] = {"kind": "array", "dtype": "float64", "shape": [points]}
    (directory / "data.json").write_text(json.dumps(meta))
    return directory


def codon_generator(directory):
    build = directory / "tools"
    build.mkdir(parents=True, exist_ok=True)
    generator = build / "gen"
    driver = CODON_BACKEND / "gen.codon"
    if not generator.exists() or generator.stat().st_mtime < driver.stat().st_mtime:
        # The existing generator supplies the state layout and loop. Accept an
        # in-memory schedule over stdin and return source through stdout.
        src = driver.read_text()
        src = src[:src.index("\ndef main():")] + '''
if len(sys.argv) != 2:
    raise ValueError("expected a precision argument")
schedule = json.loads(sys.stdin.read())
generator = Gen(schedule, sys.argv[1], "codon", double_set(schedule))
print(generator.generate())
'''
        path = build / "gen.codon"
        path.write_text(src)
        timer = execute([str(codon_command()), "build", "-release", "-exe", "-o",
                         str(generator), str(path)])
        emit(dict(step="compile_generator", elapsed_s=timer))
    return generator


def generate_codon(sched, precision, out):
    gen = codon_generator(out.parents[1])
    start = time.perf_counter()
    code = subprocess.run([str(gen), precision], input=json.dumps(sched),
                          capture_output=True, text=True, check=True).stdout
    helper_code = CODON_HELPERS.format(real="float32" if precision == "f32" else "float",
                                       round_n="round_nf" if precision == "f32" else "round_n")
    code = code.replace("from rt import *", "from rt import *\n" + helper_code, 1)
    return code, time.perf_counter() - start


def jit_codon(sched, precision, out, data, book, workers, reps):
    from codon.jit_session import JIT
    from workflow import quote

    generated, seconds = generate_codon(sched, precision, out)
    emit(dict(step="generate", elapsed_s=seconds))
    runtime = (CODON_BACKEND / "rt.codon").read_text()
    model = generated.replace("from rt import *", "")
    driver = (CODON_BACKEND / "loop.codon").read_text().replace("from GENMOD import *", "")
    begin = driver.index("def main():")
    body = driver.index("    load_data(inputs)", begin)
    driver = (driver[:begin] + "def project_book(inputs: str, book: str, W: int, out: str, reps: int):\n"
              + driver[body:]).removesuffix("\nmain()\n")
    with JIT(codon_command(), ROOT / "codon/live_loop.codon") as jit:
        load_s = jit.execute(runtime + "\n" + model + "\n" + driver)
        start = time.perf_counter()
        call = f"project_book({quote(str(data))}, {quote(book)}, {workers}, {quote(str(out))}, {int(reps)})"
        jit_s = jit.execute(call)
        emit(dict(step="jit_call", model_registration_s=load_s, compile_and_run_s=jit_s,
                  invoke_wall_s=time.perf_counter() - start))


def build_codon(sched, precision, out):
    generated, seconds = generate_codon(sched, precision, out)
    emit(dict(step="generate", elapsed_s=seconds))
    model_path = out / "genmodel.codon"
    model_path.write_text(generated)
    shutil.copyfile(CODON_BACKEND / "rt.codon", out / "rt.codon")
    source = (CODON_BACKEND / "loop.codon").read_text().replace("GENMOD", "genmodel")
    path = out / "loop.codon"
    path.write_text(source)
    binary = out / "loop"
    timer = execute([str(codon_command()), "build", "-release", "-exe", "-o",
                     str(binary), str(path)])
    emit(dict(step="aot_build", elapsed_s=timer, artifact_bytes=binary.stat().st_size))
    return binary


def save_build_manifest(out, args, source):
    compiler = julia_command(1)[0] if args.platform == "julia" else str(codon_command())
    version = subprocess.run([compiler, "--version"], text=True, capture_output=True, check=True).stdout.strip()
    manifest = {
        "platform": args.platform, "model": args.model, "precision": args.precision,
        "source_sha256": sha256(source.encode()).hexdigest(),
        "toolchain": compiler, "toolchain_version": version, "machine": platform.machine(),
        "compiler_flags": ["-O3"] if args.platform == "julia" else ["-release", "-exe"],
        "pilot_options": {key: os.environ[key] for key in
                          ("PILOT_GEN_INLINE", "PILOT_F32_REDUCE", "PILOT_ROUND_F64") if key in os.environ},
    }
    if args.platform == "codon":
        manifest["binary_sha256"] = sha256((out / "loop").read_bytes()).hexdigest()
    (out / "artifact.json").write_text(json.dumps(manifest, indent=2) + "\n")


def run(args, product_dir):
    out = product_dir / args.precision
    out.mkdir(parents=True, exist_ok=True)
    data = prepared_data(args.model, out, getattr(args, "expense_maint", None))
    if args.action == "artifact" and not (out / "artifact.json").is_file():
        raise ValueError(f"No production artifact in {out}. Build the model first.")
    if args.action != "artifact":
        start = time.perf_counter()
        source = native_source(args.platform, args.model).read_text()
        formulas = current_formulas(args.platform, args.model, source)
        capture_s = time.perf_counter() - start
        sched, times = schedule(args.model, formulas)
        emit(dict(step="analyze", capture_s=capture_s, **times))
        metadata = dict(inputs=sched["inputs"], check=sched["check"], quantities=sched["quantities"],
                        month={"cells": [{"name": c["name"], "type": c["type"]}
                                         for c in sched["month"]["cells"]]})
        (out / "schedule-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    book = getattr(args, "book", "shipped")
    workers = getattr(args, "workers", 1)
    reps = os.environ.get("PILOT_REPS", "3")
    if args.action == "gpu-check-cpu":
        if args.platform != "codon":
            raise ValueError("The direct device layout check is available for Codon")
        from codon_gpu import check_device_layout
        emit(check_device_layout(sched, args.precision, out, data, generate_codon))
        verify(args.model, "shipped", out, args.precision)
        return
    if args.platform == "codon" and args.action in ("gpu", "gpu-build"):
        from codon_gpu import build_native_gpu
        binary, metrics = build_native_gpu(sched, args.precision, out, generate_codon)
        emit(dict(step="gpu_build", **metrics))
        if args.action == "gpu-build":
            return
        from ctypes import CDLL
        driver = os.environ.get("CODON_CUDA", "libcuda.so.1")
        try:
            CDLL(driver)
        except OSError as error:
            raise RuntimeError(f"Native GPU execution requires the NVIDIA driver ({error})") from None
        elapsed = execute([str(binary), str(data), book, str(out), reps], dict(os.environ, CODON_CUDA=driver))
        emit(dict(step="process", elapsed_s=elapsed))
        if getattr(args, "expense_maint", None) is None:
            verify(args.model, book, out, args.precision)
        return
    if args.platform == "codon" and args.action == "loop-jit":
        jit_codon(sched, args.precision, out, data, book, workers, reps)
    elif args.platform == "codon":
        binary = out / "loop"
        if args.action != "artifact":
            binary = build_codon(sched, args.precision, out)
            save_build_manifest(out, args, source)
        else:
            manifest = json.loads((out / "artifact.json").read_text())
            if sha256(binary.read_bytes()).hexdigest() != manifest["binary_sha256"]:
                raise ValueError(f"{binary} differs from its build manifest. Rebuild the model.")
        if args.action == "build":
            return
        elapsed = execute([str(binary), str(data), book, str(workers), str(out), reps])
        emit(dict(step="process", elapsed_s=elapsed))
    else:
        cmd = julia_command(workers) + [
            str(ROOT / "julia/loop.jl"), str(JULIA_BACKEND), str(out), str(data),
            args.precision, book, str(workers), str(out),
            "generate" if args.action == "build" else args.action,
        ]
        if args.action == "artifact":
            cmd[1:1] = ["--compiled-modules=existing", "--pkgimages=existing"]
        start = time.perf_counter()
        subprocess.run(cmd, input=json.dumps(sched) if args.action != "artifact" else "",
                       text=True, check=True, env=julia_env())
        emit(dict(step="process", elapsed_s=time.perf_counter() - start))
        if args.action == "build":
            save_build_manifest(out, args, source)
            return
        if args.action == "gpu-build":
            return
    if getattr(args, "expense_maint", None) is None:
        verify(args.model, book, out, args.precision)


def session_command(model, out, data):
    return julia_command(1) + [
        str(ROOT / "julia/loop.jl"), str(JULIA_BACKEND), str(out), str(data), "f64",
        "shipped", "1", str(out), "session",
    ]


def optimized_demo(args, base):
    """Check all shipped values after assumption and formula changes."""
    from contextlib import ExitStack
    import numpy as np
    from workflow import edit_formula

    out = base / "optimized-demo"
    out.mkdir(exist_ok=True)
    data = prepared_data(args.model, out)
    original = native_source(args.platform, args.model).read_text()
    fixture = json.loads((inputs(args.model) / "results.json").read_text())
    refs = json.loads((inputs(args.model) / "refs.json").read_text())["refs"]
    assumption = float.fromhex(refs["expense_maint"]["value"])
    shape = fixture["points"], len(fixture["quantities"]), fixture["T"]
    cf = fixture["quantities"].index("net_cf")
    expense = fixture["quantities"].index("expenses")
    premium = fixture["quantities"].index("premiums")
    results = {}
    schedules = {}

    with ExitStack() as stack:
        if args.platform == "julia":
            env = julia_env()
            env.setdefault("PILOT_GEN_INLINE", "auto")
            process = stack.enter_context(subprocess.Popen(
                session_command(args.model, out, data), env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
            ))
            stack.callback(process.stdin.close)
        for label, src, value in (
            ("initial", original, assumption),
            ("assumption", original, assumption * 1.1),
            ("arithmetic_edit", edit_formula(args.platform, original, False), assumption),
            ("dependency_edit", edit_formula(args.platform, original, True), assumption),
            ("restored", original, assumption),
        ):
            start = time.perf_counter()
            revision = sha256(src.encode()).hexdigest()
            prepared_data(args.model, out, value)
            cached_analysis = revision in schedules
            if not cached_analysis:
                schedules[revision], timings = schedule(args.model, current_formulas(args.platform, args.model, src))
                emit(dict(step="analyze", revision=revision, **timings))
            sched = schedules[revision]
            if args.platform == "julia":
                process.stdin.write(json.dumps(dict(revision=revision, schedule=sched)) + "\n")
                process.stdin.flush()
                line = process.stdout.readline()
                if not line:
                    raise RuntimeError(f"Julia loop session stopped (exit {process.poll()})")
                metrics = json.loads(line)
                if "error" in metrics:
                    raise RuntimeError(metrics["error"])
                emit(metrics)
            else:
                revision_dir = out / revision
                revision_dir.mkdir(exist_ok=True)
                binary = revision_dir / "loop"
                if not cached_analysis:
                    binary = build_codon(sched, "f64", revision_dir)
                execute([str(binary), str(data), "shipped", "1", str(out), "3"])
            path = out / sched["check"]["shipped_out"]
            observed = np.fromfile(path, dtype="<f8").reshape(shape)
            if label == "initial":
                verify(args.model, "shipped", out)
                expected = observed
            else:
                baseline = results["initial"]
                expected = baseline.copy()
                if label == "assumption":
                    # The expense assumptions only feed expenses and net cash flow.
                    expected[:, expense] = observed[:, expense]
                    expected[:, cf] += baseline[:, expense] - observed[:, expense]
                    if np.array_equal(expected[:, expense], baseline[:, expense]):
                        raise RuntimeError("The assumption edit did not change expenses")
                elif label in ("arithmetic_edit", "dependency_edit"):
                    delta = baseline[:, expense] * 0.01
                    if label == "dependency_edit":
                        delta += baseline[:, premium] * 0.001
                    expected[:, expense] += delta
                    expected[:, cf] -= delta
                np.testing.assert_allclose(observed, expected, rtol=1e-10, atol=1e-6)
            results[label] = observed
            emit(dict(step=label, elapsed_s=time.perf_counter() - start, revision=revision,
                      reused_analysis=cached_analysis, checked_values=observed.size))
