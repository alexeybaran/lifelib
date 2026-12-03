from common import *
for s, r in [(0, 29), (0, 30)]:
    P = m.Path[s]; R = P.Run[r]
    for t in (23, 35):
        f = np.asarray(P.fxv(t)); sec = {}; inv = 0.0
        for d, u in R.qty(t).items():
            b = R.cohort(d)
            x = np.maximum(np.asarray(u, float), 0) * np.maximum(np.asarray(R.val(d, t).pvc), 0)
            for p in np.nonzero(x)[0]:
                k = b.contracts[p].get('sector'); sec[k] = sec.get(k, 0) + x[p]
            inv += x.sum()
        base = inv + float(np.asarray(R.cash(t)) @ f)
        print(s, r, t, {k: f'{v/base:.1%}' for k, v in sorted(sec.items(), key=lambda kv: -kv[1])})
print([ (l.name, l.attr, l.max_share, l.per_key) for l in m.Path[0].Run[29].param('limits')])
