"""before (a50f502) vs after (f23970d), every rule run: key-rate gap left beyond the band
(sum over decisions), cash share (mean over months), turnover (sum of decision shares),
bid-offer, margin sales, swap notional, bond sales for key rates; decisions where the after
plan sells for margin vs before; idle cash."""
import json, numpy as np, collections
def load(f):
    R = [json.loads(l) for l in open(f)]
    cs = R[-1]['cash_share']; R = R[:-1]
    return {(r['s'], r['r'], r['t']): r for r in R}, cs
B, csb = load('/home/user/alm_build/rev7-scratch/rule_before.jsonl')
A, csa = load('/home/user/alm_build/rev7-scratch/rule_after.jsonl')
runs = sorted({k[1] for k in A})
print('run | mode | gap left beyond band, sum of decisions b -> a | cash share mean b -> a | turnover sum b -> a | bid-offer b -> a | margin sales b -> a | swap notional b -> a | kr bond sales b -> a | excess over floor+post-buffer at decisions b -> a   (all 4 paths summed / averaged)')
tot = collections.Counter()
for r in runs:
    ks = [k for k in A if k[1] == r]
    def S(D, f): return sum(D[k][f] for k in ks if k in D)
    cb = np.mean([np.mean(csb[f'{s}:{r}']) for s in (0, 1, 9003, 9004)]); ca = np.mean([np.mean(csa[f'{s}:{r}']) for s in (0, 1, 9003, 9004)])
    mode = A[ks[0]]['mode']
    print(f"{r:3d} | {mode} | {S(B,'gap_left_total'):12,.0f} -> {S(A,'gap_left_total'):12,.0f} | {100*cb:6.2f}% -> {100*ca:6.2f}% | {100*S(B,'turnover_share'):6.2f}% -> {100*S(A,'turnover_share'):6.2f}% | {S(B,'bidoffer'):8.1f} -> {S(A,'bidoffer'):8.1f} | {S(B,'margin_sales'):8.0f} -> {S(A,'margin_sales'):8.0f} | {S(B,'swap_notional'):10,.0f} -> {S(A,'swap_notional'):10,.0f} | {S(B,'kr_bond_sales'):9,.0f} -> {S(A,'kr_bond_sales'):9,.0f} | {S(B,'excess'):10,.0f} -> {S(A,'excess'):10,.0f}")
    for f in ('gap_left_total', 'turnover_share', 'bidoffer', 'margin_sales', 'swap_notional', 'kr_bond_sales'):
        tot[f + '_b'] += S(B, f); tot[f + '_a'] += S(A, f)
print({k: round(v, 4) for k, v in tot.items()})
# decisions that sell for margin after: what did before do; gap left and purchases
print('\nmargin-selling decisions (after): purchases before -> after, gap left before -> after, cash excess before -> after')
for k in sorted(k for k in A if A[k]['margin_sales'] > 0):
    a, b = A[k], B.get(k)
    if b is None: continue
    print(k, 'margin %.0f -> %.0f | purchases %.0f -> %.0f | gap_left %.0f -> %.0f | excess %.0f -> %.0f | bidoffer %.1f -> %.1f' % (
        b['margin_sales'], a['margin_sales'], b['purchases'], a['purchases'], b['gap_left_total'], a['gap_left_total'], b['excess'], a['excess'], b['bidoffer'], a['bidoffer']))
# decisions where after leaves a larger gap than before (same-history only: first decision of a run)
