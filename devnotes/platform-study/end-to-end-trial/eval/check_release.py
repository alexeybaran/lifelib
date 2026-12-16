"""Verify retained release outputs and their exact build identity."""
from pathlib import Path
import tempfile
import json
import sys
import numpy as np
from check import validate, e, require, exact_set


def verify(row, folder='test'):
    stage = Path(row['stage'])
    m = row['model']
    key = row['case']+('-2' if m == 'va' else '')
    binary = stage/'cpp/build'/m/'f64/bin/pilot'
    for k, path in [('binary',binary),('source',stage/'formulas.json'),
                    ('plan_hash',stage/'schedule'/f'{m}.json'),('schema',stage/'results.json'),
                    ('header',binary.parent/'model.h'),('cuda',binary.parent/'kernel.cu')]:
        require(e.digest(path)==row[k], 'stale '+k)
    r = row['worker']
    require(r['ok'] and r['precision']=='f64' and not r['errors']['flags'] and
            not r['errors']['policies'] and r['book']=='shipped' and r['model']==m, 'flags')
    outputs = {('unseen' if m == 'ulsg' else m)+'_results':'values', 'policy':'ids', 'discrete_shipped':'discrete'}
    exact_set([n+'.bin' for n in outputs], list(row['outputs']))
    with tempfile.TemporaryDirectory() as d:
        for name,field in outputs.items():
            src = stage/folder/(name+'.bin')
            require(e.digest(src)==row['outputs'][src.name], 'changed report')
            (Path(d)/(field+'.bin')).symlink_to(src.resolve())
        np.zeros(r['policies'],'<i8').tofile(Path(d)/'flags.bin')
        result = validate(Path(d),key,original=True)
        return dict(route='py', key=key, artifact=row['binary'], plan=row['plan_hash'], **result)


if __name__ == '__main__':
    failed = False
    for name in sys.argv[1:]:
        for row in map(json.loads,open(name)):
            try:
                print(json.dumps(verify(row)), flush=True)
            except Exception as exc:
                failed = True
                print(json.dumps(dict(key=row['case'],status='failed',reason=str(exc))))
    sys.exit(failed)
