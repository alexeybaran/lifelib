"""One persistent VA modelx session. The evaluator's saved vectors are opened outside the session."""
import sys,json,time,resource,subprocess,os
from pathlib import Path
import numpy as np
if __name__=='__main__' and len(sys.argv)>1:
    sys.path.insert(0,'py')
    from live import mx,session,ROOT,query
    now=time.perf_counter
    start=now()
    m=mx.new_model()
    p=session(m,ROOT/'round2/va-inputs',5)
    loaded=now()
    base=query(p)
    series=[p.net_cf(t) for t in range(p.proj_len())]
    monthly=now()
    baseline=p.phi_glwb_curr
    p.phi_glwb_curr=.0135
    after=len(p.net_cf)
    changed=query(p)
    edit=now()
    rows=[]
    for i in range(23):
        p.idx=i
        vals=[p.net_cf(t) for t in range(p.proj_len())]
        rows.append((p.point_id(),vals))
    book=now()
    p.idx=5
    drill=query(p)
    drilled=now()
    p.phi_glwb_curr=baseline
    restored=query(p)
    rollback=now()
    data=json.dumps(dict(base=base,series=series,changed=changed,rows=rows,drill=drill,restored=restored),allow_nan=False)
    serialized=now()
    Path(sys.argv[1]).write_text(data)
    print(json.dumps(dict(load=loaded-start,series=monthly-loaded,after_invalidation=after,edit_and_query=edit-monthly,
                          portfolio=book-edit,drill_s=drilled-book,rollback=rollback-drilled,serialize=serialized-rollback,
                          bytes=len(data),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))
    m.close()
elif __name__=='__main__':
    import tempfile,hashlib
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'dashboard.json'
        job=subprocess.run([sys.executable,__file__,str(path)],check=True,text=True,capture_output=True)
        a=json.loads(path.read_text())
        gold=Path(os.environ['POC4_GOLD'])
        def reference(key):
            row=json.loads((gold/(key+'.json')).read_text())
            return np.load(gold/(key+'.npz'))['values'][:,row['columns'].index('net_cf')],row['ids']
        base,ids=reference('amount2-2')
        after,_=reference('override-2')
        def check(actual,expected):
            z=np.asarray(actual)
            if z.shape!=expected.shape or not np.isfinite(z).all() or (abs(z-expected)>1e-6+1e-10*abs(expected)).any() or (z[expected==0]!=0).any():
                raise ValueError('dashboard mismatch')
        check(a.pop('series'),base[5,:json.loads(Path('../round2/va-inputs/results.json').read_text())['proj_len'][5]])
        rows=a.pop('rows')
        if [r[0] for r in rows]!=ids:raise ValueError('IDs')
        check([r+[0.]*(735-len(r)) for _,r in rows],after)
        check([a[k]['net'] for k in ('base','changed','drill','restored')],np.array([base[5,2],after[5,2],after[5,2],base[5,2]]))
        print(json.dumps(dict(checked=after.size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**a,**json.loads(job.stdout))))
