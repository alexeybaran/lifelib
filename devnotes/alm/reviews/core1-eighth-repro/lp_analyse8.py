import json, collections, numpy as np
R=[json.loads(l) for l in open('/home/user/alm_build/rev8-scratch/lp_sweep8.jsonl')]
print('decisions', len(R), 'errors', sum('error' in r for r in R))
print('status', collections.Counter(r['status'] for r in R), 'cold', collections.Counter(r.get('status_cold') for r in R))
print('presolve retry (cold / model):', collections.Counter(str(r.get('presolve_retry')) for r in R), collections.Counter(str(r.get('model_presolve_retry')) for r in R))
how=collections.Counter((r.get('lex') or {}).get('how','none') for r in R); print('lex how', how)
rej=[(r['s'],r['r'],r['t'],r['lex'].get('objective_change')) for r in R if (r.get('lex') or {}).get('rejected')]
print('pass rejected', len(rej), rej[:5])
def dif(x): return x if isinstance(x,str) else (x['set'] or x['rel']>0)
for v in ('seed7','seed13','seed99','pert1','pert2','shuffle_cand','shuffle_held'):
    d=[(r['s'],r['r'],r['t'],r['status'],r['lex_var'][v]) for r in R if v in r.get('lex_var',{}) and dif(r['lex_var'][v])]
    print(f'lex {v:12s} differing {len(d)}', [(a,b,c,st,(round(x["rel"],8),x['abs']) if isinstance(x,dict) else x) for a,b,c,st,x in d][:6])
for v in ('seed7','seed13','seed99','pert1','pert2'):
    d=[(r['s'],r['r'],r['t'],r['status']) for r in R if v in r.get('nolex_var',{}) and dif(r['nolex_var'][v])]
    print(f'nolex(dual 1e-10) {v:6s} differing {len(d)}', d[:6])
for v in ('seed7','seed13','pert1'):
    d=[(r['s'],r['r'],r['t'],r['status']) for r in R if v in r.get('nolex9_var',{}) and dif(r['nolex9_var'][v])]
    print(f'nolex(dual 1e-9) {v:6s} differing {len(d)}', d[:6])
ch=[r for r in R if 'lex_vs_nolex' in r and dif(r['lex_vs_nolex'])]
print('pass changes the plan (lex vs nolex, same tolerance):', len(ch), 'of', len(R), [(r['s'],r['r'],r['t'],r['status'],round(r['given_bp'],10), r['lex_vs_nolex']['abs']) for r in ch][:10])
g=[r['given_bp'] for r in R if 'given_bp' in r]
print('given up bp: max %.3e min %.3e' % (max(g), min(g)))
zrel=[(r['z_lex']-r['z_nolex'])/abs(r['z_nolex']) for r in R if 'z_lex' in r and r['z_nolex']]
print('given up rel to |z|: max %.3e' % max(zrel))
s6=[r for r in R if 'sixth' in r and dif(r['sixth']['diff'])]
print('sixth face (abs 1e-7, dual 1e-9) plan differs from now:', len(s6), 'dz_bp range', (min([r['sixth']['dz_bp'] for r in s6] or [0]), max([r['sixth']['dz_bp'] for r in s6] or [0])))
d9=[r for r in R if 'dual9' in r and dif(r['dual9']['diff'])]
print('this face at dual 1e-9: plan differs', len(d9), [(r['s'],r['r'],r['t']) for r in d9][:6])
st9=collections.Counter(r['dual9']['status'] for r in R if 'dual9' in r); print('status at dual 1e-9', st9)
tl=np.array([r['t_lex'] for r in R if 't_lex' in r]); tn=np.array([r['t_nolex'] for r in R if 't_nolex' in r]); t9=np.array([r['dual9']['t'] for r in R if 'dual9' in r]); tn9=np.array([r['nolex9']['t'] for r in R if 'nolex9' in r]); t6=np.array([r['sixth']['t'] for r in R if 'sixth' in r])
print('time mean/max s: lex(1e-10) %.4f/%.3f nolex(1e-10) %.4f/%.3f lex(1e-9) %.4f/%.3f nolex(1e-9) %.4f/%.3f sixth %.4f/%.3f' % (tl.mean(),tl.max(),tn.mean(),tn.max(),t9.mean(),t9.max(),tn9.mean(),tn9.max(),t6.mean(),t6.max()))
mc=[(r['s'],r['r'],r['t'],r['status'],r['model_vs_cold']) for r in R if 'model_vs_cold' in r and dif(r['model_vs_cold'])]
print('model (warm) vs cold:', len(mc), [(a,b,c,st,x['abs'],x['rel']) for a,b,c,st,x in mc])
# relaxed decisions: seeds
rel=[r for r in R if r['status']=='relaxed']
print('relaxed', len(rel), 'lex var differing', sum(any(dif(v) for v in r['lex_var'].values()) for r in rel), [(r['s'],r['r'],r['t'],{k:(v['abs'] if isinstance(v,dict) else v) for k,v in r['lex_var'].items() if dif(v)}) for r in rel if any(dif(v) for v in r['lex_var'].values())])
