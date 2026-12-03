import json, sys
import numpy as np
rows = [json.loads(l) for l in open('m2.jsonl')]
keys = sorted({(d['s'], d['r']) for d in rows}, key=lambda x: (x[1], x[0]))
print('s r | reinvested total | mean cash% non-decision months (all / 12-22) | decisions: t forced_need forced sales purch turnover% | max|own-tgt| | max cf chk | max over-reserve (tgt - minres) | months blocked only by over-reserve')
for s, r in keys:
    R = [d for d in rows if d['s'] == s and d['r'] == r]
    reinv = sum(d.get('reinvested', 0) for d in R)
    cs = [d['liq'] / d['value'] for d in R if not d['dec']]
    cs2 = [d['liq'] / d['value'] for d in R if not d['dec'] and 12 <= d['t'] <= 22]
    decs = [f"t{d['t']}:{d['forced_need']:,.0f}/{d['forced']:,.0f}/{d['sales']:,.0f}/{d['purchases']:,.0f}/{d['turnover']/d['base']:.2%}" for d in R if d['dec']]
    own = [abs(d['own_target'] - d['target_buffer']) for d in R if 'own_target' in d]
    cfc = [d['cf_vs_buffer_cf'] for d in R if 'cf_vs_buffer_cf' in d]
    over = [d['target_buffer'] - d['min_reserve_for_nd'] for d in R if 'min_reserve_for_nd' in d]
    blocked = []
    for d in R:
        if 'min_reserve_for_nd' in d and d['K'] > 0:
            ex_min = d['liq_pre'] - d['floor'] - d['min_reserve_for_nd']
            ex = d['liq_pre'] - d['floor'] - d['target_buffer']
            if ex_min > 1000 and ex <= 1000:
                blocked.append((d['t'], round(ex_min)))
    print(f"{s:5d} {r:2d} | {reinv:9,.0f} | {np.mean(cs):.2%} / {np.mean(cs2) if cs2 else float('nan'):.2%} | {' '.join(decs)} | "
          f"{max(own) if own else float('nan'):.1e} | {max(cfc) if cfc else float('nan'):.1e} | {max(over) if over else float('nan'):,.0f} | {blocked}")
