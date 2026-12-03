import json, numpy as np
rows=[json.loads(l) for l in open('f5.jsonl')]
from collections import defaultdict
G=defaultdict(list)
for x in rows: G[(x['s'],x['r'])].append(x)
print('own recomputation vs model target: max |diff|')
d=[]
for x in rows:
    if 'target' in x:
        own = x['own_next'] if x['how']=='next_decision' else (x['own_at'] if x['how']=='at_next_decision' else x['term0'])
        d.append(abs(own-x['target']))
print('  ', max(d))
print('path run how | reinvested | mean cash share | forced need at decs | forced sales at decs | months target<term0 (max shortfall) | months liq_pre<floor between decs | between-decision sales months')
for (s,r),xs in sorted(G.items()):
    how=xs[0]['how']
    rein=sum(x.get('reinvested',0) for x in xs)
    cs=np.mean([x['cash']/x['value'] for x in xs])
    fn=sum(x.get('forced_need',0) for x in xs if x['dec'] and x['t']>xs[0]['t'])
    fs=sum(x.get('forced',0) for x in xs if x['dec'] and x['t']>xs[0]['t'])
    below=[x['term0']-x['target'] for x in xs if 'target' in x and x['target'] < x['term0']-1e-6]
    dips=[x['t'] for x in xs if not x['dec'] and x['liq_pre'] < x['floor']-1e-6]
    bs=[(x['t'],x['between_sales_method']) for x in xs if 'between_sales_method' in x]
    print(f"{s:5d} {r:3d} {how:17s} | {rein:10,.0f} | {100*cs:6.2f}% | {fn:9,.0f} | {fs:9,.0f} | {len(below):2d} ({max(below) if below else 0:,.0f}) | {dips} | {bs}")
