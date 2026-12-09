"""Summarise results/timing.jsonl: min (median) per (run, host, timers)."""
import json, statistics as stt
from pathlib import Path
H = Path(__file__).parent
rows = [json.loads(l) for l in open(H / 'results' / 'timing.jsonl')]
g = {}
for r in rows:
    g.setdefault((str(r['run']), r['host'], r['timing']), []).append(r)
out = {}
for (run, host, tm), rs in sorted(g.items()):
    d = {}
    for k in ('loop_s', 'kernel_s', 'outside_s', 'book_building_s'):
        v = [x[k] for x in rs if x[k] is not None]
        if v:
            d[k] = dict(min=min(v), median=stt.median(v), n=len(v))
    d['rows_values'] = rs[0]['kernel']['rows_values']
    d['load'] = [round(x['loadavg_start'][0], 2) for x in rs]
    out[f'{run}|{host}|{"timers" if tm else "notime"}'] = d
    print(run, host, 'timers' if tm else 'notime', ' '.join(f"{k}={v['min']:.3f}({v['median']:.3f})" for k, v in d.items() if isinstance(v, dict)), d['rows_values'], d['load'])
json.dump(out, open(H / 'results' / 'timing_summary.json', 'w'), indent=1)
