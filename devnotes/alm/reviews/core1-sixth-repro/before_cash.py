"""Cash share by month (cash at fx / value) and decision trades for rule runs, on whichever
code tree almcore_path/model_fixture resolve to (CORE given as argv[1]); writes JSON argv[2]."""
import sys, json
CORE = sys.argv[1]
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
import almcore
print('almcore from', almcore.__file__, 'ROOT', almcore_path.ROOT, flush=True)
m = F.get()
runs = [int(x) for x in sys.argv[3].split(',')]
out = []
for s in (0, 1, F.STRESS_DEC_ID, 9004):
    for r in runs:
        R = m.Path[s].Run[r]
        f = m.Path[s].fxv
        for t in range(R.v0(), R.last() + 1):
            rec = dict(s=s, r=r, t=t, cash=float(R.cash(t) @ f(t)), value=float(R.value(t)),
                       floor=float(R.cash_floor(t)), dec=bool(R.is_decision(t)))
            if R.is_decision(t):
                d = R.decision(t)['plan'].diagnostics
                tv = d['turnover']
                rec.update(buf_after=float(R.buffer_after(t)), sales=tv['sales'], purchases=tv['purchases'],
                           turnover_share=tv['turnover_share'], forced=tv['forced_sales'],
                           bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'],
                           kr={k: v for k, v in d.get('kr_rebalance', {}).items() if isinstance(v, (int, float))})
            out.append(rec)
json.dump(out, open(sys.argv[2], 'w'))
print('done', len(out))
