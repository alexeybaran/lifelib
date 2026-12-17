"""Checked resident transitions. The clock stops at a parsed local response."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parents[1]
COMMAND = {'P':[sys.executable,HERE/'p/resident.py'], 'C':['bash',HERE/'cs/resident.sh'],
           'J':['bash',HERE/'poc7/native_resident.sh']}


def answer(root, case):
    doc=json.loads((root/'gold'/f'{case}.json').read_text())
    with np.load(root/'gold'/f'{case}.npz') as book:
        return float(book['values'][doc['ids'].index(6),doc['columns'].index('net_cf'),2])


def run(root, route, index):
    start, override = (answer(root,k) for k in ('amount2-2','override-2'))
    begin=time.perf_counter()
    with subprocess.Popen(COMMAND[route], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as worker:
        def request(kind, op, arg, expected, n=1):
            times=[]
            for _ in range(n):
                t=time.perf_counter()
                print(json.dumps(dict(op=op,value=arg)),file=worker.stdin,flush=True)
                reply=json.loads(worker.stdout.readline())
                end=time.perf_counter()
                if reply['error'] or reply['id']!=6 or not reply['revision'] or not np.isclose(
                        reply['net'],expected,rtol=1e-10,atol=1e-6):
                    raise ValueError(reply)
                times.append(end-(begin if kind=='cold' else t))
            print(json.dumps(dict(route=route,session=index,kind=kind,arg=arg,
                                  revision=reply['revision'],net=reply['net'],seconds=times,
                                  rss=reply.get('peak_kib'),status='pass')),flush=True)
        try:
            request('cold','query',None,start)
            request('cached','query',None,start,1000)
            for _ in range(4):
                request('assumption','assumption',.0135,override)
                request('restore','assumption',.0125,start)
            for j in range(4):
                rate=.0112+.000123*(4*index+j)
                request('helper','rate',rate,start+(.02-rate)*100000)
            for j in range(4):
                request('lag','lag',21+4*index+j,start+2000)
        finally:
            worker.stdin.close()
        if worker.wait():
            raise RuntimeError(route)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--sessions',type=int,default=5)
    parser.add_argument('--routes',default='PCJ')
    args=parser.parse_args()
    for i in range(args.sessions):
        for route in args.routes[i%3:]+args.routes[:i%3]:
            run(args.root,route,i)
