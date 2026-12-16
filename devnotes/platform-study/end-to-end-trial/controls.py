"""Fresh-process release controls. Invoke from end-to-end-trial."""
import os,sys,subprocess,time,tempfile,hashlib,random,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path('../gpu-pilot/backends/runner').resolve()))
import run_platforms as pilot

back=Path(os.environ['BACK'])
match=Path(os.environ['MATCH'])
gold=Path(os.environ['POC4_GOLD'])
def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def run(p,m,b,w,rotation):
    root=match if p=='matched' else back
    s=pilot.sched(m)
    ref=pilot.Refs(s)
    if p=='matched':
        ref.shipped=np.load(gold/'amount2-2.npz')['values']
    n=pilot.book_n(s,b)
    if b=='shipped':
        expected=ref.shipped
        limit=1e-6+1e-10*abs(expected)
    else:
        expected=np.zeros_like(ref.shipped[0])
        for i in range(n):
            expected+=ref.shipped[i%len(ref.shipped)]
        limit=ref.totals_tol(n)
    env=dict(os.environ,PILOT_DATA=s['_inputs'],PILOT_REPS='1',OMP_NUM_THREADS=str(w))
    d=root/('cpp' if p=='matched' else p)
    args=['bash',str(d/'run.sh')]
    binary=d/f'build/{m}/f64/bin/pilot'
    if p=='dotnet': binary=d/f'build/{m}/loop-f64/bin/Release/net10.0/Backend.dll'
    if p=='julia':
        args=['julia','-t',str(w),'-O3','--project='+str(d),str(d/'src/cli.jl')]
        binary=d/'src/cli.jl'
    row=dict(platform=p,model=m,book=b,workers=w,rotation=rotation,n=n,load=os.getloadavg(),time=time.time())
    with tempfile.TemporaryDirectory() as out:
        try:
            cmd=args+['loop-run',m,b,str(w),'f64',out]
            t=time.perf_counter()
            r=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=600)
            row.update(wall=time.perf_counter()-t,exit=r.returncode,stderr=r.stderr[-1200:])
            c=json.loads(r.stdout.splitlines()[-1])
            row.update(worker=c,artifact=digest(binary),schedule=digest(root/f'schedule/{m}.json'))
            path=pilot.out_path(s,b,out)
            a=np.fromfile(path,'<f8').reshape(expected.shape)
            e=abs(a-expected)
            strict=(e>1e-6+1e-10*abs(expected))|((expected==0)&(a!=0))
            ok=np.isfinite(a).all() and (e<=limit).all() and (b!='shipped' or not strict.any())
            row.update(values=a.size,strict_fail=int(strict.sum()),max_error=float(e.max()),output=digest(path))
            if b=='shipped':
                disc=np.fromfile(Path(out)/'discrete_shipped.bin','<i8')
                refdisc=np.load(gold/({'va':'base-2','myga':'myga-base','ulsg':'ulsg-base'}[m]+'.npz'))['discrete'].ravel()
                row['discrete_errors']=int((disc!=refdisc).sum())
                ok=ok and not row['discrete_errors']
            row['passed']=bool(ok and not r.returncode and c['ok'] and c['precision']=='f64' and c['workers']==w and c['policies']==n and c['errors']['flags']==c['errors']['policies']==0 and len(c['runs_s'])==1 and c['runs_s'][0]>0)
        except Exception as exc:
            row.update(passed=False,error=str(exc))
    print(json.dumps(row),flush=True)
    return row['passed']

if __name__=='__main__':
    platforms=sys.argv[2:] or ['cpp','dotnet','julia','matched']
    jobs=[(p,m) for p in platforms for m in ['va','myga','ulsg'] if p!='matched' or m=='va']
    if sys.argv[1]=='verify':
        sys.exit(not all([run(p,m,'shipped',1,0) for p,m in jobs]))
    good={(r['platform'],r['model']) for r in map(json.loads,open(os.environ['CHECKS'])) if r['passed'] and r['book']=='shipped'}
    if set(jobs)-good: raise ValueError(set(jobs)-good)
    rng=random.Random(4104)
    for m in ['va','myga','ulsg']:
        group=[p for p,x in jobs if x==m]
        rng.shuffle(group)
        for k in range(5):
            for w in ([1,4] if k%2==0 else [4,1]):
                for p in group[k%len(group):]+group[:k%len(group)]:
                    if not run(p,m,'timing',w,k): sys.exit(1)
