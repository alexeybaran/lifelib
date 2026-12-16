"""Fresh reviewer build in an empty scratch directory and fail-closed fault injections."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import numpy as np
from books import HERE, GOLD
from check import validate, exact_set, e, require, FILES

KEY = 'amount2-2'


def show(**kw):
    print(json.dumps(kw,sort_keys=True), flush=True)


def refusal(name, test):
    try:
        test()
    except (ValueError, FileNotFoundError) as err:
        show(test=name,rejected=str(err))
    else:
        raise RuntimeError(f'accepted {name}')


def bind(root, row):
    files = {'source':'formulas.json','schedule':'schedule/va.json',
             'binary':'cpp/build/va/f64/bin/pilot','header':'cpp/build/va/f64/bin/model.h',
             'schema':'results.json','refs':'refs.json','overlay':'adjustments.json'}
    for key,path in files.items():
        require(e.digest(root/path)==row[key], 'stale '+key)
    exact_set([KEY], [r['key'] for r in row['runs']])
    run, = row['runs']
    w = run['worker']
    require(w['ok'] and w['precision']=='f64' and w['policies']==23 and
            not w['errors']['flags'] and not w['errors']['policies'], 'worker status')


def fault_suite(root, row, good):
    bind(root,row)
    for name in ['formulas.json','schedule/va.json','cpp/build/va/f64/bin/pilot']:
        path = root/name
        orig = path.read_bytes()
        path.write_bytes(orig+b' ')
        refusal('stale '+name, lambda:bind(root,row))
        path.write_bytes(orig)
    run, = row['runs']
    for name, runs in [('missing',[]),('duplicate',[run,run])]:
        refusal(name, lambda:bind(root,dict(row,runs=runs)))
    run['worker']['errors']['flags'] = 1
    refusal('successful exit with worker flag',lambda:bind(root,row))
    run['worker']['errors']['flags'] = 0
    bind(root,row)
    scratch=root/'poison'
    shutil.copytree(good,scratch)
    for label,field in [('nonfinite','values'),('tiny nonzero','values'),('swap rows','values'),
                        ('swap IDs','ids'),('truncate','values'),('FP32','values'),
                        ('FP32 widened','values'),('bad decision','discrete'),('flag','flags')]:
        path=scratch/(field+'.bin')
        a=np.fromfile(path,'<f8' if field=='values' else '<i8')
        if label=='nonfinite':
            a[0]=float('nan')
        elif label=='tiny nonzero':
            a[np.flatnonzero(a==0)[0]]=1e-20
        elif label.startswith('swap'):
            x=a.reshape(23,-1)
            x[[0,1]]=x[[1,0]]
        elif label=='truncate':
            a=a[:-1]
        elif label.startswith('FP32'):
            a=a.astype('<f4')
            if label.endswith('widened'):
                a=a.astype('<f8')
        else:
            a[0]+=1
        a.tofile(path)
        refusal(label,lambda:validate(scratch,KEY))
        shutil.copy(good/path.name,path)
    validate(scratch,KEY)
    show(restored=True)


def replay():
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        t = time.perf_counter()
        proc = subprocess.run([sys.executable,'run.py','amount2'],cwd=HERE.parent/'py',
                              env=dict(os.environ,POC4_HOME=d),capture_output=True,text=True)
        wall = time.perf_counter()-t
        if proc.returncode:
            raise RuntimeError(proc.stderr, proc.stdout)
        row = json.loads(proc.stdout)
        root = Path(row['stage'])
        require(work in root.parents,'expected scratch build')
        bind(root,row)
        out=work/'poc4-out/py'
        show(build=row, process_s=wall)
        for mode in ('recursive','cpu'):
            result = validate(out/mode/KEY,KEY)
            require(result['hashes']==row['runs'][0][mode], 'candidate receipt')
            show(mode=mode, **result)
        show(process_through_external_check_s=time.perf_counter()-t)
        fault_suite(root,row,out/'cpu'/KEY)


if __name__ == '__main__':
    replay()
