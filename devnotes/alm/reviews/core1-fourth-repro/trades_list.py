"""List every rule/LP decision's buys and sells by family (units, value) for given paths/runs."""
import sys, json
from common import *
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')]
for s in paths:
    P = m.Path[s]
    for r in runs:
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.plan(t)
            dp = R.decision(t)['plan']
            out = []
            nc = R.new_cohorts(t)
            for d, u in nc.items():
                b = R.cohort(d)
                for k in np.nonzero(np.asarray(u) > 0)[0]:
                    out.append(('B', d, int(k), b.pk_family[k], float(u[k]), b.contracts[k].get('label')))
            for c, rr, dq in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
                b = R.cohort(int(c))
                out.append(('S', int(c), int(rr), b.pk_family[int(rr)], float(dq), b.contracts[int(rr)].get('label')))
            fams = {}
            for x in out:
                key = x[0] + ':' + x[3]
                fams[key] = fams.get(key, 0) + 1
            print(s, r, t, pl.method, dp.status, fams)
            if '-v' in sys.argv:
                for x in out:
                    if x[3] not in ('BOND',):
                        print('   ', x)
