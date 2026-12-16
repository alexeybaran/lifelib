"""Separate per-policy numerical drift from summation error using shipped vectors."""
from controls import pilot,back,digest
from pathlib import Path
import tempfile,subprocess,os,json,numpy as np
for m in ('va','myga','ulsg'):
    s=pilot.sched(m)
    refs=pilot.Refs(s)
    N=100000
    stable=refs.totals(N)
    count=np.bincount(np.arange(N)%len(refs.shipped))
    sequential=np.zeros_like(stable)
    for i in range(N):sequential+=refs.shipped[i%len(count)]
    for p in ('cpp','dotnet'):
        with tempfile.TemporaryDirectory() as out:
            r=subprocess.run(['bash',back/p/'run.sh','loop-run',m,'shipped','1','f64',out],
                env=dict(os.environ,PILOT_REPS='1',PILOT_DATA=s['_inputs']),check=True,capture_output=True,text=True)
            c=json.loads(r.stdout.splitlines()[-1])
            if not c['ok'] or c['errors']['flags']:raise ValueError(c)
            f=pilot.out_path(s,'shipped',out)
            a=np.fromfile(f,'<f8').reshape(refs.shipped.shape)
            current=pilot.Refs(s)
            current.shipped=a
            predicted=current.totals(N)
            difference=abs(predicted-sequential)
            threshold=1e-6+1e-10*abs(sequential)
            bad=np.argwhere((difference>threshold)|((sequential==0)&(predicted!=0)))
            allowed=refs.totals_tol(N)
            details=[]
            for q,t in bad:
                details.append(dict(quantity=s['quantities'][q]['name'],t=int(t),ordered=sequential[q,t],fsum=stable[q,t],
                                    worker_fsum=predicted[q,t],strict=threshold[q,t],allowed=allowed[q,t],
                                    gross=float(count@abs(refs.shipped[:,q,t])),
                                    max_policy_error=float(abs(a[:,q,t]-refs.shipped[:,q,t]).max())))
            print(json.dumps(dict(model=m,platform=p,shipped=digest(f),max_order_error=float(abs(stable-sequential).max()),
                                  max_model_delta=float(abs(stable-predicted).max()),predicted_strict_misses=details)),flush=True)
