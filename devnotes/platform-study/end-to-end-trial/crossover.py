"""Estimate break-even in warm VA uses after one externally checked report."""
import json, math, statistics, sys
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
def read(name):
    return [json.loads(l) for l in (root/(name+'.jsonl')).read_text().splitlines()]
cs,=[r for r in read('workflow') if r['route']=='cs' and r['passed']]
build,a,b=read('reuse')
binary=json.loads(build['build']['output'].splitlines()[-1])['binary']
if build['check']['exit'] or build['build']['exit'] or [a['workers'],b['workers']]!=[1,4]:
    raise ValueError('unchecked workflow')
for py in [a,b]:
    w=py['workers']
    samples=json.loads(py['measured']['output'])['runs_s']
    ref,=[r for r in read('timing-cs') if r['platform']=='cs' and r['workers']==w and r['passed']]
    if len(samples)!=10 or py['binary']!=binary or ref['worker']['image'].lower() not in cs['verify']['output'].lower():
        raise ValueError('artifact or sample mismatch')
    p=statistics.median(samples)
    c=ref['worker']['runs_s'][0]
    print('W',w,'Python checked',build['checked'],'median',p,'1/10/100',py['checked_plus_one'],py['checked_plus_ten'],py['estimate_100'])
    print('C# estimated',*[cs['checked']+k*c for k in (1,10,100)],'first Python win', math.floor((build['checked']-cs['checked'])/(c-p))+1 if c>p else 'none')
