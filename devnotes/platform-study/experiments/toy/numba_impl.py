"""Toy kernel "bondproj" with Numba (JIT-compiled Python loops). Same contract as ref.py.
Usage: python numba_impl.py N S T THREADS [out.bin]
"""
import sys
import time

import numpy as np
import numba
from numba import njit, prange

from ref import make_inputs

SPR = np.array([0.002, 0.006, 0.012, 0.025])
KMAX = 360


@njit(cache=False)
def run_scenario(T, tenor, m0, c0, bucket, w, rate, liab, shape, spr, out_mv, out_cash):
    n = m0.shape[0]
    m = m0.copy()
    c = c0.copy()
    units = np.full(n, 1000.0)
    v = np.zeros(n)
    cash = 0.0
    df = np.zeros((4, KMAX + 1))
    for t in range(1, T + 1):
        r = rate[t]
        for b in range(4):
            for k in range(KMAX + 1):
                df[b, k] = np.exp(-(r + shape[k] + spr[b]) * (k / 12.0))
        for i in range(n):
            m[i] -= 1
            mi = m[i]
            if mi % 6 == 0:
                cash += units[i] * c[i] * 0.5
            if mi == 0:
                cash += units[i]
                units[i] = 0.0
                ten = tenor[i]
                a = 0.0
                for k in range(6, ten + 1, 6):
                    a += df[bucket[i], k]
                c[i] = 2.0 * (1.0 - df[bucket[i], ten]) / a
                m[i] = ten
        cash -= liab[t]
        mv = 0.0
        for i in range(n):
            b = bucket[i]
            mi = m[i]
            a = 0.0
            k = mi
            while k > 0:
                a += df[b, k]
                k -= 6
            v[i] = c[i] * 0.5 * a + df[b, mi]
            mv += units[i] * v[i]
        excess = cash - 0.02 * (mv + cash)
        if excess > 0.0:
            for i in range(n):
                units[i] += excess * w / v[i]
            cash -= excess
            mv += excess
        elif excess < 0.0 and mv > 0.0:
            f = min(1.0, -excess / mv)
            for i in range(n):
                units[i] *= 1.0 - f
            cash += f * mv
            mv -= f * mv
        out_mv[t - 1] = mv
        out_cash[t - 1] = cash


@njit(parallel=True, cache=False)
def run_all(T, tenor, m0, c0, bucket, w, rates, liab, shape, spr, out_mv, out_cash):
    for s in prange(rates.shape[0]):
        run_scenario(T, tenor, m0, c0, bucket, w, rates[s], liab, shape, spr, out_mv[s], out_cash[s])


def main():
    N, S, T, threads = (int(x) for x in sys.argv[1:5])
    tenor, m0, c0, bucket, w, rates, liab, shape = make_inputs(N, S, T)
    tenor = np.array(tenor, dtype=np.int64)
    m0 = np.array(m0, dtype=np.int64)
    bucket = np.array(bucket, dtype=np.int64)
    c0 = np.array(c0)
    rates = np.array(rates)
    liab = np.array(liab)
    shape = np.array(shape)
    numba.set_num_threads(threads)
    out_mv = np.zeros((S, T))
    out_cash = np.zeros((S, T))
    t0 = time.perf_counter()
    run_all(1, tenor, m0, c0, bucket, w, rates[:1], liab, shape, SPR, out_mv[:1], out_cash[:1])
    jit_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    run_all(T, tenor, m0, c0, bucket, w, rates, liab, shape, SPR, out_mv, out_cash)
    dt = time.perf_counter() - t0
    chk = 0.0
    for x, y in zip(out_mv.ravel().tolist(), out_cash.ravel().tolist()):
        chk += x + y
    print(f"numba N={N} S={S} T={T} threads={threads} compute_s={dt:.4f} jit_s={jit_s:.2f} checksum={chk!r}")
    if len(sys.argv) > 5:
        with open(sys.argv[5], "wb") as fh:
            out_mv.tofile(fh)
            out_cash.tofile(fh)


if __name__ == "__main__":
    main()
