"""X6 (task; PLAN-M2 X10, H7): fixed-proportion rebalancing on the step, against the rule.

usage:
  /root/.venv-alm/bin/python fixed_run.py RUN STRAT              functional: results/<RUN>_<STRAT>.json
  quiet-run taskset -c 3 /root/.venv-alm/bin/python fixed_run.py RUN STRAT --time
                                                                one line to results/timing.jsonl
STRAT: fixed (m2/fixedprop.FixedProportions) | rule (the run's own strategy, for comparison)

Strategy mode: decisions made in the run (Deciding: decision inputs, the strategy's decide,
the plan checks of portfoliolib (``take_plan``), the funding after the decision).  Timed: the
strategy's ``decide`` per decision (what H7 bounds: under 1 ms at W1 size), the decision
month as a whole (inputs + decide + checks + new cohort), the loop.  Functional: per decision
rows bought / sold, the floor gap reported by the plan, the shares by group before and after.
"""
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
import decide  # noqa: E402
import fixedprop  # noqa: E402
import reinvest  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


PARTS = {}


def _timed(name, f):
    def g(*a, **kw):
        t0 = _pc()
        try:
            return f(*a, **kw)
        finally:
            PARTS[name] = PARTS.get(name, 0.0) + _pc() - t0
    return g


class TimedS:
    """Wraps the strategy's decide (and keeps the plans' summaries)."""

    def __init__(self, S):
        self.S = S
        self.per = []
        self.plans = []

    def decide(self, inp, trial=0, k=0):
        t0 = _pc()
        pl = self.S.decide(inp, trial=trial, k=k)
        self.per.append(_pc() - t0)
        d = pl.diagnostics
        sub = {k: v for k, v in PARTS.items()}
        PARTS.clear()
        self.plans.append(dict(t=int(inp.as_of), n_cand=int(inp.cand.n),
                               n_held=int(inp.held.n) if inp.held is not None else 0,
                               bought=int(len(pl.buy_rows)), sold=int(len(pl.sell_units)),
                               floor_gap=float(d.get('floor_gap', 0.0)),
                               target=np.asarray(d.get('target', [])).tolist(),
                               held=np.asarray(d.get('held', [])).tolist(),
                               decide_ms=self.per[-1] * 1e3,
                               parts_ms={k: v * 1e3 for k, v in sub.items()}))
        return pl

    def __getattr__(self, k):
        return getattr(self.S, k)


class TimedPlan:
    def __init__(self, inner):
        self.inner = inner
        self.per = []

    def plan(self, c, mi, M, P):
        t0 = _pc()
        out = self.inner.plan(c, mi, M, P)
        self.per.append(_pc() - t0)
        return out

    def __getattr__(self, k):
        return getattr(self.inner, k)


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    which = a[1]
    timing = '--time' in a
    load = os.getloadavg()
    path, spec, S0, P0, _ = setup_run(env.CAPTURE, run, 'strategy')
    run_id = int(path.cap.manifest['run'])
    if which == 'fixed' and not timing:  # functional: split decide into the library's parts
        fixedprop.plan_from_units = _timed('plan_from_units', fixedprop.plan_from_units)
        fixedprop.post_buffer = _timed('post_buffer_held', fixedprop.post_buffer)
        fixedprop.liquidity = _timed('liquidity', fixedprop.liquidity)
    S = fixedprop.FixedProportions(dict(S0.params)) if which == 'fixed' else S0
    TS = TimedS(S)
    P = st.make_policies(path, spec, S.params, TS, trial=run_id)
    P.reinvest_policy = reinvest.reinvest
    P.emit = st.emit_none
    strat = TimedPlan(decide.Deciding(TS, trial=run_id))
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    for mi in mis:
        mi.ctx
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    c0, _ = st.opening_carry(path, spec, P)
    st.KERNEL.reset()
    st.KERNEL.timing = timing
    t0 = _pc()
    carry, _, _ = st.run_loop(c0, mis, P, strat, keep=lambda t, em: None)
    loop = _pc() - t0
    per = np.asarray(TS.per)
    res = dict(run=run, strategy=which, loop_s=loop, decisions=len(per),
               decide_ms_min=float(per.min() * 1e3), decide_ms_median=float(np.median(per) * 1e3),
               decide_ms_max=float(per.max() * 1e3), decide_s_total=float(per.sum()),
               decision_month_s_total=float(np.sum(strat.per)), loadavg_start=load)
    if timing:
        K = st.KERNEL.as_dict()
        res['kernel_s'] = K['t_values'] + K['t_receipts'] + K['t_mtm']
        with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
    else:
        res['plans'] = TS.plans
        res['final_value'] = float(carry.cash @ mis[-1].fxv)
        (HERE / 'results' / f'{run}_{which}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'plans'}))


if __name__ == '__main__':
    main()
