"""M2 (c)/(f): at each decision, sales of what the monthly reinvestment bought since the previous
decision (cohorts t-10..t), next_decision vs current."""
import sys
sys.path.insert(0, '/home/user/alm_build/rev5-scratch')
from common5 import *
for s in (0, 9003, 1):
    for r in (29, 61, 30, 60, 43, 41, 62, 63):
        R = m.Path[s].Run[r]
        out = []
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t) or t < 12:
                continue
            pl = R.plan(t)
            inp = R.Decision[t].inputs(); h = inp.held; f = np.asarray(inp.fx)
            key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
            prev = R.last_decision(t - 1)
            rein = 0.0; dec_prev = 0.0; tot = 0.0
            for co, ro, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                i = key.get((int(co), int(ro)))
                if i is None or h.deriv[i]:
                    continue
                v = float(u * abs(h.vcash[i]) * f[h.ccy[i]]); tot += v
                if int(co) == prev + 1: dec_prev += v
                elif prev + 1 < int(co) <= t: rein += v
            out.append(f't{t}: sales {tot:,.0f} of reinvested {rein:,.0f} of previous decision {dec_prev:,.0f}')
        print(s, r, R.param('reinvest_target'), '; '.join(out), flush=True)
