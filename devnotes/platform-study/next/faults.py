from regression import *
import acceptance, repair, shutil
from strict.check import compare

def reject(test,fn):
    try: fn()
    except (ValueError,RuntimeError) as ex: print(test,'rejected',str(ex)[-200:])
    else: raise AssertionError(test)

def verify(expected,actual,artifact):
    if expected!=actual: raise ValueError(artifact)

with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
    root=Path(d)
    cfg,book,s=e.stage(root,'va','base')
    p=root/'formulas.json'
    obj=e.read(p)
    c=obj['Projection']
    repair.edit('guard',c)
    p.write_text(json.dumps(obj))
    repair.prepare(root)
    e.RULES['compiler_flags']='-ffp-contract=off -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE'
    rev=acceptance.fingerprint(root,book)
    e.build(root,'va')
    print(e.run(root,'bash','cpp/run.sh','loop-build','va','f32',PILOT_CXXFLAGS_EXTRA=e.RULES['compiler_flags']))
    folder=root/'cpp/build/va'
    good=folder/'f64/bin/pilot'
    expected=e.digest(good)
    print('trusted',rev,expected)
    shutil.copyfile(folder/'f32/bin/pilot',good)
    reject('stale FP32',lambda:verify(expected,e.digest(good),good))
    reject('unregistered GPU after CPU build',lambda:verify(None,e.digest(folder/'f32/bin/kernel.cu'),'kernel.cu'))
    c['partial_fee']=c['partial_fee'].replace('0.01','0.02')
    p.write_text(json.dumps(obj))
    reject('stale helper',lambda:verify(rev,acceptance.fingerprint(root,book),p))

for label in ['history','width']:
    with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
        root=Path(d)
        e.stage(root,'va','base')
        if label=='width':
            p=root/'data.json'
            spec=e.read(p)
            spec['fund_sub_ids']['shape'][1]+=1
            p.write_text(json.dumps(spec))
            reject(label,lambda:e.run(root,'python','-E','-s','derive.py'))
        else:
            p=root/'formulas.json'
            obj=e.read(p)
            c=obj['Projection']
            repair.edit('guard',c)
            c['fee_helper']=c['fee_helper'].replace('>= 2','>= 1')
            p.write_text(json.dumps(obj))
            reject(label,lambda:repair.prepare(root))
for x,y in [(2**53+1,2**53),(True,False)]:
    result=compare(np.array([x]),np.array([y]))
    assert result['status']=='FAIL'
    print(result)
reject('strict conversion',lambda:compare(np.array([True]),np.array([1])))
