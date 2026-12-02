"""Concurrency diagnosis: per-phase time of decide() serially and inside 4 worker threads (8 decisions, 10,000 / 10,000)."""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from almopt import decision as dc, xmandate as xm
inst = dc.Instance(10000, 10000); lt, mk = inst.target(), inst.mkt(); md = xm.default_mandate(); st = inst.state()
P=8
DATA = [dc.evaluate_pool(inst.prepare(seed=s), inst.path, 0, inst.edges) for s in range(P)]
def job(i):
    T={}; t=time.perf_counter(); p=xm.decide(md, st, DATA[i], lt, mk, timings=T); T['total']=time.perf_counter()-t; T['highs']=p.diagnostics['highs_time']; return T
def run(ex=None):
    t=time.perf_counter()
    Ts = list(ex.map(job, range(P))) if ex else [job(i) for i in range(P)]
    return time.perf_counter()-t, Ts
run(); s, Ts = min((run() for _ in range(3)), key=lambda z: z[0])
with ThreadPoolExecutor(4) as ex:
    run(ex); t, Tt = min((run(ex) for _ in range(3)), key=lambda z: z[0])
print('wall serial', round(1e3*s), 'threads4', round(1e3*t), 'speedup', round(s/t,2))
for k in Ts[0]:
    if isinstance(Ts[0][k], float):
        print(f'{k:10s} per decision serial {1e3*np.mean([x[k] for x in Ts]):7.2f}  in 4 threads {1e3*np.mean([x[k] for x in Tt]):7.2f}')
