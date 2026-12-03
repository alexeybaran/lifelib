import json, numpy as np, sys
R = [json.loads(l) for l in open('/home/user/alm_build/rev7-scratch/lp_sweep.jsonl')]
print('decisions', len(R), 'errors', sum('error' in r for r in R))
st = {}
for r in R: st[r['status']] = st.get(r['status'], 0) + 1
print('status', st)
def bad(v): return isinstance(v, str) or v['set'] or v['rel'] > 0
for name in ('seed7', 'seed13', 'seed99', 'pert1', 'pert2', 'shuffle_cand', 'shuffle_held'):
    b = [(r['s'], r['r'], r['t'], r['lex_var'][name]) for r in R if name in r['lex_var'] and bad(r['lex_var'][name])]
    print('lex', name, 'differing', len(b), b[:4])
for name in ('seed7', 'seed13', 'pert1'):
    b = [(r['s'], r['r'], r['t']) for r in R if bad(r['nolex_var'][name])]
    print('nolex', name, 'differing', len(b), b[:6])
mv = [r for r in R if bad(r['lex_vs_nolex'])]
print('lex plan != nolex plan:', len(mv))
stable_nolex = [r for r in mv if not any(bad(v) for v in r['nolex_var'].values())]
print('  of which the nolex plan was itself stable (seeds 7/13, pert):', len(stable_nolex))
g = np.array([r['given_bp'] for r in R]); 
zrel = np.array([(r['z_lex'] - r['z_nolex']) / max(abs(r['z_nolex']), 1e-12) for r in R])
zabs = np.array([(r['z_lex'] - r['z_nolex']) for r in R])
print('given up bp: mean %.3g max %.3g min %.3g' % (g.mean(), g.max(), g.min()))
print('given up abs (objective units): max %.3g ; relative to |objective|: max %.3g' % (zabs.max(), zrel.max()))
i = int(np.argmax(zrel)); r = R[i]
print('  worst rel:', r['s'], r['r'], r['t'], 'z_nolex %.6g z_lex %.6g' % (r['z_nolex'], r['z_lex']), 'moved', r['lex'].get('moved'), r['lex_vs_nolex'])
for r in sorted(stable_nolex, key=lambda r: -(r['z_lex'] - r['z_nolex']))[:8]:
    print('  override of a stable plan:', r['s'], r['r'], r['t'], 'dz %.3g (rel %.3g, %.3g bp) moved %.4g abs-diff %.4g' % (
        r['z_lex'] - r['z_nolex'], (r['z_lex'] - r['z_nolex']) / abs(r['z_nolex']), r['given_bp'], r['lex'].get('moved', 0), r['lex_vs_nolex']['abs']),
        'tol1e-9 dz_bp %.3g same-as-lex %s' % (r['tol1e-09']['dz_bp'], not bad(r['tol1e-09']['diff'])))
hows = {}
for r in R:
    h = (r.get('lex') or {}).get('how', 'none'); hows[h] = hows.get(h, 0) + 1
print('lex how', hows)
for tl in ('tol1e-09', 'tol1e-05'):
    b = [r for r in R if bad(r[tl]['diff'])]
    print(tl, 'plan differs from tol 1e-7 in', len(b), 'dz_bp range %.3g..%.3g' % (min(r[tl]['dz_bp'] for r in R), max(r[tl]['dz_bp'] for r in R)))
mc = [r for r in R if bad(r['model_vs_cold'])]
print('model (run reproducibility, warm) plan != cold one-shot lex plan:', len(mc), [(r['s'], r['r'], r['t'], r['model_vs_cold']['abs'], r['model_status']) for r in mc][:12])
tl = np.array([r['t_lex'] for r in R]); tn = np.array([r['t_nolex'] for r in R])
lt = np.array([(r.get('lex') or {}).get('time', 0.0) for r in R])
print('optimiser call s: lex %.4f nolex %.4f ratio %.3f; pass time mean %.5f max %.5f' % (tl.mean(), tn.mean(), tl.mean() / tn.mean(), lt.mean(), lt.max()))
print('relaxed decisions:', [(r['s'], r['r'], r['t'], r.get('lex')) for r in R if r['status'] != 'optimal'][:5])
