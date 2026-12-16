"""Paired statistics for validated, synchronized measurements."""
import itertools
import json
from pathlib import Path
import random

import numpy as np

RULES = json.loads(Path(__file__).with_name('freeze.json').read_text())


def schedule(confirm):
    rng = random.Random(RULES['seed'] + int(confirm))
    orders = list(itertools.permutations('PCJ'))
    rng.shuffle(orders)
    n = RULES['pairs'] if confirm else RULES['screen']
    sides = {r: ['HF','FH']*(n//2) for r in 'PCJ'}
    if confirm:
        for sequence in sides.values():
            rng.shuffle(sequence)
    return [dict(block=i, routes=orders[i%6], workers=[1,4,8] if i%2==0 else [4,1,8],
                 order={r:sides[r][i] for r in sides}) for i in range(n)]


def passes(record):
    seconds = np.asarray(record['runs_s'],dtype=float)
    if seconds.shape!=(3,) or not np.isfinite(seconds).all() or (seconds<=0).any():
        raise ValueError('three positive finite times required')
    if record['outputs'] != [record['verified_output']]*3 or not record['verified_output']:
        raise ValueError('unverified pass')
    if record['flags'] or record['artifact'] != record['verified_artifact'] or not record['artifact']:
        raise ValueError('invalid artifact or worker error')
    return seconds


def interval(ratios):
    rng = np.random.default_rng(RULES['seed'])
    samples = rng.choice(ratios, size=(RULES['bootstrap'],len(ratios)))
    return np.percentile(np.median(samples,axis=1),[2.5,97.5]).tolist()


def summarize(pairs):
    if len(pairs)!=RULES['pairs'] or sorted(p['block'] for p in pairs)!=list(range(RULES['pairs'])):
        raise ValueError('incomplete or duplicate confirmation blocks')
    pairs = sorted(pairs,key=lambda p:p['block'])
    orders = np.array([p['order'] for p in pairs])
    if sorted(orders)!=['FH']*10+['HF']*10:
        raise ValueError('unbalanced orders')
    if any(len({p[k]['artifact'] for p in pairs})!=1 for k in ('H','F')):
        raise ValueError('artifact drift')
    h,f = (np.stack([passes(p[k]) for p in pairs]) for k in ('H','F'))
    ratios = h.min(axis=1)/f.min(axis=1)
    lo,hi = interval(ratios)
    return dict(ratios=ratios.tolist(),median=float(np.median(ratios)),lower=lo,upper=hi,
                iqr=np.percentile(ratios,[25,75]).tolist(),above=int((ratios>=1).sum()),
                first=float(np.median(h[:,0]/f[:,0])),
                warm_median=float(np.median(np.median(h,axis=1)/np.median(f,axis=1))),
                order=[float(np.median(ratios[orders==k])) for k in ('HF','FH')],
                halves=[float(np.median(x)) for x in np.split(ratios,2)])


def prefer_smaller(recovery,slowdown):
    return (len(recovery)==len(slowdown)==30
            and np.isfinite(recovery).all() and np.isfinite(slowdown).all()
            and min(slowdown)>0 and min(recovery)>=RULES['floor']
            and max(slowdown)<=RULES['simpler_upper'])


def peer_ratios(elapsed):
    """Routes x common confirmation blocks x workloads, already reduced to warm medians."""
    times = np.asarray(elapsed,dtype=float)
    if times.ndim!=3 or times.shape[1]!=RULES['pairs'] or not times.size:
        raise ValueError('incomplete paired workloads')
    if not np.isfinite(times).all() or (times<=0).any():
        raise ValueError('invalid elapsed time')
    def ratios(sample):
        medians=np.median(sample,axis=1)
        return medians.min(axis=0,keepdims=True)/medians
    rng=np.random.default_rng(RULES['seed'])
    blocks=rng.integers(times.shape[1],size=(RULES['bootstrap'],times.shape[1]))
    # Resample entire blocks across routes and workloads. Re-evaluate the
    # fastest eligible peer inside each resample, including ties.
    boot=np.empty((len(blocks),times.shape[0],times.shape[2]))
    for first in range(0,len(blocks),100):
        batch=blocks[first:first+100]
        medians=np.median(times[:,batch,:],axis=2)
        boot[first:first+len(batch)]=(medians.min(axis=0)/medians).transpose(1,0,2)
    return ratios(times),np.percentile(boot,[2.5,97.5],axis=0)


def results(grid, records):
    """Join independently verified pair receipts to the exact frozen workloads."""
    def key(row):
        return tuple(row[k] for k in ('route','product','case','mode','workers'))
    index = {key(spec): spec for spec in grid}
    if len(index)!=90 or len(grid)!=90:
        raise ValueError('incomplete timing matrix')
    observed = {}
    for pair in records:
        if key(pair) not in index:
            raise ValueError("unregistered workload")
        spec = index[key(pair)]
        if any(pair[k]!=v for k,v in spec.items()):
            raise ValueError('wrong control, dimensions or floor')
        group = observed.setdefault(key(pair),[])
        if pair['block'] in {p['block'] for p in group}:
            raise ValueError('duplicate block')
        group.append(pair)
    output=[]
    for spec in grid:
        pairs = observed.get(key(spec),[])
        row = dict(spec,pairs=len(pairs),median='',lower='',upper='',status='unresolved')
        if pairs:
            if len(pairs)>RULES['pairs']:
                raise ValueError('unregistered extra observations')
            for pair in pairs:
                for side in ('H','F'):
                    passes(pair[side])
            if len(pairs)==RULES['pairs']:
                stats=summarize(pairs)
                row.update({name:stats[name] for name in ('median','lower','upper')})
                if stats['upper']<RULES['floor']:
                    row['status']='below requirement'
                elif stats['lower']>=RULES['floor'] and all(p['bias_review']=='clear' for p in pairs):
                    row['status']='confirmed'
        output.append(row)
    return output


if __name__ == '__main__':
    print(json.dumps(dict(screen=schedule(False),confirm=schedule(True)),indent=2))
