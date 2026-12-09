"""Summarise results/timing.jsonl (F3): per config min (median) over processes of the 8-trial
totals and parts; per trial (median over processes); the repeat of the first trial."""
import json, statistics as stt
from pathlib import Path
H = Path(__file__).parent
rows = [json.loads(l) for l in open(H / 'results' / 'timing.jsonl')]
out = {}
for cfg in ('indep', 'shared'):
    rs = [r for r in rows if r['config'] == cfg]
    d = {'n_processes': len(rs), 'load': [round(r['loadavg_start'][0], 2) for r in rs]}
    for k in ('total_s', 'valuation_s', 'decision_s', 'rest_s'):
        v = [r[k] for r in rs]
        d[k] = dict(min=min(v), median=stt.median(v))
    per = []
    for i in range(9):
        p = [r['per_trial'][i] for r in rs]
        e = dict(b=p[0]['b'], repeat_of_first=p[0]['repeat_of_first'], rows=p[0]['rows_valued'])
        for k in ('total_s', 'valuation_s', 'decision_s', 'rest_s'):
            e[k] = stt.median(x[k] for x in p)
        items = {}
        for k in p[0]['items']:
            items[k] = stt.median(x['items'].get(k, 0.0) for x in p)
        e['items'] = items
        if 'table_bytes' in p[0]:
            e['table_mb'] = p[0]['table_bytes'] / 1e6
            e['rows_computed_cum'] = p[0]['universe']['rows_computed']
        e['maxrss_mb'] = stt.median(x['maxrss_mb'] for x in p)
        per.append(e)
    d['per_trial'] = per
    out[cfg] = d
    print(cfg, d['load'], {k: (round(d[k]['min'], 2), round(d[k]['median'], 2)) for k in ('total_s', 'valuation_s', 'decision_s', 'rest_s')})
    for e in per:
        print('  %9.0f %s tot %.2f val %.2f dec %.2f rest %.2f rows %d %s rss %.0f' % (e['b'], 'R' if e['repeat_of_first'] else ' ', e['total_s'], e['valuation_s'], e['decision_s'], e['rest_s'], e['rows'], ('tab %.0f' % e['table_mb']) if 'table_mb' in e else '', e['maxrss_mb']))
    print('  items (sum of 8 trials, medians):', {k: round(sum(e['items'][k] for e in per[:8]), 3) for k in per[0]['items']})
json.dump(out, open(H / 'results' / 'timing_summary.json', 'w'), indent=1)
