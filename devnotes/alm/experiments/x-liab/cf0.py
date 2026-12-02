"""Each policy's expected net cash flows from the valuation date on the base curve (close -1),
monthly: the compression calibration data (one projection per policy, scenario-free: every
path observes the initial curve at t = 0).

    python cf0.py --build DIR --book BOOKDIR --out FILE.npy
"""
import argparse, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import load  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument('--build'); p.add_argument('--book'); p.add_argument('--out')
a = p.parse_args()
m = load(a.build, a.book)
V = m.Valuation
m.Actual.collect(1)
ids = list(V.point_indices())
T = max(len(V.projection_months(-1)), 1)
cf = np.zeros((len(ids), T))
for r, i in enumerate(ids):
    it = V[-1, i, 1, -1]
    for k in range(it.remaining_months()):
        cf[r, k] = it.cashflow_at_offset(k)
    del it, V[-1, i, 1, -1]
np.save(a.out, cf)
print(cf.shape, 'saved')
