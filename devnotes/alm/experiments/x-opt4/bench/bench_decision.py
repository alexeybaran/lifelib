"""One decision at as-of 0, phase by phase: data preparation, expression building, matrix
compilation, hand-off to HiGHS, solve, extraction, plan construction.
Usage: bench_decision.py N M K0 LAYER [reps] [method]
  K0 = 0 full LP, > 0 column pricing; LAYER = new (X-OPT4) | xopt2 (ref/almopt_xopt2);
  method = lp | round (round-and-repair with 30 names, lots and tickets) | rule
Fresh process per configuration; one warm-up, then ``reps``; min and median per phase."""
import os
import sys
import time

from common import emit, stats, rss_mb, ROOT
import numpy as np

N, M, K0, LAYER = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
REPS = int(sys.argv[5]) if len(sys.argv) > 5 else 7
METHOD = sys.argv[6] if len(sys.argv) > 6 else 'lp'

from almopt import decision as dc, xmandate as xnew, rules  # noqa: E402
if LAYER == 'xopt2':
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    from almopt_xopt2 import xmandate as xm                   # noqa: E402
else:
    xm = xnew

inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
kw = dict(max_new_names=30, lots=True, min_ticket=True) if METHOD == 'round' else {}
md = xm.default_mandate(**kw)
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
st = inst.state()


def one():
    T = {}
    t0 = time.perf_counter()
    if METHOD == 'rule':
        p = rules.decide(xnew.default_mandate(), st, ca, lt, mk)
        T['total'] = time.perf_counter() - t0
        return T, p
    p = xm.decide(md, st, ca, lt, mk, pricing=K0, timings=T,
                  method='round' if METHOD == 'round' else 'lp')
    T['total'] = time.perf_counter() - t0
    d = p.diagnostics
    T['highs'] = d.get('highs_time', 0.0)
    T['handoff'] = d.get('pass_time', 0.0)
    T['fill'] = d.get('fill_time', 0.0)
    return T, p


one()
Ts, digests = [], set()
for _ in range(REPS):
    T, p = one()
    Ts.append(T)
    digests.add(xnew.plan_digest(p))
keys = [k for k in Ts[0] if isinstance(Ts[0][k], float)]
d = p.diagnostics
emit('decision.jsonl', dict(
    N=N, M=M, k0=K0, layer=LAYER, method=METHOD, reps=REPS,
    phases_ms={k: {s: 1e3 * v for s, v in stats([t[k] for t in Ts]).items() if s != 'n'}
               for k in keys},
    rows=d.get('rows'), cols=d.get('cols'), nnz=d.get('nnz'), iters=d.get('iters'),
    status=p.status, objective=p.objective, n_buy=len(p.buy_rows), n_sell=len(p.sell_row),
    plans_identical=len(digests) == 1, digest=xnew.plan_digest(p), peak_rss_mb=rss_mb(),
    held=len(st.q), pool=ca.book.nu))
