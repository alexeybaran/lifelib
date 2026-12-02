"""Record the inputs of the 50 annual decisions of a 600-month portfolio run (live modelx,
X-OPT2's model: holdings change through purchases and maturities, the pool is new each year),
so that bench_seq.py can replay the same decisions under every mode.
Usage: record_seq.py N M [out]   (default out: ~/alm_build/x-opt4/seq_N_M.pkl)"""
import os
import pickle
import sys
import time

from common import ROOT  # noqa: F401  (sys.path)
from almopt import xmandate as xm

N, M = int(sys.argv[1]), int(sys.argv[2])
out = sys.argv[3] if len(sys.argv) > 3 else os.path.expanduser(f'~/alm_build/x-opt4/seq_{N}_{M}.pkl')
rec = []
_decide = xm.decide


def recording(md, st, cands, liab, mkt, **kw):
    plan = _decide(md, st, cands, liab, mkt, **kw)
    rec.append(dict(state=st, cands=cands, liab=liab, mkt=mkt, digest=xm.plan_digest(plan),
                    objective=plan.objective))
    return plan


xm.decide = recording
import model  # noqa: E402

t0 = time.perf_counter()
m, s, inst = model.build(N=N, M=M, n_dec=49, method='lp', pricing=300)
rows, _ = model.run(s)
with open(out, 'wb') as f:
    pickle.dump(dict(N=N, M=M, decisions=rec, md=xm.default_mandate()), f)
print(f'recorded {len(rec)} decisions in {time.perf_counter() - t0:.1f} s -> {out} '
      f'({os.path.getsize(out) / 2**20:.0f} MB); held {len(rec[0]["state"].q)} -> '
      f'{len(rec[-1]["state"].q)}, pool {rec[0]["cands"].book.nu} -> {rec[-1]["cands"].book.nu}')
