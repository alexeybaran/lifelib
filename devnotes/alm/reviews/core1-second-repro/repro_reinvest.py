"""Monthly reinvestment: where the money goes (buckets skipped, issuer concentration against
the mandate's 3% issuer limit, currency of purchases), and cash against the target."""
from common import *
P = m.Path[0]
for r in (29, 30):
    R = P.Run[r]
    tot_amt = tot_skip_w = 0.0
    for t in range(R.v0(), R.last() + 1):
        if R.is_decision(t): continue
        pl = R.plan(t)
        if pl.method != 'reinvest' or not len(pl.buy_rows): continue
        d = R.last_decision(t)
        saa = R.saa(d)
        skipped = pl.diagnostics['buckets_skipped']
        wskip = sum(w for k, w in saa.items() if '|'.join(map(str, k)) in skipped)
        pool = R.reinvest_pool(t)
        iss = [pool.contracts[x].get('issuer') for x in pl.buy_rows]
        ccy = [int(pool.pk_ccy[x]) for x in pl.buy_rows]
        print(f'r={r} t={t} amount={pl.diagnostics["amount"]:,.0f} SAA weight skipped={wskip:.3f} '
              f'buys={list(zip(iss, ccy))}')
        tot_amt += pl.diagnostics['amount']
    # issuer concentration after the reinvestment months, before the next decision
    for t in (22, 34):
        q = R.qty(t); f = P.fxv(t)
        inv = {}
        tot = 0.0
        for dd, u in q.items():
            b = R.cohort(dd); v = R.val(dd, t).pvc
            for p in np.nonzero(u)[0]:
                x = float(u[p] * v[p])
                tot += x
                i = b.contracts[p].get('issuer')
                inv[i] = inv.get(i, 0.0) + x
        cash = float(R.cash(t) @ f)
        base = tot + cash
        top = sorted(((x / base, i) for i, x in inv.items() if i not in ('UST', 'BUND')), reverse=True)[:4]
        print(f'r={r} after month {t}: top non-exempt issuer shares of assets {[(i, round(s, 4)) for s, i in top]}')
    print(f'r={r} drift at 22: {R.saa_drift(22):.3f}, at 34: {R.saa_drift(34):.3f}')
