"""Probe two independent live ULSG models and a real inherited-reference rollback."""
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p'))
import run

BOOK=HERE.parents[1]/'round2/unseen-inputs'


def check(space,case,row,months):
    meta=json.loads((gold/(case+'.json')).read_text())
    with np.load(gold/(case+'.npz')) as file:
        expected=file['values'][row,meta['columns'].index('net_cf')]
    if space.point_id()!=meta['ids'][row]:
        raise ValueError('wrong policy ID')
    observations=[]
    for month in months:
        value=space.net_cf(month)
        target=expected[month]
        if (not np.isfinite(value) or abs(value-target)>1e-6+1e-10*abs(target)
                or (target==0 and value!=0)):
            raise ValueError((case,month,value,target))
        observations.append(value)
    print(json.dumps(dict(case=case,policy=meta['ids'][row],months=months,values=observations,
                          entries=len(space.net_cf),untouched=sum(not len(c) for c in space.cells.values()))),
          flush=True)


def session():
    ids=np.fromfile(BOOK/'data/point_id.bin','<i8')
    row=ids.tolist().index(5)
    models=[run.mx.new_model() for _ in range(2)]
    try:
        a,b=[run.live(m,BOOK,'ulsg-base',idx=row) for m in models]
        months=[2,0,1,2]
        check(a,'ulsg-base',row,months)
        if len(a.net_cf)!=3:
            raise ValueError('memoization')
        models[0].Projection.grace_months=3
        if len(a.net_cf):
            raise ValueError('stale entries after parent change')
        check(a,'S-grace',row,months)
        check(b,'ulsg-base',row,months)
        models[0].Projection.grace_months=2
        check(a,'S-restore',row,months)
        source=a.expenses.formula.source
        changes,_=run.authored('S-fee',run.e.read(BOOK/'formulas.json')['Projection'])
        a.new_cells('grace_fee',changes['grace_fee'])
        a.expenses.formula=changes['expenses']
        check(a,'S-fee',row,months)
        a.expenses.formula=source
        del a.grace_fee
        check(a,'S-restore',row,months)
        check(b,'ulsg-base',row,months)
    finally:
        for model in models:
            model.close()


if __name__=='__main__':
    gold=Path(sys.argv[1])/'gold'
    session()
