"""Precision and device replay. Keep FP32 verdicts separate from FP64 checks."""
import sys,os,subprocess,json,time,tempfile
from pathlib import Path
import numpy as np
from controls import pilot,back,gold,digest
from benchmark import products,targets,home,aggregate
tools=Path('../gpu-pilot/backends/precision').resolve()
def invoke(args,env):
    start=time.perf_counter()
    r=subprocess.run(args,env=env,capture_output=True,text=True)
    obj=json.loads(r.stdout.splitlines()[-1])
    print(json.dumps(dict(command=list(map(str,args)),worker=obj,wall=time.perf_counter()-start,exit=r.returncode)),flush=True)
    if r.returncode or not obj['ok'] or obj.get('errors',{}).get('flags',0):
        raise ValueError(obj)
    return obj

def job(key,route,device,temp):
    m=products[key]
    root=back if route!='py' else (home/'release'/targets[key]).resolve().parents[2]
    schedule=root/f'schedule/{m}.json'
    s=json.loads(schedule.read_text())
    facts=np.load(gold/(key+'.npz'))
    expected=facts['values'][:,:len(s['quantities'])]
    env=dict(os.environ,PILOT_REPS='1',PILOT_DATA=pilot.sched(m)['_inputs'])
    th=json.loads((tools/'thresholds.json').read_text())
    if key=='amount2-2':
        th['models'][m]['state']+=['bonus_pp','lapse_wd_factor']
    (temp/'thresholds.json').write_text(json.dumps(th))
    for prec in ['f64','f32']:
        dst=temp/prec
        dst.mkdir()
        driver=['bash',root/('cpp' if route=='py' else route)/'run.sh']
        if route=='julia':
            driver=['julia','-t','1','-O3','--project='+str(root/route),root/route/'src/cli.jl']
        if device:
            invoke(driver+['gpu-build',m,prec],env)
        for book in ['shipped','timing']+(['100000','1000000'] if device else []):
            args=['gpu-run',m,book,prec,dst] if device else ['loop-run',m,book,'4',prec,dst]
            worker=invoke(driver+args,env)
            if worker['precision']!=prec or worker['policies']!=pilot.book_n(s,book): raise ValueError('identity')
            if device and (not worker.get('device') or worker['command']!='gpu-run'): raise ValueError('missing device')
            file=Path(pilot.out_path(s,book,dst))
            if book=='shipped':
                ref=expected
                limit=1e-6+1e-10*abs(ref)
                states=np.fromfile(dst/'discrete_shipped.bin','<i8').reshape(facts['discrete'].shape)
                if not np.array_equal(states,facts['discrete']): raise ValueError('discrete')
            else:
                ref,limit=aggregate(key,worker['policies'])
            a=np.fromfile(file,'<f8').reshape(ref.shape)
            if not np.isfinite(a).all(): raise ValueError('nonfinite')
            if prec=='f64':
                if (abs(a-ref)>limit).any() or (book=='shipped' and (a[ref==0]!=0).any()): raise ValueError('FP64 mismatch')
            elif book.isdigit():
                baseline=np.fromfile(temp/'f64'/file.name,'<f8').reshape(a.shape)
                rule=th['monthly_totals']
                peak=abs(baseline).max(axis=1,keepdims=True)
                if ((abs(baseline)>=rule['only_where_at_least_of_peak']*peak)&(abs(a-baseline)>rule['rel']*abs(baseline))).any(): raise ValueError('scale totals')
            print(json.dumps(dict(key=key,route=route,book=book,precision=prec,sha256=digest(file),max_abs=float(abs(a-ref).max()))),flush=True)
    r=subprocess.run([sys.executable,tools/'precision_check.py',m,temp/'f64',temp/'f32','--schedule',schedule,'--thresholds',temp/'thresholds.json','--json',temp/'result.json'],capture_output=True,text=True)
    print(json.dumps(dict(key=key,route=route,verdict=json.loads((temp/'result.json').read_text()),exit=r.returncode)),flush=True)
    r.check_returncode()

if __name__=='__main__':
    failure=False
    for route in sys.argv[2:]:
        for key in products:
            if route!='py' and key in ('amount2-2','myga-transfer'): continue
            with tempfile.TemporaryDirectory() as d:
                try: job(key,route,sys.argv[1]=='gpu',Path(d))
                except Exception as e:
                    failure=True
                    print(json.dumps(dict(key=key,route=route,failure=str(e))),flush=True)
    sys.exit(int(failure))
