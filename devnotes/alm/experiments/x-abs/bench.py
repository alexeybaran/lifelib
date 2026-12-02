"""One X-ABS measurement in this (fresh) process; prints one JSON line.

usage: python bench.py REP RUNTIME N WHAT [--repeats 7] [--workers 1] [--mem] [--date D]
  REP      a (scalar Cells via collect) | b (vector Cells) | c (kernel)
  WHAT     act    loans on the path view (Pool.rows of the path), 360 months
           wf     the waterfall on the path view alone (pool rows already computed)
           cond   one conditional base view at date D: loans only (path state already there)
           w6     valuation date D: base + 5 key rates (loans + waterfall) + spread, all tranches
                  (the path run that hands over the state is done before the timer)
           w6full the path run + valuation date D
           dates  the path run + 30 annual dates x (base + 5 key rates + spread): Val.flowbook
           cond6  the six loan views of date D (loans only, no waterfall)
  --mem    one run only; peak RSS and RSS after the run (no timing repeats)
  --nested 1: a date's views in one loans -> views -> months pass (LoanV / project_views)

Fresh model instance per repeat (live: rebuilt; export/compiled: new instance of the class with
the pool bound). Inputs are generated before the timer. CPU time (process) and wall time.
"""
import argparse
import gc
import json
import statistics
import time

import runtime

ap = argparse.ArgumentParser()
ap.add_argument('rep')
ap.add_argument('rt')
ap.add_argument('n', type=int)
ap.add_argument('what')
ap.add_argument('--repeats', type=int, default=7)
ap.add_argument('--workers', type=int, default=1)
ap.add_argument('--mem', action='store_true')
ap.add_argument('--date', type=int, default=5)
ap.add_argument('--path', type=int, default=1)
ap.add_argument('--banded', action='store_true')
ap.add_argument('--grouped', action='store_true')
ap.add_argument('--alive-at', type=int, default=-1, help='keep only loans maturing after this month')
ap.add_argument('--revolve', type=int, default=0, help='revolving months (new loans bought monthly)')
ap.add_argument('--k', type=int, default=50, help='purchase templates per month')
ap.add_argument('--nested', type=int, default=0, help='1: loans -> views -> months at a date (a, c)')
args = ap.parse_args()

import numpy as np      # noqa: E402
import pool as L        # noqa: E402

P = runtime.P
env = runtime.env
R = runtime.Runtime(args.rep, args.rt)
pool = L.make_pool(args.n, banded=args.banded)
n_loans = args.n
if args.grouped:
    pool, _ = L.group(pool)
if args.alive_at >= 0:
    pool = L.take(pool, np.nonzero(pool['term'] - pool['age0'] > args.alive_at)[0])
tpl = L.revolving_template(args.k) if args.revolve else None
s, d = args.path, args.date
act = s * P.VIEWS_PER_PATH
mat = np.minimum(pool['term'] - pool['age0'], P.N_MONTHS)


def loan_months(v):
    return int(np.maximum(mat - v, 0).sum())


def prepare(m):
    m.Mkt.table(s)                    # the path's market (all views): an input, built untimed
    if args.what in ('wf',):
        m.Pool.rows(act)
    elif args.what in ('cond', 'w6', 'cond6'):
        m.Pool.rows(act)
        if args.rep == 'a':
            m.Hist.states(s)
            if args.revolve:
                [m.NHist.states(s, c) for c in range(1, args.revolve + 1)]
        elif args.rep == 'b':
            m.VHist.states(s)
            if args.revolve:
                m.NVHist.states(s)
        elif args.revolve:
            m.Kern.run_new(act)
        m.WF[act].bal(P.VDATES[d], 0)


def run(m):
    w = args.what
    if w == 'act':
        return float(np.asarray(m.Pool.rows(act))[3].sum())
    if w == 'wf':
        wf = m.WF[act]
        return sum(wf.cash(u, j) for u in range(1, P.NW) for j in range(P.N_TR))
    if w == 'cond6':
        return sum(float(np.asarray(m.Pool.orig(m.Views.of(s, d, k)))[0].sum()) for k in range(-1, P.N_KR))
    if w == 'cond':
        return float(np.asarray(m.Pool.rows(m.Views.of(s, d, -1)))[0].sum())
    if w in ('w6', 'w6full'):
        return float(np.asarray(m.Val.date_vk(s, d)).sum())
    if w == 'dates':
        fb = m.Val.flowbook(s)
        return float(fb.V.sum() + fb.K.sum())
    raise ValueError(w)


work = {'act': loan_months(0), 'cond': loan_months(P.VDATES[d]),
        'w6': 6 * loan_months(P.VDATES[d]), 'cond6': 6 * loan_months(P.VDATES[d]), 'w6full': loan_months(0) + 6 * loan_months(P.VDATES[d]),
        'dates': loan_months(0) + 6 * sum(loan_months(v) for v in P.VDATES), 'wf': 0}[args.what]
if args.revolve:                    # new loans: (360 - c) months each, from their purchase month
    work += (args.k * sum(P.N_MONTHS - c for c in range(1, args.revolve + 1))
             * {'act': 1, 'cond': 1, 'cond6': 6, 'w6': 6, 'w6full': 7, 'dates': 1 + 6 * P.N_DATES, 'wf': 0}[args.what])
rec = {'rep': args.rep, 'rt': args.rt, 'tag': env.TAG, 'n': n_loans, 'rows': len(pool['bal0']),
       'alive_at': args.alive_at, 'revolve': args.revolve, 'k': args.k if args.revolve else 0,
       'what': args.what, 'nested': args.nested, 'date': d, 'v': P.VDATES[d], 'workers': args.workers,
       'loan_months': work, 'banded': args.banded, 'grouped': args.grouped,
       'load_start': env.load()[0]}
gc.collect()
if args.mem:
    rss0 = env.rss_mb()
    m = R.fresh(pool, workers=args.workers, template=tpl, revolve=args.revolve, nested=args.nested)
    prepare(m)
    t0, c0 = time.perf_counter(), time.process_time()
    chk = run(m)
    rec.update(wall=time.perf_counter() - t0, cpu=time.process_time() - c0, check=chk,
               rss_before=rss0, rss_after=env.rss_mb(), peak_rss=env.peak_rss_mb())
else:
    m = R.fresh(pool, workers=args.workers, template=tpl, revolve=args.revolve, nested=args.nested)
    prepare(m)
    t0, c0 = time.perf_counter(), time.process_time()
    chk = run(m)
    rec['warmup_wall'] = time.perf_counter() - t0
    walls, cpus = [], []
    for _ in range(args.repeats):
        del m
        gc.collect()
        m = R.fresh(pool, workers=args.workers, template=tpl, revolve=args.revolve, nested=args.nested)
        prepare(m)
        gc.collect()
        t0, c0 = time.perf_counter(), time.process_time()
        c2 = run(m)
        walls.append(time.perf_counter() - t0)
        cpus.append(time.process_time() - c0)
        assert c2 == chk or abs(c2 - chk) <= 1e-7 * abs(chk), (c2, chk)
    rec.update(wall_min=min(walls), wall_med=statistics.median(walls), cpu_min=min(cpus),
               cpu_med=statistics.median(cpus), repeats=args.repeats, check=chk,
               peak_rss=env.peak_rss_mb())
    if work:
        rec['ns_per_loan_month'] = 1e9 * min(walls) / work
rec['load_end'] = env.load()[0]
print(json.dumps(rec), flush=True)
