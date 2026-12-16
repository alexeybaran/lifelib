"""Generate fixtures and independent references outside the compiler directory."""
import sys
import tempfile
import numpy as np
from lower import HERE, e, save, Path
import independent, repair

CASES=e.read(HERE/'manifest.json')['cases'].split()
def widths(case):
    return {'quarter':[2,3],'quarterdoc':[2,3],'credit':[2,3,4],'h2':[2,3]}.get(case,[2])

def array(book,key,mode='r'):
    spec=e.read(book/'data.json')[key]
    return np.memmap(book/'data'/(key+'.bin'),dtype=spec['dtype'],mode=mode,
                     shape=tuple(spec['shape']),order='F')

def books(work):
    with tempfile.TemporaryDirectory() as d:
        _,shipped,_=e.stage(Path(d),'va','base')
    for w in [3,4]:
        target=work/str(w)
        target.mkdir()
        b=repair.fixture(target,shipped)
        if w==4:
            def data(k):return array(b,k,'r+')
            for k in ('fund_sub_count','fund_sub_id_last'): data(k)[1]=4
            data('fund_sub_ids')[1,3]=4
            data('fund_held')[1,4]=1
            data('alloc_array')[1,3:5]=.1
            data('fund_expense_array')[1,4]=data('fund_expense_array')[1,3]
            data('return_array')[:,4,:]=data('return_array')[:,3,:]
            data('return_first_mths')[:,4]=data('return_first_mths')[:,3]
            init=data('sa_pp_init_array')
            init[:,3]/=2
            init[:,4]=init[:,3]

def bookpath(work,case,width,shipped):
    if width==2: return shipped
    return work/('hidden' if case=='h2' else str(width))/'book'

def generate(work,case):
    for w in widths(case):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            _,b,s=e.stage(root,'va','base')
            book=bookpath(work,case,w,b)
            raw,disc,ids,info,diag=independent.reference(root,book,s,case)
            info['ids']=ids
            name=work/f'{case}-{w}'
            save(name.with_suffix('.json'),info)
            np.savez(name,raw=raw,disc=disc,diag=diag)
            print(case,w,info['changed'],flush=True)

if __name__=='__main__':
    work=Path(sys.argv[1])
    if len(sys.argv)==2: books(work)
    for case in sys.argv[2:] or CASES: generate(work,case)
