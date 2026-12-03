"""Context for the gap left: liability key-rate target, band and the asset risk after the plan
(f23970d) at the first decision of runs 0, 15, 24, 38 (path 0)."""
import sys
CORE = sys.argv[1]
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore.mandate import rules as RU
cap = {}
orig = RU._plan
def wrap(B, D, p, state, mkt, sale_mode):
    cap['B'], cap['D'], cap['p'] = B, D, p
    return orig(B, D, p, state, mkt, sale_mode)
RU._plan = wrap
m = F.get()
for arg in sys.argv[2:]:
    s, r, t = (int(x) for x in arg.split(':'))
    R = m.Path[s].Run[r]
    pl = R.strategy().decide(R.Decision[t].inputs())
    B, D, p = cap['B'], cap['D'], cap['p']
    band = p.kr_tol_rel * np.abs(D.L_kr) + p.kr_tol_abs
    print(arg, 'L_kr', np.round(D.L_kr[:10]).tolist())
    print('   asset kr after', np.round(B.kr[:10]).tolist())
    print('   band', np.round(band[:10]).tolist(), 'sum|L| %.0f  gap beyond band %.0f  base %.0f' % (np.abs(D.L_kr).sum(), np.maximum(np.abs(D.L_kr - B.kr) - band, 0).sum(), D.base))
