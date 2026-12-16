"""Recompute paired CPU and session-level uncertainty from immutable rows."""
import itertools
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parents[1]
SEED = json.loads((HERE/'freeze.json').read_text())['seed']


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def sessions(folder):
    path = folder/'latency.jsonl'
    if not path.exists():
        return []
    rows = load(path)
    output = []
    rng = np.random.default_rng(SEED)
    sample, counts = np.unique(np.sort(rng.integers(5,size=(10000,5)),axis=1),
                               axis=0,return_counts=True)
    for route in 'PCJ':
        for kind,n in [('cold',1),('cached',1000),('assumption',4),('restore',4),('helper',4),('lag',4)]:
            selected = [r for r in rows if r['route']==route and r['kind']==kind]
            if not selected:
                continue
            values = np.array([[t for r in selected if r['session']==i for t in r['seconds']]
                               for i in range(5)])
            if (values.shape != (5,n) or not np.isfinite(values).all() or np.min(values)<=0
                    or any(r['status']!='pass' for r in selected)):
                raise ValueError(f'Incomplete {kind} series')
            if kind in ('helper','lag') and len({r['revision'] for r in selected})!=20:
                raise ValueError('repeated source')
            boot = np.repeat(np.median(values[sample],axis=(1,2)),counts)
            output.append(dict(route=route,kind=kind,n=values.size,
                               median=float(np.median(values)),p95=float(np.quantile(values,.95)),
                               maximum=float(values.max()),minimum=float(values.min()),
                               low=float(np.quantile(boot,.025)),high=float(np.quantile(boot,.975))))
    return output


def blocks(folder):
    path = folder/'blocks.jsonl'
    if not path.exists():
        return []
    data = load(path)
    result = []
    cols = ('p','cs','jl')
    sample = np.random.default_rng(SEED).integers(6,size=(10000,6))
    for w in (1,4):
        rows = [r for r in data if r['workers']==w]
        if len(rows)!=6:
            continue
        if ({tuple(r['order']) for r in rows}!=set(itertools.permutations(cols))
                or {r['block'] for r in rows}!=set(range(6))):
            raise ValueError('unbalanced blocks')
        times = np.array([[r[c]['seconds'] for c in cols] for r in rows])
        if not np.isfinite(times).all() or times.min()<=0:
            raise ValueError('bad times')
        medians = np.median(times,axis=0)
        boot = np.median(times[sample],axis=1)
        shares = boot.min(axis=1)[:,None]/boot
        for i,col in enumerate(cols):
            x = times[:,i]
            first = np.array([r['order'][0]==col for r in rows])
            result.append(dict(route='PCJ'[i],workers=w,kind=f'MYGA cpu W{w}',median=medians[i],
                     n=6,minimum=min(x),maximum=max(x),iqr=np.quantile(x,[.25,.75]).tolist(),
                     throughput=11200/medians[i],fraction=medians.min()/medians[i],
                     low=np.quantile(shares[:,i],.025),high=np.quantile(shares[:,i],.975),
                     first_effect=np.median(x[first])/np.median(x[~first]),
                     half_effect=np.median(x[:3])/np.median(x[3:]),
                     pair_ratios={c:np.quantile(boot[:,i]/boot[:,j],[.025,.5,.975]).tolist()
                                  for j,c in enumerate(cols) if j!=i}))
    return result
