import json, sys, numpy as np, collections
f = sys.argv[1]
R = [json.loads(l) for l in open(f)]
cs = R[-1].get('cash_share'); R = [r for r in R if 'cash_share' not in r]
print(f, 'rule decisions', len(R), 're-decided identically', sum(r['same'] for r in R))
fl = [r for r in R if r['flags']]
print('flags (two directions / unwind+restrike):', len(fl), collections.Counter(x[0] for r in fl for x in r['flags']))
ms = [r for r in R if r['margin_sales'] > 0]
print('margin-selling decisions', len(ms))
if ms:
    ex = np.array([r['excess'] for r in ms]); rel = ex / np.array([r['base'] for r in ms])
    print('  independent liq - floor - post buffer: min %.2f max %.2f; max/base %.3g; reported margin_excess max %s' % (
        ex.min(), ex.max(), rel.max(), max((r['margin_excess'] or 0) for r in ms)))
    print('  purchases in margin-selling decisions: max %.3g' % max(r['purchases'] for r in ms))
    for r in sorted(ms, key=lambda r: -r['excess'])[:5]:
        print('   ', r['s'], r['r'], r['t'], 'margin %.0f excess %.2f floor_gap %.2f purchases %.2f gap_left_total %.0f' % (r['margin_sales'], r['excess'], r['floor_gap'], r['purchases'], r['gap_left_total']))
neg = [r for r in R if r['excess'] < -1e-6 * r['base']]
print('decisions short of floor + post buffer (indep.):', len(neg), 'all reported in floor_gap:',
      all(abs(r['floor_gap'] + r['excess']) < 1e-3 * max(1, r['floor_gap']) for r in neg))
for r in neg[:6]:
    print('   short', r['s'], r['r'], r['t'], 'excess %.1f floor_gap %.1f' % (r['excess'], r['floor_gap']))
if 'log' in R[0]:
    nonconv = [(r['s'], r['r'], r['t'], e) for r in R for e in r['log'] if e[0] == 'plan_swaps' and e[3]]
    print('plan_swaps calls', sum(1 for r in R for e in r['log'] if e[0] == 'plan_swaps'), 'passes hist',
          collections.Counter(e[2] for r in R for e in r['log'] if e[0] == 'plan_swaps'),
          'NOT converged (moved after the last pass):', len(nonconv), nonconv[:5])
    st = collections.Counter()
    for r in R:
        seq = [e for e in r['log'] if e[0] == 'strike']
        st[len(seq)] += 1
    print('strike calls per decision', dict(st))
    third = [(r['s'], r['r'], r['t']) for r in R if sum(1 for e in r['log'] if e[0] == 'strike' and e[1]) >= 3 and [e for e in r['log'] if e[0] == 'strike' and e[1]][-1][2] > 0]
    print('over_only strike loop still had a plan at its 3rd round:', len(third), third[:5])
    # event order
    msap = ppms = 0; gb_val = gb_bo = 0.0; gbn = 0; gbs = []
    for r in R:
        seen_bond = seen_ms = False
        for e in r['log']:
            if e[0] == 'buy' and e[1] == 0:
                if seen_ms: ppms += 1
                seen_bond = True
            if e[0] == 'margin_sale':
                if seen_bond: msap += 1
                seen_ms = True
            if e[0] == 'give_back':
                gbn += 1; gb_val += e[1]; gb_bo += e[2]; gbs.append((r['s'], r['r'], r['t'], round(e[1], 1), round(e[2], 4)))
    print('margin sale after a bond purchase:', msap, '; bond purchase after a margin sale:', ppms)
    print('give_back: calls with a buy-back %d, value bought back %.1f, bid-offer avoided %.3f; largest %s' % (gbn, gb_val, gb_bo, sorted(gbs, key=lambda x: -x[3])[:5]))
    re = [(r['s'], r['r'], r['t'], [e for e in r['log'] if e[0] == 'raise_end']) for r in R if any(e[0] == 'raise_end' and e[1] > 1e-6 for e in r['log'])]
    print('raise_margin ending short > 0:', len(re), re[:3])
