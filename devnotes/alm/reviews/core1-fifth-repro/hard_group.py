"""m8: a constant (no-variable) infeasible row: kept for a relaxable group, raised for a hard one."""
import sys
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
import almcore_path; almcore_path.setup()
import numpy as np
from almcore.mandate import Model, Index, A, solve as S
from almcore.mandate.model import MandateError
for relax in (1.0, float('inf')):
    ix = Index('x', 2, attrs=dict(c=np.array([1.0, 2.0]), g=np.array([0, 1])))
    m = Model('t'); x = m.var('x', ix, ub=np.array([1.0, 0.0])) if False else m.var('x', ix)
    m.subject_to('need', x.sum() >= 1.0)
    # a row with no variables that cannot hold: 0 >= 1
    try:
        e = (A.c * x).sum(by='g')
        m.subject_to('const', (0.0 * x).sum() >= 1.0, relax=relax)
        lp = m.compile()
        r, viol = S.relax(m, lp)
        print('relax', relax, '-> kept; notes', m.notes, 'violations', viol)
    except MandateError as e:
        print('relax', relax, '-> MandateError:', str(e)[:150])
    except Exception as e:
        print('relax', relax, '-> other', type(e).__name__, str(e)[:200])
