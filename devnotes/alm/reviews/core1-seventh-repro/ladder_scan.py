"""Every rule decision (paths 0, 1, 9003, 9004): the cash ladder after the plan (rules' own
measure: cash_c + receipts_cb - need_cb, min over currency x bucket, need = (1 + ladder_buffer)
x liability ladder as the rule's D.liab_lad), and before it (pre-trade book)."""
import sys, json
CORE = sys.argv[1]
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU
cap = {}
orig = RU._plan
def wrap(B, D, p, state, mkt, sale_mode):
    cap['B'], cap['D'] = B, D
    return orig(B, D, p, state, mkt, sale_mode)
RU._plan = wrap
m = F.get()
runs = [r for r, sp in sorted(F.specs().items()) if sp.strategy.kind == 'rule']
out = open(sys.argv[2], 'w')
for s in (0, 1, F.STRESS_DEC_ID, F.STRESS_MID_ID):
    for r in runs:
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t) or R.decision(t)['plan'].method != 'rule':
                continue
            inp = R.Decision[t].inputs()
            cap.clear()
            R.strategy().decide(inp)
            B, D = cap['B'], cap['D']
            C, nb = D.C, D.nb
            need = D.liab_lad.reshape(C, nb)
            after = np.repeat(B.cash, nb) + B.lad - need.ravel()
            h = D.held
            lad0 = (h['q'] @ h['lad']) if h.n else np.zeros(C * nb)
            before = np.repeat(D.ccys['cash0'], nb) + lad0 - need.ravel()
            rec = dict(s=s, r=r, t=t, after_min=float(after.min()), before_min=float(before.min()),
                       after=after.round(2).tolist(), before=before.round(2).tolist(),
                       fx=D.fx.tolist())
            out.write(json.dumps(rec) + '\n'); out.flush()
