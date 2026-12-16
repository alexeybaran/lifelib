"""Exploratory recurring cost only. Rotate routes, never overlap jobs."""
import time
import statistics
from collect import *

def measure(work):
    rows=[]
    with np.load(work/'amount2-2.npz') as data:
        raw=np.concatenate([data['raw'],data['diag']],axis=1)
    target=np.zeros_like(raw[0])
    for n in range(6647): target+=raw[n%23]
    for j in range(5):
        for route in ROUTES[j%3:]+ROUTES[:j%3]:
            info=e.read(work/f'{route}-amount2.json')
            root=Path(info['stage'])
            exe=root/'cpp/build/va/f64/bin/pilot'
            b=Path(info['runs'][0]['worker']['data'])
            for workers in ([4,1] if j%2 else [1,4]):
                start=time.monotonic()
                check(all(info[k]==v for k,v in identity(root,exe).items()),'stale binary')
                check(inputs(b)==info['runs'][0]['input'],'input changed')
                out=Path(tempfile.mkdtemp(dir=work))
                result=json.loads(e.run(root,exe,'loop-run','timing',str(workers),out,
                                         PILOT_DATA=str(b),PILOT_REPS='1'))
                check(result['ok'] and result['policies']==6647 and result['workers']==workers
                      and not result['errors']['flags'] and result['precision']=='f64',result)
                value=read(out/'va_totals.bin','<f8',target.shape)
                stats=compare(target[None,:,:],value[None,:,:],info['columns'])
                row=dict(route=route,rotation=j,workers=workers,wall=time.monotonic()-start,
                         binary=info['binary'],worker=result,**stats)
                rows.append(row)
                print(json.dumps(row),flush=True)
    for route in ROUTES:
        for workers in [1,4]:
            selected=[x for x in rows if x['route']==route and x['workers']==workers]
            print(json.dumps(dict(route=route,workers=workers,
                 median=statistics.median(x['worker']['runs_s'][0] for x in selected),
                 wall=statistics.median(x['wall'] for x in selected))))

if __name__=='__main__': measure(Path(sys.argv[1]))
