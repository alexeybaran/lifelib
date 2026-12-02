from common import *
for r in (1, 30):
  R = m.Path[0].Run[r]
  for t in (11, 23):
    p = R.plan(t)
    d = p.diagnostics
    print(r, t, p.method, 'status', p.status, 'binding', d.get('binding'), 'soft', d.get('soft'), 'relax', d.get('relaxation'))
    q = R.qty(t); f = m.Path[0].fxv(t)
    inv = {}; rat = {}; tot = 0.0
    for dd, u in q.items():
        b = R.cohort(dd); v = R.val(dd, t).pvc
        for pp in np.nonzero(u)[0]:
            x = float(u[pp] * v[pp]); tot += x
            c = b.contracts[pp]
            inv[c.get('issuer')] = inv.get(c.get('issuer'), 0) + x
            rat[c.get('rating')] = rat.get(c.get('rating'), 0) + x
    base = tot + float(R.cash(t) @ f)
    top = sorted(((x / base, i) for i, x in inv.items() if i not in ('UST', 'BUND')), reverse=True)[:3]
    print('   top issuer share', [(i, round(s, 4)) for s, i in top], 'BBB', round(rat.get('BBB', 0) / base, 3), 'A', round(rat.get('A', 0) / base, 3))
