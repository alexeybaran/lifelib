"""F4: medians of results/timing.jsonl -> results/timing_summary.json."""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
g = defaultdict(list)
for line in open(HERE / 'results' / 'timing.jsonl'):
    r = json.loads(line)
    g[(r['strategy'], r['host'])].append(r)
out = {}
for (s, h), rs in sorted(g.items()):
    med = lambda k: float(np.median([r[k] for r in rs]))
    o = dict(n=len(rs), loop_s=med('loop_s'), kernel_s=med('kernel_s'),
             decision_s=med('decision_s'), outside_s=med('outside_s'),
             rows_valued=rs[0]['rows_valued'], rows_end=rs[0]['rows_end'],
             min_loop_s=min(r['loop_s'] for r in rs))
    if rs[0]['fp_times'].get('n'):
        o['fp_ms_per_decision'] = {k: float(np.median([r['fp_times'][k] for r in rs])) * 1e3
                                   / rs[0]['fp_times']['n'] for k in
                                   ('gather', 'arith', 'new_issue', 'checks', 'apply')}
        o['decision_ms_per_decision'] = o['decision_s'] * 1e3 / rs[0]['fp_times']['n']
        if rs[0]['fp_times'].get('n_funding'):
            o['funding_ms_per_month'] = float(np.median([r['fp_times']['funding'] for r in rs])) \
                * 1e3 / rs[0]['fp_times']['n_funding']
            o['n_funding'] = rs[0]['fp_times']['n_funding']
    out[f'{s}/{h}'] = o
    print(s, h, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items()})
(HERE / 'results' / 'timing_summary.json').write_text(json.dumps(out, indent=1))
