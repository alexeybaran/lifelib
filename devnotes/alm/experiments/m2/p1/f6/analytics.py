"""F6: decision-time analytics of the rule (run 0) and the optimiser (run 2) on W1's path 0, by
item (exclusive times: a nested item's time is not counted again in its caller), first run and
a repeated run on the same path (pools, pool risk and candidate tables shared between runs,
X17 (v)), before and after the per-path instrument table (``M2_DECTAB=1``, m2/dectab.py).

usage:
  quiet-run taskset -c 3 python analytics.py time RUN [--tab]   -> results/analytics.jsonl
  python analytics.py check RUN                                 -> results/analytics_check_<RUN>.json
      plans and month results of the table run against the run without it (bit-equality)
RUN: 0 (rule) | 2 (optimiser).  Decided by the policy; pro-rata funding (the default); native
entry, plain-Python host, rows held; checks of plans as the strategy does them.
Items: see ITEMS.  'strike' is the capture's struck pool (Milestone I's strike, replayed: loaded
and attached, not struck again).
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / 'x01'))
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402

env.setup()
import numpy as np  # noqa: E402
import step as st  # noqa: E402
import nhost  # noqa: E402
import pathdata  # noqa: E402
import decide  # noqa: E402
import reinvest  # noqa: E402
import universe  # noqa: E402
from almcore import assetlib  # noqa: E402
from almcore.portfoliolib import decision as dec  # noqa: E402
from model import helpers as mh  # noqa: E402

_pc = time.perf_counter


class Prof:
    """Exclusive timers by item over wrapped callables."""
    def __init__(self):
        self.t = {}
        self.n = {}
        self.stack = []
        self.undo = []

    def wrap(self, obj, attr, name):
        f = getattr(obj, attr)
        prof = self

        def w(*a, **k):
            prof.stack.append(0.0)
            t0 = _pc()
            try:
                return f(*a, **k)
            finally:
                dt = _pc() - t0
                child = prof.stack.pop()
                prof.t[name] = prof.t.get(name, 0.0) + dt - child
                prof.n[name] = prof.n.get(name, 0) + 1
                if prof.stack:
                    prof.stack[-1] += dt
        setattr(obj, attr, w)
        self.undo.append((obj, attr, f))

    def reset(self):
        self.t.clear()
        self.n.clear()

    def restore(self):
        for obj, attr, f in reversed(self.undo):
            setattr(obj, attr, f)


PD, DM = pathdata.PathData, decide.DecisionMonth
ITEMS = [
    (PD, 'pool', 'strike (capture, replayed)'),
    (DM, 'pool_risk', 'pool valuation with risk'),
    (DM, 'rval', 'held valuation with risk'),
    (PD, 'ctx_shock', 'shocked contexts'),
    (dec, 'expected_ladder', 'expected ladders'),
    (DM, 'pool_window', 'expected ladders'),
    (dec, 'unit_table', 'unit tables'),
    (dec, 'stack', 'unit tables'),
    (DM, 'dval_shocked', 'stresses (derivative values, shocked)'),
    (mh, 'dval', 'stresses (derivative values, shocked)'),
    (DM, 'stress_dmtm', 'buffer (stresses, margin)'),
    (DM, 'buffer_cf', 'buffer (cash-flow window)'),
    (DM, 'buffer_on', 'buffer (rest)'),
    (PD, 'liab_kr', 'liabilities at the decision'),
    (PD, 'liab_ladder', 'liabilities at the decision'),
    (PD, 'liab_value', 'liabilities at the decision'),
    (PD, 'expected_flows', 'liabilities at the decision'),
    (DM, 'inputs', 'decision inputs (rest)'),
    (st, 'new_cohort_from_pool', 'new cohort (book, price)'),
    (decide, '_after_decision', 'after the decision (trades, margin)'),
    (mh, 'check_fund', 'post-decision funding (checks)'),
    (decide.pf, 'take_plan', 'plan checks (take_plan)'),
    (decide.Deciding, 'after', 'decision state (after)'),
    (PD, 'drop_shocked', 'drop shocked contexts'),
]


def install(prof, S):
    import dectab
    for obj, attr, name in ITEMS:
        prof.wrap(obj, attr, name)
    if dectab.ON:
        prof.wrap(dectab, '_inst_cols', 'held valuation with risk')
        prof.wrap(dectab, '_gather', 'table gather (dectab)')
    prof.wrap(S, 'decide', 'rule / optimiser (strategy.decide)')
    prof.wrap(S, 'fund', 'post-decision funding (strategy.fund)')
    prof.wrap(decide.Deciding, 'plan', 'decision (rest: shared steps)')


def setup(run):
    path = pathdata.PathData(env.CAPTURE, run)
    spec = path.cap.run_spec['spec']
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    universe.share_decisions(path)
    return path, spec, mis


def one_run(path, spec, mis, run, prof, emit=None):
    S = st.strategy_object(path, spec)
    trial = int(path.cap.manifest['run'])
    P = st.make_policies(path, spec, S.params, S, trial=trial)
    P.reinvest_policy = reinvest.reinvest
    P.checks = False
    nk = nhost.load()
    nhost.install(P, nhost.PyHost(nk, P.C, P.NS))
    strat = decide.Deciding(S, trial=trial)
    out = []
    if emit:
        P.emit = lambda M: out.append(M) and None
    else:
        P.emit = st.emit_none
    if prof is not None:
        install(prof, S)
    K = st.KERNEL
    K.reset()
    K.timing = True
    c0_ = time.process_time()
    t0 = _pc()
    c0, _ = st.opening_carry(path, spec, P)
    carry, _, _ = st.run_loop(c0, mis, P, strat)
    wall = _pc() - t0
    cpu = time.process_time() - c0_
    if prof is not None:
        prof.restore()
    return dict(wall_s=wall, cpu_s=cpu, kernel_s=K.t_values + K.t_receipts + K.t_mtm,
                final_cash=float(np.sum(carry.cash))), out, strat


def cmd_time(a):
    run = int(a[0])
    tab = '--tab' in a
    if tab:
        os.environ['M2_DECTAB'] = '1'
    import dectab
    dectab.enable(tab)
    load = os.getloadavg()
    t0 = _pc()
    path, spec, mis = setup(run)
    t_path = _pc() - t0
    runs = []
    for i in range(2):
        prof = Prof()
        r, _, strat = one_run(path, spec, mis, run, prof)
        r['items'] = dict(prof.t)
        r['calls'] = dict(prof.n)
        r['run'] = 'first' if i == 0 else 'repeat'
        r['decision_total_s'] = sum(prof.t.values())
        r['dectab'] = dectab.stats(path)
        runs.append(r)
    res = dict(run=run, tab=tab, loadavg_start=load, path_s=t_path, runs=runs,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               settings='decided; pro-rata funding; py host rows held; plan checks off')
    with open(HERE / 'results' / 'analytics.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps(dict(run=run, tab=tab, path_s=round(t_path, 3),
                          runs=[dict(wall=round(r['wall_s'], 3), dec=round(r['decision_total_s'], 3),
                                     **{k: round(v, 3) for k, v in sorted(r['items'].items(),
                                                                          key=lambda x: -x[1])})
                                for r in runs]), default=float))


def _plans(strat):
    return strat.records


def cmd_check(a):
    """The run with the table (first and repeated) against the run without (fresh path)."""
    run = int(a[0])
    import dectab
    res = {}
    outs = {}
    for tab in (False, True):
        dectab.enable(tab)
        path, spec, mis = setup(run)
        for i in range(2):
            r, out, strat = one_run(path, spec, mis, run, None, emit=True)
            outs[(tab, i)] = ([(M.t, M.cash.copy(), M.value, M.plan) for M in out], strat.records)
    ref, rrec = outs[(False, 0)]
    for k, (o, rec) in outs.items():
        d = 0.0
        nplan = 0
        for (t, c, v, p), (t2, c2, v2, p2) in zip(ref, o):
            d = max(d, float(np.max(np.abs(c - c2))))
            if np.isfinite(v) or np.isfinite(v2):
                d = max(d, abs(v - v2))
            if (len(p.buy_rows) != len(p2.buy_rows) or np.any(np.asarray(p.buy_rows) != np.asarray(p2.buy_rows))
                    or np.any(np.asarray(p.buy_units) != np.asarray(p2.buy_units))
                    or np.any(np.asarray(p.sell_dq) != np.asarray(p2.sell_dq))):
                nplan += 1
        res[f'tab={k[0]} run={"first" if k[1] == 0 else "repeat"}'] = dict(
            max_abs_diff_cash_value=d, plans_differing=nplan, months=len(o),
            records_equal=json.dumps(rec, default=float, sort_keys=True)
            == json.dumps(rrec, default=float, sort_keys=True))
    res["dectab_stats"] = dectab.stats(path)
    (HERE / "results" / f"analytics_check_{run}.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res))


if __name__ == '__main__':
    {'time': cmd_time, 'check': cmd_check}[sys.argv[1]](sys.argv[2:])
