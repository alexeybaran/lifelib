"""Evaluator-only perturbed book, same cardinality as each static worker."""
from pathlib import Path
import tempfile,sys,subprocess,os,json,hashlib
import numpy as np
sys.path[:0]=['../native-study','eval']
from distinct_book import make_book,inputs
from reference import Model,errors,e
from controls import pilot,back,digest

def verify(m,stage):
    s=pilot.sched(m)
    base=inputs(m)
    make_book(m,s['inputs']['points'],stage)
    schema=e.read(stage/'results.json')
    values=Model(base,stage,False).project(schema,[])[0]
    changes=errors(pilot.Refs(s).shipped,values)
    if not changes.any(): raise ValueError('inert perturbation')
    release=Path(os.environ['POC4_HOME'])/'release'/m
    for label,binary in [('original',back/'cpp/build'/m),('candidate',release)]:
        path=binary/'f64/bin/pilot'
        dst=stage/label
        dst.mkdir()
        proc=subprocess.run([path,'loop-run','shipped','1',dst],env=dict(os.environ,PILOT_DATA=str(stage),PILOT_REPS='1'),capture_output=True,text=True,check=True)
        worker=json.loads(proc.stdout)
        out=dst/s['check']['shipped_out']
        a=np.fromfile(out,'<f8').reshape(values.shape)
        bad=errors(values,a)
        print(json.dumps(dict(model=m,route=label,changed=int(changes.sum()),horizons=schema['proj_len'],
            inputs=digest(stage/'data/policy_count.bin'),binary=digest(path),output=digest(out),
            raw=hashlib.sha256(values.tobytes()).hexdigest(),values=a.size,mismatch=int(bad.sum()),flags=worker['errors'])),flush=True)
        if bad.any() or not np.isfinite(a).all() or worker['errors']['flags']: raise ValueError(label,m)

for m in ('myga','ulsg','va'):
    with tempfile.TemporaryDirectory() as d:
        verify(m,Path(d))
