"""X16 E5, raw: what each adapter's solver does with a NaN cost when the protocol's input check
is bypassed (``_solve`` called directly).  Usage: python e5_raw_nan.py highs|clarabel|osqp
(run under ``timeout``: HiGHS 1.16.1 did not return within 90 s with a 30 s time limit)."""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..')))
import numpy as np                                    # noqa: E402
from m2opt import data, problems                      # noqa: E402
from m2opt.protocol import BACKENDS                   # noqa: E402
from m2opt import backends                            # noqa: E402,F401

b = sys.argv[1]
U = data.universe()
prob, V = problems.p2_keyrate(U)
sf = prob.to_standard_form()
sf.c[5] = np.nan
be = BACKENDS[b](**({'max_iter': 20000} if b == 'osqp' else {}))
t = time.perf_counter()
r = be._solve(sf, None, time_limit=30, want_warm=False, explain=False)
print(b, r.status, round(time.perf_counter() - t, 2), {k: str(v)[:80] for k, v in r.diagnosis.items()},
      flush=True)
