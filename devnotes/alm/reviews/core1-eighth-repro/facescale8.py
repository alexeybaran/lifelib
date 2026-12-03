"""How wide is the face (2e-10 + 1e-6 |c_j|) against each buy column's bid-offer on the fixture?
c_j = cost_weight*bidoffer_mult*cost_j - carry_weight*carry_j (xmandate.standard_objective / line 664)."""
import sys, pickle, numpy as np
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core'); sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests'); import almcore_path; almcore_path.setup()
D = pickle.load(open('/home/user/alm_build/rev8-scratch/lp_inputs8.pkl', 'rb'))
rat, absw, carryshare = [], [], []
for d in D:
    c = d['inp'].cand; p = d['params']
    cw, bm, kw = p.get('cost_weight', 1.0), p.get('bidoffer_mult', 1.0), p.get('carry_weight', 0.2)
    cost = np.asarray(c.cost, float); carry = np.asarray(c.carry, float)
    cj = cw * bm * cost - kw * carry
    face = 2e-10 + 1e-6 * np.abs(cj)
    ok = cost > 0
    rat.append(face[ok] / (cw * bm * cost[ok]) if cw * bm > 0 else np.full(ok.sum(), np.inf))
    absw.append(face[ok]); carryshare.append(np.abs(kw * carry[ok]) / np.abs(cj[ok]))
rat = np.concatenate(rat); absw = np.concatenate(absw); cs = np.concatenate(carryshare)
q = lambda a: ' '.join(f'{x:.2e}' for x in np.quantile(a[np.isfinite(a)], [0, .1, .5, .9, 1]))
print('face width / bid-offer per unit (relative difference of bid-offer the face takes for a tie), quantiles 0/10/50/90/100%:', q(rat))
print('face width absolute per unit:', q(absw), ' (sixth check: 1e-7 absolute)')
print('|carry term| / |c_j|:', q(cs))
print('columns where the face exceeds 1e-6 of the bid-offer: %.1f%%; 1e-5: %.1f%%' % (100 * np.mean(rat > 1e-6), 100 * np.mean(rat > 1e-5)))
