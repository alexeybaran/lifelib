"""M1: feasible decisions bit-identical under 'count' and 'clip' (runs 1/67, 30/68, 25/66), and
where a decision is relaxed what changes."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *

def same_plan(a, b):
    for f in ('buy_rows', 'buy_units', 'sell_cohort', 'sell_row', 'sell_units', 'cost', 'cash_delta', 'fx_amount'):
        x, y = np.asarray(getattr(a, f)), np.asarray(getattr(b, f))
        if x.shape != y.shape or not np.array_equal(x, y):
            return False
    return True

for s in (0, 9003, 1, 9004):
    for r0, r1 in ((1, 67), (30, 68), (25, 66)):
        A, B = m.Path[s].Run[r0], m.Path[s].Run[r1]
        line = []
        for t in range(A.v0(), A.last() + 1):
            if A.is_decision(t):
                pa, pb = A.decision(t)['plan'], B.decision(t)['plan']
                line.append(f't{t}:{pa.status}/{pb.status}:{"same" if same_plan(pa, pb) else "DIFF"}'
                            + (f' gap {A.floor_gap(t):,.0f}/{B.floor_gap(t):,.0f}' if pa.status == 'relaxed' or pb.status == 'relaxed' else ''))
        cash_eq = all(np.array_equal(A.cash(t), B.cash(t)) for t in range(A.v0(), A.last() + 1))
        val_eq = all(A.value(t) == B.value(t) for t in range(A.v0(), A.last() + 1))
        print(s, r0, r1, line, 'cash bit-equal all months', cash_eq, 'value bit-equal', val_eq, flush=True)
