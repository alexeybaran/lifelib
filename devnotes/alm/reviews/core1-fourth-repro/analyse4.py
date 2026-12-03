import json, collections
rows = [json.loads(l) for l in open('scan4.jsonl')]
print('decisions', len(rows), 'paths', len({r['s'] for r in rows}), 'runs', len({r['r'] for r in rows}))
print('methods', collections.Counter(r['method'] for r in rows))
short = [r for r in rows if r['short'] > 1e-6 * max(r['need'], 1) + 1e-6]
print('short > tol:', len(short))
for r in sorted(short, key=lambda r: -r['short'])[:25]:
    print(f"s={r['s']} r={r['r']} t={r['t']} {r['method']} {r['status']} short={r['short']:,.2f} model_gap={r['model_gap']:,.2f} "
          f"dec_gap={r['dec_gap']} relief_left={r.get('relief_left', 0):,.0f} free_val={r.get('free_val_left', 0):,.0f} shortfall={r['shortfall']:,.0f} fund={r['fund']}")
unrep = [r for r in short if r.get('relief_left', 0) > 1.0]
print('short with relief left (unachieved but feasible):', len(unrep))
for r in sorted(unrep, key=lambda r: -r['short'])[:10]:
    print('  ', r['s'], r['r'], r['t'], r['method'], round(r['short'], 2), round(r['relief_left']))
# over-raising: funded decisions ending above need
fund = [r for r in rows if r['fund']]
print('decisions with funding:', len(fund))
for r in sorted(fund, key=lambda r: r['short'])[:15]:
    print(f"  s={r['s']} r={r['r']} t={r['t']} {r['method']} excess={-r['short']:,.0f} need={r['need']:,.0f} post={r['post']:,.0f} fund_need={r['fund']}")
# model_gap vs short identity
bad = [r for r in rows if abs(max(0, r['short']) - r['model_gap']) > 1e-6 * max(r['need'], 1) and r['model_gap'] != 0]
print('model_gap != max(0,short):', len(bad))
# decisions where dec_gap reported but model short differs
dg = [r for r in rows if (r['dec_gap'] or 0) > 1]
print('decision-reported gaps:', len(dg))
for r in dg[:20]:
    print('  ', r['s'], r['r'], r['t'], r['method'], 'dec_gap', round(r['dec_gap']), 'short', round(r['short']), 'model_gap', round(r['model_gap']))
