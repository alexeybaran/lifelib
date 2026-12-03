"""F3a: every LP decision of the fixture's mandate runs on paths 0,1,9003,9004: relaxed? on which
rows? For relaxed decisions re-decide with relaxed_purchase_gains='clip' (a copy of the run's own
strategy) and compare with the model's plan: limits-only -> must be bit-identical."""
import sys, copy
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
from almcore.portfoliolib import strategy as pfs
runs = [r for r, sp in sorted(F.specs().items()) if sp.strategy.kind in ('mandate',) or r in (17, 19)]
F_ = ('buy_rows', 'buy_units', 'sell_cohort', 'sell_row', 'sell_units', 'cash_delta')
n = nrel = 0
for s in (0, 1, 9003, 9004):
    for r in runs:
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            n += 1
            if pl.status != 'relaxed':
                continue
            nrel += 1
            rows = sorted({nm.split('[')[0] for nm, _, _ in pl.diagnostics.get('relaxation', [])})
            st = copy.copy(R.strategy()); st.params = dict(st.params, relaxed_purchase_gains='clip')
            inp = R.Decision[t].inputs()
            pc = st.decide(inp)
            same = all(np.array_equal(np.asarray(getattr(pl, f)), np.asarray(getattr(pc, f))) for f in F_)
            print(s, r, t, pl.method, 'cash_relaxed' if pfs.cash_relaxed(pl) else 'limits-only', rows,
                  'clip plan identical' if same else 'CLIP DIFFERS', 'relaxed_clip diag' if 'relaxed_clip' in pc.diagnostics else '', flush=True)
print('decisions', n, 'relaxed', nrel)
