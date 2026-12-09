"""Review experiment: the study's traced graph lowered to JAX (XLA), in place of the study's Rust
engine: one lax.scan over months, arrays over policies, vmap over scenarios, float64.
The study measured JAX only on the bond toy (hand-written, padded gathers) and reported that it
"gained nothing from four cores". Here the jitted function is also called from THREADS Python
threads, each on a slice of the scenarios (XLA releases the interpreter lock while it runs).
Sums use jnp.sum, whose order XLA chooses, so last-digit differences from the engine are expected.
Usage: python jax_backend.py N S T THREADS [engine_output.bin]
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import jax

jax.config.update("jax_enable_x64", True)
import jax.numpy as jnp
import numpy as np
from jax import lax

from graph import traced, data, compare


def build(M, outputs):
    kind = {n: v.kind for n, v in M.vars.items()}
    state = sorted(M._state)

    def low(e, env):
        op, a = e.op, e.args
        if op == "const": return a[0]
        if op in ("in", "ser"): return env[a[0]]
        if op == "ref": return env[a[0] + ("__prev" if a[1] == -1 else "")]
        x = [low(v, env) for v in a]
        if op == "add": return x[0] + x[1]
        if op == "sub": return x[0] - x[1]
        if op == "mul": return x[0] * x[1]
        if op == "div": return x[0] / x[1]
        if op == "min": return jnp.minimum(x[0], x[1])
        if op == "max": return jnp.maximum(x[0], x[1])
        if op == "lt": return x[0] < x[1]
        if op == "gt": return x[0] > x[1]
        if op == "where": return jnp.where(x[0], x[1], x[2])
        if op == "sum": return jnp.sum(x[0])
        raise NotImplementedError(op)

    def scenario(cols, rate):                          # one scenario: rate is (T+1,)
        n = next(iter(cols.values())).shape[0]
        shape = lambda name: (n,) if kind[name] == "vec" else ()
        env = dict(cols)
        for name in M._init_order:
            env[name] = jnp.broadcast_to(jnp.asarray(low(M._init[name], env), dtype=jnp.float64), shape(name))
        carry0 = tuple(env[s] for s in state)

        def step(carry, r):
            env = dict(cols, rate=r)
            env.update({s + "__prev": c for s, c in zip(state, carry)})
            for name in M._order:
                env[name] = low(M._step[name], env)
            new = tuple(jnp.broadcast_to(jnp.asarray(env[s], dtype=jnp.float64), shape(s)) for s in state)
            return new, tuple(env[o] for o in outputs)

        _, outs = lax.scan(step, carry0, rate[1:])
        return jnp.stack(outs)                          # (outputs, T)

    return jax.jit(jax.vmap(scenario, in_axes=(None, 0)))


def main():
    N, S, T, threads = (int(x) for x in sys.argv[1:5])
    M = traced()
    run = build(M, ["total_cf", "pv_cf"])
    cols, rates = data(N, S, T)
    cols = {k: jnp.asarray(v) for k, v in cols.items()}
    parts = [jnp.asarray(p) for p in np.array_split(rates, threads)]
    t0 = time.perf_counter()
    run(cols, parts[0]).block_until_ready()
    jit_s = time.perf_counter() - t0
    best = 1e9
    with ThreadPoolExecutor(threads) as ex:
        for _ in range(3):
            t0 = time.perf_counter()
            res = list(ex.map(lambda p: np.asarray(run(cols, p)), parts))
            best = min(best, time.perf_counter() - t0)
    out = np.concatenate(res, axis=0).transpose(1, 0, 2)
    print(f"liab-jax N={N} S={S} T={T} threads={threads} compute_s={best:.4f} ns_per_variable_value={best * 1e9 / (N * S * T * 19):.3f} jit_s={jit_s:.2f}")
    if len(sys.argv) > 5:
        compare(np.ascontiguousarray(out), sys.argv[5])


if __name__ == "__main__":
    main()
