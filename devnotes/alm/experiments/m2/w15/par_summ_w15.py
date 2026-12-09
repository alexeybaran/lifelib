"""W15 (W14's par_summ.py): summarise results/par.jsonl by tag and size: median and range of valuations per second, peak
memory, per-valuation parts -> results/par_summary.json"""
import json
import statistics as S
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'
g = defaultdict(list)
for line in open(R / 'par.jsonl'):
    r = json.loads(line)
    g[f"{r['tag']}@{r['n']}"].append(r)
out = {}
for key, rs in sorted(g.items()):
    v = [r['vals_per_s'] for r in rs]
    d = dict(runs=len(rs), valuations=rs[0]['valuations'], gil_enabled=rs[0]['gil_enabled'],
             all_equal_serial=all(r['all_equal_serial'] for r in rs),
             errors=sum(len(r['errors']) for r in rs),
             vals_per_s=dict(median=S.median(v), min=min(v), max=max(v)),
             wall_s=S.median(r['wall_s'] for r in rs),
             loadavg_start=[r['loadavg_start'][0] for r in rs],
             shared_setup_mb=S.median(r['rss_shared_before'] for r in rs) / 2**20,
             process_maxrss_mb=S.median(r['maxrss_parent'] for r in rs) / 2**20)
    if rs[0]['mode'] == 'proc':
        d['worker_peak_mb'] = S.median(max(w['maxrss'] for w in r['worker_mem']) for r in rs) / 2**20
        d['worker_end_pss_mb'] = S.median(S.mean(w['pss'] for w in r['worker_mem']) for r in rs) / 2**20
    parts = defaultdict(list)
    for r in rs:
        for x in r['per_valuation']:
            if 'lapse' not in x['id']:
                for k in ('wall_s', 'item_s', 'fill_s', 'solve_s'):
                    parts[k].append(x[k])
    d['per_valuation_median'] = {k: S.median(x) for k, x in parts.items()}
    out[key] = d
(R / 'par_summary.json').write_text(json.dumps(out, indent=1))
for k, d in out.items():
    print(k, d['runs'], round(d['vals_per_s']['median'], 2), d['all_equal_serial'],
          round(d['process_maxrss_mb']), d.get('worker_peak_mb'))
