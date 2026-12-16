"""Reconcile each requested group before summarizing. A partial set is never a full screen."""
from pathlib import Path
import json,sys,collections,math
root=Path(sys.argv[1] if len(sys.argv)>1 else 'evidence')
def rows(name):return list(map(json.loads,(root/name).read_text().splitlines()))
def need(ok,*detail):
    if not ok: raise ValueError(detail)
cases=json.loads(Path('../authoring-trial/manifest.json').read_text())['cases'].split()+['h1','h2','annual']
public={f'{c}-{w}' for c in cases for w in {'credit':[2,3,4],'quarter':[2,3],'quarterdoc':[2,3],'h2':[2,3],'annual':[2,3]}.get(c,[2])}
public.update(['myga-base','myga-transfer','ulsg-base'])
for file,keys in [('verified.jsonl',public),('changes.jsonl',{'new1-2','new2-2'})]:
    expected={(route,mode,key) for key in keys for route in ['py','cs','jl'] for mode in ['recursive','cpu']}
    for r in rows(file):
        expected.remove((r['route'],r['mode'],r['key']))
        need(r['status']=='pass',r['key'])
    need(not expected,expected)
    print(file,'complete',len(keys)*6)
models={'base-2':'va','myga-base':'myga','ulsg-base':'ulsg','amount2-2':'va','myga-transfer':'myga'}
control={('matched','va')}|{(p,m) for p in ['cpp','dotnet','julia'] for m in ['va','myga','ulsg']}
art={}
for r in rows('controls.jsonl' if (root/'controls.jsonl').exists() else 'checks.jsonl'):
    key=r['platform'],r['model']
    control.remove(key)
    need(r['passed'] and r['strict_fail']==0,key)
    art[key]=r['artifact']
need(not control,control)
for r in rows('release-check.jsonl'):
    need(r['status']=='pass',r['key'])
    art['py',r['key']]=r['artifact']
sets={'py':(20,['amount2-2'],['py','matched'],[1,4]),
      'originals':(5,list(models)[:3],['cpp','py','dotnet'],[1,4]),
      'transfer':(5,['myga-transfer'],['py'],[1,4]),
      'cs':(1,['amount2-2'],['cs','matched'],[1,4]),
      'jl':(1,['amount2-2'],['jl','matched'],[1,4]),
      'cs-base':(1,list(models)[:3],['cs'],[1,4]),
      'cs-recheck':(1,list(models)[:2],['cs'],[1,4]),
      'cs-transfer':(1,['myga-transfer'],['cs'],[1,4]),
      'jl-base':(1,list(models)[:3],['julia','jl'],[1,4]),
      'jl-transfer':(1,['myga-transfer'],['jl'],[1,4]),
      'scale':(1,list(models)[:3],['cpp','py','dotnet'],[4])}
for name,(n,keys,routes,workers) in sets.items():
    expected={(p,key if p in ['py','cs','jl'] else models[key],w,i) for i in range(n) for w in workers for p in routes for key in keys}
    file=f'timing-{name}.jsonl'
    records=rows(file)
    for r in records:
        p=r['platform']
        key=r.get('key',r.get('model'))
        expected.remove((p,key,r['workers'],r['rotation']))
        c=r['worker']
        book={'va':6647,'myga':11200,'ulsg':9000}
        need(r['n']==(100000 if name=='scale' else book[models.get(key,key)]),key)
        need(r['passed'] and r['exit']==0 and len(c['runs_s'])==1 and math.isfinite(c['runs_s'][0]) and c['runs_s'][0]>0,key)
        if (p,key) in art:need(r['artifact']==art[p,key],p,key)
        need(r['strict_fail']==0 or name=='scale',key,r['strict_fail'])
    need(not expected,expected)
    print(file,'complete',len(records),'max strict failures',max(r['strict_fail'] for r in records))
for group,route,keys in [('control','cpp',list(models)[:3]),('py','py',list(models)),('stable','py',['ulsg-base'])]:
    saved=rows('precision-'+group+'.jsonl')
    verdicts=[(r['key'],r['route'],r['exit']) for r in saved if 'verdict' in r]
    expected=[(k,route,int(group=='py' and k=='ulsg-base')) for k in keys]
    need(sorted(verdicts)==sorted(expected),group,verdicts)
    need([r['key'] for r in saved if 'failure' in r]==(['ulsg-base'] if group=='py' else []),group)
dashboard,=rows('dashboard.jsonl')
need(dashboard['after_invalidation']==0 and dashboard['checked']==23*735 and
     dashboard['restored']['net']==dashboard['base']['net'] and
     dashboard['changed']['net']==dashboard['drill']['net']!=dashboard['base']['net'],'dashboard')
deployment,=rows('deploy-retry.jsonl')
need(deployment['passed'] and deployment['run']['exit']==0,'deployment')
print('Recorded precision verdicts, including frozen ULSG failure, dashboard and deployment reconciled')
