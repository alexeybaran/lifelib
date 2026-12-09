"""Review experiment: the study's traced graph lowered to ONE fused scalar loop and compiled by
Numba, in place of the study's Rust engine. Nothing native is written or owned: the model layer
(relproj.py, unchanged) gives the graph; this file turns it into Python source (time outer,
instruments inner, every variable a local) and Numba compiles it. Sums run in index order.

Usage: python numba_backend.py N S T THREADS [engine_output.bin]
"""
import os
import sys
import time

import numpy as np
import numba
from numba import njit, prange

from graph import traced, data, compare

BIN = {"add": "+", "sub": "-", "mul": "*", "div": "/", "lt": "<", "gt": ">", "eq": "=="}


@njit(inline="always")
def fmin(x, y):
    return y if y < x else x


@njit(inline="always")
def fmax(x, y):
    return y if y > x else x


def generate(M, outputs):
    kind = {n: v.kind for n, v in M.vars.items()}
    in_kind = {n: v.kind for n, v in M.inputs.items()}

    def refs(e, insum=False, acc=None):
        acc = [] if acc is None else acc
        if e.op == "ref":
            acc.append((e.args[0], e.args[1], insum))
        for a in e.args:
            if hasattr(a, "op"):
                refs(a, insum or e.op == "sum", acc)
        return acc

    def levels(exprs, order):
        lev, sumlev = {}, {}
        for n in order:
            r = [(f, s) for f, off, s in refs(exprs[n]) if off == 0]
            if kind[n] == "vec":
                lev[n] = max([lev[f] for f, _ in r], default=0)
            else:
                sumlev[n] = max([lev[f] for f, s in r if s], default=0)
                has_sum = any(s for _, _, s in refs(exprs[n])) or "sum" in repr_ops(exprs[n])
                lev[n] = max(max([lev[f] for f, s in r if not s], default=0), sumlev[n] + 1 if has_sum else 0)
        return lev, sumlev

    def repr_ops(e):
        out = {e.op}
        for a in e.args:
            if hasattr(a, "op"):
                out |= repr_ops(a)
        return out

    state = sorted(M._state)
    lines = []

    def block(exprs, order, indent):
        lev, sumlev = levels(exprs, order)
        pad = " " * indent
        cross = {f for n in order for f, off, s in refs(exprs[n]) if off == 0 and kind[f] == "vec"
                 and (lev[f] != (sumlev[n] if s else lev[n]))}
        sums = []

        def low(e, L, owner):
            op, a = e.op, e.args
            if op == "const":
                return repr(a[0])
            if op == "in":
                return f"{a[0]}[i]" if in_kind[a[0]] == "vec" else a[0]
            if op == "ser":
                return f"{a[0]}[t]"
            if op == "ref":
                f, off = a
                if kind[f] == "scalar":
                    return f"{f}_c" if off == 0 else f"{f}_p"
                if off == -1:
                    return f"{f}_prev[i]"
                return f"{f}_c" if lev[f] == L else f"{f}_cur[i]"
            if op == "sum":
                name = f"{owner}_sum{len(sums)}"
                sums.append((name, sumlev[owner], low(a[0], sumlev[owner], owner)))
                return name
            x = [low(v, L, owner) for v in a if hasattr(v, "op")]
            if op in BIN:
                return f"({x[0]} {BIN[op]} {x[1]})"
            if op in ("min", "max"):
                return f"f{op}({x[0]}, {x[1]})"
            if op == "and":
                return f"({x[0]} and {x[1]})"
            if op == "where":
                return f"({x[1]} if {x[0]} else {x[2]})"
            if op == "modeq":
                return f"(int({x[0]}) % {a[1]} == {a[2]})"
            raise NotImplementedError(op)

        scal = {n: low(exprs[n], lev[n], n) for n in order if kind[n] == "scalar"}
        for L in range(max(lev.values(), default=0) + 1):
            for n in order:
                if kind[n] == "scalar" and lev[n] == L:
                    lines.append(f"{pad}{n}_c = {scal[n]}")
            body = []
            for n in order:
                if kind[n] == "vec" and lev[n] == L:
                    body.append(f"{n}_c = {low(exprs[n], L, n)}")
                    if n in state or n in cross:
                        body.append(f"{n}_cur[i] = {n}_c")
            here = [s for s in sums if s[1] == L]
            for name, _, ex in here:
                lines.append(f"{pad}{name} = 0.0")
                body.append(f"{name} += {ex}")
            if body:
                lines.append(f"{pad}for i in range(n):")
                lines.extend(f"{pad}    {b}" for b in body)
        return cross

    first_vec = next(n for n, k in in_kind.items() if k == "vec")
    args = list(M.inputs) + list(M.series)
    lines.append(f"def scenario(T, {', '.join(args)}, out):")
    lines.append(f"    n = {first_vec}.shape[0]")
    mark = len(lines)
    lines.append("    t = 0")
    c1 = block(M._init, M._init_order, 4)
    roll = [f"{n}_p = {n}_c" if kind[n] == "scalar" else f"{n}_prev, {n}_cur = {n}_cur, {n}_prev" for n in state]
    lines.extend("    " + r for r in roll)
    lines.append("    for t in range(1, T + 1):")
    c2 = block(M._step, M._order, 8)
    lines.extend(f"        out[{k}, t - 1] = {o}_c" for k, o in enumerate(outputs))
    lines.extend("        " + r for r in roll)
    arrays = sorted({n for n in state if kind[n] == "vec"} | c1 | c2)
    lines[mark:mark] = [f"    {n}_cur = np.zeros(n); {n}_prev = np.zeros(n)" for n in arrays]
    return "\n".join(lines) + "\n"


def main():
    N, S, T, threads = (int(x) for x in sys.argv[1:5])
    t0 = time.perf_counter()
    K = int(os.environ.get("COPIES", "0"))           # COPIES=13: the toy declared 13 times (247 variables)
    if K:
        sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/scaling")
        from bigmodel import build
        M = build(K, True)
        outs = ["total_cf_0", "pv_cf_0"]
        M.compile(outputs=outs)
    else:
        M, outs = traced(), ["total_cf", "pv_cf"]
    src = generate(M, outs)
    ns = {"np": np, "fmin": fmin, "fmax": fmax}
    exec(src, ns)
    gen_s = time.perf_counter() - t0
    scenario = njit(ns["scenario"])

    @njit(parallel=True)
    def run_all(T, av0, guar, sc0, qx, lapse0, rates, out):
        for s in prange(rates.shape[0]):
            scenario(T, av0, guar, sc0, qx, lapse0, rates[s], out[s])

    cols, rates = data(N, S, T)
    a = [cols[k] for k in M.inputs]
    numba.set_num_threads(threads)
    out = np.zeros((S, 2, T))
    t0 = time.perf_counter()
    run_all(1, *a, rates[:1], out[:1])
    jit_s = time.perf_counter() - t0
    best = 1e9
    for _ in range(3):
        t0 = time.perf_counter()
        run_all(T, *a, rates, out)
        best = min(best, time.perf_counter() - t0)
    print(f"liab-numba-fused N={N} S={S} T={T} threads={threads} compute_s={best:.4f} "
          f"ns_per_variable_value={best * 1e9 / (N * S * T * len(M.vars)):.3f} trace_and_generate_s={gen_s:.4f} jit_s={jit_s:.2f} "
          f"generated_lines={src.count(chr(10))}")
    if len(sys.argv) > 5:
        compare(np.ascontiguousarray(out.transpose(1, 0, 2)), sys.argv[5])
    if len(sys.argv) > 6:
        open(sys.argv[6], "w").write(src)


if __name__ == "__main__":
    main()
