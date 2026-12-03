"""D: what the rule sells at decision 23 (path 0 run 0) and at 11, by issuer / rating / tenor;
issuer shares before the decision against the 3% cap (UST / BUND exempt)."""
from common import *
from almcore.portfoliolib import strategy as pfs
P = m.Path[0]
R = P.Run[0]
for t in (11, 23):
    pl = R.decision(t)['plan']
    f = np.asarray(P.fxv(t))
    agg = {}
    for c, r_, u, pv in zip(pl.sell_cohort, pl.sell_row, pl.sell_units, pl.sell_cash):
        con = R.cohort(int(c)).book.contracts[int(r_)]
        k = (con.get('issuer'), con.get('rating'), con.get('label'), int(c))
        agg[k] = agg.get(k, 0.0) + float(u) * float(pv)
    print(f'--- run 0 t={t}: sold by issuer / rating / label / cohort (value)')
    for k, v in sorted(agg.items(), key=lambda x: -x[1])[:15]:
        print('   ', k, f'{v:,.0f}')
    inp = R.Decision[t].inputs(); h = inp.held
    base = float(h.q @ (h.vcash * np.asarray(inp.fx)[h.ccy])) + float(np.asarray(inp.cash) @ np.asarray(inp.fx))
    iss = {}
    for i in range(h.n):
        nm = h.issuer_name[i] if hasattr(h, 'issuer_name') else None
        iss[nm] = iss.get(nm, 0.0) + float(h.q[i] * h.vcash[i] * inp.fx[h.ccy[i]])
    print('   issuer shares before (top):', {k: round(v / base, 4) for k, v in sorted(iss.items(), key=lambda x: -x[1])[:6]})
sp = R.strategy()
print('rule limits as the strategy holds them:', sp.params.get('limits'))
