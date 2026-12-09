"""Summarise results/reconcile.jsonl: min (median) over processes per run and quantity."""
import json, statistics as stt, sys
from pathlib import Path
rows = [json.loads(l) for l in open(Path(__file__).parent / 'results' / 'reconcile.jsonl')]
out = {}
def add(run, k, v):
    out.setdefault(run, {}).setdefault(k, []).append(v)
for r in rows:
    run = r['run']
    if 'step_cold' in r:
        s = r['step_cold']
        for k in ('loop_s', 'kernel_s', 't_values', 't_receipts', 't_mtm'):
            add(run, 'step_cold.' + k, s[k])
    if 'step_warm' in r:
        for k in ('loop_s', 'kernel_s', 't_values', 't_receipts', 't_mtm'):
            add(run, 'step_warm.' + k, min(s[k] for s in r['step_warm']))
    for k in ('p0_cold', 'p0_vals_cold', 'ext_cold'):
        if k in r:
            add(run, k, r[k])
    for k in ('p0_warm', 'p0_vals_warm', 'ext_warm'):
        if k in r:
            add(run, k, min(r[k]))
    if 'p0_timers_warm' in r:
        best = min(r['p0_timers_warm'], key=lambda x: x['wall_s'])
        for k, v in best.items():
            add(run, 'p0_timers_warm.' + k, v)
    add(run, 'perf_counter_pair_ns', r['perf_counter_pair_ns'])
    add(run, 'load', r['loadavg_start'][0])
summ = {run: {k: dict(min=min(v), median=stt.median(v), n=len(v)) for k, v in d.items()}
        for run, d in out.items()}
for run, d in summ.items():
    print('run', run)
    for k, v in d.items():
        print(f"  {k:28s} {v['min']:.3f} ({v['median']:.3f}) n={v['n']}")
json.dump(summ, open(Path(__file__).parent / 'results' / 'reconcile_summary.json', 'w'), indent=1)
