"""m7 follow-up: derivative sale-group keys with a negative origin cohort (opening book: -1, -2, -3)
fall below DERIV0, so _group_label decodes them as bond groups."""
import sys, pickle, numpy as np
sys.path.insert(0,'/home/user/alm_build/review-core1-adv/devnotes/alm/core'); sys.path.insert(0,'/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
from almcore.mandate import xmandate as X
D = pickle.load(open('/home/user/alm_build/rev8-scratch/lp_inputs8.pkl', 'rb'))
from almcore.portfoliolib import decision as dec, strategy as pfs
d = next(d for d in D if d['inp'].held is not None and np.asarray(d['inp'].held.deriv).any() and d['params'].get('sell_granularity', 'group') == 'group')
inp, params = d['inp'], d['params']
sp = pfs.IMPLEMENTATIONS['mandate'](params)
mand = sp.mandate(inp.settings.codes)
objs = dec.to_mandate_objects(inp)
DD = X.decision_data(mand.params, *objs)
s = DD.sells
print('decision', d['s'], d['r'], d['t'], 'groups', s.n, 'gkeys min', s.attrs['gkey'].min() if hasattr(s, 'attrs') else None)
gk = np.asarray(s.attrs['gkey'])
neg = gk[(gk < X.DERIV0) & (gk > 10**15)]
print('derivative group keys below DERIV0 (negative origin cohort):', len(neg))
for k in neg[:3]:
    try:
        print(k, X._group_label(int(k)))
    except Exception as e:
        print(k, 'label error', type(e).__name__, e)
print('gkeys', gk[:20])
h = DD.held
print('held deriv oc', np.asarray(h['origin_cohort'])[np.asarray(h['deriv'], bool)][:10], 'sellable', np.asarray(h['sellable'])[np.asarray(h['deriv'], bool)][:10])
# all decisions: any sellable derivative with negative origin cohort?
cnt = 0; tot = 0
for d in D:
    inp = d['inp']
    if inp.held is None or not inp.held.n:
        continue
    der = np.asarray(inp.held.deriv, bool); oc = np.asarray(inp.held.origin_cohort)
    free = np.asarray(getattr(inp.held, 'free', np.ones(inp.held.n))) > 0
    cnt += int((der & (oc < 0) & free).sum()); tot += int((der & free).sum())
print('sellable held derivatives with negative origin cohort over all LP decisions:', cnt, 'of', tot)
d = next(d for d in D if d['inp'].held is not None and (np.asarray(d['inp'].held.deriv, bool) & (np.asarray(d['inp'].held.origin_cohort) < 0) & (np.asarray(d['inp'].held.free) > 0)).any())
inp, params = d['inp'], d['params']
sp = pfs.IMPLEMENTATIONS['mandate'](params); mand = sp.mandate(inp.settings.codes)
DD = X.decision_data(mand.params, *dec.to_mandate_objects(inp))
gk = np.asarray(DD.sells.attrs['gkey'])
print('decision', d['s'], d['r'], d['t'], 'granularity', mand.params.sell_granularity)
neg = gk[(gk < X.DERIV0) & (gk > 10**15)]
print('derivative group keys below DERIV0:', len(neg))
for k in neg[:3]:
    try:
        print(int(k), X._group_label(int(k)))
    except Exception as e:
        print(int(k), 'label error', type(e).__name__, e)
