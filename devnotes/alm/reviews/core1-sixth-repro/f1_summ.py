import json, sys
rows=[json.loads(l) for l in open(sys.argv[1])]
print('decisions', len(rows), 'all re-decided identical:', all(r['same'] for r in rows))
short=[r for r in rows if r['excess'] < -1e-6*max(1,r['floor']+r['buf'])]
print('short vs independent floor+post buffer:', len(short))
for r in short: print('   ', r['s'], r['r'], r['t'], f"excess {r['excess']:,.2f} reported floor_gap {r['floor_gap']:,.2f} mismatch {r['excess']+r['floor_gap']:,.4f}")
bad=[r for r in short if abs(-r['excess']-r['floor_gap'])>1e-6*max(1,r['floor']+r['buf'])+1e-6]
print('unreported/misreported shortfall:', len(bad))
# model vs decision
dm=max(abs((r['model_floor']+r['model_buf_after'])-(r['floor']+r['buf'])) for r in rows)
print('max |model floor+buffer_after - independent|', dm)
# excess above floor+buf where sales were made (possible oversell) and no purchases
print('decisions with sales>0 and purchases<1 and excess>100:')
for r in rows:
    tgt = r['trace'][-1][2] if r.get('trace') else None
    if r['sales']>0 and r['purchases']<1 and r['excess']>100:
        print('   ', r['s'], r['r'], r['t'], f"excess {r['excess']:,.0f} sales {r['sales']:,.0f} margin {r['margin_sales']:,.0f} forced {r['forced_sales']:,.0f} rule target-liq {tgt - r['liq'] if tgt else float('nan'):,.0f} vm_res {r.get('vm_reserve',0):,.0f}")
print('decisions with margin_sales>0 and purchases>1:')
for r in rows:
    if r['margin_sales']>0 and r['purchases']>1:
        print('   ', r['s'], r['r'], r['t'], f"margin {r['margin_sales']:,.0f} purchases {r['purchases']:,.0f} turnover {100*r['turnover_share']:.2f}%")
print('largest excess/value (cash above floor+post buffer):')
for r in sorted(rows, key=lambda r: -r['excess']/r['value'])[:12]:
    print('   ', r['s'], r['r'], r['t'], f"excess {r['excess']:,.0f} ({100*r['excess']/r['value']:.2f}% of value) sales {r['sales']:,.0f} purchases {r['purchases']:,.0f} margin {r['margin_sales']:,.0f} vm_res {r.get('vm_reserve',0):,.0f} target-floor-buf {r['trace'][-1][2]-r['floor']-r['buf'] if r.get('trace') else 0:,.0f}")
