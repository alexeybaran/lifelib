"""F2: run 62 (LP every 6 months, reinvestment) and 65/66 (sources) at each decision: value sold of
cohorts born in reinvestment months since the previous decision (own measure, at fx), forced need,
forced sales, discretionary; reinvested since. Compared with bench/fixture_review5._reinvest_run."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev6-scratch')
from common6 import *
sys.path.insert(0, '/home/user/alm_build/review-core1-adv/devnotes/alm/core/bench')
import fixture_review5 as FR
for s in (0, 1, 9003):
    for r in (62, 63, 64, 65, 66, 29):
        R = m.Path[s].Run[r]
        dec = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
        reinv = {}
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                pl = R.plan(t)
                if pl.method == 'reinvest' and len(pl.buy_units):
                    reinv[t] = float(np.asarray(pl.buy_units, float) @ np.asarray(pl.buy_price, float))
        theirs = {x['t']: x for x in FR._reinvest_run(m, s, r)['per_decision']}
        for k, t in enumerate(dec[1:], 1):
            prev = dec[k - 1]
            inp = R.Decision[t].inputs(); pl = R.decision(t)['plan']; h = inp.held
            fx = np.asarray(inp.fx, float)
            key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
            oc = getattr(h, 'origin_cohort', h.cohort)
            born = set(range(prev + 2, t + 1))           # reinvestments at months prev+1..t-1 -> cohorts prev+2..t
            sold = sold_fx = 0.0
            for a, b, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                i = key[(int(a), int(b))]
                if int(oc[i]) in born and not h.deriv[i]:
                    sold += abs(u * h.vcash[i]); sold_fx += abs(u * h.vcash[i]) * fx[int(h.ccy[i])]
            tv = pl.diagnostics['turnover']
            rs = sum(v for u, v in reinv.items() if prev < u < t)
            th = theirs.get(t, {})
            if rs > 0 or sold > 0:
                print(f"s {s} run {r} t {t}: reinvested since {rs:,.0f} sold of it {sold:,.0f} (at fx {sold_fx:,.0f}; bench {th.get('sold_of_reinvested', float('nan')):,.0f}) "
                      f"forced_need {tv['forced_need']:,.0f} forced {tv['forced_sales']:,.0f} sales {tv['sales']:,.0f} purchases {tv['purchases']:,.0f} "
                      f"test (ii) lhs min(sold,forced) {min(th.get('sold_of_reinvested',0), tv['forced_sales']):,.0f} vs 1% bound {0.01*max(rs,1):,.0f}", flush=True)
