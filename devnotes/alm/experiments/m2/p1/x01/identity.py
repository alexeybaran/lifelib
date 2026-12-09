"""X1 gate: identity of the step (A2s, plain Python) with a captured Milestone I run.

usage: /root/.venv-alm/bin/python identity.py RUN [replay|strategy] [--root CAPTURE] [--out FILE]

replay    decisions apply the captured plans (B3); funding and everything monthly is the step's
strategy  decisions are made by the run's strategy object on decision inputs built by the
          harness (m2/decide.py)

Writes one JSON object (opening check, comparison summary, worst months, timings of this
functional run -- not a timing measurement) to --out (default results/identity_run<RUN>_<mode>.json).
"""
import json
import os
import pickle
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
import compare  # noqa: E402


def setup_run(root, run, mode, exact_override=None):
    path = pathdata.PathData(root, run)
    info = path.cap.run_spec
    spec = info['spec']
    S = st.strategy_object(path, spec)
    run = int(path.cap.manifest['run'])     # the run id Milestone I ran (the strategy's trial)
    if exact_override:
        S.params['reproducibility'] = 'exact'
    P = st.make_policies(path, spec, S.params, S, trial=run,
                         funding=os.environ.get('M2_FUNDING', 'm1'))   # identity: M1's sale (F8)
    if mode == 'replay':
        plans = path.cap.plans
        strat = st.Replay({t: plans[t] for t in path.cap.manifest['decisions']})
    else:
        import decide
        strat = decide.Deciding(S, trial=run)
    import reinvest
    P.reinvest_policy = reinvest.reinvest
    return path, spec, S, P, strat


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    mode = a[1] if len(a) > 1 and not a[1].startswith('--') else 'replay'
    root = a[a.index('--root') + 1] if '--root' in a else pathdata.env.CAPTURE
    out = Path(a[a.index('--out') + 1]) if '--out' in a else \
        HERE / 'results' / f"identity_{run if str(run).startswith('run') else f'run{run}'}_{mode}.json"
    t0 = time.perf_counter()
    path, spec, S, P, strat = setup_run(root, run, mode)
    cap = path.cap
    months = list(cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    t_setup = time.perf_counter() - t0
    # opening
    c0, v_open = st.opening_carry(path, spec, P)
    o = cap.opening
    open_chk = dict(
        q_abs=max(float(np.max(np.abs(c0.qty[d] - o['q'][d]))) for d in o['q']),
        cohorts_equal=set(c0.qty) == set(o['q']),
        cash_abs=float(np.max(np.abs(c0.cash - o['cash']))),
        coll_abs=float(np.max(np.abs(c0.coll - o['coll']))),
        value_rel=abs(v_open - o['value']) / abs(o['value']))
    t1 = time.perf_counter()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    t_loop = time.perf_counter() - t1
    summ, per = compare.compare(cap, em)
    res = dict(run=run, mode=mode, capture=str(root), opening=open_chk, summary=summ,
               seconds=dict(setup=t_setup, loop=t_loop), kernel=st.KERNEL.as_dict(),
               note='functional run, not a timing measurement')
    if hasattr(strat, 'report'):
        res['decisions'] = strat.report()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, default=float))
    with open(out.with_suffix('.per_month.pkl'), 'wb') as f:
        pickle.dump(per, f)
    print(json.dumps(dict(opening=open_chk, worst=summ['worst'], where=summ['worst_month'],
                          plan_mismatch=summ['n_plan_mismatch'],
                          cohort_mismatch=summ['n_cohort_mismatch'], seconds=res['seconds']),
                     default=float))


if __name__ == '__main__':
    main()
