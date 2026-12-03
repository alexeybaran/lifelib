from common import *
import sys
EXEMPT = ('UST', 'BUND')
s, r = int(sys.argv[1]), int(sys.argv[2])
P = m.Path[s]; R = P.Run[r]
def weights(t, pre=False):
    q = R.qty(t - 1) if pre else R.qty(t)
    f = np.asarray(P.fxv(t))
    iss = {}; rat = {}; inv = 0.0
    for d, u in q.items():
        b = R.cohort(d)
        x = np.maximum(np.asarray(u, float), 0) * np.maximum(np.asarray(R.val(d, t).pvc), 0)
        for p in np.nonzero(x)[0]:
            c = b.contracts[p]
            iss[c.get('issuer')] = iss.get(c.get('issuer'), 0) + x[p]
            rat[c.get('rating')] = rat.get(c.get('rating'), 0) + x[p]
        inv += x.sum()
    cash = R.liquidity_pre(t) if pre else float(np.asarray(R.cash(t)) @ f)
    return iss, rat, inv + cash, inv
for t in range(0, 36):
    iss, rat, base, inv = weights(t)
    ni = {k: v / base for k, v in iss.items() if k not in EXEMPT}
    top = sorted(ni.items(), key=lambda kv: -kv[1])[:2]
    pl = R.plan(t)
    extra = ''
    if pl.method == 'reinvest':
        pool = R.reinvest(t)['book']
        con = pool.contracts
        bb = {}
        for row, u in zip(range(len(con)), R.reinvest(t)['units']):
            k = con[row].get('rating'); bb[k] = bb.get(k, 0) + u * float(R.val(t + 1, t).pvc[row])
        i0, r0, b0, _ = weights(t, pre=True)
        extra = (f" reinvest amt={pl.diagnostics['amount']:,.0f} unplaced={pl.diagnostics['unplaced']:,.0f} "
                 f"bought by rating { {k: round(v) for k, v in bb.items()} } BBB pre={r0.get('BBB',0)/b0:.2%}")
    print(f"t={t:2d} {pl.method:10s} base={base:,.0f} cash={base-inv:,.0f} BBB={rat.get('BBB',0)/base:.2%} A={rat.get('A',0)/base:.2%} top={[(k, round(v*100,2)) for k,v in top]}{extra}")
