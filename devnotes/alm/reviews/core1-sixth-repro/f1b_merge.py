"""F1b: unwinds on the merged run 3 (merge at decisions): cohort ids (merged >= MERGE_BASE),
partial or full, and that units after = units before - unwound in the next month's holdings."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.portfoliolib import MERGE_BASE
for s in (0, 1):
    R = m.Path[s].Run[3]
    for t in range(R.v0(), R.last() + 1):
        if not R.is_decision(t): continue
        inp = R.Decision[t].inputs(); pl = R.decision(t)['plan']; h = inp.held
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
            i = key[(int(a), int(b))]
            if h.deriv[i]:
                print(f"s {s} t {t} cohort {int(a)} ({'merged' if a >= MERGE_BASE else 'unmerged'}) row {int(b)} q {h.q[i]:,.1f} free {h.free[i]:,.1f} unwound {-d:,.1f} ({'partial' if -d < h.free[i] - 1e-9 else 'full'})")
