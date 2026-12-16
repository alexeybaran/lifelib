"""Offline counts, throughput, matched ratios and measured cold wall boundaries."""
import json,sys,statistics as st,collections as co,random
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
def read(path):
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip(): yield json.loads(line)

def reports(filename,n):
    rows=list(read(root/filename))
    if not rows: print(filename,'unmeasured');return
    keys=[(r['route'],r['mode'],r['key']) for r in rows]
    if len(set(keys))!=len(keys): raise ValueError('duplicate results')
    for route in ['py','cs','jl']:
        for mode in ['recursive','cpu']:
            group=[r for r in rows if r['route']==route and r['mode']==mode]
            print(filename,route,mode,sum(r['status']=='pass' for r in group),'of',n)
            for r in group:
                if r['status']!='pass':print(r['key'],r['status'],r.get('reason',''))
            if len(group)!=n: raise ValueError('truncated report set')

reports('verified.jsonl',29)
reports('changes.jsonl',2)
for path in sorted(root.glob('timing-*.jsonl')):
    groups=co.defaultdict(dict)
    for r in read(path):
        if not r['passed']:
            print(path.name,'FAILED',r.get('error',r['platform']))
            continue
        model=r.get('key',r.get('model'))
        k=model,r['platform'],r['workers'],r['n']
        if r['rotation'] in groups[k]:raise ValueError(('duplicate sample',k))
        groups[k][r['rotation']]=(r['worker']['runs_s'][0],r['wall'])
    for (m,p,w,n),series in groups.items():
        seconds,walls=zip(*series.values())
        median=st.median(seconds)
        print(f'{path.stem} {m} {p} W{w} N{n} n={len(seconds)} median {median:.5f}s [{min(seconds):.5f},{max(seconds):.5f}] {n/median:,.1f}/s process {st.median(walls):.4f}s')
        if m=='amount2-2':
            ctrl=groups.get(('va','matched',w,n),{})
        elif m in ('myga-base','ulsg-base','base-2'):
            product=m.split('-')[0] if m!='base-2' else 'va'
            ctrl=groups.get((product,dict(py='cpp',cs='dotnet',jl='julia')[p],w,n),{})
        else:continue
        ratios=[ctrl[i][0]/series[i][0] for i in series if i in ctrl]
        if ratios:
            print(f'  paired median {st.median(ratios):.4f}, >0.90 {sum(x>.90 for x in ratios)}/{len(ratios)}')
            if len(ratios)>=5:
                rng=random.Random(4104)
                boot=sorted(st.median(rng.choices(ratios,k=len(ratios))) for _ in range(10000))
                print(f'  paired bootstrap 95% [{boot[249]:.4f},{boot[9749]:.4f}]')
            if p=='py':
                receipt,=[r for r in read(root/'release.jsonl') if r['case']==m.removesuffix('-2')]
                build=receipt['build_wall']
                print('  estimated build + 1/10/100 warm executions, s:',*[round(build+median*t,2) for t in (1,10,100)])
for path in root.glob('precision*.jsonl'):
    for r in read(path):
        if 'verdict' in r:print(path.name,r['key'],'PASS' if r.get('exit')==0 else 'FAIL')
        elif 'failure' in r:print(path.name,r['key'],'error recorded in',path)
print('GPU performance unmeasured in saved host trial. See DECISION.md for qualification limits.')
