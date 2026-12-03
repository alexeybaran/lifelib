"""plan_from_units validation, on a fixture decision's inputs (lp_inputs9.pkl)."""
import sys, pickle
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.append(CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.portfoliolib import plan_from_units, liquidity
from almcore.portfoliolib.decision import liquidity_after
data = pickle.load(open('/home/user/alm_build/rev9-scratch/lp_inputs9.pkl', 'rb'))
d = [x for x in data if x['s'] == 0 and x['r'] == 21 and x['t'] == 11][0]
inp = d['inp']; c, h = inp.cand, inp.held
print('cand n', c.n, 'held n', h.n, 'held deriv', int(h.deriv.sum()), 'cand deriv', int(c.deriv.sum()),
      'cands with cost_deriv>0 and not deriv', int(((c.cost_deriv > 0) & ~c.deriv).sum()),
      'held with cost_deriv>0 and not deriv', int(((h.cost_deriv > 0) & ~h.deriv).sum()))
def t(name, f):
    try:
        p = f()
        print(f'{name:45s} ACCEPTED  nbuy={len(p.buy_rows)} nsell={len(p.sell_units)} cost={np.round(p.cost, 4)} floor_gap={p.diagnostics.get("floor_gap"):.4g}')
    except Exception as e:
        print(f'{name:45s} REJECTED  {type(e).__name__}: {str(e)[:120]}')
z, zh = np.zeros(c.n), np.zeros(h.n)
b = z.copy(); b[0] = np.nan; t('NaN buy', lambda: plan_from_units(inp, b, zh))
b = z.copy(); b[0] = np.inf; t('inf buy', lambda: plan_from_units(inp, b, zh))
s = zh.copy(); s[0] = np.nan; t('NaN sell', lambda: plan_from_units(inp, z, s))
t('buy too short (len n-5)', lambda: plan_from_units(inp, np.ones(c.n - 5), zh))
t('buy too long (len n+5)', lambda: plan_from_units(inp, np.ones(c.n + 5), zh))
t('sell too short', lambda: plan_from_units(inp, z, np.ones(max(h.n - 3, 0)) * 1e-6))
b = z.copy(); b[np.nonzero(~c.live)[0][:1]] = 1.0
t('buy a matured (not live) candidate', lambda: plan_from_units(inp, b, zh)) if (~c.live).any() else print('no matured cand')
b = z.copy(); b[np.nonzero(~c.eligible)[0][:1]] = 1.0
t('buy an ineligible candidate', lambda: plan_from_units(inp, b, zh)) if (~c.eligible).any() else print('no ineligible cand')
b = z.copy(); b[0] = 100 * liquidity(inp, inp.cash) / max(c.vcash[0], 1e-9)
t('buy 100x the liquidity', lambda: plan_from_units(inp, b, zh))
s = zh.copy(); i = int(np.nonzero(h.free < np.abs(h.q) - 1e-9)[0][0]) if (h.free < np.abs(h.q) - 1e-9).any() else None
if i is not None:
    s[i] = abs(h.q[i]); t('sell encumbered (q > free)', lambda: plan_from_units(inp, z, s))
else:
    print('no encumbered held unit in this decision')
s = zh.copy(); s[0] = h.free[0] * 1.5; t('sell 1.5x free', lambda: plan_from_units(inp, z, s))
s = zh.copy(); s[0] = h.free[0] * (1 + 1e-13) + 1e-13; t('sell free*(1+1e-13)', lambda: plan_from_units(inp, z, s))
# derivative purchase: cost vs core convention
di = np.nonzero(c.deriv & c.live)[0][:3]
b = z.copy(); b[di] = 1000.0
p = plan_from_units(inp, b, zh)
print('derivative purchase: plan.cost (rep) %.4f = sum u*cost %.4f ; of which cost_deriv %.4f, cost_cash %.4f'
      % (float(p.cost @ inp.fx), float(b @ c.cost), float(b @ c.cost_deriv), float(b @ c.cost_cash)))
# a cash bond package with a derivative part (deriv flag False but cost_deriv > 0)
pk = np.nonzero((c.cost_deriv > 0) & ~c.deriv & c.live)[0][:3]
if len(pk):
    b = z.copy(); b[pk] = 1000.0
    p = plan_from_units(inp, b, zh)
    print('package with a derivative part: plan.cost %.4f includes cost_deriv %.4f' % (float(p.cost @ inp.fx), float(b @ c.cost_deriv)))
# sale of a payer swap (q < 0)
neg = np.nonzero(h.q < 0)[0]
if len(neg):
    s = zh.copy(); s[neg[0]] = min(h.free[neg[0]], 10.0)
    p = plan_from_units(inp, z, s)
    print('payer swap close: sell_dq', p.sell_dq, 'q', h.q[neg[0]], 'free', h.free[neg[0]], 'cash_delta', p.cash_delta)
