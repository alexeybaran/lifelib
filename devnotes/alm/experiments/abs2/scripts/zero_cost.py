"""Does an addition to the library slow the default path? Two compiled kernels in ONE process,
alternating, min of repeats (run pinned: taskset -c 0): the current build and an earlier one
(its _kernel*.so copied into package kb_<commit> under OLD_DIR). The same api driver calls
either kernel (share=False: the per-loan fused loop; tables: fill_prepay + amortise).

usage: python scripts/zero_cost.py OLD_DIR COMMIT [--repeats 9]
"""
import argparse
import importlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import env  # noqa: E402

env.use_lib(True)

import numpy as np                              # noqa: E402
import market as M                              # noqa: E402
import params as P                              # noqa: E402
import pool as PL                               # noqa: E402
from loanlib import api, _kernel as new          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('old_dir')
ap.add_argument('commit')
ap.add_argument('--repeats', type=int, default=9)
args = ap.parse_args()
sys.path.insert(0, args.old_dir)
old = importlib.import_module(f'kb_{args.commit}._kernel')
assert old.__file__.endswith('.so') and new.__file__.endswith('.so')

CP = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
CD = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
CS = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
pool = PL.make_pool(10000)
lnp = M.curves(1)
mr, idx, _ = M.view(lnp, -1)
mr1, idx1 = np.ascontiguousarray(mr[None]), np.ascontiguousarray(idx[None])
st0 = api.fresh_state(pool, P.LAG)
_, est, bst = api.project_fused(pool, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES,
                                share=False)
q = P.VDATES.index(60)
live = np.nonzero(est[:, q, 0] > 0)[0]
sub, stv = api.take(pool, live), api.state_at(est, bst, q, live)
views = M.date_views(lnp, 60)
mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])


def use(k):
    api.fused, api.engine, api.behaviour = k, k, k


def run(what):
    if what == 'fused path':
        return api.project_fused(pool, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES,
                                 share=False)
    if what == 'fused date':
        return api.project_fused(sub, 60, stv, mrv, idxv, CP, CD, CS, P.LAG, share=False)
    if what == 'tables date':
        return api.project_split(sub, 60, stv, mrv, idxv, CP, CD, CS, P.LAG)


cases = [(w, k) for w in ('fused path', 'fused date', 'tables date') for k in ('old', 'new')]
ref = {}
for w, k in cases:
    use(old if k == 'old' else new)
    ref[w, k] = run(w)
for w in ('fused path', 'fused date', 'tables date'):
    assert all(np.array_equal(a, b) for a, b in zip(ref[w, 'old'], ref[w, 'new']))
best = {c: float('inf') for c in cases}
for _ in range(args.repeats):
    for w, k in cases:
        use(old if k == 'old' else new)
        t = time.perf_counter()
        run(w)
        best[w, k] = min(best[w, k], time.perf_counter() - t)
for w in ('fused path', 'fused date', 'tables date'):
    o, n = best[w, 'old'], best[w, 'new']
    print(json.dumps({'what': w, 'old': args.commit, 'old_s': o, 'new_s': n,
                      'change_pct': 100 * (n / o - 1), 'repeats': args.repeats,
                      'bit_equal': True, 'load': env.load()[0]}), flush=True)
