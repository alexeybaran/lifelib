"""Relaxed fixture decisions (lp_inputs9.pkl, status 'relaxed'): solve cold under seeds 0/7/13/99,
two 1e-12 perturbations, warm-free; record the plan and the phase objectives of the final plan:
p1 = weighted relaxation (phase 1 objective) at the final plan, p1opt = phase 1's own optimum,
p2 = phase 2 objective (cost + tb) at the final plan; the calls made (rows of each: a capped
row = fallback), statuses.  argv: tree(new|old) out.jsonl [lex|nolex]"""
import sys, json, pickle, os
tree = sys.argv[1]
CORE = ('/home/user/alm_build/review-core1-adv/devnotes/alm/core' if tree == 'new'
        else '/home/user/alm_build/rev9-scratch/old/devnotes/alm/core')
os.environ['ALMCORE_PURE'] = '1'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/bench'); sys.path.append(CORE + '/tests')
import almcore_path; almcore_path.setup()
import almcore; assert almcore.__file__.startswith(CORE), almcore.__file__
import numpy as np
import tiebreak as TB
import almcore.mandate.solve as SV
import almcore.mandate.lp as LPM

variant = sys.argv[3] if len(sys.argv) > 3 else 'lex'
CALLS = []
_orig = SV.highs_run


def rec_run(c, lb, ub, lo, hi, A, options=None, **kw):
    r = _orig(c, lb, ub, lo, hi, A, options=options, **kw)
    CALLS.append(dict(c=np.asarray(c, float).copy(), x=np.asarray(r.x, float).copy() if r.x is not None else None,
                      status=r.status, nrow=len(lo), id=id(r), lb=np.asarray(lb, float).copy(), ub=np.asarray(ub, float).copy()))
    return r


SV.highs_run = rec_run
_orig_el = SV._elastic
PH = []


def el(m, lp, *a, **k):
    start = len(CALLS)
    r, viol = _orig_el(m, lp, *a, **k)
    calls = CALLS[start:]
    n = lp.ncol
    c1 = calls[0]['c']
    p1opt = float(c1 @ calls[0]['x']) if calls[0]['x'] is not None else None
    fin = [cl for cl in calls if cl['id'] == id(r)]
    xf = fin[-1]['x'] if fin else None
    ns = len(c1) - n
    rec = dict(ncalls=len(calls), nrows=[cl['nrow'] for cl in calls], status=[cl['status'] for cl in calls],
               mrow=lp.nrow, p1opt=p1opt, weight=k.get('weight_obj', a[1] if len(a) > 1 else None),
               obj2=k.get('obj2') is not None)
    if xf is not None:
        rec['p1'] = float(c1[n:] @ xf[n:n + ns])
        c2 = calls[1]['c'][:n] if len(calls) > 1 else None
        if c2 is not None:
            rec['p2'] = float(c2 @ xf[:n])
            # phase 2's own optimum (the second call)
            rec['p2_call2'] = float(c2 @ calls[1]['x'][:n]) if calls[1]['x'] is not None else None
        rec['final_call'] = [k for k, cl in enumerate(calls) if cl is fin[-1]][0]
        # bounds feasibility of the final x against the ORIGINAL column bounds (phase 1's)
        lb0, ub0 = calls[0]['lb'], calls[0]['ub']
        rec['bound_viol'] = float(max(np.max(lb0 - xf), np.max(xf - ub0), 0.0))
    PH.append(rec)
    return r, viol


SV._elastic = el
data = [d for d in pickle.load(open('/home/user/alm_build/rev9-scratch/lp_inputs9.pkl', 'rb'))
        if d['status'] == 'relaxed']
out = open(sys.argv[2], 'w')
extra = {'tiebreak_lex': False} if variant == 'nolex' else {}
for d in data:
    for name, seed, pert in (('base', 0, 0), ('seed7', 7, 0), ('seed13', 13, 0), ('seed99', 99, 0),
                             ('pert1', 0, 1), ('pert2', 0, 2)):
        inp = TB._perturb(d['inp'], 1e-12, pert) if pert else d['inp']
        PH.clear()
        try:
            pl, dt, z, base = TB._solve(inp, d['params'], seed, extra)
            LPM.DEFAULT_OPTIONS['random_seed'] = 0
            plan = dict(b={int(r): float(u) for r, u in zip(pl.buy_rows, pl.buy_units) if abs(u) > 1e-9},
                        s={f'{int(c)},{int(r)}': float(u) for c, r, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units) if abs(u) > 1e-9},
                        f={f'{int(a)},{int(b)}': float(u) for a, b, u in zip(pl.fx_from, pl.fx_to, pl.fx_amount) if abs(u) > 1e-9})
            rec = dict(s=d['s'], r=d['r'], t=d['t'], v=name, status=pl.status, z=z, base=base, plan=plan,
                       phases=PH[-1] if PH else None, nphase=len(PH), relaxation=pl.diagnostics.get('relaxation', [])[:8])
        except Exception as e:
            import traceback
            rec = dict(s=d['s'], r=d['r'], t=d['t'], v=name, error=traceback.format_exc()[-600:])
        out.write(json.dumps(rec, default=str) + '\n'); out.flush()
        print(d['s'], d['r'], d['t'], name, rec.get('status'), flush=True)
