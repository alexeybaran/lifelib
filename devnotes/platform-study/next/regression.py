import sys, tempfile, json, time
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'verified'))
import experiment as e
from oracle import Model

def errors(a,b):
    if a.shape!=b.shape or a.dtype!=b.dtype: raise ValueError('schema')
    return (~np.isfinite(a)|~np.isfinite(b)|(abs(a-b)>1e-6+1e-10*abs(a))|((a==0)&(b!=0)))

def trial(case,repair=None):
    start=time.monotonic()
    root=Path(tempfile.mkdtemp(dir=e.HERE/'build'))
    cfg,book,s=e.stage(root,'va',case if case.startswith('lag') else 'base')
    p=root/'formulas.json'
    obj=e.read(p)
    c=obj['Projection']
    if case=='fee':
        c['phi_glwb_vix']=c['phi_glwb_vix'].replace('return phi_glwb_curr','return phi_glwb_curr + 0.001',1)
    if case=='withdrawal': c['is_wd_year']='def is_wd_year(t): return False\n'
    if repair: repair.edit(case,c)
    p.write_text(json.dumps(obj))
    if repair: repair.prepare(root)
    if repair:
        import acceptance as gate
        gate.instrument(root)
    if case in ("three","credit"): book=repair.fixture(root,book)
    if case=="override":
        refs=e.read(root/"refs.json")
        refs["refs"]["phi_glwb_curr"]["value"]=float(.0135).hex()
        (root/"refs.json").write_text(json.dumps(refs))
    e.RULES['compiler_flags']='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
    if repair: revision=gate.fingerprint(root,book)
    result=e.build(root,'va')
    result['build_wall']=time.monotonic()-start
    binary=root/'cpp/build/va/f64/bin/pilot'
    dest=root/'out'
    dest.mkdir()
    if repair:
        image=e.digest(binary)
        assert revision==gate.fingerprint(root,book) and e.digest(binary)==image
    r=json.loads(e.run(root,binary,'loop-run','shipped','1',dest,PILOT_DATA=str(book),PILOT_REPS='1'))
    assert r['ok'] and r['errors']['flags']==0,r
    m=Model(root,book,False)
    raw=m.project(s,[])[0]
    adj,disc,_=Model(root,book).project(s,e.RULES['discrete']['va'])
    worker=np.fromfile(dest/'va_results.bin','<f8').reshape(raw.shape)
    d=np.fromfile(dest/'discrete_shipped.bin','<i8').reshape(disc.shape)
    shipped=np.fromfile(book/'results_shipped.bin','<f8').reshape(raw.shape)
    ids=[m.policy(i)['point_id']() for i in range(len(raw))]
    n=s['quantities'].index('net_cf')
    loc=ids.index(6),n,2
    changed=errors(shipped,raw)
    result.update(run=r,source=e.digest(p),binary=e.digest(binary),header=e.digest(binary.parent/'model.h'),
        plan_hash=e.digest(root/'schedule/va.json'),output=e.digest(dest/'va_results.bin'),
        raw_worker=int(errors(raw,worker).sum()),raw_adjusted=int(errors(raw,adj).sum()),
        adjusted_worker=int(errors(adj,worker).sum()),discrete_worker=int((disc!=d).sum()),
        id6_month2=[x[loc] for x in (raw,adj,worker)],ids=ids,changed=int(changed.sum()),
        policies=int(changed.any((1,2)).sum()),wall=time.monotonic()-start)
    if repair:
        assert revision==gate.fingerprint(root,book)
        result.update(input_hash=revision[0],revision=revision[1],strict=gate.validate(book,root,m,s,raw,worker,d))
    print(json.dumps(result,indent=2))
    assert result['raw_worker']==(0 if repair else {'fee':3824,'withdrawal':55320}.get(case,0))
    assert not result['adjusted_worker'] and not result['discrete_worker']
    if case=='lag2': assert (result['changed'],result['policies'])==(24,11)

if __name__=='__main__':
    (e.HERE/'build').mkdir(exist_ok=True)
    trial(sys.argv[1],__import__('repair') if len(sys.argv)>2 else None)
