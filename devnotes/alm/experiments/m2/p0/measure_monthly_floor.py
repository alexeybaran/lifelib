"""P0 A2 (thresholds): what Milestone I's monthly library calls cost in a hot loop, from the capture,
and how much of the valuation is spent on matured rows and on per-cohort calls.

usage: HOME=/root PYTHONPATH=/home/user/alm_build/review-plat1 \
       /home/user/alm_build/quiet-run taskset -c 1 /root/.venv-alm/bin/python measure_monthly_floor.py RUN

One process, compiled kernels (ALM_BUILD=/root/alm_build/core1).  Contexts, attached books and
receipts tables are built first and not timed (they are inputs of the step).  Then, minimum of 3
repeats each:
  per_cohort   for every month t and every cohort d held before it: assetlib.values,
               portfoliolib.receipts_ccy, portfoliolib.mtm_by_netting -- the library calls of
               Milestone I's monthly loop, in the same order and on the same arguments, with no
               modelx Cells around them (the run's Cells, caches and plan logic excluded)
  values_only  the same, assetlib.values alone
  stacked      at 12 sample months: all cohorts held concatenated into one book once (not timed),
               then one values call -- against the per-cohort calls of those months
  live_only    at the same sample months: the held cohorts cut to their live rows (units != 0 and
               not matured) -- how much of a call's cost is rows that are no longer held
Prints one JSON line.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'capture'))
import loader  # noqa: E402

loader.use_core()
import numpy as np  # noqa: E402
from almcore import assetlib, portfoliolib as pf  # noqa: E402


def best(fn, n=3):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return min(ts), ts


def main():
    run = int(sys.argv[1])
    cap = loader.Capture(loader.DEFAULT_ROOT, run)
    man = cap.manifest
    C, NS = man['C'], man['NS']
    months = list(cap.months)
    held = {t: (cap.opening['q'] if t == months[0] else cap.monthly[t - 1]['q']) for t in months}
    t0 = time.perf_counter()
    ctx = {t: cap.ctx(t) for t in months}
    att = {d: cap.attached(d) for d in cap.books}
    fix = cap.market['fixings']
    R = {d: assetlib.receipts(att[d], fix, 0, man['T']) for d in att}
    setup_s = time.perf_counter() - t0
    out = dict(run=run, setup_s=setup_s, months=len(months),
               cohort_months=sum(len(held[t]) for t in months))

    # items: packages per call, live packages, legs
    npkg = sum(att[d].npkg for t in months for d in held[t])
    live = 0
    for t in months:
        date = ctx[t].date
        for d, q in held[t].items():
            live += int(((q != 0) & (att[d].book.pk_last_pay > date)).sum())
    out.update(package_months=npkg, live_package_months=live)

    def per_cohort():
        for t in months:
            c = ctx[t]
            for d, q in held[t].items():
                v = assetlib.values(att[d], c)
                pf.receipts_ccy(att[d], R[d], q, t, C, 0.0)
                pf.mtm_by_netting(att[d], q, v.pvd, NS)

    def values_only():
        for t in months:
            c = ctx[t]
            for d in held[t]:
                assetlib.values(att[d], c)

    out['per_cohort_s'], out['per_cohort_all'] = best(per_cohort)
    out['values_only_s'], out['values_only_all'] = best(values_only)

    # stacked and live-only at sample months
    sample = months[::50]
    stk, cut = {}, {}
    for t in sample:
        ds = sorted(held[t])
        stk[t] = assetlib.attach(assetlib.concat([cap.books[d] for d in ds]),
                                 cap.market['set_info'], cap.universe['csas'])
        date = ctx[t].date
        cut[t] = []
        for d in ds:
            rows = np.nonzero((held[t][d] != 0) & (att[d].book.pk_last_pay > date))[0]
            if len(rows):
                cut[t].append(assetlib.attach(assetlib.take(cap.books[d], rows),
                                              cap.market['set_info'], cap.universe['csas']))

    def sample_per_cohort():
        for t in sample:
            for d in held[t]:
                assetlib.values(att[d], ctx[t])

    def sample_stacked():
        for t in sample:
            assetlib.values(stk[t], ctx[t])

    def sample_live():
        for t in sample:
            for a in cut[t]:
                assetlib.values(a, ctx[t])

    # the stacked pv equals the per-cohort pv concatenated (same kernel, same rows)
    t = sample[len(sample) // 2]
    ref = np.concatenate([assetlib.values(att[d], ctx[t]).pv for d in sorted(held[t])])
    out['stacked_equal'] = bool(np.array_equal(ref, assetlib.values(stk[t], ctx[t]).pv))
    out['sample_months'] = sample
    out['sample_cohort_calls'] = sum(len(held[t]) for t in sample)
    out['sample_package_rows'] = int(sum(stk[t].npkg for t in sample))
    out['sample_live_rows'] = int(sum(a.npkg for t in sample for a in cut[t]))
    out['sample_per_cohort_s'], _ = best(sample_per_cohort, 5)
    out['sample_stacked_s'], _ = best(sample_stacked, 5)
    out['sample_live_only_s'], _ = best(sample_live, 5)
    out['loadavg'] = open('/proc/loadavg').read().split()[:3]
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    main()
