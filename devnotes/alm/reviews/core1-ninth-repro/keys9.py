"""Claim 1 (eighth m-1): on every fixture LP decision (lp_inputs9.pkl), every column and row of
the decision's LP is named, Model.to_lp writes, sol.binding works, unbounded_columns runs; the
derivative group keys: unique per (origin cohort, origin row), decode back, above every bond key."""
import sys, json, pickle, collections
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, CORE + '/bench'); sys.path.append(CORE + '/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import tiebreak as TB
from almcore.mandate import xmandate as XM, solve as SV, lp as LPM
data = pickle.load(open('/home/user/alm_build/rev9-scratch/lp_inputs9.pkl', 'rb'))
agg = collections.Counter()
negs = 0
for d in data:
    inp = d['inp']
    rec = dict(s=d['s'], r=d['r'], t=d['t'])
    try:
        pl = TB._solve(inp, d['params'], 0, {})[0]
        mm, V, D, sol = pl.diagnostics['_model']
        names = [sol.lp.col_name(j) for j in range(sol.lp.ncol)]
        rnames = [sol.lp.row_name(i) for i in range(sol.lp.nrow)]
        rec['ncol'], rec['nrow'] = len(names), len(rnames)
        rec['dup_col_names'] = len(names) - len(set(names))
        nd = [n for n in names if 'deriv c' in n]
        rec['deriv_cols'] = len(nd); rec['deriv_neg'] = sum('deriv c-' in n for n in nd)
        negs += rec['deriv_neg']
        txt = mm.to_lp(); rec['to_lp_len'] = len(txt)
        rec['binding'] = len(sol.binding(12))
        r_, hit = SV.unbounded_columns(sol.lp, LPM.DEFAULT_OPTIONS)
        rec['unbounded'] = (None if r_ is None else r_.status, hit)
        # keys from the held table
        h = inp.held
        if h is not None and h.n:
            der = np.asarray(h.deriv, bool) & (np.asarray(h.free) > 0)
            oc, orow = np.asarray(h.origin_cohort)[der], np.asarray(h.origin_row)[der]
            k = XM.deriv_group_key(oc, orow)
            rec['n_deriv_sellable'] = int(der.sum())
            rec['key_collisions'] = int(len(set(zip(oc.tolist(), orow.tolist()))) - len(set(k.tolist())))
            rec['dup_origin'] = int(der.sum() - len(set(zip(oc.tolist(), orow.tolist()))))
            rec['oc_range'] = (int(oc.min()), int(oc.max())) if len(oc) else None
            dec_ok = all(XM._group_label(int(kk)) == f'deriv c{int(a)}r{int(b)}' for kk, a, b in zip(k, oc, orow))
            rec['decode_ok'] = dec_ok
            rec['min_key_minus_DERIV0'] = int(k.min() - XM.DERIV0) if len(k) else None
        agg['ok'] += 1
    except Exception as e:
        import traceback
        rec['error'] = traceback.format_exc()[-500:]
        agg['error'] += 1
    print(json.dumps(rec, default=str), flush=True)
print('SUMMARY', dict(agg), 'deriv columns with negative cohort', negs)
# out of range keys
for oc, orow in ((-(1 << 20), 0), ((1 << 20), 0), (0, 1 << 24), (0, -1)):
    try:
        XM.deriv_group_key(np.array([oc]), np.array([orow])); print('no error', oc, orow)
    except ValueError as e:
        print('ValueError', oc, orow, e)
print('max cohort ids: FLOW_BASE + T', 500000 + 600, 'MERGE_BASE + 600', 1000000 + 600, '< 2^20 =', 1 << 20)
