"""Recompute the 45 cited rates against pinned main cases, excluding all extras."""
import json,re,subprocess
from pathlib import Path
src=Path('../gpu-pilot/backends/results-laptop/results-full.json')
if subprocess.check_output(['git','hash-object',src],text=True).strip()!='d90d37b99603aec256215ffffb50d135ebca0da6':
    raise ValueError('wrong laptop archive')
data=json.loads(src.read_text())['platforms']
labels={'C++':'cpp','C#':'dotnet','Julia':'julia'}
for row in Path('BRIEF.md').read_text().splitlines():
    if not re.match(r'^\| (VA|MYGA|ULSG) \| (C\+\+|C#|Julia) \|',row): continue
    m,name,*rates=map(str.strip,row.strip('|').split('|'))
    p=data[labels[name]]
    expected=list(map(lambda x:int(x.replace(',','')),rates))
    samples=[]
    for cmd,b,w,prec in [('loop','timing',1,'f64'),('loop','100000',8,'f64'),('gpu','100000',1,'f64'),('gpu','1000000',1,'f64'),('gpu','1000000',1,'f32')]:
        c,=[c for c in p['cases'] if (c['model'],c['command'],str(c['book']),c['workers'],c['precision'])==(m.lower(),cmd+'-run',b,w,prec)]
        samples.append(dict(rate=round(c['policies']/min(c['runs_s'])),**{k:c[k] for k in ('command','book','workers','policies','precision','runs_s','flags','ok')}))
    if [c['rate'] for c in samples]!=expected: raise ValueError(m,name,samples)
    print(json.dumps(dict(model=m,platform=name,rates=expected,samples=samples,precision=[{k:c.get(k) for k in ('part','book','against','pass')} for c in p['precision'] if c['model']==m.lower()])))
