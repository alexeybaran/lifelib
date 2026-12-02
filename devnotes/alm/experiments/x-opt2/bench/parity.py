"""Compare the pickles of runcheck.py (live, export, compiled): closing cash, units, plans.
usage: parity.py DIR N M  -> appends a line to results/raw/parity.txt"""
import os
import pickle
import sys

import numpy as np

from common import RAW

d, N, M = sys.argv[1], sys.argv[2], sys.argv[3]
P = {rt: pickle.load(open(os.path.join(d, f'{rt}.pkl'), 'rb')) for rt in ('live', 'export', 'compiled')
     if os.path.exists(os.path.join(d, f'{rt}.pkl'))}
a = P['live']
lines = []
for rt, b in P.items():
    if rt == 'live':
        continue
    ok = (np.array_equal(a['cash'], b['cash']),
          a['qty'].keys() == b['qty'].keys() and all(np.array_equal(a['qty'][k], b['qty'][k]) for k in a['qty']),
          a['digests'] == b['digests'])
    lines.append(f'N={N} M={M} live vs {rt}: closing cash bit-equal {ok[0]}, units bit-equal {ok[1]}, '
                 f'all 50 plans bit-equal {ok[2]}')
with open(os.path.join(RAW, 'parity.txt'), 'a') as f:
    f.write('\n'.join(lines) + '\n')
print('\n'.join(lines))
