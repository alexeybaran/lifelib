"""Cancel a real VA resident calculation at a deterministic policy boundary."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

import numpy as np
from lifecycle_resident import checked
from safety import require
from revision import digest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'eval'))
from latency import COMMAND


@contextmanager
def client(route):
    with subprocess.Popen(COMMAND[route],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as worker:
        def call(op,value=None):
            data=op if op in ('continue','cancel') else json.dumps(dict(op=op,value=value))
            print(data,file=worker.stdin,flush=True)
            with selectors.DefaultSelector() as selector:
                selector.register(worker.stdout,selectors.EVENT_READ)
                if not selector.select(240):
                    raise TimeoutError((route,op))
            return json.loads(worker.stdout.readline())
        try:
            yield call
        finally:
            worker.stdin.close()
            require(worker.wait(timeout=45)==0,'resident exited with error')


def probe(root,route):
    path=root/'gold/amount2-2'
    meta=json.loads(path.with_suffix('.json').read_text())
    with np.load(path.with_suffix('.npz')) as file:
        ids=file['ids'].ravel().tolist()
        net=file['values'][:,meta['columns'].index('net_cf')]
    sample=net[ids.index(6),2]
    override=json.loads((root/'gold/override-2.json').read_text())
    with np.load(root/'gold/override-2.npz') as file:
        changed=file['values'][override['ids'].index(6),override['columns'].index('net_cf'),2]
    require(sample!=changed,'inactive edit')
    with client(route) as a,client(route) as b:
        first=a('query')
        other=b('query')
        base=first['revision']
        require(base and other['revision']==base and first['session']!=other['session'],'session identity')
        for r in (first,other):
            checked(r['net'],sample)
        progress=a('pause_portfolio')
        require(progress.get('pending') and progress['completed']==1 and progress['revision']==base
                and progress['session']==first['session'] and 'rows' not in progress,'missing policy boundary')
        edit=b('assumption',.0135)
        require(edit['revision']!=base and edit['session']==other['session'],'lost edit')
        checked(edit['net'],changed)
        bad=b('lag',-1)
        require(bad.get('error') and 'net' not in bad,'accepted broken lag')
        restored=b('query')
        require(restored['revision']==edit['revision'],'broken edit leaked')
        checked(restored['net'],changed)
        cancelled=a('cancel')
        require(cancelled.get('error')=='cancelled' and 'rows' not in cancelled and 'net' not in cancelled
                and cancelled['revision']==base and cancelled['session']==first['session'],'partial publication')
        rollback=b('assumption',.0125)
        require(rollback['revision']==base,'rollback')
        checked(rollback['net'],sample)
        request=a('pause_portfolio')
        require(request.get('pending') and request['revision']==base,'restart failed')
        report=a('continue')
        require(report['revision']==base and report['session']==first['session'],'session replaced')
        labels,values=zip(*report['rows'],strict=True)
        require(list(labels)==ids and all(type(i) is int for i in labels),'ID mismatch')
        result=checked(values,net)
    return dict(route=route,mode='recursive',case='amount2-2',original=base,changed=edit['revision'],
                sessions=[first['session'],other['session']],cancelled_after=progress['completed'],
                cancelled=cancelled['error'],invalid=bad['error'],restored=rollback['revision'],
                policies=len(labels),months=net.shape[1],values_sha256=result,
                control_sha256=digest(path.with_suffix('.npz')),status='pass')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--route',action='append',choices='PCJ')
    root=Path(os.environ['RUN'])
    for route in parser.parse_args().route or 'PCJ':
        record=probe(root,route)
        print(json.dumps(record,sort_keys=True),flush=True)
