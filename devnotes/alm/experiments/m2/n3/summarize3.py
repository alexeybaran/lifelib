"""N3 timing summary from results/time.jsonl (run3.py time, time_all.sh) -> results/summary.json
and a markdown table on stdout.  Per configuration (asset build, feed, N): over the 5 processes,
median and range (min-max) of each part; a process's repeat figure is the median of its 4
repeats.  Totals: first run on a path = liability + link_path + first run (item, link_item,
months); repeat on the path = repeat run (the path's liability results are cached).
Liability + link per run: first = liability + link_path + link_item; repeat = link_item."""
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = [json.loads(x) for x in open(HERE / 'results' / 'time.jsonl')]
groups = defaultdict(list)
for r in rows:
    groups[(r['asset'], r['feed'], r['n'])].append(r)


def mr(xs):
    return dict(median=st.median(xs), min=min(xs), max=max(xs), n=len(xs))


out = {}
for key, rs in sorted(groups.items()):
    per = defaultdict(list)
    for r in rs:
        f = r['runs'][0]
        rep = r['runs'][1:]
        med = lambda k: st.median(x[k] for x in rep)
        per['load_path_s'].append(r['path_s'])
        per['load_liab_s'].append(r['liab_load_s'])
        per['load_asset_s'].append(r['asset_load_s'])
        per['liability_s'].append(r['liability_s'])
        per['link_path_s'].append(r['link_path_s'])
        per['first_item_s'].append(f['item_s'])
        per['first_link_item_s'].append(f['link_item_s'])
        per['first_months_s'].append(f['months_s'])
        per['first_asset_s'].append(f['asset_s'])
        per['first_wall_s'].append(f['wall_s'])
        per['first_total_s'].append(r['liability_s'] + r['link_path_s'] + f['wall_s'])
        per['first_liab_plus_link_s'].append(r['liability_s'] + r['link_path_s'] + f['link_item_s'])
        per['repeat_item_s'].append(med('item_s'))
        per['repeat_link_item_s'].append(med('link_item_s'))
        per['repeat_months_s'].append(med('months_s'))
        per['repeat_asset_s'].append(med('asset_s'))
        per['repeat_total_s'].append(med('wall_s'))
        per['repeat_cpu_s'].append(med('cpu_s'))
        per['maxrss_mb'].append(r['maxrss_mb'])
        per['loadavg_start'].append(r['loadavg_start'][0])
    out['/'.join(map(str, key))] = {k: mr(v) for k, v in per.items()}
(HERE / 'results' / 'summary.json').write_text(json.dumps(out, indent=1))


def f(x, scale=1000.0, nd=2):
    return f"{x['median'] * scale:.{nd}f} ({x['min'] * scale:.{nd}f}-{x['max'] * scale:.{nd}f})"


print('| build | feed | N | liability ms | link path ms | link item ms (first / repeat) | asset first ms | total first ms | asset repeat ms | total repeat ms | liab+link first ms |')
print('|---|---|---|---|---|---|---|---|---|---|---|')
for k, v in out.items():
    a, feed, n = k.split('/')
    print(f"| {a} | {feed} | {n} | {f(v['liability_s'])} | {f(v['link_path_s'], 1000, 3)} | "
          f"{f(v['first_link_item_s'], 1e6, 1)} / {f(v['repeat_link_item_s'], 1e6, 1)} µs | {f(v['first_asset_s'])} | "
          f"{f(v['first_total_s'])} | {f(v['repeat_asset_s'])} | {f(v['repeat_total_s'])} | {f(v['first_liab_plus_link_s'])} |")
