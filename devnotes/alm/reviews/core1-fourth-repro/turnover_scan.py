"""D/F: every rule / LP decision of the fixture on the given paths: turnover = min(sales,
purchases) (own computation from the plan vs the reported one), sales forced / discretionary,
the optional cap on runs 39/40, and round trips: cash instruments sold at a decision that were
bought at the previous decision (cohort 12 at month 23) or by the monthly reinvestment
(cohorts 13..23); same-decision sell+buy of the same issuer."""
import sys, json
from common import *
paths = [int(x) for x in sys.argv[1].split(',')]
out = open('turnover_scan.jsonl', 'w')
for s in paths:
    P = m.Path[s]
    for r in sorted(F.specs()):
        R = P.Run[r]
        for t in range(R.v0(), R.last() + 1):
            if not R.is_decision(t):
                continue
            pl = R.decision(t)['plan']
            if pl.method not in ('rule', 'lp'):
                continue
            inp = R.Decision[t].inputs()
            h, c = inp.held, inp.cand
            f = np.asarray(inp.fx)
            key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
            S = 0.0; rt_prev = 0.0; rt_reinv = 0.0; sold_iss = {}
            for co, ro, u in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                i = key.get((int(co), int(ro)))
                if i is None or h.deriv[i]:
                    continue
                v = float(u * abs(h.vcash[i]) * f[h.ccy[i]])
                S += v
                co = int(co)
                prev = t - 11 if R.run_spec().decision_every == 12 else None
                if co == t - 11 and t >= 23:
                    rt_prev += v
                elif t - 11 < co <= t and co > 0:
                    rt_reinv += v
                sold_iss[str(h.issuer_name[i])] = sold_iss.get(str(h.issuer_name[i]), 0.0) + v
            pos = {int(x): i for i, x in enumerate(c.row)}
            B = 0.0; bought_iss = {}
            for row, u in zip(pl.buy_rows, pl.buy_units):
                i = pos[int(row)]
                if c.deriv[i]:
                    continue
                v = float(u * abs(c.vcash[i]) * f[c.ccy[i]])
                B += v
                bought_iss[str(c.issuer_name[i])] = bought_iss.get(str(c.issuer_name[i]), 0.0) + v
            same_iss = sum(min(v, bought_iss.get(k, 0.0)) for k, v in sold_iss.items())
            tv = pl.diagnostics['turnover']
            rec = dict(s=s, r=r, t=t, method=pl.method, status=pl.status, S=S, B=B, own_turnover=min(S, B),
                       rep_turnover=tv['turnover'], rep_sales=tv['sales'], rep_purchases=tv['purchases'],
                       forced=tv['forced_sales'], forced_need=tv['forced_need'], disc=tv['discretionary_sales'],
                       cap=tv['cap'], base=tv['base'], share=tv['turnover_share'], rt_prev=rt_prev,
                       rt_reinv=rt_reinv, same_issuer=same_iss, bo_b=tv['bidoffer_bonds'], bo_d=tv['bidoffer_derivs'],
                       dn=tv['deriv_notional_traded'])
            out.write(json.dumps(rec, default=float) + '\n'); out.flush()
        print(s, r, flush=True)
