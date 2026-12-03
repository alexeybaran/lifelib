"""Monotonicity of feasibility in the opening amount on the small fixtures (live modelx), every
inner strategy: solve two paths, then the predicate on a grid around each answer (21 points
over +-5%, 21 over +-1e-4).  usage: python bench/scan_small.py CASE OUT.json"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / 'tests'))
import fw1_fixture as F  # noqa: E402

import numpy as np  # noqa: E402

from frameworks.bermuda import run as RUN  # noqa: E402
from frameworks.bermuda.solve import TrialSummary, scan  # noqa: E402

PATHS = (2001, 2004)


def main(case, out):
    cf = F.configs('scale', inner=('rule', 'exact', 'fast'))
    m = F.build(case, configs_=cf)
    res, _ = RUN.solve_paths(m, PATHS, (0, 1, 2))
    rows = []
    for s in PATHS:
        P = m.Path[s]
        for k in (0, 1, 2):
            x = res[s]['sba'][k]['x']
            grid = sorted(set([x * (1 + r) for r in np.linspace(-0.05, 0.05, 21)] +
                              [x * (1 + r) for r in np.linspace(-1e-4, 1e-4, 21)]))
            t0 = time.perf_counter()
            sc = scan(lambda b: TrialSummary.from_tuple(P.sba_trial(b, k)), grid)
            least = min(r[0] for r in sc['rows'] if r[1])
            rows.append(dict(case=case, path=s, inner=cf[k].name, x=x,
                             status=res[s]['sba'][k]['status'], monotone=sc['monotone'],
                             switches=sc['switches'], n=len(grid),
                             least_feasible_on_grid_minus_x=least - x,
                             seconds=time.perf_counter() - t0, rows=sc['rows']))
            print(json.dumps({k_: v for k_, v in rows[-1].items() if k_ != 'rows'}), flush=True)
    json.dump(rows, open(out, 'w'), indent=1)
    m.close()


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
