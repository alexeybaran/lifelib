"""What the pass moves on a decision where the plan without it was stable (fixture)."""
import sys, pickle
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core')
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench')
sys.path.append('/home/user/alm_build/review-core1-adv/devnotes/alm/core/tests')
import almcore_path; almcore_path.setup()
import numpy as np
import tiebreak as TB
data = pickle.load(open('/home/user/alm_build/rev7-scratch/lp_inputs.pkl', 'rb'))
want = [tuple(int(x) for x in a.split(':')) for a in sys.argv[1:]]
for d in data:
    if (d['s'], d['r'], d['t']) not in want:
        continue
    inp, params = d['inp'], d['params']
    out = {}
    for lab, extra in (('lex', {}), ('nolex', {'tiebreak_lex': False})):
        pl, dt, z, base = TB._solve(inp, params, 0, extra)
        _, _, D, sol = pl.diagnostics['_model']
        out[lab] = (pl, z, D, sol)
    (a, za, D, sa), (b, zb, _, sb) = out['lex'], out['nolex']
    print('decision', d['s'], d['r'], d['t'], 'base %.0f' % D.base, 'objective lex %.9g nolex %.9g' % (za, zb))
    print('  parts lex - nolex:', {k: round(sa.parts[k] - sb.parts.get(k, 0), 9) for k in sa.parts if abs(sa.parts[k] - sb.parts.get(k, 0)) > 1e-12})
    c = D.cand
    def bmap(p): return {int(r): float(u) for r, u in zip(p.buy_rows, p.buy_units)}
    def smap(p): return {(int(x), int(y)): float(u) for x, y, u in zip(p.sell_cohort, p.sell_row, p.sell_units)}
    ba, bb = bmap(a), bmap(b)
    for k in sorted(set(ba) | set(bb)):
        if abs(ba.get(k, 0) - bb.get(k, 0)) > 1e-6:
            i = int(np.nonzero(c['row'] == k)[0][0])
            print('  buy row %d kind %d ccy %d issuer %d tenor_band %d price %.4f cost/unit %.6g carry %.6g idkey %.6f: lex %.4f nolex %.4f' % (
                k, c['kind'][i], c['ccy'][i], c['issuer'][i], c['tband'][i], c['price'][i], c['cost'][i], c['carry'][i], c['idkey'][i], ba.get(k, 0), bb.get(k, 0)))
    sa_, sb_ = smap(a), smap(b)
    for k in sorted(set(sa_) | set(sb_)):
        if abs(sa_.get(k, 0) - sb_.get(k, 0)) > 1e-6:
            print('  sell', k, 'lex %.4f nolex %.4f' % (sa_.get(k, 0), sb_.get(k, 0)))
    print('  fx lex', a.fx_amount, 'nolex', b.fx_amount)
    print('  turnover lex', {k: round(v, 4) for k, v in a.diagnostics['turnover'].items() if isinstance(v, float)})
    print('  turnover nolex', {k: round(v, 4) for k, v in b.diagnostics['turnover'].items() if isinstance(v, float)})
