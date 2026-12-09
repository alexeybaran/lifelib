"""Memory per path and per run from the campaign's wrun records (tag TAG, plain builds):
VmRSS after each stage (median of 5 processes, MB): path = after fill - after imports (the path's
data, PathTab and table, References; for live also nothing of the model); load = after load -
after arrays; per run = after first - after fill (the first item) and after repeat - after first
(the second item); the kernel book (KBookB.nbytes) and the PathTab's table (table_bytes).
-> results/mem_TAG.json"""
import json
import statistics as stt
import sys
from collections import defaultdict
from pathlib import Path

R = Path(__file__).resolve().parent / 'results'
tag = sys.argv[1]
rows = defaultdict(list)
for x in (R / 'time.jsonl').read_text().splitlines():
    t = json.loads(x)
    if t['tag'] == tag and not t['parts_build']:
        rows[(t['form'], t['kind'], t['n'])].append(t)
MB = 2 ** 20
out = {}
for k, ts in sorted(rows.items()):
    f = lambda a, b: stt.median([(t['rss'][a]['VmRSS'] - t['rss'][b]['VmRSS']) / MB for t in ts])  # noqa: E731
    out['/'.join(map(str, k))] = dict(
        imports=stt.median([t['rss']['imports']['VmRSS'] / MB for t in ts]),
        path=f('arrays', 'imports'), load=f('load', 'arrays'), fill=f('fill', 'load'),
        run_first=f('first', 'fill'), run_repeat=f('repeat', 'first'),
        hwm=stt.median([t['rss']['repeat']['VmHWM'] / MB for t in ts]),
        kbook_mb=(stt.median([t['kbook_nbytes'] for t in ts]) / MB if ts[0].get('kbook_nbytes') else None),
        table_mb=stt.median([t['table_bytes'] for t in ts]) / MB)
(R / f'mem_{tag}.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(f"{k:16s}", {a: (round(b, 1) if b is not None else None) for a, b in v.items()})
