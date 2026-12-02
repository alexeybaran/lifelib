"""Parity of one representation in one runtime with the oracle (3 scenarios, 16 loans).

usage: python parity.py REP RUNTIME [WORKERS]  -> prints one JSON line (max relative errors)
Static pool: 3 default scenarios; revolving pool (6 purchase months, 4 templates): base defaults.
"""
import json
import sys

import runtime

rep, rt = sys.argv[1], sys.argv[2]
workers = int(sys.argv[3]) if len(sys.argv) > 3 else 1
R = runtime.Runtime(rep, rt)
P = runtime.P

import market as M      # noqa: E402
import oracle as O      # noqa: E402
import pool as L        # noqa: E402
from tests.helpers import relerr   # noqa: E402

out = {'rep': rep, 'runtime': rt, 'tag': runtime.env.TAG, 'workers': workers}
DATES = ((0, 0), (5, 60))
worst = 0.0
for s, mult in ((1, 1.0), (1, 15.0), (1, 60.0)):
    pool = L.make_pool(16, seed=3)
    old = P.CDR_BASE
    P.CDR_BASE = old * mult
    ref = O.run(pool, M.curves(s), dates=(0, 60), shocks=(-1, 0, 3))
    P.CDR_BASE = old
    m = R.fresh(pool, mult, workers=workers)
    act = s * P.VIEWS_PER_PATH
    errs = []
    rows = m.Pool.rows(act)
    errs += [relerr(rows[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS[:5])]
    wf = m.WF[act]
    errs += [relerr([wf.cash(w, j) for w in range(P.NW)], ref['cash'][j]) for j in range(P.N_TR)]
    errs.append(relerr([wf.residual(w) for w in range(P.NW)], ref['resid']))
    for d, v in DATES:
        for sh in (-1, 0, 3):
            e = ref['cond'][(v, sh)]
            view = m.Views.of(s, d, sh)
            crow = m.Pool.rows(view)
            errs += [relerr(crow[k], e['rows'][nm]) for k, nm in enumerate(O.ROWS[:5])]
            errs.append(relerr([m.WF[view].pv(j, 0.0) for j in range(P.N_TR)], e['values']))
            if sh == -1:
                errs.append(relerr([m.WF[view].pv(j, P.BP) for j in range(P.N_TR)], e['values_spread']))
    P.CDR_BASE = old
    out[f's{s}x{mult:g}'] = max(errs)
    worst = max(worst, max(errs))
# revolving pool
pool = L.make_pool(12, seed=3)
tpl = L.revolving_template(4)
ref = O.run_revolving(pool, tpl, M.curves(1), 6, dates=(0, 60), shocks=(-1, 0, 3))
m = R.fresh(pool, workers=workers, template=tpl, revolve=6)
act = P.VIEWS_PER_PATH
errs = [relerr([m.Pool.purchase(act, c) for c in range(1, 7)], [ref['A'][c] for c in range(1, 7)])]
rows = m.Pool.rows(act)
errs += [relerr(rows[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS[:5])]
errs += [relerr([m.WF[act].cash(w, j) for w in range(P.NW)], ref['cash'][j]) for j in range(P.N_TR)]
for d, v in DATES:
    for sh in (-1, 0, 3):
        e = ref['cond'][(v, sh)]
        view = m.Views.of(1, d, sh)
        crow = m.Pool.rows(view)
        errs += [relerr(crow[k], e['rows'][nm]) for k, nm in enumerate(O.ROWS[:5])]
        errs.append(relerr([m.WF[view].pv(j, 0.0) for j in range(P.N_TR)], e['values']))
out['revolving'] = max(errs)
worst = max(worst, max(errs))
out['max'] = worst
out['pass'] = worst < 1e-12
print(json.dumps(out))
