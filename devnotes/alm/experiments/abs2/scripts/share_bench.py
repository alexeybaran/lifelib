"""Exact-key sharing of the prepayment rates: key counts, table memory and the library-alone
cost with and without sharing, in ONE process, alternating, min of repeats.

usage: python scripts/share_bench.py [N] [--repeats 7] [--threads 1] [--unrounded]
Rows (JSON lines):
  keys    distinct prepayment keys: cut-off pool at t0 and the loans live at month 60, the
          revolving purchases (50 templates, 24 months), and with a loan-specific factor added
          to the key (FICO, the balance) as a user model with such a factor would need
  time    path (1 view, states saved at the 30 dates) and date v = 60 (six views from the
          saved states): share off (per-loan fused) / on (keys + generic engine), ns per
          loan-month-view; the key computation alone
"""
import argparse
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
from loanlib import api                         # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('n', type=int, nargs='?', default=10000)
ap.add_argument('--repeats', type=int, default=7)
ap.add_argument('--threads', type=int, default=1)
ap.add_argument('--unrounded', action='store_true')
args = ap.parse_args()

CP = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
CD = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
CS = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])
pool = PL.make_pool(args.n, rounded=not args.unrounded)
lnp = M.curves(1)
mr, idx, _ = M.view(lnp, -1)
mr1, idx1 = np.ascontiguousarray(mr[None]), np.ascontiguousarray(idx[None])
st0 = api.fresh_state(pool, P.LAG)
n = args.n
tag = dict(n=n, unrounded=args.unrounded, threads=args.threads, py=env.TAG)


def emit(**kw):
    print(json.dumps(dict(tag, **kw)), flush=True)


def nkeys(tape, v0s, state, extra=None):
    g, rep = api.prepay_keys(tape, v0s, state, CP[1])
    if extra is None:
        return len(rep)
    K = np.stack([g.astype(float), np.asarray(extra, float)], 1)
    return len(np.unique(K.view(np.int64), axis=0))


# keys ----------------------------------------------------------------------------------------
_, est, bst = api.project_fused(pool, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES,
                                share=False)
q = P.VDATES.index(60)
live = np.nonzero((est[:, q, 0] > 0) | (np.abs(est[:, q, 2:]).sum(1) > 0))[0]
sub, stv = api.take(pool, live), api.state_at(est, bst, q, live)
v0 = np.zeros(n, np.int64)
tpl = PL.revolving_template(50)
sched = PL.purchase_schedule(24, 50)
ts = [t for c in sorted(sched) for t in sched[c]]
cs_ = np.array([c for c in sorted(sched) for _ in sched[c]], np.int64)
buy = {k: np.ascontiguousarray(np.asarray(vv)[ts]) for k, vv in tpl.items()}
buy['cpn0'] = np.where(buy['kind'] == 1, np.minimum(np.maximum(idx[cs_] + buy['margin'],
                                                               buy['floor']), buy['cap']),
                       mr[cs_] + buy['cpn0'])
for name, tape, v0s, state in (('t0', pool, v0, st0), ('v60', sub, np.full(len(live), 60), stv),
                               ('revolving', buy, cs_, api.fresh_state(buy, P.LAG))):
    m = len(tape['bal0'])
    k = nkeys(tape, v0s, state)
    emit(row='keys', set=name, loans=m, keys=k,
         keys_rate_group_only=nkeys(dict(tape, age0=tape['age0'] + 10**6), v0s, state)
         if name == 't0' else None,
         keys_with_fico=nkeys(tape, v0s, state, tape['fico']),
         keys_with_balance=nkeys(tape, v0s, state, tape['bal0']),
         table_mb_6views=k * 6 * P.NW * 8 / 2**20)

# time ----------------------------------------------------------------------------------------
views = M.date_views(lnp, 60)
mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
mat = np.minimum(pool['term'] - pool['age0'], P.N_MONTHS)
work = {'path': int(mat.sum()), 'date': 6 * int(np.maximum(mat[live] - 60, 0).sum())}


def run(what, share):
    if what == 'path':
        return api.project_fused(pool, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES,
                                 share=share, threads=args.threads)
    if what == 'date':
        return api.project_fused(sub, 60, stv, mrv, idxv, CP, CD, CS, P.LAG, share=share,
                                 threads=args.threads)
    if what == 'keys':
        return api.prepay_keys(sub, np.full(len(live), 60), stv, CP[1])


cases = [('path', False), ('path', True), ('date', False), ('date', True), ('keys', None)]
a, b = run('path', False), run('path', True)      # equal, bit for bit
assert all(np.array_equal(x, y) for x, y in zip(a, b))
a, b = run('date', False), run('date', True)
assert all(np.array_equal(x, y) for x, y in zip(a, b))
best = {c: float('inf') for c in cases}
for _ in range(args.repeats):
    for c in cases:
        t = time.perf_counter()
        run(*c)
        best[c] = min(best[c], time.perf_counter() - t)
for (what, share), t in best.items():
    w = work.get(what)
    emit(row='time', what=what, share=share, wall_min=t,
         ns_per_loan_month_view=1e9 * t / w if w else None, repeats=args.repeats,
         load=env.load()[0])
