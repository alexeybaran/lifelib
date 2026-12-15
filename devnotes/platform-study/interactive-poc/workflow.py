"""Lifecycle commands and correctness gates for the PoC."""
from __future__ import annotations

import ast
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from codon.jit_session import JIT
from poc import (CODON_BACKEND, JULIA_BACKEND, MODELS, ROOT, TOOLKIT, codon_calls,
                 codon_command, codon_driver, codon_recursive_source, execute, inputs,
                 julia_command, julia_env, native_source, verify)


def julia_session_command(model, workers=1):
    return julia_command(workers) + [
        str(ROOT / "julia/session.jl"), str(TOOLKIT), str(native_source("julia", model)),
        str(inputs(model)), MODELS[model],
    ]


def quote(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def emit(result):
    print(json.dumps(result), flush=True)


def edit_formula(platform, source, dependency):
    if platform == "codon":
        formula = next(node for node in ast.parse(source).body
                       if isinstance(node, ast.FunctionDef) and node.name == "expenses")
        start = next(node.lineno for node in formula.body if not isinstance(node, ast.Expr))
        lines = source.splitlines(keepends=True)
        for node in sorted(
            (n for n in ast.walk(formula) if isinstance(n, ast.Return) and n.lineno >= start
             and not (isinstance(n.value, ast.Constant) and n.value.value == 0)),
            key=lambda n: n.lineno, reverse=True,
        ):
            expression = ast.unparse(node.value)
            changed = f"({expression}) * 1.01"
            if dependency:
                changed += " + premiums(t) * 0.001"
            indent = " " * node.col_offset
            lines[node.lineno - 1:node.end_lineno] = [f"{indent}return {changed}\n"]
        return "".join(lines)
    lines = source.splitlines(keepends=True)
    in_cell = False
    for i, line in enumerate(lines):
        if line.startswith("    @cell "):
            in_cell = "function expenses(" in line
        if in_cell and line.lstrip().startswith("return ") and line.strip() != "return 0.0":
            changed = f"({line.strip()[7:]}) * 1.01"
            if dependency:
                changed += " + premiums(t) * 0.001"
            lines[i] = f"{line.split('return', 1)[0]}return {changed}\n"
            return "".join(lines)
    raise ValueError("Could not find the Julia expenses return")


@contextmanager
def julia_session(model):
    with subprocess.Popen(julia_session_command(model) + ["interactive"], env=julia_env(),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        def receive():
            line = process.stdout.readline()
            if not line:
                raise RuntimeError(f"Julia session stopped, exit status {process.poll()}")
            response = json.loads(line)
            if "error" in response:
                raise RuntimeError(response["error"])
            return response

        def request(command, **payload):
            process.stdin.write(json.dumps(dict(command=command, **payload)) + "\n")
            process.stdin.flush()
            return receive()

        try:
            yield receive(), request
        finally:
            process.stdin.close()


@contextmanager
def codon_session(model, source):
    import signal

    src = TOOLKIT / "pilot/codon/src"
    fixture = str(inputs(model))
    start = time.perf_counter()
    debug = os.environ.get("POC_CODON_DEBUG_JIT", "1") != "0"
    with JIT(codon_command(), src / "interactive.codon", debug=debug) as jit:
        interrupt_handler = signal.getsignal(signal.SIGINT)
        try:
            jit.execute("from internal.python import setup_decorator\nsetup_decorator()")
        finally:
            signal.signal(signal.SIGINT, interrupt_handler)
        jit.execute((src / "pio.codon").read_text())
        jit.execute((src / "mrt.codon").read_text().replace("from pio import *", ""))
        original = float.fromhex(json.loads((inputs(model) / "refs.json").read_text())
                                 ["refs"]["expense_maint"]["value"])
        assumption = original
        version = 0

        def register(text):
            nonlocal version
            version += 1
            dispatch = f"poc_dispatch_{version}"
            generated = codon_recursive_source(model, text)
            generated = generated.replace("from pio import *", "").replace("from mrt import *", "")
            generated += f"""
def {dispatch}(command: int, inputs: str, policy: int, cell: str, args: list[int], value: float) -> float:
    if command == 0:
        return get_Projection(0, policy).call_cell(cell, args)
    if command == 1:
        load_refs(inputs)
        load_data(inputs)
    set_ref_expense_maint(value)
    reset_items(1)
    return 0.0
"""
            registration_s = jit.execute(generated)
            return dispatch, registration_s

        def invoke(command, policy=0, cell="", args=None):
            signature = ["int", "str", "int", "str", "list[int]", "float"]
            return jit.call(dispatch, signature, command, fixture, policy, cell, args or [], assumption)

        dispatch, loaded = register(source)
        load_start = time.perf_counter()
        invoke(1)
        load_inputs = time.perf_counter() - load_start

        def request(command, **payload):
            nonlocal assumption, dispatch
            start = time.perf_counter()
            result = {}
            if command == "cell":
                result["value"] = invoke(0, int(payload["policy"]), payload["cell"],
                                         [int(x) for x in payload["args"]])
            elif command in ("assumption", "reset"):
                value = float(payload["value"]) if command == "assumption" else original
                if not math.isfinite(value):
                    raise ValueError("Assumptions must be finite")
                assumption = value
                invoke(2)
            elif command == "reload":
                dispatch, result["register_s"] = register(payload["source"])
                invoke(1)
            else:
                raise ValueError(f"Unknown session command {command}")
            result["elapsed_s"] = time.perf_counter() - start
            return result
        yield ({"model_loading_s": loaded, "initial_compile_and_data_loading_s": load_inputs,
                "load_total_s": time.perf_counter() - start, "expense_maint": original, "debug": debug}, request)


def demo(args, out):
    model, platform = args.model, args.platform
    source_path = native_source(platform, model)
    original = source_path.read_text()
    session = (julia_session(model) if platform == "julia" else codon_session(model, original))
    with session as (info, request):
        emit(dict(step="load", **info))
        if args.interactive:
            print("Enter JSON commands: cell, assumption, reload or reset. Ctrl-D exits.", file=sys.stderr)
            for line in sys.stdin:
                payload = json.loads(line)
                command = payload.pop("command")
                if command == "reload":
                    payload["source"] = source_path.read_text()
                emit(request(command, **payload))
            return

        import numpy as np
        spec = json.loads((inputs(model) / "results.json").read_text())
        names = spec["quantities"]
        samples = np.fromfile(inputs(model) / "results_shipped.bin", dtype="<f8").reshape(
            spec["points"], len(names), spec["T"])
        scores = np.abs(samples[:, names.index("expenses"), :] * samples[:, names.index("premiums"), :])
        policy, month = (int(i) for i in np.unravel_index(scores.argmax(), scores.shape))
        emit(dict(step="select_cell_sample", policy=policy, month=month))

        def query(name, step):
            result = request("cell", policy=policy, cell=name, args=[month])
            emit(dict(step=step, cell=name, **result))
            return result["value"]

        net = query("net_cf", "initial_query")
        query("net_cf", "repeat_query")
        expenses = query("expenses", "original_expenses")
        premium = query("premiums", "original_premiums")
        emit(dict(step="assumption_edit", **request("assumption", value=info["expense_maint"] * 1.1)))
        new_net = query("net_cf", "assumption_query")
        new_expenses = query("expenses", "assumption_expenses")
        if new_expenses == expenses or not math.isclose(new_net - net, expenses - new_expenses, abs_tol=1e-8):
            raise RuntimeError("Assumption change did not propagate into net cash flow")
        request("reset")
        for changed_dependency in (False, True):
            changed = edit_formula(platform, original, changed_dependency)
            emit(dict(step="formula_edit", changed_dependency=changed_dependency,
                      **request("reload", source=changed)))
            actual = query("net_cf", "edited_query")
            expected = net - expenses * 0.01 - (premium * 0.001 if changed_dependency else 0)
            if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-8):
                raise RuntimeError(f"Formula edit produced {actual}, expected {expected}")
        request("reload", source=original)
        if query("net_cf", "restored_query") != net:
            raise RuntimeError("Restored formula did not reproduce the original value")


def codon_build_recursive(model, out, *, check_mode=False):
    source = native_source("codon", model).read_text()
    source_path = out / "recursive.codon"
    if check_mode:
        driver = ("\nimport sys\n" + (ROOT / "codon/check_cells.codon").read_text()
                  + "\ncheck_cells(sys.argv[1])\n")
    else:
        driver = codon_calls(model) + codon_driver()
    source_path.write_text(codon_recursive_source(model, source) + driver)
    src = TOOLKIT / "pilot/codon/src"
    for name in ("pio.codon", "mrt.codon"):
        (out / name).write_bytes((src / name).read_bytes())
    executable = out / "recursive"
    timer = execute([str(codon_command()), "build", "-release", "-exe", "-o",
                     str(executable), str(source_path)])
    emit(dict(step="compile_recursive", elapsed_s=timer, artifact_bytes=executable.stat().st_size))
    return executable


def recursive(args, out):
    model = args.model
    book = args.book
    if book == "timing":
        n = json.loads((inputs(model) / "results.json").read_text())["timing_policies"]
        book = f"timing{n}"
    if args.platform == "julia":
        command = julia_session_command(model, args.workers) + [
            "recursive", str(out), book, str(args.workers),
        ]
        elapsed = execute(command, julia_env())
        metrics = json.loads((out / f"timing_{MODELS[model]}.json").read_text())
    else:
        executable = codon_build_recursive(model, out)
        elapsed = execute([str(executable), str(inputs(model)), str(out), book, str(args.workers)],
                          dict(os.environ, PILOT_TASK=MODELS[model], OMP_STACKSIZE="256M"))
        metrics = json.loads((out / "timing.part.json").read_text())
    metrics["process_s"] = elapsed
    (out / f"timing_{MODELS[model]}.json").write_text(json.dumps(metrics, indent=2) + "\n")
    emit(metrics)
    verify(model, args.book, out)


def check_cells(args, out):
    if args.platform == "codon":
        binary = codon_build_recursive(args.model, out, check_mode=True)
        execute([str(binary), str(inputs(args.model))])
        return
    tool = TOOLKIT / "pilot/julia/src/cellcheck.jl"
    process = subprocess.run(julia_command(1) + [
        str(tool), str(inputs(args.model)), str(native_source("julia", args.model)),
    ], env=julia_env(), stdout=subprocess.PIPE, text=True, check=True)
    print(process.stdout, end="")
    import re
    match = re.search(r"Projection: (\d+) equal, (\d+) different, (\d+) errors", process.stdout)
    if not match or int(match[2]) or int(match[3]):
        raise RuntimeError("At least one Julia intermediate cell differs from the reference")


def run(args):
    out = args.out / args.platform / args.model
    out.mkdir(parents=True, exist_ok=True)
    if args.action == "demo":
        demo(args, out)
    elif args.action == "recursive":
        recursive(args, out)
    elif args.action == "check-cells":
        check_cells(args, out)
    elif args.action == "optimized-demo":
        from optimized import optimized_demo
        optimized_demo(args, out)
    else:
        from optimized import run as run_optimized
        run_optimized(args, out)
