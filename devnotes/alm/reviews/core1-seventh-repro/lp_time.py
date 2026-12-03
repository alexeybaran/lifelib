"""T(e): optimiser call time on the fixture's 204 optimal LP decisions, 3 repetitions each,
interleaved: (A) the earlier mechanism (HiGHS tolerances 1e-7, no pass), (B) tolerance 1e-9 no
pass, (C) adopted (1e-9 + pass)."""
import sys, pickle, time, json
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench')
sys.path.append('/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import tiebreak as TB
import almcore.mandate.lp as LPM
data = [d for d in pickle.load(open('/home/user/alm_build/rev7-scratch/lp_inputs.pkl', 'rb')) if d['status'] == 'optimal']
keep = dict(LPM.DEFAULT_OPTIONS)
T = {'A': [], 'B': [], 'C': []}
for rep in range(3):
    for d in data:
        for v in ('A', 'B', 'C'):
            LPM.DEFAULT_OPTIONS.clear(); LPM.DEFAULT_OPTIONS.update(keep)
            if v == 'A':
                LPM.DEFAULT_OPTIONS.update(primal_feasibility_tolerance=1e-7, dual_feasibility_tolerance=1e-7)
            _, dt, _, _ = TB._solve(d['inp'], d['params'], 0, {} if v == 'C' else {'tiebreak_lex': False})
            T[v].append(dt)
LPM.DEFAULT_OPTIONS.clear(); LPM.DEFAULT_OPTIONS.update(keep)
m = {k: float(np.mean(v)) for k, v in T.items()}
md = {k: float(np.median(v)) for k, v in T.items()}
print(json.dumps(dict(mean=m, median=md, C_over_A=m['C'] / m['A'], C_over_B=m['C'] / m['B'], B_over_A=m['B'] / m['A'],
                      median_C_over_A=md['C'] / md['A'])))
