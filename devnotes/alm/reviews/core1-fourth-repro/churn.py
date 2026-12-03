"""D: churn of the LP + monthly reinvestment (run 30) at decision 23, multipliers 0 / 1 / 5,
against the LP alone (run 1).  Sales by origin (opening / decision 11 / reinvestment months
12-22), purchases, turnover = min(sales, purchases), and a bucket table (rating x tenor band)
of what is sold and bought: near-identical switches (same rating, same band, cash
instruments) are the round trips."""
import sys
from dataclasses import replace
from common import *
from almcore.portfoliolib import StrategySpec, strategy as pfs
from almcore.portfoliolib import decision as dec

paths = [int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else [0, 9003]
BANDS = (0, 36, 120, 10 ** 6)


def band(months):
    return int(np.searchsorted(BANDS, months, side='right') - 1)


def analyse(R, t, pl, inp, label, detail=False):
    h, c = inp.held, inp.cand
    f = np.asarray(inp.fx)
    D = R.Decision[t]; pool = D.pool()
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    sold = {'opening': 0.0, 'decision': 0.0, 'reinvest': 0.0, 'other': 0.0}
    sold_d = 0.0
    tab = {}
    for co, ro, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
        i = key[(int(co), int(ro))]
        if h.deriv[i]:
            sold_d += float(u * h.notional[i]); continue
        val = float(u * abs(h.vcash[i]) * f[h.ccy[i]])
        co = int(co)
        src = 'opening' if co <= 0 else ('decision' if co in (12,) else ('reinvest' if 13 <= co <= 23 else 'other'))
        sold[src] += val
        k = (int(h.rating[i]), band(int(h.tenor[i]) if hasattr(h, 'tenor') else 0), int(h.ccy[i]))
        tab.setdefault(k, [0.0, 0.0])[0] += val
    bought = 0.0; bought_d = 0.0
    pos = {int(r): i for i, r in enumerate(c.row)}
    for row, u in zip(pl.buy_rows, pl.buy_units):
        i = pos[int(row)]
        if c.deriv[i]:
            bought_d += float(u * c.notional[i]); continue
        val = float(u * abs(c.vcash[i]) * f[c.ccy[i]])
        bought += val
        k = (int(c.rating[i]), band(int(c.tenor[i])), int(c.ccy[i]))
        tab.setdefault(k, [0.0, 0.0])[1] += val
    S = sum(sold.values())
    tv = pl.diagnostics.get('turnover', {})
    base = tv.get('base', np.nan)
    matched_same_bucket = sum(min(a, b) for a, b in tab.values())
    print(f'  {label:28s} sales {S:10,.0f} (opening {sold["opening"]:9,.0f} dec11 {sold["decision"]:9,.0f} reinvest {sold["reinvest"]:9,.0f}) '
          f'purchases {bought:10,.0f}  turnover {min(S, bought):10,.0f} = {min(S, bought) / base:6.2%} of base '
          f'[report {tv.get("turnover", np.nan):10,.0f}]  same-bucket switch {matched_same_bucket:10,.0f}  '
          f'deriv notional sold/bought {sold_d:10,.0f}/{bought_d:10,.0f}  bid-offer {tv.get("bidoffer_bonds", 0):7,.1f}/{tv.get("bidoffer_derivs", 0):6,.1f}', flush=True)
    if detail:
        for k, (a, b) in sorted(tab.items()):
            if min(a, b) > 100:
                print(f'      rating code {k[0]} band {k[1]} ccy {k[2]}: sold {a:10,.0f} bought {b:10,.0f}')
    return dict(S=S, B=bought, sold=sold, base=base)


for s in paths:
    P = m.Path[s]
    for r in (1, 30, 31, 32):
        R = P.Run[r]
        for t in (11, 23):
            inp = R.Decision[t].inputs()
            pl = R.decision(t)['plan']
            print(f's={s} run {r} t={t} method {pl.method} status {pl.status}')
            analyse(R, t, pl, inp, 'actual (multiplier 1)', detail=(r == 30 and t == 23))
            if r in (1, 30) and t == 23:
                for mult in (0.0, 5.0, 20.0):
                    sp = pfs.make(StrategySpec('mandate', (('between', 'reinvest'),) if r == 30 else (),), m.Strategy.defaults)
                    sp = pfs.make(StrategySpec('mandate', tuple(dict(R.strategy().params).items()) if False else
                                               ((('between', 'reinvest'), ('bidoffer_mult', mult)) if r == 30 else (('bidoffer_mult', mult),))),
                                  m.Strategy.defaults)
                    pl2 = sp.decide(inp)
                    analyse(R, t, pl2, inp, f'multiplier {mult:g}', detail=(r == 30 and mult == 5.0))
    # reinvestment volume months 12-22 (run 30)
    R = P.Run[30]
    tot = 0.0
    for t in range(12, 23):
        pl = R.plan(t)
        if pl.method == 'reinvest':
            tot += float(np.asarray(pl.buy_units) @ np.asarray(pl.buy_price))
    print(f's={s} run 30: reinvested months 12-22 {tot:,.0f}')
