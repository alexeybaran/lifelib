"""plan_from_units charges a purchase's derivative-part bid-offer as a fee (cost) AND the model
posts the day-one value (entry) through margin: double count?  Compare with the core's plans."""
import sys, json
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats')
import almcore_path; almcore_path.setup()
import numpy as np
from model import export
m = export.load('/home/user/alm_build/rev9-scratch/mymodel', 'rev9_strat_model')
for s in (0,):
    for r in (68, 100, 101, 102):
        R = m.Path[s].Run[r]
        for t in (11, 23):
            inp = R.Decision[t].inputs()
            c = inp.cand
            pl = R.decision(t)['plan']
            pos = np.searchsorted(c.row, pl.buy_rows)
            bu = np.asarray(pl.buy_units)
            fee_cash = float(bu @ c.cost_cash[pos]); fee_der = float(bu @ c.cost_deriv[pos])
            tr = R.trades(t)
            print(s, r, t, 'plan.cost %.2f' % float(np.asarray(pl.cost) @ inp.fx),
                  'sum bu*cost_cash %.2f' % fee_cash, 'sum bu*cost_deriv %.2f' % fee_der,
                  'model entry_cost %.2f' % tr['entry_cost'], 'cost_rep %.2f' % tr['cost_rep'],
                  'n bought with cost_deriv>0: %d (deriv flag %d)' % (int((c.cost_deriv[pos] > 0).sum()), int(c.deriv[pos].sum())),
                  'kinds', sorted(set(int(k) for k in c.kind[pos][c.cost_deriv[pos] > 0])), flush=True)
# the core's own LP / rule plans: does plan.cost include cost_deriv of purchases?  fixture-like check in
# the core: xmandate.to_tradeplan puts cost_cash only (cost_deriv into cash_delta).
