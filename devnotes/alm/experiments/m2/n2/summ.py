"""Median and range of the campaign's runs per tag (results/solve.jsonl).

usage: python summ.py PREFIX  -> results/summary_PREFIX.json and a table on stdout
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
pre = sys.argv[1]
rows = [json.loads(x) for x in (HERE / 'results' / 'solve.jsonl').read_text().splitlines()]
by = defaultdict(list)
for r in rows:
    if r['tag'].startswith(pre + '_'):
        by[(r['tag'], r['n'])].append(r)


def mr(v):
    return [round(st.median(v), 4), round(min(v), 4), round(max(v), 4)]


out = {}
for (tag, n), rs in sorted(by.items(), key=lambda k: (k[0][1], k[0][0])):
    d = dict(tag=tag, n=n, runs=len(rs), total=mr([r['total_s'] for r in rs]),
             setup=mr([r['setup_s'] for r in rs]), fill=mr([r['fill_s'] for r in rs]),
             solve=mr([r['solve_s'] for r in rs]), trials=sorted({r['n_trials'] for r in rs}),
             x=sorted({repr(r['x']) for r in rs}), x_minus_f10=sorted({r['x_minus_f10'] for r in rs}),
             digests_equal_f10=sorted({str(r.get('digests_equal_f10')) for r in rs}),
             histories_identical=len({json.dumps(r['history']) for r in rs}) == 1,
             history=rs[0]['history'],
             python=sorted({r.get('python', '?') for r in rs}),
             gil=sorted({str(r.get('gil_enabled')) for r in rs}),
             loadavg_start=[r['loadavg_start'][0] for r in rs])
    parts = defaultdict(list)
    for r in rs:
        for k, v in r['setup_parts'].items():
            parts[k].append(v)
    d['setup_parts_median'] = {k: round(st.median(v), 4) for k, v in parts.items()}
    tw = [[t['wall_s'] for t in r['trials']] for r in rs]
    d['trial_wall_median'] = [round(st.median(c), 4) for c in zip(*tw)]
    d['trial_run_median'] = [round(st.median(c), 4) for c in zip(*[[t['run_s'] for t in r['trials']] for r in rs])]
    out[f'{tag}@{n}'] = d
    print(f"{n:5d} {tag:28s} total {d['total'][0]:.3f} [{d['total'][1]:.3f},{d['total'][2]:.3f}] "
          f"setup {d['setup'][0]:.3f} fill {d['fill'][0]:.3f} solve {d['solve'][0]:.3f} "
          f"trials {d['trials']} x {d['x']} same_hist {d['histories_identical']} dig {d['digests_equal_f10']}")
(HERE / 'results' / f'summary_{pre}.json').write_text(json.dumps(out, indent=1))
