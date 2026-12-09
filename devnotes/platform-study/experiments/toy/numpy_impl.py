"""Toy kernel "bondproj" with NumPy arrays over (scenario, bond). Same contract as ref.py.

To keep the reference's summation order, sums that the reference takes in index order are taken
with cumsum (sequential), not np.sum (pairwise). The cash-flow loop of each bond is a padded
loop of at most 60 gathers.
Usage: python numpy_impl.py N S T THREADS [out.bin]     (THREADS is ignored: one thread)
"""
import sys
import time

import numpy as np

from ref import make_inputs

SPR = np.array([0.002, 0.006, 0.012, 0.025])
KMAX = 360


def run_all(T, tenor, m0, c0, bucket, w, rates, liab, shape):
    S = rates.shape[0]
    N = m0.shape[0]
    m = np.tile(m0, (S, 1))
    c = np.tile(c0, (S, 1))
    units = np.full((S, N), 1000.0)
    cash = np.zeros(S)
    kk = np.arange(KMAX + 1) / 12.0
    sidx = np.arange(S)[:, None]
    bidx = np.broadcast_to(bucket, (S, N))
    tidx = np.broadcast_to(tenor, (S, N))
    out_mv = np.zeros((S, T))
    out_cash = np.zeros((S, T))
    for t in range(1, T + 1):
        r = rates[:, t]
        df = np.exp(-(r[:, None, None] + shape[None, None, :] + SPR[None, :, None]) * kk)
        m -= 1
        cpn = np.where(m % 6 == 0, units * c * 0.5, 0.0)
        matured = m == 0
        red = np.where(matured, units, 0.0)
        flows = np.concatenate([cash[:, None], np.stack([cpn, red], axis=2).reshape(S, 2 * N)], axis=1)
        cash = np.cumsum(flows, axis=1)[:, -1]
        if matured.any():
            units = np.where(matured, 0.0, units)
            ann = np.cumsum(df[:, :, 6::6], axis=2)
            a = ann[sidx, bidx, tidx // 6 - 1]
            c = np.where(matured, 2.0 * (1.0 - df[sidx, bidx, tidx]) / a, c)
            m = np.where(matured, tidx, m)
        cash = cash - liab[t]
        a = np.zeros((S, N))
        for j in range(int(m.max()) // 6 + 1):
            k = m - 6 * j
            a += np.where(k > 0, df[sidx, bidx, np.maximum(k, 0)], 0.0)
        v = c * 0.5 * a + df[sidx, bidx, m]
        mv = np.cumsum(units * v, axis=1)[:, -1]
        excess = cash - 0.02 * (mv + cash)
        buy = excess > 0.0
        sell = (excess < 0.0) & (mv > 0.0)
        f = np.where(sell, np.minimum(1.0, -excess / np.where(mv > 0.0, mv, 1.0)), 0.0)
        units = np.where(buy[:, None], units + (excess * w)[:, None] / v, units * (1.0 - f)[:, None])
        cash = np.where(buy, cash - excess, cash + f * mv)
        mv = np.where(buy, mv + excess, mv - f * mv)
        out_mv[:, t - 1] = mv
        out_cash[:, t - 1] = cash
    return out_mv, out_cash


def main():
    N, S, T, threads = (int(x) for x in sys.argv[1:5])
    tenor, m0, c0, bucket, w, rates, liab, shape = make_inputs(N, S, T)
    args = (np.array(tenor), np.array(m0), np.array(c0), np.array(bucket), w,
            np.array(rates), np.array(liab), np.array(shape))
    t0 = time.perf_counter()
    out_mv, out_cash = run_all(T, *args)
    dt = time.perf_counter() - t0
    chk = 0.0
    for x, y in zip(out_mv.ravel().tolist(), out_cash.ravel().tolist()):
        chk += x + y
    print(f"numpy N={N} S={S} T={T} threads=1 compute_s={dt:.4f} checksum={chk!r}")
    if len(sys.argv) > 5:
        with open(sys.argv[5], "wb") as fh:
            out_mv.tofile(fh)
            out_cash.tofile(fh)


if __name__ == "__main__":
    main()
