"""F5: medians of results/timing.jsonl per (path, run, host, mode) -> results/timing_summary.json."""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
g = defaultdict(list)
for line in open(HERE / 'results' / 'timing.jsonl'):
    r = json.loads(line)
    g[(r['path'], r['run'], r['host'], r['mode'])].append(r)
out = {}
for k, rs in sorted(g.items()):
    o = {f: float(np.median([r[f] for r in rs])) for f in ('loop_s', 'kernel_s', 'decision_s', 'outside_s')}
    o.update(n=len(rs), rows_valued=rs[0]['rows_valued'], loadavg=[r['loadavg_start'][0] for r in rs])
    out['/'.join(map(str, k))] = o
    print(k, {a: round(b, 3) for a, b in o.items() if isinstance(b, float)}, o['rows_valued'])
(HERE / 'results' / 'timing_summary.json').write_text(json.dumps(out, indent=1))
