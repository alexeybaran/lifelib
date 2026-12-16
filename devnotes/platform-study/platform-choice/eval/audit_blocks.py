"""Recompute the aggregate using exact repetition counts and extended precision."""
import json
from pathlib import Path
import sys
import numpy as np
from statistics_p6 import load
from audit_pair import Refs, digest

root=Path(sys.argv[1])
folder=root/'triad'
rows=load(folder/'blocks.jsonl')
require_count=12
if len(rows)!=require_count:
    raise ValueError('incomplete block series')
with np.load(root/'gold/myga-transfer.npz') as gold:
    values=gold['values']
    exact=values.sum(axis=0,dtype=np.longdouble)*800
    pilot=Refs.__new__(Refs)
    pilot.shipped=values
    limits=pilot.totals_tol(11200)
    for row in rows:
        index=str(row['block'])
        workers=str(row['workers'])
        for lang in row['order']:
            validated=folder/lang
            trial=folder/index/workers/lang
            receipt=row[lang]
            before=json.loads((validated/'checked.json').read_text())
            report=validated/('build/cs/cpu/myga-transfer-benchmark' if lang=='cs' else 'report')
            for name in ('ids','flags','values'):
                expected=gold[name]
                observed=np.fromfile(report/(name+'.bin'),dtype=expected.dtype).reshape(expected.shape)
                if name=='values':
                    np.testing.assert_allclose(observed,expected,rtol=1e-10,atol=1e-6,equal_nan=False)
                    np.testing.assert_array_equal(observed[expected==0],0.)
                else:
                    np.testing.assert_array_equal(observed,expected)
            method=before['identity']
            if lang=='p':
                if digest(validated/'artifacts/pilot')!=method['pilot'] or receipt['pilot']!=method['pilot']:
                    raise ValueError('wrong C++ image')
            elif any(receipt['worker'][k].lower()!=v for k,v in method.items()):
                raise ValueError('wrong native artifact')
            total=trial/'totals.bin'
            actual=np.fromfile(total,dtype='<f8').reshape(exact.shape)
            error=abs(exact-actual)
            if (not np.isfinite(actual).all() or (error>limits).any()
                    or digest(total)!=receipt['output_sha256']):
                raise ValueError(trial)
            print(json.dumps(dict(route=lang,block=row['block'],workers=row['workers'],
                                  artifact=method,sha256=digest(total),max_error=float(error.max()),
                                  values=actual.size,status='pass')))
