"""N2: month by month, issuer / rating / sector weights of the positions after month t
(cash-instrument value pvc, reporting) over the base (that value + cash at fx, as the
mandate's base), for the reinvestment runs; and cash conservation of the reinvestment."""
from common import *
import sys
EXEMPT = ('UST', 'BUND')
paths = [int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else [0, 9003]
runs = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [29, 30, 31, 32]
for s in paths:
    P = m.Path[s]
    for r in runs:
        R = P.Run[r]
        worst = dict(issuer=(0, None, None), BBB=(0, None), A=(0, None), sector=(0, None, None))
        tot_unpl = 0.0; tot_excess = 0.0; tot_bought = 0.0; maxdisc = 0.0
        for t in range(R.v0(), R.last() + 1):
            q = R.qty(t)
            f = np.asarray(P.fxv(t))
            iss = {}; rat = {}; sec = {}; inv = 0.0
            for d, u in q.items():
                b = R.cohort(d)
                x = np.maximum(np.asarray(u, float), 0) * np.maximum(np.asarray(R.val(d, t).pvc), 0)
                con = b.contracts
                for p in np.nonzero(x)[0]:
                    c = con[p]
                    iss[c.get('issuer')] = iss.get(c.get('issuer'), 0) + x[p]
                    rat[c.get('rating')] = rat.get(c.get('rating'), 0) + x[p]
                    sec[c.get('sector')] = sec.get(c.get('sector'), 0) + x[p]
                inv += x.sum()
            base = inv + float(np.asarray(R.cash(t)) @ f)
            ni = {k: v / base for k, v in iss.items() if k not in EXEMPT}
            if ni:
                k = max(ni, key=ni.get)
                if ni[k] > worst['issuer'][0]:
                    worst['issuer'] = (ni[k], k, t)
            for kk in ('BBB', 'A'):
                w = rat.get(kk, 0) / base
                if w > worst[kk][0]:
                    worst[kk] = (w, t)
            if not R.is_decision(t) and t >= 0:
                pl = R.plan(t)
                if pl.method == 'reinvest':
                    dg = pl.diagnostics
                    tot_unpl += dg['unplaced']; tot_excess += dg['amount']; tot_bought += dg['bought']
                    # cash conservation: liquidity_pre - liquidity after trades = spent; left = excess - spent
                    spent = R.liquidity_pre(t) - float(np.asarray(R.cash_pre(t) + R.vm_pre(t).sum(axis=0) + R.trades(t)['cash']) @ f)
                    disc = dg['amount'] - spent - dg['unplaced']
                    maxdisc = max(maxdisc, abs(disc) / max(dg['amount'], 1))
                    if abs(disc) > 1e-3 * dg['amount']:
                        print(f'   t={t} amount={dg["amount"]:,.0f} bought={dg["bought"]:,.0f} spent={spent:,.0f} unplaced={dg["unplaced"]:,.0f} clipped={dg["clipped"]:,.0f} disc={disc:,.0f}')
        print(f's={s} r={r}: max non-exempt issuer {worst["issuer"][0]:.2%} ({worst["issuer"][1]} at {worst["issuer"][2]}); '
              f'max BBB {worst["BBB"][0]:.2%} at {worst["BBB"][1]}; max A {worst["A"][0]:.2%} at {worst["A"][1]}; '
              f'reinvested excess {tot_excess:,.0f} bought {tot_bought:,.0f} unplaced {tot_unpl:,.0f}; max |amount-spent-unplaced|/amount {maxdisc:.2e}', flush=True)
