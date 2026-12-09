"""Third backend for the same relationship model: lower the traced graph to Polars expressions.
One row per (scenario, policy); one collect per month. Tests the objection "why build an
engine when a dataframe engine already runs expression graphs over vectors on all cores".
Usage: python polars_backend.py N S T out.bin
"""
import sys
import time

import numpy as np
import polars as pl

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/toy")
from ref import make_inputs
from liab_model import M
from run_liab import liab_inputs


def lower(e):
    op, a = e.op, e.args
    if op == "const": return pl.lit(a[0])
    if op in ("in", "ser"): return pl.col(a[0])
    if op == "ref": return pl.col(a[0] + ("__prev" if a[1] == -1 else ""))
    x = [lower(v) for v in a]
    if op == "add": return x[0] + x[1]
    if op == "sub": return x[0] - x[1]
    if op == "mul": return x[0] * x[1]
    if op == "div": return x[0] / x[1]
    if op == "min": return pl.min_horizontal(x[0], x[1])
    if op == "max": return pl.max_horizontal(x[0], x[1])
    if op == "lt": return x[0] < x[1]
    if op == "gt": return x[0] > x[1]
    if op == "where": return pl.when(x[0]).then(x[1]).otherwise(x[2])
    if op == "sum": return x[0].sum().over("scenario")
    raise NotImplementedError(op)


def main():
    N, S, T = (int(v) for v in sys.argv[1:4])
    M.compile(outputs=["total_cf", "pv_cf"])
    rates = np.array(make_inputs(N, S, T)[5])
    cols = liab_inputs(N)
    base = {k: np.tile(v, S) for k, v in cols.items()}
    base["scenario"] = np.repeat(np.arange(S), N)
    state = sorted(M._state)
    t0 = time.perf_counter()
    lf = pl.DataFrame(base).lazy()
    for name in M._init_order:
        lf = lf.with_columns(lower(M._init[name]).cast(pl.Float64).alias(name))
    df = lf.collect().rename({n: n + "__prev" for n in state})
    keep = list(base) + sorted(set(state) | {"total_cf", "pv_cf"})
    out = np.zeros((2, S, T))
    for t in range(1, T + 1):
        lf = df.lazy().with_columns(pl.Series("rate", np.repeat(rates[:, t], N)))
        for name in M._order:
            lf = lf.with_columns(lower(M._step[name]).alias(name))
        df = lf.select(keep).collect()
        first = df.select("total_cf", "pv_cf").gather_every(N).to_numpy()
        out[0, :, t - 1], out[1, :, t - 1] = first[:, 0], first[:, 1]
        df = df.rename({n: n + "__prev" for n in state})
    dt = time.perf_counter() - t0
    print(f"liab-polars N={N} S={S} T={T} threads={pl.thread_pool_size()} compute_s={dt:.4f}")
    if len(sys.argv) > 4:
        out.tofile(sys.argv[4])


if __name__ == "__main__":
    main()
