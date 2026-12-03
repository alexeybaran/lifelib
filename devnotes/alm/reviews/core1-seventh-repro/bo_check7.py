"""Derivative bid-offer of rule decisions: plan diagnostics vs sum |units| x cost_deriv over every
sold and bought unit (packages included), and the unwinds' share; and the cash the plan books for
the unwound swaps vs units x proceeds."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
for s, r in [tuple(int(y) for y in x.split(':')) for x in sys.argv[1].split(',')]:
    R = m.Path[s].Run[r]
    worst = 0.0
    for t in range(R.v0(), R.last() + 1):
        if not R.is_decision(t): continue
        inp = R.Decision[t].inputs(); pl = R.decision(t)['plan']; h, c = inp.held, inp.cand
        tv = pl.diagnostics['turnover']; mine = 0.0; unw = 0.0
        if h is not None and h.n:
            key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
            for a, b, d in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq):
                i = key[(int(a), int(b))]; mine += abs(d) * h.cost_deriv[i]
                if h.deriv[i]: unw += abs(d) * h.cost_deriv[i]
        pos = np.searchsorted(c.row, pl.buy_rows)
        mine += float(np.abs(pl.buy_units) @ c.cost_deriv[pos])
        rel = abs(tv['bidoffer_derivs'] - mine) / max(mine, 1e-12)
        worst = max(worst, rel)
        print(s, r, t, f"diag {tv['bidoffer_derivs']:.4f} mine {mine:.4f} rel {rel:.1e} unwinds {unw:.4f} swaps kr_rebalance bo {pl.diagnostics.get('kr_rebalance',{}).get('swap_bidoffer',0):.4f}")
    print('worst rel', worst)
