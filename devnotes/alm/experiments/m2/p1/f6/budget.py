"""F6: the whole-run budget in plan v9's nine parts (+ solver), for the simple policy, the rule
(run 0) and the optimiser (run 2) on W1's path 0; a first run and a repeated run on the same
path in one process; optionally on a stratified sample of the opening book (``--book N``).

usage (one process per call; the launcher passes its clock so interpreter start is counted):
  T_LAUNCH=$(date +%s.%N) quiet-run taskset -c 3 python budget.py POLICY [--funding m1]
      [--book N]            -> results/budget.jsonl (one line per process)
POLICY: simple | rule | opt.   Decided by the policy; pro-rata funding unless --funding m1
(Milestone I's sale, for comparison); plan checks off; decision records off (simple); output a
default aggregated reducer (month, cash and value in the reporting currency).
Hosts: simple -> nhost.TableHost (per-path value table, F8); rule, opt -> nhost.PyHost (rows
held) with the per-path decision table (m2/dectab.py, F6) on.

Parts (named timers; exclusive: a nested timer's time is not counted in its caller):
  1 decisions      the strategy slot's plan (decision inputs, rule, after-decision funding),
                   less what is listed elsewhere; shocked contexts stay here
  solver           the optimiser's strategy.decide (HiGHS and its setup)
  2 kernels        host.month / margin_post / valuer (values, receipts, margin; on a first run
                   they include the per-day memo fill of the month's context)
  3 loop           run_loop less every timer inside it (the step's Python)
  4 funding        Policies.funding and the application of its plan
  5 outputs        the reducer (Policies.emit)
  6 liabilities    the path's liability look-ups during the run (captured: Milestone I's
                   projection, replayed)
  7 path, market   PathData, month inputs and their 600 contexts, pools (before the first run)
  8 load           interpreter start (launch to the script's first line) and imports
  9 checkpoints    none asked (0)
  opening          the opening carry (per run)
  unattributed     process wall - every part
"""
import os
import time

T_SCRIPT = time.time()
_pc = time.perf_counter
P_SCRIPT = _pc()
import json  # noqa: E402
import resource  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / 'x01'))
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE))
import env  # noqa: E402

env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
import nhost  # noqa: E402
import pathdata  # noqa: E402
import decide  # noqa: E402
import reinvest  # noqa: E402
import universe  # noqa: E402
import fixedprop2 as fp  # noqa: E402
import dectab  # noqa: E402
from analytics import Prof  # noqa: E402
import booksample  # noqa: E402

T_IMPORTED = _pc()
PD = pathdata.PathData
LIAB = ('liab_value', 'liab_kr', 'liab_ladder', 'expected_flows', 'floor_close',
        'liab_payment')


def setup(policy, book):
    run = 2 if policy == 'opt' else 0
    path = pathdata.PathData(env.CAPTURE, run)
    info = booksample.apply(path, book) if book else None
    spec = path.cap.run_spec['spec']
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    universe.share_decisions(path)
    nk = nhost.load()
    return path, spec, mis, nk, info


def one_run(path, spec, mis, nk, policy, funding):
    prof = Prof()
    S = st.strategy_object(path, spec)
    trial = int(path.cap.manifest['run'])
    P = st.make_policies(path, spec, S.params, S, trial=trial, funding=funding)
    P.checks = False
    out = []
    fx = path.fxv

    def emit(M):
        out.append((M.t, float(M.cash @ fx[M.t]), M.value))
    P.emit = emit
    if policy == 'simple':
        strat = fp.FixedProportions2(S.params, P=P, keep_records=False)
        P.fast_hold = True
        H = nhost.TableHost(nk, P.C, P.NS)
    else:
        P.reinvest_policy = reinvest.reinvest
        strat = decide.Deciding(S, trial=trial)
        H = nhost.PyHost(nk, P.C, P.NS)
        prof.wrap(S, 'decide', 'solver' if policy == 'opt' else 'decisions')
        prof.wrap(S, 'fund', 'decisions')
    nhost.install(P, H)
    prof.wrap(type(strat), 'plan', 'decisions')
    for k in ('month_kernel', 'margin_post', 'valuer'):
        if getattr(P, k, None) is not None:
            prof.wrap(P, k, 'kernels')
    prof.wrap(P, 'funding', 'funding')
    f_w = P.funding
    last = {'plan': None}

    def funding(*x, **k):
        r = f_w(*x, **k)
        last['plan'] = r
        return r
    P.funding = funding
    if getattr(P, 'reinvest_policy', None) is not None:
        prof.wrap(P, 'reinvest_policy', 'decisions')
    prof.wrap(P, 'emit', 'outputs')
    for k in LIAB:
        if hasattr(PD, k):
            prof.wrap(PD, k, 'liabilities')
    a0 = st._apply_plan

    def apply(c, mi, M, P_, plan, *x):
        prof.stack.append(0.0)
        t0 = _pc()
        try:
            return a0(c, mi, M, P_, plan, *x)
        finally:
            dt = _pc() - t0
            child = prof.stack.pop()
            k = 'funding' if plan is last['plan'] else 'decisions'
            prof.t[k] = prof.t.get(k, 0.0) + dt - child
            if prof.stack:
                prof.stack[-1] += dt
    st._apply_plan = apply
    K = st.KERNEL
    K.reset()
    c_0 = time.process_time()
    t0 = _pc()
    c0, _ = st.opening_carry(path, spec, P)
    t_open = _pc() - t0
    prof.reset()
    t1 = _pc()
    carry, _, _ = st.run_loop(c0, mis, P, strat)
    t_loop = _pc() - t1
    cpu = time.process_time() - c_0
    st._apply_plan = a0
    prof.restore()
    parts = {k: prof.t.get(k, 0.0) for k in ('decisions', 'solver', 'kernels', 'funding',
                                             'outputs', 'liabilities')}
    parts['loop'] = t_loop - sum(parts.values())
    parts['opening'] = t_open
    return dict(wall_s=t_open + t_loop, cpu_s=cpu, parts=parts, rows_valued=K.rows_values,
                end_cash=out[-1][1], end_value=out[-1][2],
                n_dec=prof.n.get('decisions', 0), n_fund=prof.n.get('funding', 0))


def main():
    a = sys.argv[1:]
    policy = a[0]
    funding = a[a.index('--funding') + 1] if '--funding' in a else 'prorata'
    book = int(a[a.index('--book') + 1]) if '--book' in a else None
    launch = float(os.environ.get('T_LAUNCH', T_SCRIPT))
    load = os.getloadavg()
    dectab.enable(policy != 'simple')
    t0 = _pc()
    path, spec, mis, nk, info = setup(policy, book)
    t_path = _pc() - t0
    runs = []
    for i in range(2):
        r = one_run(path, spec, mis, nk, policy, funding)
        r['run'] = 'first' if i == 0 else 'repeat'
        runs.append(r)
    t_end = _pc()
    interp = max(T_SCRIPT - launch, 0.0)
    res = dict(policy=policy, funding=funding, book=book or 5000, book_info=info,
               loadavg_start=load, interpreter_start_s=interp, imports_s=T_IMPORTED - P_SCRIPT,
               path_s=t_path, runs=runs,
               process_wall_s=interp + (t_end - P_SCRIPT),
               unattributed_s=(t_end - P_SCRIPT) - (T_IMPORTED - P_SCRIPT) - t_path
               - sum(r['wall_s'] for r in runs),
               dectab=dectab.stats(path) if policy != 'simple' else None,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               settings='decided; checks off; aggregated output; simple: TableHost; rule/opt: '
                        'PyHost + dectab')
    with open(HERE / 'results' / os.environ.get('F6_OUT', 'budget.jsonl'), 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(dict(policy=policy, funding=funding, book=book, path=round(t_path, 3),
                          load=round(interp + T_IMPORTED - P_SCRIPT, 3),
                          runs=[dict(w=round(r['wall_s'], 3), **{k: round(v, 3) for k, v in
                                                                  r['parts'].items()})
                                for r in runs]), default=float))


if __name__ == '__main__':
    main()
