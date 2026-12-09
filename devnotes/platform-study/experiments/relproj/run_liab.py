"""Usage: python run_liab.py plan plan.txt | live N S T out.bin"""
import sys
import time
from array import array

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/toy")
from ref import make_inputs, LCG
from liab_model import M


def liab_inputs(N):
    g = LCG(777)
    cols = {k: np.zeros(N) for k in ("av0", "guar", "sc0", "qx", "lapse0")}
    for i in range(N):
        cols["av0"][i] = 10000.0 + 90000.0 * g.u()
        cols["guar"][i] = 0.01 + 0.02 * g.u()
        cols["sc0"][i] = float(int(g.u() * 84.0))
        cols["qx"][i] = (0.0005 + 0.002 * g.u()) / 12.0
        cols["lapse0"][i] = 0.03 + 0.05 * g.u()
    return cols


def main():
    if sys.argv[1] == "plan":
        t0 = time.perf_counter()
        plan = M.compile(outputs=["total_cf", "pv_cf"])
        dt = time.perf_counter() - t0
        open(sys.argv[2], "w").write(plan)
        print(f"traced {len(M.vars)} variables in {dt * 1000:.2f} ms; {plan.count(chr(10)) - 5} plan lines")
    else:
        N, S, T = (int(x) for x in sys.argv[2:5])
        rates = make_inputs(N, S, T)[5]
        cols = liab_inputs(N)
        a, b = array("d"), array("d")
        t0 = time.perf_counter()
        for s in range(S):
            M.live(dict(cols, rate=rates[s]))
            for t in range(1, T + 1):
                a.append(float(M.value("total_cf", t)))
                b.append(float(M.value("pv_cf", t)))
        print(f"liab-live-python N={N} S={S} T={T} threads=1 compute_s={time.perf_counter() - t0:.4f}")
        with open(sys.argv[5], "wb") as fh:
            a.tofile(fh)
            b.tofile(fh)


if __name__ == "__main__":
    main()
