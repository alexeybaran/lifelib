"""F1: reconcile the step loop's kernel time (A2, X1: 1.61 s rule run / 1.32 s optimiser run)
with P0's bare loop of the same calls (1.36 / 0.95 s, ``p0/results/monthly_floor_run*.json``).

usage (one measurement per process, under the lock, pinned):
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python reconcile.py RUN ORDER
ORDER: ``step-first``  the step loop on cold contexts (A2's measurement), then the bare loops
                       (warm), then the step loop again (warm)
       ``bare-first``  P0's bare loop on cold contexts, then warm repeats, then the step (warm)
Appends one JSON line to results/reconcile.jsonl.

Bare loops (no Cells, no plan logic; contexts, attached books, receipts tables built before):
  p0       P0's loop: for every month t and cohort d held at t-1: assetlib.values,
           receipts_ccy, mtm_by_netting (one), as ``p0/measure_monthly_floor.py``
  p0_vals  the same, values only
  ext      p0 + the calls the step makes on top: a second mtm_by_netting per closing cohort
           (post-trade margin) and assetlib.values of the decision's new cohort
Each bare loop is also timed with the step's per-call timers (``timers``) to size their cost.
"""
import gc
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parents[0] / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
from almcore import assetlib, portfoliolib as pf  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    order = a[1]
    load = os.getloadavg()
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'replay')
    cap = path.cap
    months = list(cap.months)
    mis = [path.month_inputs(t, spec) for t in months]        # contexts built, never valued
    for dm in cap.manifest['decisions']:
        path.pool(dm)
    P.emit = st.emit_none
    C, NS = path.C, path.NS
    # bare-loop inputs, as P0 (held at t-1 from the capture; books attached by the harness)
    held = {t: (cap.opening['q'] if t == months[0] else cap.monthly[t - 1]['q']) for t in months}
    closing = {t: cap.monthly[t]['q'] for t in months}
    att = {d: path.attach(cap.books[d], f'cohort {d}') for d in cap.books}
    R = {d: path.receipts_table(att[d]) for d in att}
    ctx = {t: mis[i].ctx for i, t in enumerate(months)}
    dec = set(cap.manifest['decisions'])
    newc = {t: t + 1 for t in months if t in dec and (t + 1) in att}
    zero_pvd = {d: np.zeros(att[d].npkg) for d in att}
    counts = dict(cohort_months=sum(len(held[t]) for t in months),
                  package_months=sum(att[d].npkg for t in months for d in held[t]),
                  post_mtm_calls=sum(len(closing[t]) for t in months),
                  new_cohorts=len(newc),
                  new_rows=sum(att[newc[t]].npkg for t in newc))

    def p0():
        for t in months:
            c = ctx[t]
            for d, q in held[t].items():
                v = assetlib.values(att[d], c)
                pf.receipts_ccy(att[d], R[d], q, t, C, 0.0)
                pf.mtm_by_netting(att[d], q, v.pvd, NS)

    def p0_vals():
        for t in months:
            c = ctx[t]
            for d in held[t]:
                assetlib.values(att[d], c)

    def ext():
        for t in months:
            c = ctx[t]
            pvd = {}
            for d, q in held[t].items():
                v = assetlib.values(att[d], c)
                pvd[d] = v.pvd
                pf.receipts_ccy(att[d], R[d], q, t, C, 0.0)
                pf.mtm_by_netting(att[d], q, v.pvd, NS)
            if t in newc:
                d = newc[t]
                pvd[d] = assetlib.values(att[d], c).pvd
            for d, q in closing[t].items():
                pf.mtm_by_netting(att[d], q, pvd.get(d, zero_pvd[d]), NS)

    def p0_timers():
        """p0 with the step's kernel timers (kvalues / kreceipts / kmtm) around each call."""
        st.KERNEL.reset()
        st.KERNEL.timing = True
        for t in months:
            c = ctx[t]
            for d, q in held[t].items():
                v = st.kvalues(att[d], c)
                st.kreceipts(att[d], R[d], q, t, C, 0.0)
                st.kmtm(att[d], q, v.pvd, NS)
        st.KERNEL.timing = False

    def timed(fn):
        gc.collect()
        t0 = _pc()
        fn()
        return _pc() - t0

    def step_loop():
        c0, _ = st.opening_carry(path, spec, P)
        st.KERNEL.reset()
        st.KERNEL.timing = True
        gc.collect()
        t0 = _pc()
        st.run_loop(c0, mis, P, strat)
        loop = _pc() - t0
        K = st.KERNEL.as_dict()
        st.KERNEL.timing = False
        return dict(loop_s=loop, kernel_s=K['t_values'] + K['t_receipts'] + K['t_mtm'], **K)

    out = dict(run=run, order=order, loadavg_start=load, counts=counts)
    if order == 'step-first':
        out['step_cold'] = step_loop()
        out['p0_warm'] = [timed(p0) for _ in range(3)]
        out['p0_vals_warm'] = [timed(p0_vals) for _ in range(3)]
        out['ext_warm'] = [timed(ext) for _ in range(3)]
        tm = []
        for _ in range(3):
            s = timed(p0_timers)
            K = st.KERNEL.as_dict()
            tm.append(dict(wall_s=s, inside_s=K['t_values'] + K['t_receipts'] + K['t_mtm'],
                           t_values=K['t_values'], t_receipts=K['t_receipts'], t_mtm=K['t_mtm']))
        out['p0_timers_warm'] = tm
        out['step_warm'] = [step_loop() for _ in range(2)]
    elif order == 'bare-first':
        out['p0_cold'] = timed(p0)
        out['p0_warm'] = [timed(p0) for _ in range(2)]
        out['p0_vals_warm'] = [timed(p0_vals) for _ in range(3)]
        out['step_warm'] = [step_loop() for _ in range(2)]
    elif order == 'vals-first':
        out['p0_vals_cold'] = timed(p0_vals)
        out['p0_vals_warm'] = [timed(p0_vals) for _ in range(2)]
        out['ext_warm'] = [timed(ext) for _ in range(2)]
    elif order == 'ext-first':
        out['ext_cold'] = timed(ext)
        out['ext_warm'] = [timed(ext) for _ in range(2)]
    else:
        raise SystemExit(f'order {order!r}')
    # timer cost: one perf_counter pair
    n = 200000
    t0 = _pc()
    for _ in range(n):
        x = _pc()
        x = _pc() - x
    out['perf_counter_pair_ns'] = 1e9 * (_pc() - t0) / n
    out['loadavg_end'] = os.getloadavg()
    with open(HERE / 'results' / 'reconcile.jsonl', 'a') as f:
        f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(out, default=float))


if __name__ == '__main__':
    main()
