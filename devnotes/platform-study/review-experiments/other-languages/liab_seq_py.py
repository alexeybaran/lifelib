"""Review experiment: the study's liability toy as one sequential loop per policy in plain typed
Python. Run as is under CPython, or compiled ahead of time with mypyc (and, where available,
PyPy, Nuitka or Codon take the same file). Sums in index order, same inputs as the study.
Usage: python -c "import liab_seq_py as m; m.main(['1000','4','600','out.bin'])"
"""
import time
from array import array
from typing import List

MASK: int = (1 << 64) - 1


class LCG:
    def __init__(self, seed: int) -> None:
        self.x: int = seed & MASK

    def u(self) -> float:
        self.x = (self.x * 6364136223846793005 + 1442695040888963407) & MASK
        return (self.x >> 11) * (1.0 / 9007199254740992.0)


def scenario(av0: List[float], guar: List[float], sc0: List[float], qx: List[float], lapse0: List[float],
             rate: List[float], T: int, cf_out: List[float], pv_out: List[float]) -> None:
    n = len(av0)
    infl = [1.0] * (T + 1)
    for t in range(1, T + 1):
        infl[t] = infl[t - 1] * 1.0016515813019202
    cf = [0.0] * (T + 1)
    for i in range(n):
        mort = qx[i]
        scm = sc0[i]
        pols = 1.0
        avpp = av0[i]
        g = guar[i]
        l0 = lapse0[i]
        for t in range(1, T + 1):
            r = rate[t]
            mort *= 1.001
            scm = scm - 1.0 if scm - 1.0 > 0.0 else 0.0
            sc_rate = 0.07 * scm / 84.0
            cred = r - 0.015 if r - 0.015 > g else g
            shortfall = r - cred - sc_rate
            if not shortfall > 0.0:
                shortfall = 0.0
            lr = l0 * (1.0 + 20.0 * shortfall)
            if not lr < 1.0:
                lr = 1.0
            lapse_rate = lr / 12.0
            deaths = pols * mort
            lapses = (pols - deaths) * lapse_rate
            expense = pols * 5.0 * infl[t]
            pols = pols - deaths - lapses
            avpp = avpp + avpp * cred / 12.0
            cf[t] += deaths * avpp + lapses * avpp * (1.0 - sc_rate) + expense
    disc = 1.0
    pv = 0.0
    for t in range(1, T + 1):
        disc = disc / (1.0 + rate[t] / 12.0)
        pv = pv + cf[t] * disc
        cf_out.append(cf[t])
        pv_out.append(pv)


def main(argv: List[str]) -> None:
    N, S, T = int(argv[0]), int(argv[1]), int(argv[2])
    g = LCG(12345)
    for i in range(N):
        g.u()
        g.u()
    sq3 = 3.0 ** 0.5
    sq12 = (1.0 / 12.0) ** 0.5
    rates: List[List[float]] = []
    for s in range(S):
        r = 0.03
        path = [r]
        for t in range(1, T + 1):
            z = (g.u() + g.u() + g.u() + g.u() - 2.0) * sq3
            r = r + 0.05 * (0.03 - r) / 12.0 + 0.01 * sq12 * z
            path.append(r)
        rates.append(path)
    g2 = LCG(777)
    av0: List[float] = []
    guar: List[float] = []
    sc0: List[float] = []
    qx: List[float] = []
    lapse0: List[float] = []
    for i in range(N):
        av0.append(10000.0 + 90000.0 * g2.u())
        guar.append(0.01 + 0.02 * g2.u())
        sc0.append(float(int(g2.u() * 84.0)))
        qx.append((0.0005 + 0.002 * g2.u()) / 12.0)
        lapse0.append(0.03 + 0.05 * g2.u())
    cf_out: List[float] = []
    pv_out: List[float] = []
    t0 = time.perf_counter()
    for s in range(S):
        scenario(av0, guar, sc0, qx, lapse0, rates[s], T, cf_out, pv_out)
    dt = time.perf_counter() - t0
    print(f"liab-seq-python N={N} S={S} T={T} threads=1 compute_s={dt:.4f} ns_per_variable_value={dt * 1e9 / (N * S * T * 19):.2f}")
    if len(argv) > 3:
        # all total_cf (S x T), then all pv (S x T)
        with open(argv[3], "wb") as fh:
            array("d", cf_out).tofile(fh)
            array("d", pv_out).tofile(fh)
