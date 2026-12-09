"""F3: a Bermuda-style trial sequence on one path (the same path run N = 8 times with the
opening sizes a funding solve asks for), with and without the shared per-unit value table
(X17 (v), ``m2/universe.py``, ``keep=True``: trials are sequential, so lockstep is not open).

usage:
  python trials.py seq                  the trial sequence: the framework's funding solve
                                        (``frameworks/bermuda/solve.funding_solve``) driving
                                        step trials on runberm's path, max_trials 8
                                        -> results/trial_sequence.json
  python trials.py check                every trial of the sequence run independently and with
                                        the shared table in one process; figures compared
                                        exactly -> results/check.json
  quiet-run taskset -c 3 python trials.py time CONFIG     CONFIG: indep | shared
                                        -> one line in results/timing.jsonl

A trial is runberm's run spec (W1 path 0; the framework's D&D haircuts, SBA strategy
parameters, the core rule with sale mode 'priority', merging above 12; X2) with the opening
``Scaled(amount=b)`` (the framework's control 'scale', ``frameworks/bermuda/model.trial_spec``),
in strategy mode (the rule decides).  Its summary is the framework's (``model.summarise``):
a month fails when its borrowing exceeds 1e-9 b; terminal condition 'runoff' (liabilities
have run off by month 599 on this path: their value is 0 at close 587, the last close).

Timing protocol: contexts and month inputs built before the clock and shared by all trials
(path-level in both configs); per trial: total, valuation (``step.KERNEL.t_values``), decision-
time work (the strategy slot's ``plan`` and ``after``: decision inputs, expected ladders,
candidate tables, the rule, funding after the decision, the new cohort), the rest; inside the
decision-time work, inclusive timers on the items that do not depend on the trial.
"""
import dataclasses
import gc
import importlib.util
import json
import math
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
import pathdata  # noqa: E402
import step as st  # noqa: E402
import decide  # noqa: E402
import reinvest  # noqa: E402
import universe  # noqa: E402
import valuers  # noqa: E402
from almcore import assetlib  # noqa: E402

_pc = time.perf_counter
RUN = 'runberm'
N_TRIALS = 8
FUNDING = os.environ.get('M2_FUNDING', 'm1')    # F8: 'prorata' (the new default) | 'm1' (F3's runs)
OUT = Path(os.environ.get('M2_OUT', str(HERE / 'results')))
FIELDS = ('cash', 'coll', 'value', 'value_pre', 'cash_floor', 'funding_need', 'receipts')


def _fws():
    """frameworks/bermuda/solve.py, loaded on its own (the package imports modelx)."""
    f = Path(env.CORE_SRC) / 'frameworks' / 'bermuda' / 'solve.py'
    spec = importlib.util.spec_from_file_location('fw_bermuda_solve', f)
    m = importlib.util.module_from_spec(spec)
    sys.modules['fw_bermuda_solve'] = m
    spec.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ timers (decision-time items)

T = {}


def _acc(k, dt):
    T[k] = T.get(k, 0.0) + dt


def _wrap(owner, name, key):
    f = getattr(owner, name)

    def w(*a, **k):
        t0 = _pc()
        try:
            return f(*a, **k)
        finally:
            _acc(key, _pc() - t0)
    setattr(owner, name, w)


def install_timers(path):
    DM = decide.DecisionMonth
    _wrap(DM, 'pool_risk', 'pool_risk')          # pool values with risk (path, pool)
    _wrap(DM, 'cands', 'cands')                  # candidate unit table (incl. pool_risk, window)
    _wrap(DM, 'held', 'held')                    # held unit table (incl. held risk, ladders)
    _wrap(DM, 'rval', 'held_risk')               # held cohorts' values with risk
    _wrap(DM, 'expected_receipts', 'held_ladders')   # expected-receipt ladders of held cohorts
    _wrap(DM, 'buffer_on', 'buffer')
    _wrap(path, 'ctx_shock', 'ctx_shock')        # shocked contexts (path, month, shock)
    _wrap(path, 'pool', 'pool_attach')           # struck pool attached (path, decision)
    _wrap(path, 'receipts_table', 'receipts_tables')  # receipts tables (new / merged cohorts)
    _wrap(st, 'new_cohort_from_pool', 'new_cohort')   # rows taken, priced, attached
    _wrap(assetlib, 'values', 'assetlib_values')      # Milestone I entry outside the valuer
    _wrap(st.Policies, 'funding', 'funding_rule')     # funding sales between decisions (rest)
    _wrap(st, '_apply_plan', 'apply_plan')            # trade application (rest)
    _wrap(st.pf, 'apply', 'pf_apply')                 # units after trades (rest)


# ------------------------------------------------------------------ one trial

def nsell(M):
    """Rows sold in the month (a TradePlan's sale list; an ArrayPlan's negative changes)."""
    if getattr(M.plan, 'array_level', False):
        return int(sum(int((dq < 0).sum()) for dq in M.plan.dq.values()))
    return len(M.plan.sell_units)


def emit_trial(M):
    return dict(t=M.t, cash=M.cash, value=M.value, nsell=nsell(M))


def emit_check(M):
    d = {k: getattr(M, k) for k in FIELDS}
    d['q'] = {k: np.array(v) for k, v in M.qty.items()}
    d['t'] = M.t
    d['nsell'] = nsell(M)
    return d


class Timed:
    """Strategy slot wrapper: time in ``plan`` and ``after`` (decision-time work)."""

    def __init__(self, inner):
        self.inner = inner
        self.s = 0.0

    def plan(self, c, mi, M, P):
        t0 = _pc()
        try:
            return self.inner.plan(c, mi, M, P)
        finally:
            self.s += _pc() - t0

    def after(self, *a):
        t0 = _pc()
        try:
            return self.inner.after(*a)
        finally:
            self.s += _pc() - t0


def make_trial(path, spec, run_id, b, valuer):
    o = spec.opening
    sp = dataclasses.replace(spec, opening=dataclasses.replace(o, amount=float(b)))
    S = st.strategy_object(path, sp)
    P = st.make_policies(path, sp, S.params, S, trial=run_id, funding=FUNDING)  # F8
    P.reinvest_policy = reinvest.reinvest
    P.checks = os.environ.get('M2_CHECKS', '1') != '0'     # F8: array-plan checks (off when timed)
    strat = decide.Deciding(S, trial=run_id)
    P.valuer = valuer
    if isinstance(valuer, universe.Shared):
        strat = universe.Recording(strat, valuer)
    return sp, P, Timed(strat)


def summarise(path, b, out):
    """frameworks/bermuda/model.summarise on the step's emitted months."""
    tol = 1e-9 * float(b)
    first_fail, peak, minliq, defl, sale_months = -1, 0.0, math.inf, 1.0, 0
    cash = []
    for em in out:
        t = em['t']
        c = np.asarray(em['cash'])
        f = path.fxv[t]
        rep = float(c @ f)
        cash.append(rep)
        sf = float(np.maximum(0.0, -c) @ f)
        peak = max(peak, sf)
        minliq = min(minliq, rep)
        if first_fail < 0 and sf > tol:
            first_fail = t
        if em['nsell']:
            sale_months += 1
        defl = defl / float(path.acc[t][0])
    end_value = float(out[-1]['value'])
    end_liab = 0.0
    feasible = first_fail < 0 and end_value >= end_liab - tol
    if first_fail < 0 and not feasible:
        first_fail = out[-1]['t'] + 1
    import hashlib
    digest = hashlib.sha1(np.asarray(cash, dtype=float).tobytes()).hexdigest()[:16]
    return dict(b=float(b), feasible=bool(feasible), first_fail=int(first_fail),
                peak_shortfall=float(peak), min_liquidity=float(minliq), end_value=end_value,
                end_liability=end_liab, residual=(end_value - end_liab) * defl,
                sale_months=float(sale_months), digest=digest)


def run_trial(path, spec, run_id, mis, b, valuer, emit):
    sp, P, strat = make_trial(path, spec, run_id, b, valuer)
    P.emit = emit
    K = st.KERNEL
    k0 = (K.t_values, K.t_receipts, K.t_mtm, K.rows_values)
    T0 = dict(T)
    gc.collect()
    c_0 = time.process_time()
    t0 = _pc()
    c0, _ = st.opening_carry(path, sp, P)
    carry, out, _ = st.run_loop(c0, mis, P, strat)
    total = _pc() - t0
    cpu = time.process_time() - c_0
    vals = K.t_values - k0[0]
    rec = dict(b=float(b), total_s=total, cpu_s=cpu, valuation_s=vals, decision_s=strat.s,
               rest_s=total - vals - strat.s, receipts_kernel_s=K.t_receipts - k0[1],
               mtm_kernel_s=K.t_mtm - k0[2], rows_valued=K.rows_values - k0[3],
               items={k: v - T0.get(k, 0.0) for k, v in T.items()})
    return out, rec


def setup():
    path = pathdata.PathData(env.CAPTURE, RUN)
    spec = path.cap.run_spec['spec']
    run_id = int(path.cap.manifest['run'])
    t0 = _pc()
    mis = [path.month_inputs(t, spec) for t in path.cap.months]
    t_ctx = _pc() - t0
    return path, spec, run_id, mis, t_ctx


# ------------------------------------------------------------------ commands

def cmd_seq(a):
    fws = _fws()
    path, spec, run_id, mis, _ = setup()
    b0 = float(path.liab_value(-1))
    btol = 1e-9 * b0
    st.KERNEL.timing = True
    runs = []

    def trial(b):
        out, rec = run_trial(path, spec, run_id, mis, b, valuers.Rows(), emit_trial)
        s = summarise(path, b, out)
        runs.append(dict(summary=s, seconds=rec['total_s']))
        print(json.dumps(s), flush=True)
        return fws.TrialSummary(**s, seconds=rec['total_s'])
    # the solve converges in 7 trials on this path; one verification trial (the solve's own
    # option ``verify``: x (1 + 1e-3) must be feasible) makes N = 8
    res = fws.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol, max_trials=N_TRIALS,
                            verify=(1e-3,))
    out = dict(run=RUN, b0=b0, xtol=max(1.0, btol), max_trials=N_TRIALS, result=res.as_dict(),
               trials=runs, b_sequence=[h[0] for h in res.history],
               capture_b=float(spec.opening.amount))
    (OUT / 'trial_sequence.json').write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(dict(status=res.status, x=res.x, lo=res.lo, trials=res.trials,
                          b=out['b_sequence'])))


def load_seq():
    d = json.loads((OUT / 'trial_sequence.json').read_text())
    return d['b_sequence']


def diff(a, b):
    worst, months = 0.0, 0
    for x, y in zip(a, b):
        w = 0.0
        for k in FIELDS + ('nsell',):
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


def cmd_check(a):
    bs = load_seq()
    path, spec, run_id, mis, _ = setup()
    universe.share_decisions(path)       # pools kept (both configs read the same pools)
    del path.shared_decision             # ... but no decision quantity shared
    ref = [run_trial(path, spec, run_id, mis, b, valuers.Rows(), emit_check)[0] for b in bs]
    U = universe.Universe(path, keep=True)
    sh = [run_trial(path, spec, run_id, mis, b, universe.Shared(U), emit_check)[0] for b in bs]
    cmp = []
    for b, x, y in zip(bs, ref, sh):
        w, m = diff(x, y)
        sx, sy = summarise(path, b, x), summarise(path, b, y)
        cmp.append(dict(b=b, worst_abs=w, months_differing=m, summary_equal=sx == sy,
                        feasible=sx['feasible'], residual=sx['residual'], digest=sx['digest']))
    seq = json.loads((OUT / 'trial_sequence.json').read_text())
    same_as_seq = [c['digest'] == t['summary']['digest'] for c, t in zip(cmp, seq['trials'])]
    res = dict(run=RUN, b=bs, vs_indep=cmp, digests_equal_to_sequence_run=same_as_seq,
               universe=U.stats(), note='functional run, not a timing measurement')
    (OUT / 'check.json').write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, default=float))


def cmd_time(a):
    config = a[0]
    load = os.getloadavg()
    bs = load_seq()
    path, spec, run_id, mis, t_ctx = setup()
    universe.share_decisions(path)       # pools attached once per path in both configs
    del path.shared_decision
    install_timers(path)
    st.KERNEL.reset()
    st.KERNEL.timing = True
    U = universe.Universe(path, keep=True) if config == 'shared' else None
    recs = []
    rss = []
    for i, b in enumerate(bs + [bs[0]]):          # + the first trial again (warm contexts)
        v = universe.Shared(U) if U is not None else valuers.Rows()
        _, rec = run_trial(path, spec, run_id, mis, b, v, emit_trial)
        rec['repeat_of_first'] = i == len(bs)
        if U is not None:
            rec['table_bytes'] = U.nbytes()
            rec['universe'] = U.stats()
        rec['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        recs.append(rec)
        rss.append(rec['maxrss_mb'])
    tr = recs[:len(bs)]
    res = dict(config=config, funding=FUNDING, run=RUN, n_trials=len(bs), loadavg_start=load,
               contexts_s=t_ctx, cpu_s=sum(r['cpu_s'] for r in tr),
               total_s=sum(r['total_s'] for r in tr),
               valuation_s=sum(r['valuation_s'] for r in tr),
               decision_s=sum(r['decision_s'] for r in tr),
               rest_s=sum(r['rest_s'] for r in tr), per_trial=recs)
    with open(OUT / 'timing.jsonl', 'a') as f:
        f.write(json.dumps(res, default=float) + '\n')
    print(json.dumps({k: v for k, v in res.items() if k != 'per_trial'}, default=float))


if __name__ == '__main__':
    cmd, rest = sys.argv[1], sys.argv[2:]
    {'seq': cmd_seq, 'check': cmd_check, 'time': cmd_time}[cmd](rest)
