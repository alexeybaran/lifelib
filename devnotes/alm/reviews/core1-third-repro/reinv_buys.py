"""For every reinvestment month: did the month's purchases take any issuer (non-exempt) above
3% or BBB above 25% / A above 50% of the base (own computation: positions held before the
month at pvc + liquidity before trades)?  Also cash: liquidity before - after trades vs bought."""
from common import *
import sys
EX = ('UST', 'BUND')
CAPS = {'BBB': 0.25, 'A': 0.50}
paths = [int(x) for x in sys.argv[1].split(',')]
runs = [int(x) for x in sys.argv[2].split(',')]
for s in paths:
    P = m.Path[s]
    for r in runs:
        R = P.Run[r]
        nre = 0; viol = []; tot_amt = tot_bought = tot_unpl = 0.0; worst_cons = 0.0
        for t in range(0, R.last() + 1):
            if R.is_decision(t): continue
            pl = R.plan(t)
            if pl.method != 'reinvest': continue
            nre += 1
            f = np.asarray(P.fxv(t))
            q = R.qty(t - 1)
            iss = {}; rat = {}; inv = 0.0
            for d, u in q.items():
                b = R.cohort(d)
                x = np.maximum(np.asarray(u, float), 0) * np.maximum(np.asarray(R.val(d, t).pvc), 0)
                for p in np.nonzero(x)[0]:
                    c = b.contracts[p]
                    iss[c.get('issuer')] = iss.get(c.get('issuer'), 0) + x[p]
                    rat[c.get('rating')] = rat.get(c.get('rating'), 0) + x[p]
                inv += x.sum()
            base = inv + R.liquidity_pre(t)
            rv = R.reinvest(t)
            bk = rv['book']; u = rv['units']; v = R.val(t + 1, t).pvc
            bi = {}; br = {}
            for p, (c, uu) in enumerate(zip(bk.contracts, u)):
                bi[c.get('issuer')] = bi.get(c.get('issuer'), 0) + uu * v[p]
                br[c.get('rating')] = br.get(c.get('rating'), 0) + uu * v[p]
            for k, x in bi.items():
                if k in EX or x <= 0: continue
                post = (iss.get(k, 0) + x) / base
                if post > 0.03 + 1e-9:
                    viol.append((t, 'issuer', k, round(iss.get(k, 0) / base * 100, 3), round(post * 100, 3)))
            for k, x in br.items():
                if k in CAPS and x > 0 and (rat.get(k, 0) + x) / base > CAPS[k] + 1e-9:
                    viol.append((t, 'rating', k, round(rat.get(k, 0) / base * 100, 3), round((rat.get(k, 0) + x) / base * 100, 3)))
            dg = pl.diagnostics
            tot_amt += dg['amount']; tot_bought += dg['bought']; tot_unpl += dg['unplaced']
            liq_after = float(np.asarray(R.cash_call(t) + R.trades(t)['cash']) @ f)   # before sweep, at spot
            spent = R.liquidity_pre(t) - liq_after
            worst_cons = max(worst_cons, abs(dg['amount'] - dg['unplaced'] - spent) / dg['amount'])
        print(f's={s} r={r}: reinvestment months {nre}, amount {tot_amt:,.0f}, bought {tot_bought:,.0f}, unplaced {tot_unpl:,.0f}, '
              f'max |amount-unplaced-spent|/amount {worst_cons:.2e}; purchases above a cap: {viol[:6]} (n={len(viol)})', flush=True)
