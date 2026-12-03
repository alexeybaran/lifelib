"""C: bid-offer levels by family from the decision inputs (candidates and holdings), the
reinvestment pool's costs and the funding sale's rates; zero-cost search."""
from common import *
from almcore.portfoliolib import decision as dec
P = m.Path[0]
stats = {}
zero = []


def add(src, fam, cc, cd, val, notional, deriv_only):
    st = stats.setdefault((src, fam), [])
    st.append((cc, cd, val, notional))
    if cc + cd <= 0 and (abs(val) > 1e-9 or notional > 0):
        zero.append((src, fam, cc, cd, val, notional, deriv_only))


for r in (1, 30, 37, 0, 29):
    R = P.Run[r]
    for t in (11, 23):
        D = R.Decision[t]; inp = D.inputs(); c = inp.cand; pool = D.pool()
        f = np.asarray(inp.fx)
        for i in range(c.n):
            row = int(c.row[i])
            fam = str(pool.pk_family[row]) if row < pool.npkg else 'ABS(flow)'
            add('cand', fam, float(c.cost_cash[i]), float(c.cost_deriv[i]), float(c.vcash[i] * f[c.ccy[i]]), float(c.notional[i]), bool(c.deriv_only[i]))
        h = inp.held
        for i in range(h.n):
            b = R.cohort(int(h.cohort[i]))
            fam = str(b.book.pk_family[int(h.row[i])]) if getattr(b, 'kind', 'legs') == 'legs' else 'ABS(flow)'
            add('held', fam, float(h.cost_cash[i]), float(h.cost_deriv[i]), float(h.vcash[i] * f[h.ccy[i]]), float(h.notional[i]), bool(h.deriv_only[i]))
# reinvestment pool costs (run 30 / 29, months 12-22)
for r in (30, 29):
    R = P.Run[r]
    for t in range(12, 23):
        pool = R.reinvest_pool(t)
        if isinstance(pool, int):
            continue
        v = __import__('almcore').assetlib.values(pool, R.ctx(t))
        hs = R.strategy().half_spreads({0: pool}, (0,), {0: v}, P.fxv(t), t, on='pv')[0]
        for p in range(pool.npkg):
            fam = f'{pool.book.pk_family[p]}/{pool.book.contracts[p].get("rating")}'
            add('reinvest', fam, float(hs[p] * v.pv[p]), 0.0, float(v.pv[p]), 0.0, False)
print(f'{"source":9s} {"family":22s} {"n":>5s} {"cash part bp of value (min-max)":>34s} {"deriv part bp of notional (min-max)":>38s}')
for (src, fam), xs in sorted(stats.items()):
    a = np.array(xs)
    ok = np.abs(a[:, 2]) > 1e-9
    cb = a[ok, 0] / np.abs(a[ok, 2]) * 1e4 if ok.any() else np.array([np.nan])
    okd = a[:, 3] > 0
    db = a[okd, 1] / a[okd, 3] * 1e4 if okd.any() else np.array([np.nan])
    print(f'{src:9s} {fam:22s} {len(a):5d} {np.nanmin(cb):15.3f} - {np.nanmax(cb):8.3f}      {np.nanmin(db):15.3f} - {np.nanmax(db):8.3f}')
print('zero-cost tradable rows:', len(zero))
for z in zero[:20]:
    print('  ', z)
