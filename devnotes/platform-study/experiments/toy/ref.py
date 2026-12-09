"""Toy kernel "bondproj": plain-Python reference. It defines the numerical contract.

N fixed-rate bonds with semi-annual coupons, S interest-rate scenarios, T months.
Each month, per scenario: build 4 discount tables (one per spread bucket), take coupons and
redemptions, reissue matured slots at the par coupon, pay the liability, value every bond by
looping over its remaining cash flows, then rebalance to a 2 % cash target (buy pro rata to
fixed weights, or sell pro rata to holdings).

Every implementation must produce the same S x T arrays of market value and cash, written as
little-endian float64 (all market values, then all cash). Sums run in index order.

Usage: python ref.py N S T out.bin
"""
import math
import sys
import time
from array import array

MASK = (1 << 64) - 1
TENORS = (24, 60, 120, 240, 360)
SPR = (0.002, 0.006, 0.012, 0.025)
KMAX = 360
SQ3 = math.sqrt(3.0)
SQ12 = math.sqrt(1.0 / 12.0)


class LCG:
    def __init__(self, seed):
        self.x = seed & MASK

    def u(self):
        self.x = (self.x * 6364136223846793005 + 1442695040888963407) & MASK
        return (self.x >> 11) * (1.0 / 9007199254740992.0)


def make_inputs(N, S, T, seed=12345):
    g = LCG(seed)
    tenor = [0] * N
    m0 = [0] * N
    c0 = [0.0] * N
    bucket = [0] * N
    for i in range(N):
        tenor[i] = TENORS[i % 5]
        m0[i] = 1 + int(g.u() * tenor[i])
        c0[i] = 0.02 + 0.04 * g.u()
        bucket[i] = (i // 5) % 4
    w = 1.0 / N
    rates = [[0.0] * (T + 1) for _ in range(S)]
    for s in range(S):
        r = 0.03
        rates[s][0] = r
        for t in range(1, T + 1):
            z = (g.u() + g.u() + g.u() + g.u() - 2.0) * SQ3
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * SQ12 * z
            rates[s][t] = r
    l0 = 0.006 * N * 1000.0
    liab = [l0 / (1.0 + t / 120.0) for t in range(T + 1)]
    shape = [0.01 * k / (k + 60.0) for k in range(KMAX + 1)]
    return tenor, m0, c0, bucket, w, rates, liab, shape


def run_scenario(N, T, tenor, m0, c0, bucket, w, rate, liab, shape):
    m = list(m0)
    c = list(c0)
    units = [1000.0] * N
    v = [0.0] * N
    cash = 0.0
    df = [[0.0] * (KMAX + 1) for _ in range(4)]
    out_mv = [0.0] * T
    out_cash = [0.0] * T
    for t in range(1, T + 1):
        r = rate[t]
        for b in range(4):
            d = df[b]
            for k in range(KMAX + 1):
                d[k] = math.exp(-(r + shape[k] + SPR[b]) * (k / 12.0))
        for i in range(N):
            m[i] -= 1
            mi = m[i]
            if mi % 6 == 0:
                cash += units[i] * c[i] * 0.5
            if mi == 0:
                cash += units[i]
                units[i] = 0.0
                ten = tenor[i]
                d = df[bucket[i]]
                a = 0.0
                for k in range(6, ten + 1, 6):
                    a += d[k]
                c[i] = 2.0 * (1.0 - d[ten]) / a
                m[i] = ten
        cash -= liab[t]
        mv = 0.0
        for i in range(N):
            d = df[bucket[i]]
            mi = m[i]
            a = 0.0
            k = mi
            while k > 0:
                a += d[k]
                k -= 6
            v[i] = c[i] * 0.5 * a + d[mi]
            mv += units[i] * v[i]
        excess = cash - 0.02 * (mv + cash)
        if excess > 0.0:
            for i in range(N):
                units[i] += excess * w / v[i]
            cash -= excess
            mv += excess
        elif excess < 0.0 and mv > 0.0:
            f = min(1.0, -excess / mv)
            for i in range(N):
                units[i] *= 1.0 - f
            cash += f * mv
            mv -= f * mv
        out_mv[t - 1] = mv
        out_cash[t - 1] = cash
    return out_mv, out_cash


def main():
    N, S, T = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    tenor, m0, c0, bucket, w, rates, liab, shape = make_inputs(N, S, T)
    t0 = time.perf_counter()
    mvs = array("d")
    cashes = array("d")
    for s in range(S):
        a, b = run_scenario(N, T, tenor, m0, c0, bucket, w, rates[s], liab, shape)
        mvs.extend(a)
        cashes.extend(b)
    dt = time.perf_counter() - t0
    chk = 0.0
    for i in range(S * T):
        chk += mvs[i] + cashes[i]
    print(f"ref-python N={N} S={S} T={T} threads=1 compute_s={dt:.4f} checksum={chk!r}")
    if len(sys.argv) > 4:
        with open(sys.argv[4], "wb") as fh:
            mvs.tofile(fh)
            cashes.tofile(fh)


if __name__ == "__main__":
    main()
