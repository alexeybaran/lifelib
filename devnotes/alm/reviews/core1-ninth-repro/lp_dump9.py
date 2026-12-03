"""Dump every LP (non-rule) decision's inputs of the fixture (paths 0, 1, 9003, 9004), with the
model's own plan (its run's reproducibility setting, warm across decisions by default) and its
lex diagnostics.  -> lp_inputs.pkl"""
import sys, pickle, json
pass
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
m = F.get()
specs = F.specs()
out = []
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in sorted(specs):
        R = m.Path[s].Run[r]
        try:
            kind = specs[r].strategy.kind
        except Exception:
            kind = '?'
        if kind not in ('mandate', 'rule', 'llsba'):
            continue
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            if pl.method == 'rule':
                continue
            inp = R.Decision[t].inputs()
            params = dict(R.strategy().params)
            out.append(dict(s=s, r=r, t=t, inp=inp, params=params, method=pl.method,
                            status=pl.status,
                            plan=dict(buy_rows=np.asarray(pl.buy_rows), buy_units=np.asarray(pl.buy_units),
                                      sell_cohort=np.asarray(pl.sell_cohort), sell_row=np.asarray(pl.sell_row),
                                      sell_units=np.asarray(pl.sell_units), fx_amount=np.asarray(pl.fx_amount),
                                      fx_from=np.asarray(pl.fx_from), fx_to=np.asarray(pl.fx_to),
                                      objective=pl.objective),
                            lex=pl.diagnostics.get('lex'), presolve_retry=pl.diagnostics.get('presolve_retry'), relaxed_clip='relaxed_clip' in pl.diagnostics))
            print(s, r, t, pl.method, pl.status, json.dumps(pl.diagnostics.get('lex'), default=str)[:200], flush=True)
pickle.dump(out, open('/home/user/alm_build/rev9-scratch/lp_inputs9.pkl', 'wb'))
print('decisions', len(out))
