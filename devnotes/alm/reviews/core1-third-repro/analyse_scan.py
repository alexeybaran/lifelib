import json, sys
recs = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'scan_n1.jsonl')]
print('decisions scanned', len(recs), 'paths', sorted({r['s'] for r in recs}), 'runs', len({r['r'] for r in recs}))
def rel(r): return r['short'] / max(r['need'], 1.0)
bad = [r for r in recs if r['short'] > 1e-9 * max(r['need'], 1)]
print('decisions short of floor + post buffer (any amount):', len(bad))
bad.sort(key=lambda r: -r['short'])
for r in bad[:25]:
    print(f"  s={r['s']} r={r['r']} t={r['t']} {r['method']}: liq={r['liq']:,.2f} need={r['need']:,.2f} short={r['short']:,.4f} rel={rel(r):.2e} gap_reported={r['gap']} strat_post={r['strat_post']} model_post={r['post']:,.2f} foreign={r['foreign']:,.2f} shortfall={r['shortfall']:.2f}")
big = [r for r in bad if r['short'] > (r['gap'] or 0) + 1e-5 * r['need'] + 1.0]
print('short beyond reported gap + test tolerance:', len(big))
for r in big[:20]:
    print('   ', r)
# gap truthfulness
gp = [r for r in recs if (r['gap'] or 0) > 0]
print('decisions reporting a gap:', len(gp))
for r in gp[:30]:
    print(f"  s={r['s']} r={r['r']} t={r['t']} {r['method']}: gap={r['gap']:,.2f} actual short={r['short']:,.2f} nsell={r['nsell']}")
# strategy post vs model post
dd = [(abs((r['strat_post'] or 0) - r['post']), r) for r in recs if r['strat_post'] is not None and '+fund' not in r['method']]
dd.sort(key=lambda x: -x[0])
print('max |strategy post - model post| (no funding after):', dd[0][0] if dd else None, {k: dd[0][1][k] for k in ('s','r','t','method')} if dd else '')
dd2 = [(abs((r['strat_post'] or 0) - r['post']), r) for r in recs if r['strat_post'] is not None and '+fund' in r['method']]
dd2.sort(key=lambda x: -x[0])
for x in dd2[:5]:
    print('   +fund', round(x[0], 2), {k: x[1][k] for k in ('s','r','t','method','post','strat_post','short')})
