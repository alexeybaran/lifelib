"""Concurrency diagnosis: HiGHS run time on one thread while three other threads of the SAME process do
pure Python, small numpy ops, large numpy ops, the layer build, or HiGHS. Usage: diag_interference.py"""
import sys, os, time, threading; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from almopt import decision as dc, xmandate as xm
from almopt.lp import lp_run
inst = dc.Instance(10000, 10000); lt, mk = inst.target(), inst.mkt(); md = xm.default_mandate(); st = inst.state()
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
D = xm.decision_data(md.params, st, ca, lt, mk); m,_ = md.build(D); lp = m.compile()
stop = False
def bg(kind):
    x = np.full(4_000_000, 1.0); y = np.full(5000, 1.0); k = 0
    while not stop:
        if kind == 'py': k = sum(i*i for i in range(10000))
        elif kind == 'npbig': (x*1.0001+1).sum()
        elif kind == 'npsmall': (y*1.0001+1).sum()
        elif kind == 'build': md.build(xm.decision_data(md.params, st, ca, lt, mk))[0].compile()
        elif kind == 'highs': lp_run(lp)
def highs_times(n=8):
    lp_run(lp); ts=[]
    for _ in range(n):
        t=time.perf_counter(); r=lp_run(lp); ts.append(r.time)
    return round(1e3*np.median(ts),1)
print('alone', highs_times(), flush=True)
for kind in os.environ.get('KINDS','py,npsmall,npbig,build,highs').split(','):
    stop=False; th=[threading.Thread(target=bg, args=(kind,)) for _ in range(3)]
    [t.start() for t in th]; time.sleep(0.3)
    v = highs_times(); stop=True; [t.join() for t in th]
    print(f'with 3 threads of {kind:8s}: HiGHS run {v} ms', flush=True)
