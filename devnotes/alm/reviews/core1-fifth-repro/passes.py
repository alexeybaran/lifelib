"""Count the funding passes after each decision (Strategy.fund calls) on the run-45 variants and
measure what is left short / oversold."""
import sys, json
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
import my_fixture2 as MF2
import numpy as np
from almcore.portfoliolib import strategy as pfs
from model import helpers as mh
calls = []
orig = pfs.Strategy.fund
def fund(self, *a, **k):
    calls.append((a[6] if len(a) > 6 else k.get('as_of'), float(a[4] if len(a) > 4 else k['need'])))
    return orig(self, *a, **k)
pfs.Strategy.fund = fund
m = MF2.get()
paths = [int(x) for x in sys.argv[1].split(',')]
for s in paths:
    P = m.Path[s]
    for r in sorted(MF2.specs()):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            calls.clear()
            pl = R.plan(t)
            c = [x for x in calls if x[0] == t]
            f = np.asarray(P.fxv(t), float)
            liq = float(mh.liquidity(R.cash(t), f, 0, R.param('fx_cost')))
            need = float(R.cash_floor(t) + R.buffer_after(t))
            free = 0.0
            q, en = R.qty(t), R.enc(t)
            for d, u in q.items():
                pvc = np.asarray(R.val(d, t).pvc, float)
                fr = np.maximum(np.asarray(u, float) - (np.asarray(en[d]) if d in en else 0.0), 0)
                free += float(fr[pvc > 0] @ pvc[pvc > 0])
            print(json.dumps(dict(s=s, r=r, t=t, passes=len(c), needs=[round(x[1], 2) for x in c], short=round(need - liq, 3),
                                  gap=round(float(R.floor_gap(t)), 3), free_cash_inst_value=round(free), label=R.run_spec().label)), flush=True)
