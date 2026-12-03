"""W1 run under the tie-break face of this tree (new) or the sixth check's (old: absolute 1e-7, no accept test, dual tolerance 1e-9): every decision's turnover share, base and plan, to results.  usage: python bench/w1_face_compare.py new|old|dual9|face_old RUN"""
import sys, json
sys.path[:0] = ['.', 'bench']
import almcore_path; almcore_path.setup()
import almcore.mandate.solve as SV, almcore.mandate.lp as LPM
from model import export
import tiebreak as TB
mode = sys.argv[1]; run = int(sys.argv[2])
if mode == 'old':
    SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT = 1e-7, 0.0, 1e9
    LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = 1e-9
elif mode == 'dual9':
    LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = 1e-9
elif mode == 'face_old':
    SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT = 1e-7, 0.0, 1e9
m = export.load('/root/alm_build/core1/w1cmp', 'core_model')
R = m.Path[0].Run[run]
out = {}
for u in range(R.v0() + 1, R.last() + 1):
    R.trades(u)
    if R.is_decision(u):
        pl = R.decision(u)['plan']
        tv = pl.diagnostics['turnover']
        out[u] = dict(ts=tv['turnover_share'], base=tv['base'],
                      key=[{str(k): v for k, v in x.items()} for x in TB._plan_key(pl)])
json.dump(out, open(f'/root/alm_build/core1/m1/r{run}_{mode}.json', 'w'))
print(mode, run, 'turnover sum', sum(v['ts'] for v in out.values()), flush=True)
