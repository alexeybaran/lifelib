"""X17 (i)-(iv): valuation variants on the step, checked against Milestone I and timed.

usage:
  /root/.venv-alm/bin/python valuation.py RUN VARIANT [replay|strategy]        identity check
  /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python valuation.py RUN VARIANT --time
VARIANT: m1 (assetlib.values, the baseline) | lean | rows | block12 | block600 | rowsblock12 |
         mtab | lazy (with value_every_month=False: value / value_pre only at decisions)

Identity: compare.compare against the capture (results/<RUN>_<VARIANT>_<mode>.json; for lazy the
value figures are not computed outside decisions and are excluded). Timing (results/timing.jsonl):
replay mode, contexts and pools built before the clock, emit nothing; the valuation time is the
variant's own (``KERNEL.t_values``), reported against the 1.04 s P0 floor for run 0
(``p0/results/monthly_floor_run0.json`` values_only_s), with package-months valued.
"""
import json
import math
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
import step as st  # noqa: E402
import valuers  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


def make(variant, P):
    if variant == 'm1':
        return None
    if variant == 'lazy':
        P.value_every_month = False
        return valuers.Lazy()
    return {'lean': valuers.Lean, 'rows': valuers.Rows, 'mtab': valuers.MTab,
            'block12': lambda: valuers.Block(12), 'block600': lambda: valuers.Block(600),
            'rowsblock12': lambda: valuers.Block(12, rows=True)}[variant]()


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    variant = a[1]
    timing = '--time' in a
    mode = a[2] if len(a) > 2 and not a[2].startswith('--') else 'replay'
    load = os.getloadavg()
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, mode)
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    if timing:
        for dm in path.cap.manifest['decisions']:
            path.pool(dm)
        P.emit = st.emit_none
    P.valuer = make(variant, P)
    c0, _ = st.opening_carry(path, spec, P)
    st.KERNEL.reset()
    st.KERNEL.timing = timing
    t0 = _pc()
    carry, em, _ = st.run_loop(c0, mis, P, strat)
    t_loop = _pc() - t0
    K = st.KERNEL.as_dict()
    res = dict(run=run, variant=variant, mode=mode, loadavg_start=load, loop_s=t_loop,
               kernel=K, package_months_valued=K['rows_values'],
               values_s=K['t_values'] if timing else None,
               vs_floor_1_04=(K['t_values'] / 1.04) if timing else None)
    if isinstance(P.valuer, valuers.Block):
        res['block_months_valued'] = P.valuer.months_valued
    if timing:
        kern = K['t_values'] + K['t_receipts'] + K['t_mtm']
        res.update(kernel_s=kern, outside_s=t_loop - kern)
        with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
    else:
        summ, per = compare.compare(path.cap, em)
        if variant == 'lazy':
            for k in ('value_rel', 'value_pre_rel'):
                summ['worst'][k] = 'not computed outside decisions'
        res['identity'] = summ
        res['final_carry_equal'] = bool(np.array_equal(carry.cash, path.cap.monthly[months[-1]]['cash']))
        (HERE / 'results').mkdir(exist_ok=True)
        (HERE / 'results' / f'{run}_{variant}_{mode}.json').write_text(
            json.dumps(res, indent=1, default=lambda x: None if isinstance(x, float) and math.isnan(x) else float(x)))
    print(json.dumps({k: v for k, v in res.items() if k != 'identity'}, default=str)[:900])
    if not timing:
        print(json.dumps(res['identity']['worst'], default=str), res['identity']['n_plan_mismatch'])


if __name__ == '__main__':
    main()
