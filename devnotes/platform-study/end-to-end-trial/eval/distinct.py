"""Small distinct VA book. The compiled worker must already exist."""
from pathlib import Path
import tempfile
import shutil
import sys
import json
import numpy as np
from books import BOOKS
from reference import Model, oracle, fingerprint, errors, e, require
from check import hashed


def test(stage):
    exe=stage/'cpp/build/va/f64/bin/pilot'
    identity={p.name:e.digest(p) for p in (exe,stage/'formulas.json',stage/'schedule/va.json')}
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        book=root/'distinct'
        shutil.copytree(BOOKS/'3',book)
        ids=np.arange(23,dtype='<i8') + 2**53
        ids.tofile(book/'data/point_id.bin')
        count=book/'data/policy_count.bin'
        weights=np.fromfile(count,'<f8')*(.95+.10*np.arange(1,24)/24)
        weights.tofile(count)
        schema=e.read(book/'results.json')
        for field in ('lapse_wd_factor','bonus_pp'):
            schema['quantities'].append(field)
            schema['calls'][field]=[field]
        oracle.edit(book,'amount2')
        model=Model(book,book,False)
        labels=e.RULES['discrete']['va'].copy()
        i=labels.index('wd_in_year')
        labels.pop(i)
        raw,d,_=model.project(schema,labels)
        d=np.insert(d,i,0,axis=1)
        for j,h in enumerate(schema['proj_len']):
            n=model.policy(j)
            require(n['point_id']()==int(ids[j]),'id')
            for t in range(h):
                n['net_cf'](t)
            _,prefix=oracle.ledger(n,h,'amount2')
            d[j,i,:h]=prefix
            n.clear()
        destination=root/'out'
        destination.mkdir()
        result=json.loads(e.run(stage,exe,'loop-run','shipped','1',destination,
                                PILOT_DATA=str(book),PILOT_REPS='1'))
        require(result['ok'] and result['precision']=='f64' and result['errors']['flags']==0,result)
        values=np.fromfile(destination/'va_results.bin','<f8').reshape(raw.shape)
        disc=np.fromfile(destination/'discrete_shipped.bin','<i8').reshape(d.shape)
        observed=np.fromfile(destination/'policy.bin','<i8')
        row=dict(identity=identity,inputs=fingerprint(book),worker=result,ids=observed.tolist(),
                 unique_horizons=len(set(schema['proj_len'])),weights=weights.tolist(),
                 values=hashed(values),discrete=hashed(disc),expected=hashed(raw),
                 mismatches=int(errors(raw,values).sum()),decisions=int((disc!=d).sum()))
        print(json.dumps(row),flush=True)
        require(not row['mismatches'] and not row['decisions'] and np.array_equal(observed,ids),'distinct')


if __name__=='__main__':
    test(Path(sys.argv[1]).resolve())
