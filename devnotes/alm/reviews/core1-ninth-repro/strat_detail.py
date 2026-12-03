import sys, json, math
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats')
import almcore_path; almcore_path.setup()
import numpy as np
from model import export
m = export.load('/home/user/alm_build/rev9-scratch/mymodel', 'rev9_strat_model')
P = m.Path[0]
R = P.Run[115]
for t in (10, 11, 12, 13, 23, 35):
    print('115 t', t, 'cash', R.cash(t), 'value', R.value(t), 'id_cash', R.id_cash(t), 'id_value', R.id_value(t), 'id_units', R.id_units(t))
q = R.qty(12)
for d, u in q.items():
    if np.isnan(u).any():
        print('cohort', d, 'nan units', int(np.isnan(u).sum()), 'of', len(u))
# NaN cohort trades: plan and trades
tr = R.trades(11)
print('trades 11 cash', tr['trade_cash'], 'cost', tr['cost'])
# swap strategy: key-rate gap before/after per decision (reporting currency keys)
for r in (100, 101, 102):
    Rr = P.Run[r]
    for t in (11, 23):
        D = Rr.Decision[t]
        pre, post = np.asarray(D.gap_pre()), np.asarray(D.gap_post())
        print(r, t, 'gap USD pre', np.round(pre[:5], 1), 'post', np.round(post[:5], 1), '|post|/|pre| %.3f' % (np.abs(post[:5]).sum() / np.abs(pre[:5]).sum()))
# reproducibility of state: re-evaluate decision of a fresh load in a different order (path 1 first then 0)
R103 = P.Run[103]
print('103 plans', [(t, float(np.sum(R103.decision(t)['plan'].buy_units))) for t in (11, 23)])
