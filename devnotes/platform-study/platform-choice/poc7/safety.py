"""Concurrent revision and cancellation probes on the full ULSG reports."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import tempfile
from threading import Event

import numpy as np
from revision import Session,Revision,Rejected
import trial


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def blocked(fn,reason):
    try:
        fn()
    except Rejected as exc:
        require(reason in str(exc),str(exc))
        return
    raise ValueError('accepted '+reason)


def stage(root,route,case,mode,path):
    row=trial.inspect(root,route,case,mode)
    require(row['status']=='pass',row)
    source=root/'screen'/route/case/mode
    book,_=trial.options(root,case)
    for folder in ('artifacts','report'):
        shutil.copytree(source/folder,path/folder)
    for file in ('refs.json','data.json','results.json'):
        shutil.copyfile(book/file,path/file)
    shutil.copytree(book/'data',path/'data')
    return Revision.capture(route,case,mode,path)


def probe(root,route,mode,scratch):
    a,b=Session(),Session()
    base,edit=scratch/'base',scratch/'edit'
    old=stage(root,route,'ulsg-base',mode,base)
    new=stage(root,route,'S-fee',mode,edit)
    require(old.key!=new.key,'identical keys')
    a.activate(old,base)
    b.activate(old,base)
    def compute(revision,path):
        result=trial.screen.check.validate(path/'report',revision.case,gold=root/'gold')
        return bytes.fromhex(result['hashes']['values'])
    original=b.evaluate(compute,Event())
    with ThreadPoolExecutor(max_workers=2) as pool:
        for action in ('cancel','edit','restore'):
            start=Event()
            resume=Event()
            cancelled=Event()
            def worker(revision,path):
                start.set()
                if not resume.wait(120):
                    raise TimeoutError('no revision update')
                return compute(revision,path)
            future=pool.submit(a.evaluate,worker,cancelled)
            require(start.wait(120),'no worker')
            try:
                if action=='cancel':
                    cancelled.set()
                else:
                    a.activate(new,edit)
                    if action=='restore':
                        a.activate(old,base)
                require(b.evaluate(compute,Event())==original,'cross-session contamination')
            finally:
                resume.set()
            blocked(future.result,'superseded')
            if action=='edit':
                changed=a.evaluate(compute,Event())
                require(changed[0]==new.key and changed[1]!=original[1],'lost fee')
                a.activate(old,base)
            require(a.evaluate(compute,Event())==original,'failed restoration')
    saved=scratch/'saved'
    shutil.copytree(base,saved)
    a.activate(old,saved)
    require(a.evaluate(compute,Event())==original,'failed reload')
    files=['refs.json','results.json','data.json','report/ids.bin','report/values.bin',
           'report/flags.bin','report/discrete.bin']
    files+=['artifacts/'+name for name in {
        'P':['effective.json','edit.diff']+(['pilot','ulsg.json'] if mode=='cpu' else []),
        'C':['Source.cs','Formulas.cs','Policy.dll','plan.json'],
        'J':['revision.jl','report.jl','artifact.sha256']}[route]]
    for file in files:
        target=edit/file
        data=target.read_bytes()
        target.write_bytes(data+b'!')
        try:
            blocked(lambda:a.activate(new,edit),'stale')
            require(a.latest==original,'failed revision replaced a valid result')
        finally:
            target.write_bytes(data)
    # Force duplicate IDs through the numeric checker independently of the manifest.
    target=edit/'report/ids.bin'
    ids=np.fromfile(target,'<i8')
    ids[1]=ids[0]
    ids.tofile(target)
    try:
        compute(new,edit)
    except ValueError as exc:
        require('ids' in str(exc),str(exc))
    else:
        raise ValueError('accepted duplicate ID')
    print(json.dumps(dict(route=route,mode=mode,original=old.key,edited=new.key,
                          stale_blocked=files,duplicate='blocked',cancelled=True,
                          concurrent=True,restored=True)),flush=True)


if __name__=='__main__':
    root=Path(os.environ['RUN'])
    for route in 'PCJ':
        for mode in ('recursive','cpu'):
            with tempfile.TemporaryDirectory(dir=root) as work:
                probe(root,route,mode,Path(work))
