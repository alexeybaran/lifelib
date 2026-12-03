"""lex_pass on a tiered model (Model.subject_to(..., soft=, tier=)): solve_tiers adds rows to
the HiGHS instance and to lp.nrow/row bounds but not to lp.A_*; lex_pass rebuilds the matrix
from lp.A_* (lp_matrix), so the tier rows are empty in the keyed LP."""
import sys
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A
for lex in (False, True):
    ix = Index('x', 3, attrs=dict(c=np.array([1.0, 1.0, 1.0]), w=np.array([1.0, 0.0, 0.0])))
    m = Model('t')
    x = m.var('x', ix)
    m.subject_to('need', x.sum() >= 1.0)
    m.subject_to('pref', (A.w * x).sum() >= 1.0, soft=1.0, tier=1)   # prefer x0 (tier 1)
    m.minimize(cost=(A.c * x).sum())
    if lex:
        m.lexkey(x, np.array([1.9, 1.1, 1.5]))                       # keys prefer x1
    sol = m.solve()
    print('lex' if lex else 'nolex', sol.status, np.round(np.asarray(sol[x]), 9),
          'tiers', sol.diagnostics.get('tiers'), 'lex diag', sol.diagnostics.get('lex'))
