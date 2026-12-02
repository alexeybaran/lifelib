"""One ABS-2 measurement in this (fresh) process; prints one JSON line.

usage: python bench.py VARIANT N WHAT [--rt compiled] [--repeats 7] [--threads 1] [--workers 1]
                       [--date 5] [--mem] [--revolve 0] [--unrounded] [--fixed]
                       [--fixed-tranches]
  VARIANT  fused (i) | tables (ii) | chunked (ii-c) | cells (iv: rates from Cells)
           | user_age (rates by age from Cells) | cpr_age (CPR by age, standard default)
  WHAT     path   loans on the path: Path[1].rows() (pool rows, states at the 30 dates)
           pathwf the same + the waterfall on the path (receipts)
           date   one valuation date (v = 12 * date): its six views (loans + waterfall) and the
                  spread bump: Date.collect() over that date only (the path run done untimed)
           dates  the path run + 30 annual dates: Book.book(1)
  --threads  the library's threads (Behaviour.threads); --workers  modelx collect workers
  --mem      one run: peak RSS and RSS after (fresh process), no repeats

A fresh model instance per repeat (export/compiled: a new instance of the built class with the
tape bound); inputs are generated before the timer. Wall and process CPU time.
"""
import argparse
import gc
import json
import statistics
import time

import runtime

ap = argparse.ArgumentParser()
ap.add_argument('variant')
ap.add_argument('n', type=int)
ap.add_argument('what')
ap.add_argument('--rt', default='compiled')
ap.add_argument('--repeats', type=int, default=7)
ap.add_argument('--threads', type=int, default=1)
ap.add_argument('--workers', type=int, default=1)
ap.add_argument('--chunk', type=int, default=256)
ap.add_argument('--date', type=int, default=5)
ap.add_argument('--mem', action='store_true')
ap.add_argument('--revolve', type=int, default=0)
ap.add_argument('--unrounded', action='store_true', help='fixed coupons off the 1/8 grid')
ap.add_argument('--fixed', action='store_true', help='every loan fixed-rate')
ap.add_argument('--fixed-tranches', action='store_true', help='no floating tranche coupon')
args = ap.parse_args()

import numpy as np          # noqa: E402
import params as P          # noqa: E402
import pool as PL           # noqa: E402
from parity import VARIANTS  # noqa: E402

env = runtime.env
R = runtime.Runtime(args.rt)
pool = PL.make_pool(args.n, rounded=not args.unrounded)
if args.fixed:
    pool['kind'][:] = 0
terms = {'tr_float': (0, 0, 0, 0)} if args.fixed_tranches else None
tpl = sched = None
if args.revolve:
    tpl = PL.revolving_template(50)
    sched = PL.purchase_schedule(args.revolve, 50)
inputs = dict(VARIANTS[args.variant], threads=args.threads, chunk=args.chunk)
d = args.date
v = P.VDATES[d]


def fresh():
    m = R.fresh(pool, tpl, sched, workers=args.workers, terms=terms, **inputs)
    if args.what == 'date':
        m.Path.date_filter = (d,)
    return m


def prepare(m):
    p = m.Path[1]
    p.lnp()
    if args.what == 'date':
        p.rows()
        p.state(d)
        if args.revolve:
            p.nstate(d)
        p.live_dates()
        p.Deal.bal(v, 0)


def run(m):
    p = m.Path[1]
    if args.what == 'path':
        return float(np.asarray(p.rows())[4].sum())
    if args.what == 'pathwf':
        p.rows()
        return sum(p.receipt(j, w) for j in range(4) for w in range(P.NW))
    if args.what == 'date':
        vk = p.Date.collect().individual[d].vk
        return float(np.asarray(vk).sum())
    if args.what == 'dates':
        fb = m.Book.book(1)
        return float(fb.V.sum() + fb.K.sum())
    raise ValueError(args.what)


mat = np.minimum(pool['term'] - pool['age0'], P.N_MONTHS)


def loan_months(v0):
    return int(np.maximum(mat - v0, 0).sum())


work = {'path': loan_months(0), 'pathwf': loan_months(0), 'date': 6 * loan_months(v),
        'dates': loan_months(0) + 6 * sum(loan_months(x) for x in P.VDATES)}[args.what]
rec = {'variant': args.variant, 'rt': args.rt, 'tag': env.TAG, 'n': args.n, 'what': args.what,
       'v': v if args.what == 'date' else None, 'threads': args.threads, 'workers': args.workers,
       'chunk': args.chunk, 'revolve': args.revolve, 'unrounded': args.unrounded,
       'fixed': args.fixed, 'fixed_tranches': args.fixed_tranches,
       'loan_months': work,
       'load_start': env.load()[0]}
gc.collect()
if args.mem:
    rss0 = env.rss_mb()
    m = fresh()
    prepare(m)
    t0, c0 = time.perf_counter(), time.process_time()
    chk = run(m)
    rec.update(wall=time.perf_counter() - t0, cpu=time.process_time() - c0, check=chk,
               rss_before=rss0, rss_after=env.rss_mb(), peak_rss=env.peak_rss_mb())
else:
    m = fresh()
    prepare(m)
    t0 = time.perf_counter()
    chk = run(m)
    rec['warmup_wall'] = time.perf_counter() - t0
    walls, cpus = [], []
    for _ in range(args.repeats):
        del m
        gc.collect()
        m = fresh()
        prepare(m)
        gc.collect()
        t0, c0 = time.perf_counter(), time.process_time()
        c2 = run(m)
        walls.append(time.perf_counter() - t0)
        cpus.append(time.process_time() - c0)
        assert c2 == chk or abs(c2 - chk) <= 1e-9 * abs(chk), (c2, chk)
    rec.update(wall_min=min(walls), wall_med=statistics.median(walls), cpu_min=min(cpus),
               cpu_med=statistics.median(cpus), repeats=args.repeats, check=chk,
               peak_rss=env.peak_rss_mb())
    if work:
        rec['ns_per_loan_month'] = 1e9 * min(walls) / work
rec['load_end'] = env.load()[0]
print(json.dumps(rec), flush=True)
