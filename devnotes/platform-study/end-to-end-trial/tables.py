"""Generate compact tables from checked serialized measurements. No package dependencies."""
from pathlib import Path
import json,sys,statistics as st
d=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
def read(name):return [json.loads(x) for x in (d/(name+'.jsonl')).read_text().splitlines()]
def runs(name,route,key,w):
    rows=[r for r in read('timing-'+name) if r['platform']==route and r.get('key',r.get('model'))==key and r['workers']==w]
    if not rows or not all(r['passed'] for r in rows):raise ValueError((name,route,key,w))
    return rows
def stats(rows):
    n=rows[0]['n']
    return n/st.median(r['worker']['runs_s'][0] for r in rows)
def pair(a,b):
    if len(a)!=len(b) or any(x['rotation']!=y['rotation'] for x,y in zip(a,b)):raise ValueError('incomplete pair')
    return st.median(x['worker']['runs_s'][0]/y['worker']['runs_s'][0] for x,y in zip(a,b))
def cells(key,m,w):
    result=[]
    for p,c in [('py','cpp'),('cs','dotnet'),('jl','julia')]:
        screen={'py':'originals','cs':'cs-recheck' if m!='ulsg' else 'cs-base','jl':'jl-base'}[p]
        a=runs('jl-base' if p=='jl' else 'originals',c,m,w)
        b=runs(screen,p,key,w)
        ratio=pair(a,b) if p!='cs' else stats(b)/stats(a)
        result.append(f'{stats(a):,.0f} → {stats(b):,.0f} ({ratio:.3f})')
    return ' | '.join(result)

print('''# Rates computed from validated receipts

Rates in policies/s. Each unedited cell gives original worker → current worker (retention). Python uses the median of five paired time ratios. C# uses an unpaired original five-run median and a single new observation. Julia has one pair. No comparison to archived laptop rates enters the calculation.

| Book | Workers | C++ → Python-generated C++ | Original .NET → C# | Original Julia → Julia |
|---|---:|---:|---:|---:|''')
for key,m in [('base-2','va'),('myga-base','myga'),('ulsg-base','ulsg')]:
    for w in (1,4):print(f'| {m.upper()} | {w} | {cells(key,m,w)} |')
print('''
[Originals and Python](evidence/timing-originals.jsonl) · [C#](evidence/timing-cs-base.jsonl) · [C# quiet repeat](evidence/timing-cs-recheck.jsonl) · [Julia](evidence/timing-jl-base.jsonl)

| MYGA transfer | Python | C# | Julia |
|---|---:|---:|---:|''')
for w in (1,4):
    rates=[stats(runs(label,p,'myga-transfer',w)) for label,p in [('transfer','py'),('cs-transfer','cs'),('jl-transfer','jl')]]
    print(f'| W{w} | '+' | '.join(f'{r:,.0f}' for r in rates)+' |')
print('''
[Python](evidence/timing-transfer.jsonl) · [C#](evidence/timing-cs-transfer.jsonl) · [Julia](evidence/timing-jl-transfer.jsonl)

| 100,000 policies at W4 | Original C++ | Python-generated C++ | Original .NET |
|---|---:|---:|---:|''')
for key,m in [('base-2','va'),('myga-base','myga'),('ulsg-base','ulsg')]:
    rates=[stats(runs('scale',p,k,4)) for p,k in [('cpp',m),('py',key),('dotnet',m)]]
    print(f'| {m.upper()} | '+' | '.join(f'{r:,.0f}' for r in rates)+' |')
print('''
[Scale observations](evidence/timing-scale.jsonl) are single samples. The native edited workers were not run at this scale. See [measurements](MEASUREMENTS.md) for all limitations.''')
