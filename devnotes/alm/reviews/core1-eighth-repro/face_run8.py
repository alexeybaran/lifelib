"""Run 11 analogue on the fixture: whole LP runs with reinvest_source 'decision' (42 annual, 65
6-monthly) and controls ('saa': 62; 1), under this tree's face (new), the sixth check's face (old:
absolute 1e-7, no accept, dual 1e-9), and new at HiGHS seed 7.  Per decision: turnover share, base,
objective, plan (keyed) -> JSON.  usage: face_run8.py MODE OUT.json"""
import sys, json
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path[:0] = [CORE, CORE + '/tests', CORE + '/bench']
import almcore_path; almcore_path.setup()
import almcore.mandate.solve as SV, almcore.mandate.lp as LPM
mode = sys.argv[1]
if mode == 'old':
    SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT = 1e-7, 0.0, 1e9
    LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = 1e-9
elif mode == 'seed7':
    LPM.DEFAULT_OPTIONS['random_seed'] = 7
elif mode == 'nolex':
    SV.lex_pass = lambda m, lp, res, *a, **k: res
elif mode == 'old_seed7':
    SV.LEX_TOL, SV.LEX_RTOL, SV.LEX_ACCEPT = 1e-7, 0.0, 1e9
    LPM.DEFAULT_OPTIONS['dual_feasibility_tolerance'] = 1e-9
    LPM.DEFAULT_OPTIONS['random_seed'] = 7
import tiebreak as TB
import model_fixture as F
m = F.get()
out = {}
for s in (0, 1, F.STRESS_DEC_ID):
    for r in (42, 65, 62, 64, 1, 44, 66):
        R = m.Path[s].Run[r]
        for t in range(R.v0(), R.last() + 1):
            R.cash(t)
            if R.is_decision(t):
                pl = R.decision(t)['plan']
                tv = pl.diagnostics['turnover']
                k = TB._plan_key(pl)
                out[f'{s}:{r}:{t}'] = dict(ts=tv['turnover_share'], base=tv['base'], obj=pl.objective,
                                           status=pl.status, lex=(pl.diagnostics.get('lex') or {}).get('how'),
                                           key=[{str(a): b for a, b in x.items()} for x in k])
        out[f'{s}:{r}:value_end'] = float(R.value(R.last()))
json.dump(out, open(sys.argv[2], 'w'))
print(mode, 'done', len(out))
