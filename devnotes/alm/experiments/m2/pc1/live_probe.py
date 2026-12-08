"""PC1 in live modelx (prototype on alm/m2-platform): Cells.set_retention drops values on store
and leaves their TraceGraph nodes ("hollow", P-SCOPE (v)). Checks:
  1. a forward run keeps only the window and checkpoints; re-reads equal the run without a window;
     decisions are not solved again;
  2. a Reference change clears every dependent, through hollow nodes, and recomputes as a fresh
     model with the new value would;
  3. Cells.clear() of the windowed Cell reaches the dependents of hollow nodes;
  4. inspection (precedents) of a hollow node.

  python live_probe.py [T] [n]
"""
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toy  # noqa: E402

sys.setrecursionlimit(20000)
T = int(sys.argv[1]) if len(sys.argv) > 1 else 120
n = int(sys.argv[2]) if len(sys.argv) > 2 else 64
mode = sys.argv[3] if len(sys.argv) > 3 else 'checks'
out = dict(T=T, n=n)


def forward(m):
    for t in range(T + 1):
        m.Run.state(t)


if mode == 'peak':            # peak RSS of one forward run, window (1, 12) or none
    w = None if sys.argv[4] == 'none' else (1, 12)
    m = toy.build('Peak', T=T, n=n, window=w)
    t0 = time.perf_counter()
    forward(m)
    out.update(window=sys.argv[4], t_run=time.perf_counter() - t0,
               peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               kept=len(m.Run.state._impl.data))
    print(json.dumps(out))
    sys.exit()

ref = toy.build('Ref', T=T, n=n)
forward(ref)
m = toy.build('Probe', T=T, n=n, window=(1, 12))
r = m.Run
forward(m)
out['kept_after_run'] = sorted(k[0] for k in r.state._impl.data)[:6]
out['n_kept_after_run'] = len(r.state._impl.data)
solves = r.ncalls[0]
months = (5, 13, 61, 119, 7, 100)
out['reread_equal'] = all(np.array_equal(r.state(t)[1], ref.Run.state(t)[1]) for t in months)
out['decision_resolved_on_reread'] = r.ncalls[0] != solves
out['n_kept_after_rereads'] = len(r.state._impl.data)
# 2. Reference change through hollow nodes; total(t) cached for a dropped month first
tot5 = r.total(5)
new_ret = r.ret.copy()
new_ret[3] += 0.01
try:
    r.ret = new_ret
    out['total5_cleared'] = not r.total._impl.has_node((5,))
    ref.Run.ret = new_ret
    forward(ref)
    forward(m)
    out['after_change_equal'] = (r.total(5) == ref.Run.total(5) != tot5
                                 and np.array_equal(r.state(T)[1], ref.Run.state(T)[1]))
    out['ref_change_error'] = None
except Exception as e:      # noqa: BLE001
    out['ref_change_error'] = f'{type(e).__name__}: {e}'
# 3. Cells.clear() reaches dependents of hollow nodes
r.total(7)
r.state.clear()
out['clear_reaches_total7'] = not r.total._impl.has_node((7,))
forward(m)
# 4. inspection of a hollow node
try:
    out['precedents_of_hollow'] = repr(r.state.precedents(7))[:80]
except Exception as e:      # noqa: BLE001
    out['precedents_of_hollow'] = f'{type(e).__name__}: {e}'
print(json.dumps(out))
