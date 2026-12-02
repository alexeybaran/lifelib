"""One process: cold decide (min/median of REPS) and warm Decider on 20 funding trials
(median of decisions 3..20), with whichever almopt is first on sys.path (bench/ab_vs_commit.sh)."""
import json, sys, time
from dataclasses import replace
import numpy as np
N, M, K0, REPS, TAG = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
from almopt import decision as dc, xmandate as xm
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
st = inst.state(); md = xm.default_mandate()
xm.decide(md, st, ca, lt, mk, pricing=K0)
cold = []
for _ in range(REPS):
    t = time.perf_counter(); p = xm.decide(md, st, ca, lt, mk, pricing=K0); cold.append(time.perf_counter() - t)
seq = [replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b) for b in np.tile(np.linspace(0.9, 1.1, 10), 2)]
d = xm.Decider(md, mode='warm', pricing=K0); warm = []
for s2 in seq:
    t = time.perf_counter(); q = d.decide(s2, ca, lt, mk); warm.append(time.perf_counter() - t)
print(json.dumps(dict(tag=TAG, N=N, M=M, k0=K0, cold_min=1e3*min(cold), cold_med=1e3*float(np.median(cold)),
                      warm_min=1e3*min(warm[2:]), warm_med=1e3*float(np.median(warm[2:])),
                      iters=p.diagnostics['iters']['simplex'], obj=p.objective, warm_obj=q.objective,
                      digest=xm.plan_digest(p))))
