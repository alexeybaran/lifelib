"""Summarise results/time.jsonl and results/bermuda.jsonl: per configuration (form, kind, n,
build) the min and median over processes of the first run, of the repeats (each process's
median repeat), CPU of the repeat, RSS.  usage: python summarize.py -> results/summary.json"""
import json, statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = [json.loads(l) for l in open(HERE / 'results' / 'time.jsonl')]
g = defaultdict(list)
for r in rows:
    g[(r['form'], r['kind'], r['n'], r.get('build', 'base'))].append(r)
out = {}
for k, rs in sorted(g.items()):
    first = [r['runs'][0]['wall_s'] for r in rs]
    rep = [st.median([x['wall_s'] for x in r['runs'][1:]]) for r in rs if len(r['runs']) > 1]
    repc = [st.median([x['cpu_s'] for x in r['runs'][1:]]) for r in rs if len(r['runs']) > 1]
    out['/'.join(map(str, k))] = dict(
        processes=len(rs), first_min=min(first), first_med=st.median(first),
        repeat_min=min(rep) if rep else None, repeat_med=st.median(rep) if rep else None,
        repeat_cpu_med=st.median(repc) if repc else None,
        us_per_month_repeat_med=st.median(rep) / 600 * 1e6 if rep else None,
        rss_mb_med=st.median([r['maxrss_mb'] for r in rs]),
        loadavg_start=[r['loadavg_start'][0] for r in rs])
bp = HERE / 'results' / 'bermuda.jsonl'
if bp.exists():
    bg = defaultdict(list)
    for l in open(bp):
        r = json.loads(l)
        bg[(r['form'], r['n'], r['build'])].append(r)
    for k, rs in sorted(bg.items()):
        tot = [r['total_s'] for r in rs]
        out['bermuda/' + '/'.join(map(str, k))] = dict(
            processes=len(rs), total_min=min(tot), total_med=st.median(tot),
            trial_med=[st.median([r['trials'][j]['wall_s'] for r in rs]) for j in range(8)],
            differing=[max(r['trials'][j]['value_months_differing'] for r in rs) for j in range(8)],
            maxrel=max(t['value_maxrel'] for r in rs for t in r['trials']),
            rss_mb_med=st.median([r['maxrss_mb'] for r in rs]))
(HERE / 'results' / 'summary.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items() if a not in ('loadavg_start', 'trial_med', 'differing')})
