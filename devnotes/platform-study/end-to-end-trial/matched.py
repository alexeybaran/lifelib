"""Private evaluator control only. Never imported by a candidate."""
from pathlib import Path
import sys, json, shutil
back, dst = map(Path, sys.argv[1:])
shutil.copytree(back/'cpp', dst/'cpp', ignore=shutil.ignore_patterns('build','.deps','results'))
(dst/'schedule').mkdir()
s=json.loads((back/'schedule/va.json').read_text())
cells={c['name']:c for c in s['month']['cells']}
cells['premiums'].update(ring_depth=2,ring_size=4)
ret=cells['expenses']['stmts'][0]['else'][-1]
def real(op,**kw):
    return dict(op=op,type='f64',p='r',**kw)
t=dict(op='month',type='i64')
two=dict(op='const',type='i64',value=2)
past=dict(op='sub',type='i64',a=t,b=two)
premium=real('hist',name='premiums',t=past,shift=0)
fee=real('mul',a=real('const',value=.02),b=premium)
guard=dict(op='ge',type='bool',a=t,b=two)
ret['x']=real('add',a=ret['x'],b=real('select',c=guard,a=fee,b=real('const',value=0.)))
for n in ['lapse_wd_factor','bonus_pp']:
    s['quantities'].append(dict(name=n,cell=n,index=len(s['quantities']),delay=cells[n]['delay']))
(dst/'schedule/va.json').write_text(json.dumps(s))
