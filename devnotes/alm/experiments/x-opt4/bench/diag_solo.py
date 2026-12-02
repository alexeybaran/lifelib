"""Concurrency diagnosis: one process runs HiGHS while 3 OTHER processes run W (build | big); compare with alone.
Usage: diag_solo.py W SLEEP"""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from almopt import decision as dc, xmandate as xm
from almopt.lp import lp_run
W = sys.argv[1]
inst = dc.Instance(10000, 10000); lt, mk = inst.target(), inst.mkt(); md = xm.default_mandate(); st = inst.state()
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
m, _ = md.build(xm.decision_data(md.params, st, ca, lt, mk)); lp = m.compile()
x = np.full(2_000_000, 1.0); y = np.full(5000, 1.0)
def work():
    if W == 'build':
        m, _ = md.build(xm.decision_data(md.params, st, ca, lt, mk)); m.compile()
    elif W == 'solve': lp_run(lp)
    elif W == 'big': [float((x*1.0001+1).sum()) for _ in range(5)]
    else: [float((y*1.0001+1).sum()) for _ in range(500)]
work(); time.sleep(float(sys.argv[2]))
ts=[]
for _ in range(int(os.environ.get("NREP", 15))):
    t=time.perf_counter(); work(); ts.append(time.perf_counter()-t)
print(W, round(1e3*np.median(ts),2))
