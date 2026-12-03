"""Decisions whose post-trade book GAINS under every named stress (min_k agg_k > 0) while the
window cash flow is negative: the gain offsets a real cash-flow shortfall."""
from common import *
import json
out = []
for s in (0, 1, 2, 3, 9003, 9004, 2000, 2001, 2002, 2003, 2004, 2005, 2006, 2007, 2008):
    P = m.Path[s]
    for r in sorted(F.specs()):
        R = P.Run[r]
        if R.param('buffer_method') != 'cashflow' or R.strategy().kind == 'none':
            continue
        for t in (11, 23):
            if not R.is_decision(t): continue
            cf = float(R.buffer_cf(t, True).sum())
            sc = R.stressed_change(t, True)
            agg = sc.sum(axis=1) if R.param('buffer_mode') == 'net' else np.minimum(sc, 0).sum(axis=1)
            pre = R.stressed_change(t, False).sum(axis=1)
            w = float(agg.min()) if len(agg) else 0.0
            if w > 0 and cf < 0:
                out.append((s, r, t, R.plan(t).method, round(cf), np.round(agg).tolist(), np.round(pre).tolist(),
                            round(max(0, -cf)), round(max(0, -(cf + w)))))
for o in out:
    print('s=%s r=%s t=%s %s cf=%s post stress=%s pre stress=%s bracket w/o gain=%s with gain=%s' % o)
print('n', len(out))
