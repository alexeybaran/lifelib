"""Usage:
  python run_model.py plan plan.txt            trace the model and write the plan (times it)
  python run_model.py live N S T out.bin       run the same model live in Python (memoised recursion)
  python run_model.py show N T SCEN MONTH BOND live values of every variable for one bond
"""
import sys
import time
from array import array

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/toy")
from ref import make_inputs
from bond_model import M


def live_inputs(N, S, T, s):
    tenor, m0, c0, bucket, w, rates, liab, shape = make_inputs(N, S, T)
    return dict(tenor=np.array(tenor, float), m0=np.array(m0, float), c0=np.array(c0), bucket=np.array(bucket, float),
                weight=w, curve_shape=shape, rate=rates[s], liability=liab)


if sys.argv[1] == "plan":
    t0 = time.perf_counter()
    plan = M.compile(outputs=["market_value", "cash"])
    dt = time.perf_counter() - t0
    open(sys.argv[2], "w").write(plan)
    print(f"traced {len(M.vars)} variables in {dt * 1000:.2f} ms; order: {' '.join(M.order())}")
elif sys.argv[1] == "live":
    N, S, T = (int(x) for x in sys.argv[2:5])
    mv, cash = array("d"), array("d")
    t0 = time.perf_counter()
    for s in range(S):
        M.live(live_inputs(N, S, T, s))
        for t in range(1, T + 1):
            mv.append(float(M.value("market_value", t)))
            cash.append(float(M.value("cash", t)))
    print(f"relproj-live N={N} S={S} T={T} threads=1 compute_s={time.perf_counter() - t0:.4f}")
    with open(sys.argv[5], "wb") as fh:
        mv.tofile(fh)
        cash.tofile(fh)
elif sys.argv[1] == "show":
    N, T, s, t, i = (int(x) for x in sys.argv[2:7])
    M.live(live_inputs(N, max(s + 1, 2), T, s))
    for name in M.vars:
        if name == "df":
            continue
        v = M.value(name, t)
        print(f"{name:16} {float(v[i]) if np.ndim(v) else float(v)!r}")
