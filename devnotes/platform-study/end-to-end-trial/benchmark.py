"""Balanced serial screen and paired confirmation. Every invocation has its own output directory."""
import argparse,random,subprocess,os,time,json,tempfile,resource
from pathlib import Path
import numpy as np
from controls import run,back,gold,digest,match,pilot
from functools import lru_cache

home=Path(os.environ['POC4_HOME'])
products={'base-2':'va','amount2-2':'va','myga-base':'myga','myga-transfer':'myga','ulsg-base':'ulsg'}
targets=dict(zip(products,['va','amount2','myga','transfer','ulsg']))
@lru_cache(None)
def aggregate(key,n):
    a=np.load(gold/(key+'.npz'))['values']
    if key=='base-2': a=a[:,:20]
    total=np.zeros_like(a[0])
    for i in range(n): total+=a[i%len(a)]
    counts=np.bincount(np.arange(n)%len(a),minlength=len(a))
    return total,np.tensordot(counts,1e-6+1e-10*abs(a),axes=(0,0))

def sample(route,key,w,k,n,mode,artifact=None):
    m=products[key]
    s=pilot.sched(m)
    book='timing' if n==s['inputs']['timing_policies'] else str(n)
    if route in ['cpp','dotnet','julia','matched']:
        return run(route,m,book,w,k)
    row=dict(platform=route,key=key,workers=w,rotation=k,n=n,mode=mode,load=os.getloadavg(),time=time.time())
    with tempfile.TemporaryDirectory() as out:
        try:
            expected,limit=aggregate(key,n)
            env=dict(os.environ,PILOT_DATA=s['_inputs'],PILOT_REPS='1',OMP_NUM_THREADS=str(w))
            path=Path(out)/'totals.bin'
            if route=='py':
                if mode!='cpu': raise ValueError('recursive Python batch unavailable')
                binary=home/'release'/targets[key]/'f64/bin/pilot'
                row['artifact']=digest(binary)
                path=Path(pilot.out_path(s,book,out))
                cmd=[str(binary),'loop-run',book,str(w),out]
            else:
                cmd=['bash',route+'/replay.sh','timing',key,mode,str(n),str(w),str(path)]
                row['sources']={x.name:digest(x) for x in Path(route).iterdir() if x.suffix in ('.cs','.csproj','.jl','.sh')}
            row['command']=cmd
            start=time.perf_counter()
            r=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=600)
            row.update(wall=time.perf_counter()-start,exit=r.returncode,stderr=r.stderr[-1500:])
            c=json.loads(r.stdout.splitlines()[-1])
            row['worker']=c
            a=np.fromfile(path,'<f8').reshape(expected.shape)
            e=abs(a-expected)
            strict=(e>1e-6+1e-10*abs(expected))|((expected==0)&(a!=0))
            row.update(values=a.size,strict_fail=int(strict.sum()),max_error=float(e.max()),output=digest(path))
            valid=(c['ok'] and c['policies']==n and c['precision']=='f64' and c['workers']==w and
                   c['errors']['flags']==c['errors']['policies']==0) if route=='py' else c['flags']==0
            if route=='cs':
                valid = valid and (c['n'],c['threads'],c['label'],c['mode'],c['image'].lower(),c['output'].lower()) == (n,w,key,mode,artifact,digest(path))
            row['passed']=bool(valid and not r.returncode and np.isfinite(a).all() and (e<=limit).all()
                               and len(c['runs_s'])==1 and c['runs_s'][0]>0 and c['warmup_s']>0)
        except Exception as exc:
            row.update(passed=False,error=str(exc))
    print(json.dumps(row),flush=True)
    return row['passed']

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--keys',nargs='+',default=list(products),choices=products)
    parser.add_argument('--routes',nargs='+',default=['py','cs','jl'])
    parser.add_argument('--workers',nargs='+',type=int,default=[1,4])
    parser.add_argument('--rounds',type=int,default=5)
    parser.add_argument('--mode',choices=['cpu','recursive'],default='cpu')
    parser.add_argument('--n',type=int)
    args=parser.parse_args()
    checks=list(map(json.loads,open(os.environ['CHECKS'])))
    verified=list(map(json.loads,open(os.environ['VERIFIED'])))
    rng=random.Random(4104)
    failed=False
    for key in args.keys:
        m=products[key]
        n=args.n or pilot.sched(m)['inputs']['timing_policies']
        routes=args.routes.copy()
        artifacts={}
        for p in routes:
            if p in ['cpp','dotnet','julia','matched']:
                if (p=='matched')!=(key=='amount2-2') or key=='myga-transfer' or args.mode!='cpu': raise ValueError('unmatched control')
                c,=[r for r in checks if r['platform']==p and r['model']==m and r['passed']]
                d=back/p
                f={'cpp':d/f'build/{m}/f64/bin/pilot','matched':match/'cpp/build/va/f64/bin/pilot',
                   'dotnet':d/f'build/{m}/loop-f64/bin/Release/net10.0/Backend.dll','julia':d/'src/cli.jl'}[p]
                if digest(f)!=c['artifact']: raise ValueError('stale control',p)
            else:
                c,=[r for r in verified if (r['route'],r['mode'],r['key'],r['status'])==(p,args.mode,key,'pass')]
                artifacts[p]=c.get('artifact')
                if p=='py':
                    root=(home/'release'/targets[key]).resolve()
                    binary=root/'f64/bin/pilot'
                    receipt,=[r for r in map(json.loads,open(os.environ['RELEASE'])) if r.get('binary')==digest(binary)]
                    ok,=[r for r in map(json.loads,open(os.environ['RELEASE_CHECK'])) if r['key']==key and r['status']=='pass']
                    if ok['artifact']!=receipt['binary']: raise ValueError('unchecked binary')
                    if receipt['model']!=m or receipt['case']!=key.removesuffix('-2'): raise ValueError('stale release')
                else:
                    for name,h in c['reviewer_snapshot'].items():
                        if digest(Path(p)/name)!=h: raise ValueError('changed since verification',name)
        rng.shuffle(routes)
        for k in range(args.rounds):
            for w in (args.workers if k%2==0 else args.workers[::-1]):
                offset=k%len(routes)
                for p in routes[offset:]+routes[:offset]:
                    if not sample(p,key,w,k,n,args.mode,artifacts.get(p)): failed=True
    raise SystemExit(int(failed))
