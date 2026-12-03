"""Every row name of decision (0, 21, 11): which raise (the derivative group of origin cohort < 0).
sol.binding(12) names the top-12 rows by |dual| for every LP decision (xmandate.py:776)."""
import sys, pickle, numpy as np
sys.path[:0] = ['/home/user/alm_build/review-core1-adv/devnotes/alm/core', '/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests', '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench']
import almcore_path; almcore_path.setup()
import tiebreak as TB
D = pickle.load(open('/home/user/alm_build/rev8-scratch/lp_inputs8.pkl', 'rb'))
d = next(d for d in D if (d['s'], d['r'], d['t']) == (0, 21, 11))
pl, _, _, _ = TB._solve(d['inp'], d['params'], 0, {})
_, _, DD, sol = pl.diagnostics['_model']
lp = sol.lp
bad = []
for i in range(lp.nrow):
    try:
        lp.row_name(i)
    except Exception as e:
        bad.append((i, lp.row_group(i).name, type(e).__name__, str(e)))
print('rows', lp.nrow, 'rows whose name raises', len(bad), bad[:4])
if bad:
    i = bad[0][0]
    print('dual of that row', float(sol.res.row_dual[i]), '| 12th largest |dual|', float(np.sort(np.abs(sol.res.row_dual))[-12]))
badc = []
for j in range(lp.ncol):
    try:
        lp.col_name(j)
    except Exception as e:
        badc.append((j, type(e).__name__, str(e)))
print('cols', lp.ncol, 'columns whose name raises', len(badc), badc[:3])
import subprocess
print(subprocess.run(['grep', '-rn', 'col_name(', '/home/user/alm_build/review-core1-adv/devnotes/alm/core/almcore/mandate/'], capture_output=True, text=True).stdout[:800])
mm = pl.diagnostics['_model'][0]
print('model object', type(mm).__name__)
try:
    txt = mm.to_lp(); print('to_lp ok', len(txt))
except Exception as e:
    print('Model.to_lp() on decision (0, 21, 11):', type(e).__name__, e)
