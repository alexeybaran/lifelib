"""X17 (v): N runs on one path with different opening sizes, sharing the path's instrument
universe (per-unit value tables) against independent valuation.

usage:
  /root/.venv-alm/bin/python universe_runs.py CONFIG [--run runberm] [--factors 0.8,0.9,1,1.1,1.2]
                                              [--mode strategy|replay] [--time] [--check]
CONFIG:
  indep     each run values its own held rows (``valuers.Rows``), pools dropped after each
            decision (today's harness)
  shared    one ``universe.Universe(keep=True)`` for the path, runs one after another; the
            decision quantities of the path (pool values with risk, candidate unit table)
            shared between runs
  lockstep  ``Universe(keep=False)``: the runs advance month by month together, a month's
            tables dropped when the next month starts; decision quantities shared
  decisions as indep, with the decision quantities shared (separates the two savings)

--check  (functional) also runs ``indep`` in the same process and compares every run's
         monthly figures exactly; the run at factor 1 is compared with the capture.
--time   under quiet-run; one line to results/universe_runs.jsonl.

Opening sizes: ``Scaled.amount`` times each factor (the Bermuda-trial case: N runs on one
path).  Contexts, month inputs are built once before the clock and shared by all configs.
"""
import dataclasses
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import compare  # noqa: E402
import pathdata  # noqa: E402
import step as st  # noqa: E402
import universe  # noqa: E402
import valuers  # noqa: E402

_pc = time.perf_counter
FIELDS = ('cash', 'coll', 'value', 'value_pre', 'cash_floor', 'funding_need', 'receipts')


def emit_small(M):
    d = {k: getattr(M, k) for k in FIELDS}
    d['q'] = {k: np.array(v) for k, v in M.qty.items()}
    d['t'] = M.t
    return d


def make_run(path, spec, run_id, factor, mode, emit):
    o = spec.opening
    sp = dataclasses.replace(spec, opening=dataclasses.replace(o, amount=o.amount * factor))
    S = st.strategy_object(path, sp)
    P = st.make_policies(path, sp, S.params, S, trial=run_id, emit=emit, funding='m1')  # F8
    import reinvest
    P.reinvest_policy = reinvest.reinvest
    if mode == 'replay':
        plans = path.cap.plans
        strat = st.Replay({t: plans[t] for t in path.cap.manifest['decisions']})
    else:
        import decide
        strat = decide.Deciding(S, trial=run_id)
    return sp, P, strat


def run_config(config, path, spec, run_id, mis, factors, mode, emit):
    """Returns (per-run outputs, stats)."""
    U = None
    if config in ('shared', 'lockstep'):
        U = universe.Universe(path, keep=(config == 'shared'))
    if config in ('shared', 'lockstep', 'decisions'):
        universe.share_decisions(path)
    runs = []
    for f in factors:
        sp, P, strat = make_run(path, spec, run_id, f, mode, emit)
        if U is None:
            P.valuer = valuers.Rows()
        else:
            P.valuer = universe.Shared(U)
            strat = universe.Recording(strat, P.valuer)
        runs.append([sp, P, strat])
    st.KERNEL.reset()
    st.KERNEL.timing = True
    outs, per_run = [], []
    t_all = _pc()
    if config == 'lockstep':
        carries = []
        for sp, P, strat in runs:
            c0, _ = st.opening_carry(path, sp, P)
            carries.append(c0)
        outs = [[] for _ in runs]
        for mi in mis:
            for i, (sp, P, strat) in enumerate(runs):
                carries[i], em = st.step(carries[i], mi, P, strat)
                outs[i].append(em)
    else:
        for sp, P, strat in runs:
            t0 = _pc()
            k0 = st.KERNEL.t_values
            r0 = st.KERNEL.rows_values
            c0, _ = st.opening_carry(path, sp, P)
            carry, em, _ = st.run_loop(c0, mis, P, strat)
            outs.append(em)
            per_run.append(dict(loop_s=_pc() - t0, values_s=st.KERNEL.t_values - k0,
                                rows=st.KERNEL.rows_values - r0))
    t_all = _pc() - t_all
    K = st.KERNEL.as_dict()
    stats = dict(config=config, n_runs=len(runs), total_s=t_all, values_s=K['t_values'],
                 rows_served=K['rows_values'], n_values=K['n_values'],
                 receipts_s=K['t_receipts'], mtm_s=K['t_mtm'], per_run=per_run)
    if U is not None:
        stats['universe'] = U.stats()
    if config in ('shared', 'lockstep', 'decisions'):
        stats['shared_decisions'] = len(path.shared_decision)
        del path.shared_decision
        del path.drop_pool          # back to the class method
    return outs, stats


def diff(a, b):
    """Largest absolute difference over the compared fields and units, and months differing."""
    worst, months = 0.0, 0
    for x, y in zip(a, b):
        w = 0.0
        for k in FIELDS:
            u, v = np.asarray(x[k], float), np.asarray(y[k], float)
            if u.shape != v.shape:
                w = float('inf')
                continue
            m = np.abs(u - v)
            m = m[~(np.isnan(u) & np.isnan(v))]
            if m.size:
                w = max(w, float(m.max()))
        if set(x['q']) != set(y['q']):
            w = float('inf')
        else:
            for d in x['q']:
                if x['q'][d].shape != y['q'][d].shape:
                    w = float('inf')
                elif len(x['q'][d]):
                    w = max(w, float(np.max(np.abs(x['q'][d] - y['q'][d]))))
        worst = max(worst, w)
        months += w != 0.0
    return worst, months


def main():
    a = sys.argv[1:]
    config = a[0]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d   # noqa: E731
    run = opt('--run', 'runberm')
    run = int(run) if run.isdigit() else run
    factors = [float(x) for x in opt('--factors', '0.8,0.9,1,1.1,1.2').split(',')]
    mode = opt('--mode', 'strategy')
    timing = '--time' in a
    check = '--check' in a
    load = os.getloadavg()
    path = pathdata.PathData(env.CAPTURE, run)
    spec = path.cap.run_spec['spec']
    run_id = int(path.cap.manifest['run'])
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for mi in mis:                       # contexts built before the clock (X1-SPEC §6)
        mi.ctx
    if timing:
        outs, stats = run_config(config, path, spec, run_id, mis, factors, mode, st.emit_none)
        stats.update(run=run, mode=mode, factors=factors, loadavg_start=load)
        with open(HERE / 'results' / 'universe_runs.jsonl', 'a') as f:
            f.write(json.dumps(stats) + '\n')
        print(json.dumps({k: v for k, v in stats.items() if k != 'per_run'}))
        return
    outs, stats = run_config(config, path, spec, run_id, mis, factors, mode, emit_small)
    res = dict(run=run, mode=mode, factors=factors, stats=stats)
    if check:
        ref, rstats = run_config('indep', path, spec, run_id, mis, factors, mode, emit_small)
        res['indep_stats'] = rstats
        res['vs_indep'] = [dict(factor=f, worst_abs=w, months_differing=m)
                           for f, (w, m) in zip(factors, (diff(x, y) for x, y in zip(outs, ref)))]
    if 1.0 in factors:
        i = factors.index(1.0)
        sp, P, strat = make_run(path, spec, run_id, 1.0, mode, st.emit_full)
        if config in ('indep', 'decisions'):
            P.valuer = valuers.Rows()
        else:
            U = universe.Universe(path, keep=True)
            P.valuer = universe.Shared(U)
            strat = universe.Recording(strat, P.valuer)
        c0, _ = st.opening_carry(path, sp, P)
        _, em, _ = st.run_loop(c0, mis, P, strat)
        summ, _ = compare.compare(path.cap, em)
        res['capture_identity_factor1'] = dict(worst=summ['worst'],
                                               n_plan_mismatch=summ['n_plan_mismatch'])
        del i
    out = HERE / 'results' / f'universe_{run}_{config}_{mode}.json'
    out.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k not in ('stats', 'indep_stats')},
                     default=str)[:3000])
    print(json.dumps({k: v for k, v in stats.items() if k != 'per_run'}, default=str))


if __name__ == '__main__':
    main()
