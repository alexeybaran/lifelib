"""Mutation checks always run in disposable directories."""
import copy
import shutil
from worker import *
from lower import FLAGS

def runset(expected,actual):
    check(sorted(expected)==sorted(actual),'run set',actual)

def reject(label,test):
    try: test()
    except (ValueError,RuntimeError) as ex:
        print(json.dumps(dict(test=label,status='safe refusal',detail=str(ex)[:300])))
    else: raise AssertionError(label)

def faults(work):
    base=e.read(work/'py-base.json')
    root=Path(base['stage'])
    source=Path(base['runs'][0]['worker']['data'])
    exe=root/'cpp/build/va/f64/bin/pilot'
    expected=identity(root,exe)
    check(all(expected[k]==base[k] for k in expected),'initial revision')
    tmp=Path(tempfile.mkdtemp(dir=work))
    for field in ['source','plan','binary']:
        wrong=dict(expected)
        wrong[field]=e.read(work/'py-lag2.json')[field]
        reject('stale '+field,lambda:execute(root,exe,source,tmp/field,wrong))
    print(e.run(root,'bash','cpp/run.sh','loop-build','va','f32',PILOT_CXXFLAGS_EXTRA=FLAGS))
    small=root/'cpp/build/va/f32/bin/pilot'
    reject('FP32 substitution',lambda:execute(root,small,source,tmp/'f32',expected))
    for actual in [[],['shipped','shipped']]:
        reject('multiplicity',lambda:runset(['shipped'],actual))
    flagged=copy.deepcopy(base['runs'][0]['worker'])
    flagged['errors']['flags']=2
    reject('zero exit with flags',lambda:status(flagged))
    def bundle(folder):
        return [folder/x for x in ('va_results.bin','discrete_shipped.bin','policy.bin')]
    def verify_base(folder):
        return verify(work,'base-2',bundle(folder),base['columns'])
    for test in ['nan','truncated','rows','duplicate id','bool']:
        out=tmp/test
        shutil.copytree(root/'out2',out)
        y,d,i=bundle(out)
        if test=='truncated': y.write_bytes(y.read_bytes()[:-1])
        if test=='nan': np.memmap(y,'<f8','r+')[0]=np.nan
        if test=='duplicate id': np.memmap(i,'<i8','r+')[0]=2
        if test=='bool': np.memmap(d,'<i8','r+')[735]=2
        if test=='rows':
            a=np.memmap(y,'<f8','r+',shape=(23,22,735))
            a[[0,1]]=a[[1,0]]
        reject(test,lambda:verify_base(out))
    book=tmp/'inputs'
    shutil.copytree(source,book)
    ids=array(book,'point_id','r+')
    ids[:2]=[2,1]
    execute(root,exe,book,tmp/'swap',expected)
    check(e.digest(bundle(tmp/'swap')[0])==base['runs'][0]['hashes'][0],'numeric control')
    reject('input id swap',lambda:verify_base(tmp/'swap'))
    ids[0]=2**53+1
    execute(root,exe,book,tmp/'wide',expected)
    check(np.fromfile(bundle(tmp/'wide')[2],'<i8')[0]==2**53+1,'ID truncation')
    print('worker preserved',int(ids[0]))
    array(book,'fund_sub_count','r+')[1]=10
    reject('width 10',lambda:execute(root,exe,book,tmp/'bad',expected))
    for route in ['py','cs','jl']:
        obj=e.read(work/(route+'2')/'guard.json')
        for k,v in obj['cells'].items():
            obj['cells'][k]=v.replace('t >= 2','t >= 1')
        stage=Path(tempfile.mkdtemp(dir=tmp))
        e.stage(stage,'va','base')
        reject(route+' weak lag',lambda:prepare(stage,obj['cells']))

if __name__=='__main__': faults(Path(sys.argv[1]))
