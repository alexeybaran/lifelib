"""Live parity: (1) 12-key DV01/CS01 totals of the shipped book on path 1, years 0-2, against
dv01-sec.md's published totals; (2) ValuationK (in-item shocks, with and without restart)
bit for bit against per-shock Valuation items."""
import sys, time, json
import numpy as np
from xliab.model import build_model, GROUPS, S12

m = build_model()
V, VK, M = m.Valuation, m.ValuationK, m.Market
ids = V.point_indices()
closes = (-1, 11, 23)
s = 1
dv = cs = 0.0
pv = {}
t0 = time.time()
for v in closes:
    base = 0.0
    cf = {}
    for i in ids:
        it = V[v, i, s, -1]
        pv[v, i, -1] = it.liability_pv()
        base += pv[v, i, -1]
        for k in V.projection_months(v):
            cf[k] = cf.get(k, 0.0) + it.cashflow_at_offset(k)
        del it, V[v, i, s, -1]
    for key in S12 + (12, 13, 14, 15, 16, 17):
        sh = 0.0
        for i in ids:
            pv[v, i, key] = V[v, i, s, key].liability_pv()
            sh += pv[v, i, key]
            del V[v, i, s, key]
        if key in S12:
            dv += base - sh
            mk = M(v + 1, s, key)
            disc = [mk.price(v + k + 2) for k in cf]
            cs += base - float(-np.dot(tuple(cf.values()), disc))
print(f'DV01 total {dv:.6f} (published 1213.007886)  CS01 total {cs:.6f} (published 1532.723324)  {time.time()-t0:.0f}s')
mism = {}
for restart in (True, False):
    VK.restart = restart
    n = bad = 0
    for v in closes:
        for i in ids:
            for g in (0, 1, 2, 5):
                it = VK[v, i, s, g]
                b = it.liability_pv(-1)
                n += 1; bad += (b != pv[v, i, -1])
                for jpos, sid in enumerate(GROUPS[g]):
                    x = it.liability_pv(jpos)
                    n += 1
                    if x != pv[v, i, sid]:
                        bad += 1
                        mism.setdefault(restart, []).append((v, i, sid, x, pv[v, i, sid]))
                del it, VK[v, i, s, g]
    print(f'restart={restart}: {n} values, {bad} not bit-equal')
print('first mismatches', {k: v[:5] for k, v in mism.items()})
