"""Stub inputs: data/book.csv (50 instruments: 42 bonds, 8 swaps) and data/liab.npy (600 months)."""
import csv
import os

import numpy as np

here = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
rng = np.random.default_rng(1)
rows = []
for i in range(42):
    cls = ('GOV', 'A', 'BBB')[i % 3]
    mat = 12 + 15 * i + int(rng.integers(0, 12))         # 12 .. about 650 months
    held = 1000.0 if i < 24 else 0.0                       # later issues: not held at opening
    rows.append(dict(id=i, cls=cls, coupon=round(0.02 + 0.004 * (i % 3) + 0.01 * rng.random(), 4),
                     maturity=mat, units=held))
for j in range(8):
    rows.append(dict(id=42 + j, cls='SWAP', coupon=round(0.028 + 0.002 * j, 4),
                     maturity=60 * (j + 1), units=500.0))
with open(os.path.join(here, 'book.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
t = np.arange(600)
np.save(os.path.join(here, 'liab.npy'), 70.0 * np.exp(-t / 240.0) + 10.0 * (t % 12 == 11))
