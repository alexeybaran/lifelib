"""F5: identity and loop timings of the step on the captures of other paths (capture_path.py).

usage:
  python paths_run.py check S RUN MODE HOST      -> results/identity_p<S>_<RUN>_<MODE>_<HOST>.json
  quiet-run taskset -c 3 python paths_run.py time S RUN HOST [MODE]   -> results/timing.jsonl
S: path (0 = /root/alm_build/m2/capture, else /root/alm_build/m2/capture_p<S>); MODE replay |
strategy; HOST as f2/native_run.py (m1: Milestone I entry; py: native entry, rows held).
Timing protocol as f2/native_run.py time (X1-SPEC §6): contexts and pools built before the clock,
emit nothing; strategy mode adds the decisions."""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'f2'))
import native_run as nr  # noqa: E402  (sets up env, m2/ and x01/ on sys.path)
from native_run import st, nhost, setup_run, np  # noqa: E402

_pc = time.perf_counter


def root(s):
    return '/root/alm_build/m2/capture' if int(s) == 0 else f'/root/alm_build/m2/capture_p{s}'


def check(a):
    import compare
    s, run, mode, host = int(a[0]), int(a[1]), a[2], a[3]
    path, spec, S, P, strat = setup_run(root(s), run, mode)
    H, _ = nr.make_host(host, P)
    if H is not None:
        nhost.install(P, H)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    c0, _ = st.opening_carry(path, spec, P)
    st.KERNEL.reset()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    summ, per = compare.compare(path.cap, em)
    res = dict(path=s, run=run, mode=mode, host=host, root=root(s), summary=summ,
               rows_valued=st.KERNEL.rows_values, note='functional run')
    (HERE / 'results' / f'identity_p{s}_{run}_{mode}_{host}.json').write_text(
        json.dumps(res, indent=1, default=float))
    print(json.dumps(dict(path=s, run=run, mode=mode, host=host, worst=summ['worst'],
                          plan_mismatch=summ['n_plan_mismatch'],
                          cohort_mismatch=summ['n_cohort_mismatch'],
                          rows=st.KERNEL.rows_values), default=float))


def timing(a):
    s, run, host = int(a[0]), int(a[1]), a[2]
    mode = a[3] if len(a) > 3 else 'replay'
    load = os.getloadavg()
    path, spec, S, P, strat = setup_run(root(s), run, mode)
    H, _ = nr.make_host(host, P)
    if H is not None:
        nhost.install(P, H)
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    P.emit = st.emit_none
    c0, _ = st.opening_carry(path, spec, P)
    dt = [0.0]
    if mode == 'strategy':
        inner = strat.plan

        def timed(*x):
            t1 = _pc()
            try:
                return inner(*x)
            finally:
                dt[0] += _pc() - t1
        strat.plan = timed
    st.KERNEL.reset()
    st.KERNEL.timing = True
    t1 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    loop = _pc() - t1
    K = st.KERNEL.as_dict()
    kern = K['t_values'] + K['t_receipts'] + K['t_mtm']
    res = dict(path=s, run=run, host=host, mode=mode, loadavg_start=load, loop_s=loop,
               kernel_s=kern, decision_s=dt[0], outside_s=loop - kern - dt[0],
               rows_valued=K['rows_values'],
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    {'check': check, 'time': timing}[sys.argv[1]](sys.argv[2:])
