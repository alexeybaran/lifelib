"""Toy kernel "bondproj" with JAX (XLA-compiled array program, float64). Same contract as ref.py.

Months are a lax.scan; scenarios and bonds are array axes. The per-bond cash-flow loop is a
padded loop of 60 gathers, unrolled at trace time.
Usage: python jax_impl.py N S T THREADS [out.bin]     (threads are XLA's own; see README)
"""
import sys
import time

import jax

jax.config.update("jax_enable_x64", True)
import jax.numpy as jnp
import numpy as np
from jax import lax

from ref import make_inputs

SPR = jnp.array([0.002, 0.006, 0.012, 0.025])
KMAX = 360


def make_run(N, S, tenor, m0, c0, bucket, w, shape):
    kk = jnp.arange(KMAX + 1) / 12.0
    sidx = jnp.arange(S)[:, None]
    bidx = jnp.broadcast_to(bucket, (S, N))
    tidx = jnp.broadcast_to(tenor, (S, N))

    def step(state, x):
        m, c, units, cash = state
        r, liab_t = x
        df = jnp.exp(-(r[:, None, None] + shape[None, None, :] + SPR[None, :, None]) * kk)
        m = m - 1
        cpn = jnp.where(m % 6 == 0, units * c * 0.5, 0.0)
        matured = m == 0
        red = jnp.where(matured, units, 0.0)
        flows = jnp.concatenate([cash[:, None], jnp.stack([cpn, red], axis=2).reshape(S, 2 * N)], axis=1)
        cash = jnp.cumsum(flows, axis=1)[:, -1]
        units = jnp.where(matured, 0.0, units)
        ann = jnp.cumsum(df[:, :, 6::6], axis=2)
        a = ann[sidx, bidx, tidx // 6 - 1]
        c = jnp.where(matured, 2.0 * (1.0 - df[sidx, bidx, tidx]) / a, c)
        m = jnp.where(matured, tidx, m)
        cash = cash - liab_t
        a = jnp.zeros((S, N))
        for j in range(KMAX // 6):
            k = m - 6 * j
            a = a + jnp.where(k > 0, df[sidx, bidx, jnp.maximum(k, 0)], 0.0)
        v = c * 0.5 * a + df[sidx, bidx, m]
        mv = jnp.cumsum(units * v, axis=1)[:, -1]
        excess = cash - 0.02 * (mv + cash)
        buy = excess > 0.0
        sell = (excess < 0.0) & (mv > 0.0)
        f = jnp.where(sell, jnp.minimum(1.0, -excess / jnp.where(mv > 0.0, mv, 1.0)), 0.0)
        units = jnp.where(buy[:, None], units + (excess * w)[:, None] / v, units * (1.0 - f)[:, None])
        cash = jnp.where(buy, cash - excess, cash + f * mv)
        mv = jnp.where(buy, mv + excess, mv - f * mv)
        return (m, c, units, cash), (mv, cash)

    @jax.jit
    def run(rates, liab):
        state = (jnp.tile(m0, (S, 1)), jnp.tile(c0, (S, 1)), jnp.full((S, N), 1000.0), jnp.zeros(S))
        _, (mv, cash) = lax.scan(step, state, (rates[:, 1:].T, liab[1:]))
        return mv.T, cash.T

    return run


def main():
    N, S, T, threads = (int(x) for x in sys.argv[1:5])
    tenor, m0, c0, bucket, w, rates, liab, shape = make_inputs(N, S, T)
    run = make_run(N, S, jnp.array(tenor), jnp.array(m0), jnp.array(c0), jnp.array(bucket), w, jnp.array(shape))
    rates = jnp.array(rates)
    liab = jnp.array(liab)
    t0 = time.perf_counter()
    out_mv, out_cash = run(rates, liab)
    out_mv.block_until_ready()
    first = time.perf_counter() - t0
    t0 = time.perf_counter()
    out_mv, out_cash = run(rates, liab)
    out_mv.block_until_ready()
    dt = time.perf_counter() - t0
    out_mv = np.asarray(out_mv)
    out_cash = np.asarray(out_cash)
    chk = 0.0
    for x, y in zip(out_mv.ravel().tolist(), out_cash.ravel().tolist()):
        chk += x + y
    print(f"jax N={N} S={S} T={T} threads={threads} compute_s={dt:.4f} jit_s={first - dt:.2f} checksum={chk!r}")
    if len(sys.argv) > 5:
        with open(sys.argv[5], "wb") as fh:
            np.ascontiguousarray(out_mv).tofile(fh)
            np.ascontiguousarray(out_cash).tofile(fh)


if __name__ == "__main__":
    main()
