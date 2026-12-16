"""Probe the VA worker's actual ID channel independently of the schema gate."""
from regression import *
import repair,acceptance,shutil
with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
    root=Path(d)
    _,book,s=e.stage(root,'va','base')
    repair.prepare(root)
    acceptance.instrument(root)
    e.RULES['compiler_flags']='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
    e.build(root,'va')
    sample=root/'sample'
    shutil.copytree(book,sample)
    src=sample/'data/point_id.bin'
    original=np.fromfile(src,'<i8')
    ids=original.copy()
    ids[0]=2**53+1
    ids.tofile(src)
    m=Model(root,sample,False)
    assert m.policy(0)['point_id']()==int(ids[0])
    def invoke(tag):
        out=root/tag
        out.mkdir()
        r=json.loads(e.run(root,root/'cpp/build/va/f64/bin/pilot','loop-run','shipped','1',out,PILOT_DATA=str(sample),PILOT_REPS='1'))
        assert r['ok'] and not r['errors']['flags']
        return np.fromfile(out/'policy.bin','<i8'),e.digest(out/'va_results.bin')
    actual,sha=invoke('large')
    assert np.array_equal(actual,ids)
    print('raw and worker Int64',int(actual[0]),sha)
    ids[[0,2]]=ids[[2,0]]
    ids.tofile(src)
    observed,sha2=invoke('reordered')
    assert not np.array_equal(actual,observed) and sha==sha2
    print('reordered input rejected by identity comparison despite matching output',observed[:3],sha2)
