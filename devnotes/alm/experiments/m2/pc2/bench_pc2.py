"""PC2 per-month cost, in one process, interleaved, minimum of REPS fresh instances each:
  whole      compiled whole model (J1): Asset.asset(t) forward
  blockonly  bare compiled block, rates written into the bound array, net_cf(t) read
  loop       Python month loop with the host formulas, Component.step(t, rates=...) (J4 / A2s)
  python DIR [REPS]
"""
import importlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
D = Path(sys.argv[1]).resolve()
REPS = int(sys.argv[2]) if len(sys.argv) > 2 else 5
sys.path.insert(0, str(D))
T = 600

import model  # noqa: E402
from modelx_cython.binding import bind_mapping  # noqa: E402
from modelx_cython.component import Component  # noqa: E402

LIAB_IN = model.make_inputs()
HOST_IN = model.host_inputs()
whole_cls = type(importlib.import_module('Whole_nomx_cy').mx_model)
block_cls = type(importlib.import_module('LiabBlock_nomx_cy').mx_model)
cred_ref = None
times = {'whole': [], 'blockonly': [], 'loop': []}
for _ in range(REPS):
    m = whole_cls()
    bind_mapping(m, {'Liab': LIAB_IN, 'Asset': HOST_IN})
    t0 = time.perf_counter()
    for t in range(T + 1):
        m.Asset.asset(t)
    times['whole'].append(time.perf_counter() - t0)
    cred_ref = [m.Asset.cred(t) for t in range(T + 1)]
    del m

    b = block_cls()
    rates = np.full(T + 1, np.nan)
    bind_mapping(b, {'Liab': dict(LIAB_IN, rates=rates)})
    s = b.Liab
    t0 = time.perf_counter()
    for t in range(T + 1):
        rates[t] = cred_ref[t]
        s.net_cf(t)
    times['blockonly'].append(time.perf_counter() - t0)
    del b, s

    blk = Component('LiabBlock_nomx_cy', 'Liab', LIAB_IN, {'rates': T + 1}, ('net_cf',))
    a0, y, shock = HOST_IN['a0'], HOST_IN['y'], HOST_IN['shock']
    t0 = time.perf_counter()
    asset = a0
    for t in range(1, T + 1):
        x = 0.8 * (y + 0.02 * math.tanh(asset / a0 - 1.0)) / 12.0
        c = x if x > 0.0 else 0.0
        asset = asset * (1.0 + (y / 12.0 + shock[t])) + blk.step(t, rates=c)[0]
    times['loop'].append(time.perf_counter() - t0)
    del blk
res = {k: dict(min_s=min(v), us_per_month=min(v) / T * 1e6, all=v) for k, v in times.items()}
res['reps'] = REPS
print(json.dumps(res))
