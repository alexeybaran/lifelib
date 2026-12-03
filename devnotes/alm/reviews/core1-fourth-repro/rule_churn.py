"""D: the rule's sales at decision 23 (path 0 run 0, run 29): limit excess or key-rate band,
and whether its purchases re-create what it sold for (key-rate position before / after
rebalancing / after the plan, against the band); rebalance=False for comparison."""
from common import *
from almcore.portfoliolib import StrategySpec, strategy as pfs
from almcore.portfoliolib import decision as dec
P = m.Path[0]
for r in (0, 29):
    R = P.Run[r]
    t = 23
    inp = R.Decision[t].inputs()
    h, c = inp.held, inp.cand
    L = np.asarray(inp.liab_kr, float)
    band = R.param('kr_tol_rel') * np.abs(L) + R.param('kr_tol_abs')
    pl = R.decision(t)['plan']
    hq, cq = dec.post_units(inp, pl)
    kr_pre = h.q @ h.kr
    kr_post = hq @ h.kr + cq @ c.kr
    print(f'run {r} t=23: key-rate (assets - liabilities) / band, per currency x key (USD 2,5,10,20,30 | EUR ...)')
    print('  pre :', np.round((kr_pre - L) / band, 2))
    print('  post:', np.round((kr_post - L) / band, 2))
    print('  L   :', np.round(L), ' band', np.round(band))
    # sold value by tenor bucket and rating; bought likewise
    f = np.asarray(inp.fx)
    sold = (h.q - hq) * np.abs(h.vcash) * f[h.ccy]
    for lab, mask in (('<=3y', h.tenor <= 36), ('3-10y', (h.tenor > 36) & (h.tenor <= 120)), ('>10y', h.tenor > 120)):
        print(f'  sold {lab}: {sold[mask & ~h.deriv].sum():,.0f}', end='')
    bought = cq * np.abs(c.vcash) * f[c.ccy]
    for lab, mask in (('<=3y', c.tenor <= 36), ('3-10y', (c.tenor > 36) & (c.tenor <= 120)), ('>10y', c.tenor > 120)):
        print(f'  bought {lab}: {bought[mask & ~c.deriv].sum():,.0f}', end='')
    print()
    for reb in (False,):
        sp = pfs.make(StrategySpec('rule', (('rebalance', reb),) + ((('between', 'reinvest'),) if r == 29 else ())), m.Strategy.defaults)
        try:
            pl2 = sp.decide(inp)
            tv = pl2.diagnostics['turnover']
            hq2, cq2 = dec.post_units(inp, pl2)
            print(f'  rebalance={reb}: sales {tv["sales"]:,.0f} purchases {tv["purchases"]:,.0f} turnover {tv["turnover"]:,.0f}; post kr/band',
                  np.round((hq2 @ h.kr + cq2 @ c.kr - L) / band, 2))
        except Exception as e:
            print('  rebalance', reb, 'failed', repr(e)[:200])
    tv = pl.diagnostics['turnover']
    print(f'  actual: sales {tv["sales"]:,.0f} purchases {tv["purchases"]:,.0f} turnover {tv["turnover"]:,.0f} ({tv["turnover_share"]:.2%})')
    print('  limit breaches month 22 (drift):', R.limit_breaches(22))
