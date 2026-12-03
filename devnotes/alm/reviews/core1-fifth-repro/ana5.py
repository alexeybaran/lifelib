import json
import numpy as np
rows = [json.loads(l) for l in open('scan5.jsonl')]
print('decisions', len(rows), 'paths', sorted({d['s'] for d in rows}), 'runs', len({d['r'] for d in rows}))
fund = [d for d in rows if d['fund_rows'] > 0]
print('decisions with funding after the decision:', len(fund))
over = sorted(fund, key=lambda d: d['short'])[:8]
print('largest oversell (liq - need) where funding sold:')
for d in over:
    print(f"  s{d['s']} r{d['r']} t{d['t']} oversold {-d['short']:,.2f} need {d['need']:,.0f} fund_val {d['fund_val']:,.0f} bm {d['bm']}")
short = [d for d in rows if d['short'] > 1e-6 * max(d['need'], 1) and d['bm'] != 'none']
print('short decisions:', len(short))
for d in sorted(short, key=lambda d: -d['short'])[:60]:
    print(f"  s{d['s']} r{d['r']} t{d['t']} {d['method']} {d['status']} short {d['short']:,.1f} model_gap {d['model_gap']:,.1f} relief_left {d.get('relief_left', 0):,.0f} free_val_left {d.get('free_val_left', 0):,.0f} fund_rows {d['fund_rows']} bm {d['bm']}")
gapmis = [d for d in rows if abs(max(0, d['short']) - d['model_gap']) > 1e-6 * max(1, d['need']) and d['bm'] != 'none']
print('floor_gap != max(0, short):', len(gapmis))
