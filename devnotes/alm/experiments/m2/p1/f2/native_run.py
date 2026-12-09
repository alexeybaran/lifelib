"""F2: the step with the native kernel entry (``m2/native/nkern/nstep``, hosts in ``m2/nhost.py``).

usage:
  python native_run.py check RUN [replay|strategy] HOST [--root CAPTURE] [--tag TAG]
      identity against the capture (compare.compare); writes results/identity_<run>_<mode>_<host>.json
  quiet-run taskset -c 3 python native_run.py time RUN HOST [--notime] [--root CAPTURE] [--tag TAG]
      monthly loop timing (X1-SPEC §6 protocol as time_a2s.py: replay mode, contexts and pools
      built before the clock, emit nothing); appends to results/timing.jsonl
  python native_run.py build-model DIR      export the NHost model (for modelx-cython)
HOST: m1        Milestone I entry (A2's step as it was; the reference)
      py        native entry, plain-Python host, zero-unit rows skipped (X17 (iii))
      py-all    native entry, plain-Python host, every row valued
      cy / cy-all   the same loop in a modelx Cell compiled with native_kernels (DIR/cy)
      ex / ex-all   that Cell exported, not compiled (Python), for reference
Compiled hosts need PYTHONPATH with the modelx and modelx-cython forks and --model DIR.
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parents[0] / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
import nhost  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


def make_host(name, P, model_dir=None):
    if name == 'm1':
        return None, None
    nk = nhost.load()
    all_rows = name.endswith('-all')
    kind = name.split('-')[0]
    if kind == 'py':
        return nhost.PyHost(nk, P.C, P.NS, all_rows), None
    d = Path(model_dir).resolve()
    if kind == 'cy':
        sys.path.insert(0, str(d / 'cy'))
        import NHost_nomx_cy as mod
    elif kind == 'ex':
        sys.path.insert(0, str(d))
        import NHost_nomx as mod
    else:
        raise SystemExit(f'host {name!r}')
    m = mod.mx_model
    return nhost.CompiledHost(nk, P.C, P.NS, m.S, all_rows), m


def opt(a, k, d):
    return a[a.index(k) + 1] if k in a else d


def check(a):
    import compare
    run = int(a[0]) if a[0].isdigit() else a[0]
    mode, host = a[1], a[2]
    root = opt(a, '--root', env.CAPTURE)
    path, spec, S, P, strat = setup_run(root, run, mode)
    H, model = make_host(host, P, opt(a, '--model', None))
    if H is not None:
        nhost.install(P, H)
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    c0, _ = st.opening_carry(path, spec, P)
    st.KERNEL.reset()
    t0 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    t_loop = _pc() - t0
    summ, per = compare.compare(path.cap, em)
    res = dict(run=run, mode=mode, host=host, capture=str(root), summary=summ,
               kernel=st.KERNEL.as_dict(), seconds=dict(loop=t_loop),
               fallback_months=getattr(H, 'fallback_months', None),
               note='functional run, not a timing measurement')
    tag = opt(a, '--tag', '')
    out = HERE / 'results' / f'identity_{run}_{mode}_{host}{tag}.json'
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(dict(run=run, mode=mode, host=host, worst=summ['worst'],
                          plan_mismatch=summ['n_plan_mismatch'],
                          cohort_mismatch=summ['n_cohort_mismatch'],
                          rows=st.KERNEL.rows_values), default=float))


def timing(a):
    run = int(a[0]) if a[0].isdigit() else a[0]
    host = a[1]
    timing_on = '--notime' not in a
    root = opt(a, '--root', env.CAPTURE)
    load = os.getloadavg()
    t0 = _pc()
    path, spec, S, P, strat = setup_run(root, run, 'replay')
    H, model = make_host(host, P, opt(a, '--model', None))
    if H is not None:
        nhost.install(P, H)
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    P.emit = st.emit_none
    c0, _ = st.opening_carry(path, spec, P)
    t_setup = _pc() - t0
    # book building at decisions, as time_a2s.py (decision-only work)
    bb = [0.0]
    f_new, f_merge = st.new_cohort_from_pool, st._merge

    def new(*x, **k):
        t1 = _pc()
        r = f_new(*x, **k)
        bb[0] += _pc() - t1
        return r

    def merge(*x, **k):
        t1 = _pc()
        r = f_merge(*x, **k)
        bb[0] += _pc() - t1
        return r
    st.new_cohort_from_pool, st._merge = new, merge
    st.KERNEL.reset()
    st.KERNEL.timing = timing_on
    t1 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    t_loop = _pc() - t1
    K = st.KERNEL.as_dict()
    kern = K['t_values'] + K['t_receipts'] + K['t_mtm']
    res = dict(run=run, host=host, timing=timing_on, tag=opt(a, '--tag', ''), root=str(root),
               loadavg_start=load, setup_s=t_setup, loop_s=t_loop, kernel=K,
               kernel_s=kern if timing_on else None, book_building_s=bb[0],
               outside_s=(t_loop - kern - bb[0]) if timing_on else None,
               fallback_months=getattr(H, 'fallback_months', None),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               final_cash=float(np.sum(carry.cash)))
    with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(res, default=float))


def build_model(a):
    d = Path(a[0])
    d.mkdir(parents=True, exist_ok=True)
    m = nhost.build_model()
    m.export(str(d / 'NHost_nomx'))
    print('exported', d / 'NHost_nomx')


if __name__ == '__main__':
    cmd, rest = sys.argv[1], sys.argv[2:]
    {'check': check, 'time': timing, 'build-model': build_model}[cmd](rest)
