"""X1, loop placement A2s (months in a loop inside one function): timing of the monthly loop.

usage (one measurement per process, under the lock, pinned):
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python time_a2s.py RUN [--notime]
        [--months N] [--emit none|full] [--root CAPTURE] [--tag TAG]
Appends one JSON line to results/timing_a2s.jsonl.

Protocol (X1-SPEC §6): decisions in replay mode (captured plans applied, not solved); path-level
inputs (contexts, pools attached, liability arrays) built before the clock and timed
separately; the clock covers the month loop from the opening carry to the last month.

Split of the loop:
- kernel: ``assetlib.values``, ``portfoliolib.receipts_ccy``, ``portfoliolib.mtm_by_netting``
  (PLAN §9 (a): the three library calls of the P0 floor), timed per call when timing is on;
- decision-time book building: the new cohort at a decision (rows taken from the pool,
  valued for the price paid, attached, receipts table) and merges (attach, receipts table);
- outside the kernels: the rest (the step's Python, trade application, funding rule, sweep...).
With ``--notime`` only the loop total is taken (the timer overhead is the difference).
With ``--breakdown`` the outside-kernel part is split further (outermost-only timers): trade
application (checks, trade cash, FX, units after trades), the funding rule, the monthly policies
(collateral, sweep, operating base, need, merge test, haircut rates, liquidity) and the rest of
the step (P0's "step overhead": bookkeeping, sums, records).
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


class _T:
    new = merge = 0.0
    n_new = n_merge = 0


def _wrap():
    f_new, f_merge = st.new_cohort_from_pool, st._merge

    def new(*a, **k):
        t0 = _pc()
        r = f_new(*a, **k)
        _T.new += _pc() - t0
        _T.n_new += 1
        return r

    def merge(*a, **k):
        t0 = _pc()
        r = f_merge(*a, **k)
        _T.merge += _pc() - t0
        _T.n_merge += 1
        return r
    st.new_cohort_from_pool, st._merge = new, merge


GROUPS = {
    'trades': [('st', '_apply_plan'), ('pf', 'apply'), ('st', '_any_matured'), ('st', '_enc_after')],
    'funding_rule': [('P', 'funding')],
    'policies': [('P', 'collateral'), ('P', 'sweep'), ('P', 'operating_base'),
                 ('P', 'funding_need'), ('P', 'merge_ids'), ('P', 'haircut_rates'),
                 ('mh', 'liquidity')],
}
_B = {k: 0.0 for k in GROUPS}
_depth = [0]


def _wrap_breakdown():
    """Outermost-only timers on the step's non-kernel parts (a call inside another timed call
    is counted once, in the outer group)."""
    from almcore import portfoliolib as pf
    from model import helpers as mh
    owners = {'st': st, 'pf': pf, 'mh': mh, 'P': st.Policies}
    for g, fns in GROUPS.items():
        for o, name in fns:
            obj = owners[o]
            f = getattr(obj, name)

            def w(*a, _f=f, _g=g, **k):
                if _depth[0]:
                    return _f(*a, **k)
                _depth[0] += 1
                t0 = _pc()
                try:
                    return _f(*a, **k)
                finally:
                    _B[_g] += _pc() - t0
                    _depth[0] -= 1
            setattr(obj, name, w)
    import step as _s
    if hasattr(_s, 'pf'):
        _s.pf = pf


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d     # noqa: E731
    timing = '--notime' not in a
    n_months = int(opt('--months', 0))
    emit = opt('--emit', 'none')
    root = opt('--root', env.CAPTURE)
    load = os.getloadavg()

    t0 = _pc()
    path, spec, S, P, strat = setup_run(root, run, 'replay')
    months = list(path.cap.months)
    if n_months:
        months = months[:n_months]
    mis = [path.month_inputs(t, spec) for t in months]       # contexts built here
    for dm in path.cap.manifest['decisions']:
        if dm in set(months):
            path.pool(dm)                                     # pools attached here
    P.emit = st.emit_none if emit == 'none' else None
    c0, _ = st.opening_carry(path, spec, P)
    t_setup = _pc() - t0

    _wrap()
    breakdown = '--breakdown' in a
    if breakdown:
        _wrap_breakdown()
    st.KERNEL.reset()
    st.KERNEL.timing = timing
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t1 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    t_loop = _pc() - t1
    K = st.KERNEL.as_dict()
    kern = K['t_values'] + K['t_receipts'] + K['t_mtm']
    res = dict(run=run, months=len(months), emit=emit, timing=timing, tag=opt('--tag', ''),
               loadavg_start=load, cpu=os.sched_getaffinity(0).__len__(),
               setup_s=t_setup, loop_s=t_loop, kernel=K,
               kernel_s=kern if timing else None,
               book_building_s=_T.new + _T.merge, n_new=_T.n_new, n_merge=_T.n_merge,
               outside_s=(t_loop - kern - _T.new - _T.merge) if timing else None,
               outside_incl_building_s=(t_loop - kern) if timing else None,
               values_us_per_row=(1e6 * K['t_values'] / K['rows_values']) if timing else None,
               maxrss_before_loop_mb=rss0 / 1024,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               final_cash=float(np.sum(carry.cash)))
    if breakdown and timing:
        res['breakdown_s'] = dict(_B)
        res['breakdown_s']['step_overhead'] = res['outside_s'] - sum(_B.values())
    out = HERE / 'results' / 'timing_a2s.jsonl'
    with open(out, 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(res, default=float))


if __name__ == '__main__':
    main()
