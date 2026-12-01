"""Evolving-universe measurements (ARCHITECTURE 4.2a) for one representation, compiled.

usage: python bench_cohort.py REP [--repeats 7] [--n 10000] [--date 25]
  REP a | b | c

1. dead rows: one valuation (V and K at date e) over a table of the L rows alive at e plus D
   matured rows (D/L = 0, 1, 3, 9; synthetic bonds that matured before month 12e), and, for (b),
   the same table with the collect domain restricted to the live rows by the driver.
2. cohorts: one valuation at e over the rows created by e as one table, versus the same rows as
   up to e+1 annual cohort blocks (cohort 0 = opening book, cohort c created at month 12c), one
   call / collect per block; and, for (a), R built per cohort block versus one table.
Each configuration: a fresh model instance per repeat; warm-up separate; per-table preparation
((a) CSR table, (b) Data/Market caches) is done before the timer -- the timer is one valuation.
"""
import argparse
import gc
import json
import statistics
import sys
import time

import numpy as np

import env

p = argparse.ArgumentParser()
p.add_argument('rep')
p.add_argument('--repeats', type=int, default=7)
p.add_argument('--n', type=int, default=10000)
p.add_argument('--date', type=int, default=25)
p.add_argument('--part', default='all', help='dead | cohorts | all')
p.add_argument('--ratios', default='0,1,3,9', help='dead/live ratios for --part dead')
args = p.parse_args()
env.use_kernel(True)
import book as B  # noqa: E402

mod = __import__(f'model_{args.rep}')
sys.path.insert(0, str(env.BUILD / f'{args.rep}{env.TAG}'))
import model_cy  # noqa: E402
import model_cy._mx_classes as _cls  # noqa: E402
assert _cls.__file__.endswith('.so')
base = model_cy.mx_model
mkt = B.market()
e = args.date
M = 12 * e


def dead_bonds(k, seed=7):
    """k bonds that matured before month M (issued before 0 or after, maturity in [12, M-12])."""
    rng = np.random.default_rng(seed)
    terms = np.array(B.TERMS)
    t = rng.choice(terms[terms * 12 <= M - 12], size=k)
    mat = rng.integers(12, M - 11, size=k)
    issue = mat - 12 * t
    return {'issue': issue.astype(np.int64), 'term': (12 * t).astype(np.int64),
            'day': rng.integers(1, 29, size=k).astype(np.int64),
            'coupon': np.round(rng.uniform(0.02, 0.06, size=k) * 800) / 800,
            'zspread': np.round(rng.uniform(0, 0.03, size=k) * 1e4) / 1e4,
            'cohort': np.zeros(k, np.int64)}


def concat(a, b):
    out = {k: np.concatenate([a[k], b[k]]) for k in a}
    order = np.argsort(out['cohort'], kind='stable')
    return {k: v[order] for k, v in out.items()}


def instance(c):
    m = type(base)()
    mod.set_inputs(m, c, mkt)
    return m


def prepare(m, c):
    """Untimed per-table work: (a) the CSR table; (b) Data/Market caches of every row."""
    if args.rep == 'a':
        m.Assets.prepared()
        for co in range(B.NDATES):
            if np.any(c['cohort'] == co):
                m.Assets.cohort_book(co)
    elif args.rep == 'b':
        for i in range(len(c['issue'])):
            m.Data.issue(i); m.Data.nflows(i); m.Data.day(i); m.Data.coupon(i); m.Data.zspread(i)


def valuation(m, c, mode, rows=None):
    if args.rep == 'a':
        A = m.Assets
        if mode == 'table':
            return A.vk_at(e)
        return [A.cohort_vk(co, e) for co in range(e + 1)]
    if args.rep == 'c':
        A = m.Arr
        if mode == 'table':
            return A.vk_at(e)
        return [A.cohort_vk(co, e) for co in range(e + 1)]
    # (b): Val.collect(e) over the domain the driver sets, then assembly
    if mode == 'table':
        m.Val.rows = tuple(rows) if rows is not None else tuple(range(len(c['issue'])))
        return mod.valuation(m, e)
    out = []
    coh = c['cohort']
    for co in range(e + 1):
        lo, hi = np.searchsorted(coh, co, 'left'), np.searchsorted(coh, co, 'right')
        m.Val.rows = tuple(range(int(lo), int(hi)))
        out.append(mod.valuation(m, e))
    return out


def measure(c, mode, rows=None, what='valuation'):
    def once():
        m = instance(c)
        prepare(m, c)
        gc.collect()
        t = time.perf_counter()
        c0 = time.process_time()
        if what == 'valuation':
            valuation(m, c, mode, rows)
        elif mode == 'table':
            m.Assets.R()
        else:
            [m.Assets.cohort_R(co) for co in range(B.NDATES)]
        return time.perf_counter() - t, time.process_time() - c0
    warm = once()
    runs = [once() for _ in range(args.repeats)]
    ts = [r[0] for r in runs]
    cs = [r[1] for r in runs]
    return {'warmup_s': warm[0], 'min_s': min(ts), 'median_s': statistics.median(ts), 'times': ts,
            'cpu_min_s': min(cs), 'cpu_median_s': statistics.median(cs)}


book = B.make_contracts(args.n)
alive = (book['issue'] <= M) & (book['issue'] + book['term'] >= M)
live = B.subset(book, np.nonzero(alive)[0])
L = len(live['issue'])
res = {'part': args.part, 'ratios': args.ratios, 'rep': args.rep, 'python': env.TAG, 'n_book': args.n, 'date': e, 'live_rows': L,
       'load_before': env.load(), 'dead_rows': [], 'cohorts': {}}
for ratio in ([int(x) for x in args.ratios.split(',')] if args.part in ('dead', 'all') else []):
    D = ratio * L
    c = concat(live, dead_bonds(D)) if D else live
    r = measure(c, 'table')
    r.update({'live': L, 'dead': D, 'total': L + D, 'domain': 'all rows'})
    res['dead_rows'].append(r)
    print(json.dumps({k: v for k, v in r.items() if k != 'times'}), file=sys.stderr)
    if args.rep == 'b' and D:
        live_idx = np.nonzero((c['issue'] <= M) & (c['issue'] + c['term'] >= M))[0]
        r = measure(c, 'table', rows=live_idx)
        r.update({'live': L, 'dead': D, 'total': L + D, 'domain': 'live rows (driver)'})
        res['dead_rows'].append(r)
        print(json.dumps({k: v for k, v in r.items() if k != 'times'}), file=sys.stderr)

created = B.subset(book, np.nonzero(book['cohort'] <= e)[0])
res['cohorts']['rows_created'] = len(created['issue'])
res['cohorts']['blocks'] = e + 1
if args.part in ('cohorts', 'all'):
    res['cohorts']['one_table'] = measure(created, 'table')
    res['cohorts']['per_cohort'] = measure(created, 'cohorts')
if args.rep == 'a' and args.part in ('cohorts', 'all'):
    res['cohorts']['R_one_table'] = measure(book, 'table', what='R')
    res['cohorts']['R_per_cohort_50'] = measure(book, 'cohorts', what='R')
res['load_after'] = env.load()
print(json.dumps(res))
