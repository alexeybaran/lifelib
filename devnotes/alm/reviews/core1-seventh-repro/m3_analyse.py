import json, collections
R = [json.loads(l) for l in open('/home/user/alm_build/rev7-scratch/m3_targets.jsonl')]
T = [r for r in R if 'how' in r and 'm4' not in r]
M4 = [r for r in R if 'm4' in r]
print('months checked', len(T))
chk = [r for r in T if 'mine' in r]
print('formula vs code: months with a K>0 formula', len(chk), 'max |code - formula| %.3g' % max(abs(r['diff_code']) for r in chk))
print('at_next >= current everywhere:', all(r['at_next'] >= r['current'] - 1e-9 for r in chk), '; next >= at_next:', all(r['next'] >= r['at_next'] - 1e-9 for r in chk))
print('code target >= buffer_on(t,False) for at_next runs:', all(r['code'] >= r['buffer_on'] - 1e-9 * max(1, r['code']) for r in T if r['how'] == 'at_next_decision'))
print('current == buffer_on:', max(abs(r['current'] - max(r['buffer_on'], 0)) for r in chk))
d = [r for r in chk if r['next'] - r['at_next'] > 1e-6]
print('months next != at_next:', len(d), 'of', len(chk), collections.Counter((r['s'], r['r']) for r in d))
bind = [r for r in d if r['liq_pre'] > r['floor'] + r['at_next'] + 1e-6]
print('  of which liquidity above floor + at_next (where the two settings would reinvest differently):', len(bind))
for r in bind[:10]:
    print('   ', r['s'], r['r'], r['t'], 'K', r['K'], 'liq-floor %.0f current %.0f at_next %.0f next %.0f argmax_k %d reinvested %.0f' % (r['liq_pre'] - r['floor'], r['current'], r['at_next'], r['next'], r['argmax_next'], r['reinvested']))
three = [r for r in chk if r['next'] - r['at_next'] > 1e-6 and r['at_next'] - r['current'] > 1e-6]
print('months where all three differ:', len(three))
for r in sorted(three, key=lambda r: -(r['next'] - r['current']))[:6]:
    print('   ', r['s'], r['r'], r['t'], r['how'], 'K', r['K'], 'current %.1f  at_next %.1f  next %.1f  (code %.1f) liq-floor %.0f' % (r['current'], r['at_next'], r['next'], r['code'], r['liq_pre'] - r['floor']))
print('\nM4')
for r in M4:
    assert r['forced'] <= r['forced_need'] + 1e-9 * r['base'] and r['sold'] >= r['forced'] >= 0
print('the test assertion (ii) holds on all', len(M4), 'decisions incl. current-target runs 46/48/63')
for rr in (46, 48, 63, 62, 29, 47):
    xs = [r for r in M4 if r['r'] == rr and r['sold'] > 0]
    print('  run', rr, 'decisions selling reinvested units', len(xs), 'sold %.0f forced %.0f need %.0f' % (sum(r['sold'] for r in xs), sum(r['forced'] for r in xs), sum(r['forced_need'] for r in xs)))
print('  forced_sales <= forced_need on every decision (definition min(sales, need)):', all(r['forced_sales'] <= r['forced_need'] + 1e-9 for r in M4))
print('  run 1 (no reinvestment) spent:', [r['spent'] for r in R if 'm4_run1' in r])
