"""Fresh compilation and verified execution. Keep outputs private until the entire set passes."""
import hashlib
import json
import sys
import tempfile
import traceback
import numpy as np
from lower import HERE, e, save, Path, prepare, EXTRA
from fixtures import array, bookpath, widths, CASES
from regression import errors

LABELS=e.RULES['discrete']['va']
def sha(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()

def inputs(book):
    return sha({p.name:e.digest(p) for p in [book/'data.json',*(book/'data').glob('*.bin')]})

def check(ok,*why):
    if not ok: raise ValueError(why)

def compare(ref,out,labels):
    mismatch=errors(ref,out) if ref.dtype.kind=='f' else ref!=out
    if mismatch.any():
        i,j,t=map(int,np.argwhere(mismatch)[0])
        raise ValueError((int(mismatch.sum()),labels[j],i+1,t,ref[i,j,t],out[i,j,t]))
    return dict(count=ref.size,mismatches=0,max_abs=float(abs(ref-out).max()))

def read(path,dtype,shape):
    check(path.stat().st_size==np.prod(shape)*8,'length',path)
    return np.fromfile(path,dtype).reshape(shape)

def verify(work,key,files,columns,native=False):
    ref=e.read(work/(key+'.json'))
    y,d,i=files
    ids=read(i,'<i8',(23,)).tolist()
    check(ids==ref['ids'],'policy order',ids)
    observed=read(y,'<f8',(23,len(columns),735))
    decisions=read(d,'<i8',(23,22,735))
    with np.load(work/(key+'.npz')) as gold:
        stats=dict(continuous=compare(gold['raw'],observed[:,:20],columns),
                   discrete=compare(gold['disc'],decisions,LABELS))
        if not native: stats['consumers']=compare(gold['diag'],observed[:,20:],EXTRA)
    return dict(**stats,ids=ids,hashes=[e.digest(p) for p in files],reference=e.digest(work/(key+'.npz')))

def identity(root,exe):
    return dict(source=e.digest(root/'formulas.json'),refs=e.digest(root/'refs.json'),
                lowering=e.digest(root/'adjustments.json'),plan=e.digest(root/'schedule/va.json'),
                binary=e.digest(exe),header=e.digest(exe.parent/'model.h'))

def status(r):
    check(r['ok'] and r['errors']['flags']==0 and r['precision']=='f64'
          and r['policies']==23 and r['workers']==1 and r['book']=='shipped',r)

def domain(book):
    count=array(book,'fund_sub_count')
    check(0<=count.min() and count.max()<=9,'position domain',count)
    for n,row in zip(count,array(book,'fund_sub_ids')):
        check(all(0<=x<10 for x in row[:n]),'position id')

def execute(root,exe,book,out,expected):
    domain(book)
    check(identity(root,exe)==expected,'stale artifact')
    before=inputs(book)
    out.mkdir()
    r=json.loads(e.run(root,exe,'loop-run','shipped','1',out,PILOT_DATA=str(book),PILOT_REPS='1'))
    status(r)
    check(identity(root,exe)==expected and inputs(book)==before,'changed in flight')
    return r,before

def trial(work,route,case):
    src=work/(route+'2')/(case+'.json')
    root=Path(tempfile.mkdtemp(dir=work))
    _,b,s=e.stage(root,'va','base')
    obj=e.read(src)
    prepare(root,obj['cells'],obj['refs'])
    result=e.build(root,'va')
    plan=e.read(root/'schedule/va.json')
    cols=s['quantities']+EXTRA
    check(cols==[x['name'] for x in plan['quantities']],'schema')
    month=plan['month']['cells']
    check([x['name'] for x in month if x['type']!='f64']==LABELS,'discrete order')
    exe=root/'cpp/build/va/f64/bin/pilot'
    expected=identity(root,exe)
    receipt=dict(route=route,case=case,stage=str(root),author=e.digest(src),**expected,
        axes=['policy','quantity','month'],columns=cols,types=['<f8','<i8'],labels=LABELS,
        schedule={x['name']:[x['delay'],x.get('ring_depth',0),x.get('ring_size',0)] for x in month},
        abi={x['name']:x['abi'] for x in plan['keyed_functions']},build=result['build'],runs=[])
    for w in widths(case):
        book=bookpath(work,case,w,b)
        out=root/f'out{w}'
        r,rev=execute(root,exe,book,out,expected)
        key=f'{case}-{w}'
        files=[out/x for x in ['va_results.bin','discrete_shipped.bin','policy.bin']]
        check(set(out.iterdir())==set(files),'extra outputs')
        stats=verify(work,key,files,cols)
        receipt['runs'].append(dict(key=key,input=rev,worker=r,**stats))
    receipt['bundle']=sha(receipt)
    save(work/f'{route}-{case}.json',receipt)

def run(args):
    work,route,case=args
    try:
        trial(work,route,case)
        print(route,case,'pass',flush=True)
        return True
    except Exception:
        print(route,case,traceback.format_exc(),flush=True)
        return False

if __name__=='__main__':
    from multiprocessing import Pool
    work,route=sys.argv[1:3]
    with Pool(3) as pool:
        if not all(pool.map(run,[(Path(work),route,c) for c in sys.argv[3:] or CASES],1)):
            sys.exit(1)
