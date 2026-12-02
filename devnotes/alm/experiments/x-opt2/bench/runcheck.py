"""Run the portfolio for 600 months on one runtime and save what parity needs.
usage: runcheck.py live|export|compiled N M OUT.pkl [DIR] [method]"""
import pickle
import sys
import time

from common import emit
import numpy as np

rt, N, M, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
folder = sys.argv[5] if len(sys.argv) > 5 else None
method = sys.argv[6] if len(sys.argv) > 6 else 'lp'
T = 600
t0 = time.perf_counter()
if rt == 'live':
    import model
    m, s, inst = model.build(N=N, M=M, n_dec=50, method=method)
else:
    import export
    mm = export.load(folder, 'xopt2_model' if rt == 'export' else 'xopt2_model_cy')
    s = mm.Portfolio
t_load = time.perf_counter() - t0
t0 = time.perf_counter()
for t in range(T):
    s.cash(t)
wall = time.perf_counter() - t0
from almopt.xmandate import plan_digest
dec = [d for d in range(1, 51)]
res = dict(cash=np.asarray(s.cash(T - 1)), qty={k: np.asarray(v) for k, v in s.qty(T - 1).items()},
           digests=[plan_digest(s.decision(d)['plan']) for d in dec],
           objectives=[s.decision(d)['plan'].objective for d in dec],
           timing={k: sum(s.decision(d)['timing'].get(k, 0.0) for d in dec)
                   for k in s.decision(1)['timing']})
pickle.dump(res, open(out, 'wb'))
emit('runtimes.jsonl', dict(runtime=rt, N=N, M=M, method=method, load_s=t_load, wall=wall,
                            decisions=sum(res['timing'].values()), split=res['timing']))
