"""F7: spot-check REPORT numbers (section 'Fifth review of c08e6f4') against results/fifth_review."""
import json, sys
from pathlib import Path
D = Path(sys.argv[1] if len(sys.argv) > 1 else '/home/user/alm_build/review-core1-adv/devnotes/alm/core/results/fifth_review')
W = Path('/home/user/alm_build/review-core1-adv/devnotes/alm/core/results/fifth_review')
J = lambda n, d=D: json.loads((d / n).read_text())
rule, ruleb = J('fixture_rule.json'), J('fixture_rule_before.json', W)
rr = {(x['s'], x['run'], x['t']): x for x in rule}; rb = {(x['s'], x['run'], x['t']): x for x in ruleb}
chk = []
def c(label, claim, val, tol=0.5):
    chk.append((label, claim, val, abs(claim - val) <= tol))
x = rr[(0, 0, 23)]; y = rb[(0, 0, 23)]
c('p0 r0 m23 margin sales', 7525, x['kr']['margin_sales']); c('before margin', 101139, y['kr']['margin_sales'])
c('swaps struck', 220249, x['kr']['swap_notional']); c('unwound', 35654, x['kr']['swap_unwound'])
c('bid-offer', 19.6, x['bidoffer'], 0.05); c('bid-offer before', 189.3, y['bidoffer'], 0.05)
c('gap_left 0:24', 201408, x['kr']['gap_left']['0:24']); c('sales', 10877, x['sales'])
x = rr[(9003, 0, 23)]; c('9003 margin', 6911, x['kr']['margin_sales']); c('9003 sales', 75919, x['sales'])
c('9003 before margin', 103674, rb[(9003, 0, 23)]['kr']['margin_sales'])
c('run 9 p0 turnover %', 8.06, 100 * rr[(0, 9, 23)]['turnover_share'], 0.005)
c('run 9 p0 before %', 11.59, 100 * rb[(0, 9, 23)]['turnover_share'], 0.005)
sw, swb = J('fixture_swaps.json'), J('fixture_swaps_before.json', W)
a = [z for z in sw if z['s'] == 0 and z['run'] == 0 and z['t'] == 11][0]; b = [z for z in swb if z['s'] == 0 and z['run'] == 0 and z['t'] == 11][0]
c('swaps gross m11', 945775, a['gross']); c('gross before', 492985, b['gross']); c('net by key', 941650, a['net_by_key']); c('net by key before', 382655, b['net_by_key'])
c('offset after ~4k', 4125, a['gross'] - a['net_by_key'], 1); c('offset before ~110k', 110330, b['gross'] - b['net_by_key'], 1)
rv = J('fixture_reinvest.json'); rvi = {(z['s'], z['run']): z for z in rv}
z = rvi[(0, 29)]; c('run 29 reinvested', 8101, z['reinvested']); c('run 29 cash share %', 21.06, 100 * z['cash_share_mean'], 0.005); c('run 29 forced', 4354, z['forced_sales_at_decisions'])
z = rvi[(0, 48)]; c('run 48 reinvested', 96125, z['reinvested']); c('run 48 sold of reinv', 70923, z['sold_of_reinvested'])
z = rvi[(0, 62)]; c('run 62 reinvested', 203069, z['reinvested']); c('run 62 forced', 103884, z['forced_sales_at_decisions']); c('run 62 sold', 53043, z['sold_of_reinvested'])
c('run 62 m23 forced 72,995', 72995, [p for p in z['per_decision'] if p['t'] == 23][0]['forced_sales'])
c('run 62 m29 forced 32,840', 32840, [p for p in z['per_decision'] if p['t'] == 29][0]['forced_sales'])
z = rvi[(1, 47)]; c('run 47 p1 reinvested', 45973, z['reinvested']); c('run 47 p1 forced', 1421, z['forced_sales_at_decisions'])
z = rvi[(9003, 30)]; c('run 30 9003 forced m23', 27416, z['forced_need_at_decisions'])
rl = J('fixture_relaxed.json')
q = [z for z in rl if z['s'] == 0 and z['case'] == 'floor 90%' and z.get('setting') == 'clip' and z.get('mult') == 1.0][0]
c('clip mincash', 57790, q['relaxed_rows']['mincash']); c('clip limit.ccy', 313266, q['relaxed_rows']['limit.ccy']); c('clip gains +', 19906, q['gains'][0]); c('clip gains -', -20117, q['gains'][1])
c('clip bid-offer', 587.6, q['bidoffer'], 0.05); c('clip deriv notional', 1386292, q['deriv_notional_traded'])
g = [z for z in rl if z['s'] == 0 and z['case'] == 'floor 90%' and z.get('setting') == 'range' and not z['cap_gains']][0]
c('range lo 90% count', 1271.1443, g['bidoffer_term_min'], 5e-5); c('range hi', 1271.1445, g['bidoffer_term_max'], 5e-5)
w9 = [json.loads(l) for l in (W / 'w1_after_r9.jsonl').read_text().splitlines() if l.startswith('{')]
w9b = [json.loads(l) for l in (W / 'w1_before_r9.jsonl').read_text().splitlines() if l.startswith('{')]
c('W1 r9 turnover after %', 2.19, 100 * w9[0]['turnover_share'], 0.005); c('W1 r9 before %', 4.31, 100 * w9b[0]['turnover_share'], 0.005)
for l in chk:
    print(f"{'OK ' if l[3] else 'BAD'} {l[0]:28s} REPORT {l[1]:>14,} file {l[2]:>16,.4f}")
print(sum(l[3] for l in chk), 'of', len(chk), 'match')
