"""F8: summaries -> results/summary.json (simple runs: min / median / CPU per part, first and
repeat; noise band = spread (max - min) of the reference host 'py' over processes)."""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE / 'results'
out = {}
g = defaultdict(lambda: defaultdict(list))
for line in open(R / 'simple_timing.jsonl'):
    r = json.loads(line)
    h = r['host']
    runs = r['runs']
    g[h]['path_s'].append(r['path_s'])
    for kind, rr in (('first', runs[:1]), ('repeat', runs[1:])):
        # per process: the first run; the median of its repeats
        w = float(np.median([x['wall_s'] for x in rr]))
        g[h][f'{kind}/wall'].append(w)
        g[h][f'{kind}/cpu'].append(float(np.median([x['cpu_s'] for x in rr])))
        for p in rr[0]['parts']:
            g[h][f'{kind}/{p}'].append(float(np.median([x['parts'][p] for x in rr])))
        for p in rr[0]['kernels']:
            g[h][f'{kind}/kernel_{p}'].append(float(np.median([x['kernels'][p] for x in rr])))
        g[h][f'{kind}/n_dec'].append(rr[0]['n_dec'])
        g[h][f'{kind}/n_fund'].append(rr[0]['n_fund'])
        g[h][f'{kind}/rows_valued'].append(rr[0]['rows_valued'])
    if 'table_bytes' in runs[-1]:
        g[h]['table_mb'].append(runs[-1]['table_bytes'] / 1e6)
    g[h]['maxrss_mb'].append(r['maxrss_mb'])
for h, d in g.items():
    out[h] = {k: dict(n=len(v), min=float(np.min(v)), median=float(np.median(v)),
                      max=float(np.max(v))) for k, v in d.items()}
for h in out:
    print(h)
    for k, v in out[h].items():
        print(f'  {k:28s} min {v["min"]:.4f}  med {v["median"]:.4f}  max {v["max"]:.4f}  n {v["n"]}')

# ---- simple-policy trial sequence (5 processes): per trial position, median over processes
seq = [json.loads(l) for l in open(R / 'simple_seq.jsonl')]
S = dict(n_processes=len(seq), b_sequence=seq[0]['b_sequence'], result=seq[0]['result'],
         table_mb=seq[0]['table_bytes'] / 1e6, per_trial=[])
nt = len(seq[0]['trials'])
for i in range(nt):
    rs = [p['trials'][i] for p in seq]
    e = dict(b=rs[0]['summary']['b'], feasible=rs[0]['summary']['feasible'],
             wall_min=min(r['wall_s'] for r in rs),
             wall_med=float(np.median([r['wall_s'] for r in rs])),
             cpu_med=float(np.median([r['cpu_s'] for r in rs])),
             n_fund=rs[0]['n_fund'], n_dec=rs[0]['n_dec'])
    for p in rs[0]['parts']:
        e[p] = float(np.median([r['parts'][p] for r in rs]))
    S['per_trial'].append(e)
tot = [sum(t['wall_s'] for t in p['trials']) for p in seq]
S['sequence_wall'] = dict(min=min(tot), median=float(np.median(tot)), max=max(tot))
out['simple_seq'] = S
print('simple sequence', json.dumps(S['sequence_wall']))
for e in S['per_trial']:
    print('  ', {k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items()})

# ---- Bermuda (rule policy, shared table): pro rata against Milestone I funding
for cfg in ('berm_prorata', 'berm_m1'):
    f = R / cfg / 'timing.jsonl'
    if not f.exists():
        continue
    L = [json.loads(l) for l in open(f)]
    agg = defaultdict(list)
    for r in L:
        tr = r['per_trial'][:r['n_trials']]
        agg['total'].append(r['total_s'])
        agg['cpu'].append(r.get('cpu_s', float('nan')))
        agg['valuation'].append(r['valuation_s'])
        agg['decision'].append(r['decision_s'])
        fund = sum(t['items'].get('funding_rule', 0.0) for t in tr)
        agg['funding'].append(fund)
        agg['rest_excl_funding'].append(r['rest_s'] - fund)
        agg['apply_plan'].append(sum(t['items'].get('apply_plan', 0.0) for t in tr))
        agg['funding_share_of_total'].append(fund / r['total_s'])
    out[cfg] = {k: dict(n=len(v), min=float(np.min(v)), median=float(np.median(v)),
                        max=float(np.max(v))) for k, v in agg.items()}
    print(cfg, {k: (round(v['min'], 3), round(v['median'], 3), round(v['max'], 3))
                for k, v in out[cfg].items()})

# ---- scaling (T-3)
if (R / 'scale.jsonl').exists():
    sc = [json.loads(l) for l in open(R / 'scale.jsonl')]
    out['scale'] = sc
    for r in sc:
        print('scale', r['N'], r['K'], r['checks'], round(r['decision_s'] * 1e6),
              round(r['t3_decision_s'] * 1e6), round(r['funding_s'] * 1e6),
              round(r['t3_funding_s'] * 1e6))
(R / 'summary.json').write_text(json.dumps(out, indent=1))
