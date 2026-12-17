"""Conditional scoring. Evidence gaps never supply a zero engine denominator."""
import math
from statistics import median

import manifest
import performance

MAXIMA=(25,20,15,20,10,10)
TARGETS=((1,.010),(2,.100),(3,1.),(3,3.),(3,5.),(3,30.))


def size_award(sizes):
    if not sizes or any(type(n) is not int or n<0 for n in sizes.values()):
        raise ValueError('missing or invalid engine size')
    best=min(sizes.values())
    return {r:15*best/n if n else 15 for r,n in sizes.items()}


def interactive(samples):
    if len(samples)!=6:
        raise ValueError('missing interaction')
    total=0.
    for series,(points,seconds) in zip(samples,TARGETS):
        if len(series)<5 or any(not math.isfinite(s) or s<=0 for s in series):
            raise ValueError('invalid session times')
        total+=points*min(1.,seconds/median(series))
    return total


def weighted(scores,weights):
    if len(scores)!=6 or len(weights)!=6 or sum(weights)!=100:
        raise ValueError('invalid scenario')
    if any(not 0<=value<=maximum for value,maximum in zip(scores,MAXIMA)):
        raise ValueError('invalid score')
    return sum(w*v/m for w,v,m in zip(weights,scores,MAXIMA))


def crossover(a,b):
    # Vary engine weight, preserving the proportions of the other five.
    engine=(a[0]-b[0])/25
    other=sum(x-y for x,y in zip(a[1:],b[1:]))/75
    if engine==other:
        return None
    point=100*other/(other-engine)
    return point if 0<=point<=100 else None


def evidence_points(values,n,options):
    if len(values)!=n or any(v not in options for v in values):
        raise ValueError('unverified dimension')
    return sum(values)


def decisions(coverage,bench,pairs,packets):
    """Join independently reviewed packets to the exact complete worker grids."""
    eligible={}
    for route in manifest.routes:
        packet=packets.get(route)
        if not packet:
            continue
        if not all(packet['gates'].get(g) is True for g in ('G1','G2','G3','G4')):
            continue
        correct=[x for x in coverage if x['route']==route]
        timed=[x for x in bench if x['route']==route]
        def matches(rows,frozen):
            return len(rows)==len(frozen) and all(all(row[k]==v for k,v in spec.items())
                                                   for row,spec in zip(rows,frozen))
        if not matches(correct,[s for s in manifest.checks if s['route']==route]):
            raise ValueError('incorrect coverage grid')
        if not matches(timed,[s for s in manifest.timing if s['route']==route]):
            raise ValueError('incorrect timing grid')
        if any(s['status']!=('pass' if s['expected']=='pass' else 'refused') for s in correct):
            continue
        if any(s['status']!='confirmed' or s['lower']<1 or s['pairs']!=20 for s in timed):
            continue
        if not packet['review'] or not packet['build'] or not packet['ledger']:
            raise ValueError('incomplete qualification packet')
        speed={}
        for spec in timed:
            selected=[p for p in pairs if all(p[k]==spec[k] for k in ('route','product','case','mode','workers'))]
            if any(p['F']['artifact']!=packet['images'][p['case']+'/'+p['mode']] for p in selected):
                raise ValueError('unselected image')
            if performance.summarize(selected)['lower']!=spec['lower']:
                raise ValueError('mismatched confidence interval')
            if spec['workers']!=8:
                speed[spec['mode'],spec['case'],spec['workers']]=median(median(p['F']['runs_s']) for p in selected)
        eligible[route]=(packet,speed)
    if not eligible:
        return {},{}
    sizes=size_award({route:p['E'] for route,(p,_) in eligible.items()})
    scores={}
    for route,(p,speed) in eligible.items():
        relative=sum(min(s[k] for _,s in eligible.values())/v for k,v in speed.items())*10/12
        maintenance=sum(evidence_points(p[name],5,(0,.5,1)) for name in ('delegation','intervention'))
        scores[route]=(sizes[route]+maintenance,evidence_points(p['modelling'],5,range(5)),
                       interactive(p['interaction']),relative,
                       evidence_points(p['integration'],5,(0,1,2)),evidence_points(p['deployment'],5,(0,1,2)))
    scenarios={key:{r:weighted(s,w) for r,s in scores.items()}
               for key,w in performance.RULES['weights'].items()}
    return scores,scenarios


def reviewed_packets(root):
    """External review must bind the submitted ledger and runs to immutable receipts."""
    import hashlib
    import json
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    filename=root/'qualification.json'
    if not filename.exists():
        return {}
    packets=json.loads(filename.read_text())
    for route,packet in packets.items():
        if route not in manifest.routes:
            raise ValueError('unknown route')
        for field,path in [('coverage','runs.jsonl'),('confirmation','confirmation.jsonl'),
                           ('review','review/'+route+'.json'),('ledger','ledger/'+route+'.json')]:
            if packet[field]!=digest(root/path):
                raise ValueError('unbound '+field)
        ledger=json.loads((root/'ledger'/(route+'.json')).read_text())
        if (ledger['route']!=route or ledger['build']!=packet['build'] or ledger['unresolved']
                or ledger['E']!=packet['E'] or sum(ledger['components'][f'E{i}'] for i in range(1,9))!=packet['E']):
            raise ValueError('ownership ledger mismatch')
        review=json.loads((root/'review'/(route+'.json')).read_text())
        if any(review[k]!=v for k,v in packet.items() if k!='review'):
            raise ValueError('review differs from submitted evidence')
    return packets
