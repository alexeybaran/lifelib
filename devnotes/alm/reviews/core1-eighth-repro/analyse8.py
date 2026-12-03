"""M1 / m3 analysis: rule_now.jsonl (62db253) vs rev7's rule_before.jsonl (a50f502) and
rule_after.jsonl (f23970d), decision by decision; hold-back mechanics; independent causes."""
import json, collections
import numpy as np


def load(f):
    R = [json.loads(l) for l in open(f)]
    cs = R[-1]['cash_share']; R = R[:-1]
    return {(r['s'], r['r'], r['t']): r for r in R}, cs


B, csb = load('/home/user/alm_build/rev7-scratch/rule_before.jsonl')
F7, csf = load('/home/user/alm_build/rev7-scratch/rule_after.jsonl')
N, csn = load('/home/user/alm_build/rev8-scratch/rule_now.jsonl')
print('decisions', len(B), len(F7), len(N), 'replay same (re-decided identical):', sum(r['same'] for r in N.values()))
print('sum gap_left: a50f502 %.0f  f23970d %.0f  now %.0f' % tuple(sum(D[k]['gap_left_total'] for k in N) for D in (B, F7, N)))

print('\n== per run (4 paths summed): gap a50 / f23 / now | turnover a50 / f23 / now | bid-offer | purchases | held back | cash share mean | excess over floor+post buffer (sum)')
runs = sorted({k[1] for k in N})
tot = collections.Counter()
for r in runs:
    ks = [k for k in N if k[1] == r]
    S = lambda D, f: sum(D[k][f] for k in ks if k in D)
    cm = lambda cs: np.mean([np.mean(cs[f'{s}:{r}']) for s in (0, 1, 9003, 9004)])
    print(f"{r:3d} {N[ks[0]]['mode']:5s} gap {S(B,'gap_left_total'):11,.0f} {S(F7,'gap_left_total'):11,.0f} {S(N,'gap_left_total'):11,.0f} | "
          f"tv {S(B,'turnover_share'):.4f} {S(F7,'turnover_share'):.4f} {S(N,'turnover_share'):.4f} | bo {S(B,'bidoffer'):8.1f} {S(F7,'bidoffer'):8.1f} {S(N,'bidoffer'):8.1f} | "
          f"buy {S(B,'purchases'):10,.0f} {S(F7,'purchases'):10,.0f} {S(N,'purchases'):10,.0f} | hb {S(N,'purchases_held_back'):8,.0f} | "
          f"cash {100*cm(csb):.2f}% {100*cm(csf):.2f}% {100*cm(csn):.2f}% | ex {S(B,'excess'):9,.0f} {S(F7,'excess'):9,.0f} {S(N,'excess'):9,.0f}")
    for f in ('turnover_share', 'bidoffer', 'purchases', 'excess', 'swap_notional', 'margin_sales', 'kr_bond_sales'):
        for tag, D in (('a50', B), ('f23', F7), ('now', N)):
            tot[f, tag] += S(D, f)
for f in ('turnover_share', 'bidoffer', 'purchases', 'excess', 'swap_notional', 'margin_sales', 'kr_bond_sales'):
    print(f'TOTAL {f:15s} a50 {tot[f,"a50"]:14,.4f} f23 {tot[f,"f23"]:14,.4f} now {tot[f,"now"]:14,.4f}')

print('\n== month 11 (same inputs), runs 15/24/38 and every run where now > a50 at month 11')
for k in sorted(N):
    if k[2] != 11:
        continue
    b, f, n = B[k]['gap_left_total'], F7[k]['gap_left_total'], N[k]['gap_left_total']
    if k[1] in (15, 24, 38) or n > b + 1:
        print(k, f'a50 {b:11,.0f} f23 {f:11,.0f} now {n:11,.0f}', {kk: (round(v), N[k]['gap_cause'][kk]) for kk, v in N[k]['gap_left'].items()},
              'held back %.1f kept %.0f' % (N[k]['purchases_held_back'], N[k]['bond_purchases_kept']))

print('\n== decisions with more gap than a50f502 (now > a50 + 1)')
more = [k for k in N if N[k]['gap_left_total'] > B[k]['gap_left_total'] + 1.0]
print(len(more), 'decisions; same-history (month 11 / first decision):', sum(1 for k in more if k[2] == min(kk[2] for kk in N if kk[:2] == k[:2])))
cause_more = collections.Counter()
excess_by_cause = collections.Counter()
for k in more:
    n, b = N[k], B[k]
    for kk, v in n['gap_left'].items():
        bv = b['gap_left'].get(kk, 0.0)
        if v > bv + 1e-6:
            cause_more[n['gap_cause'][kk]] += 1
            excess_by_cause[n['gap_cause'][kk]] += v - bv
print('keys with more gap than a50, by stated cause:', dict(cause_more), {k: round(v) for k, v in excess_by_cause.items()})

print('\n== independent cause check (fin): every gap key; stated cause vs recomputed binding constraint')
agree = collections.Counter(); rows = []
for k, n in sorted(N.items()):
    fk = n['fin'].get('keys', {})
    for kk, v in n['gap_left'].items():
        why = n['gap_cause'][kk]
        rec = fk.get(kk)
        if rec is None:
            agree[(why, 'no fin rec')] += 1
            continue
        if rec.get('swap') is None:
            ind = 'no swap'
        else:
            need = rec['need_units']
            caps = dict(ladder=rec['lad_cap'], notional=rec['not_cap'], margin=rec['margin_cap'])
            bind = min(caps, key=caps.get)
            ind = bind if caps[bind] < 0.5 * need else f'unbound({bind} {caps[bind]/max(need,1e-12):.2f}x need)'
        agree[(why, ind)] += 1
        rows.append((k, kk, round(v), why, ind, {a: (round(b_, 2) if isinstance(b_, float) else b_) for a, b_ in rec.items()}))
for a, c in sorted(agree.items(), key=lambda x: -x[1]):
    print(f'  stated {a[0]!r:14s} recomputed {a[1]!r:40s} {c}')
print('examples of disagreement (stated != recomputed):')
nshow = 0
for row in rows:
    if not (row[3] == row[4] or (row[3] == 'margin room' and row[4] == 'margin')):
        print('  ', row); nshow += 1
        if nshow > 25:
            break

print('\n== ladder-held keys: unwind capacity of held swaps against the gap (ignored by the `cut` branch?)')
for row in rows:
    if row[3] == 'ladder' and row[5].get('unwind_capacity', 0) > 1e-6:
        print('  ', row[0], row[1], 'gap', row[2], 'unwind capacity (risk)', round(row[5]['unwind_capacity']), 'within ladder', round(row[5]['unwind_capacity_ladder_ok']))

print('\n== hold_back mechanics')
rounds = collections.Counter(); exits = collections.Counter(); nhb = 0
stage_undone = collections.Counter(); stage_bought = collections.Counter()
partial_key = []
for k, n in sorted(N.items()):
    L = n['log']
    rr = [x for x in L if x[0] == 'hb_round']
    rounds[len(rr)] += 1
    for x in L:
        if x[0] == 'hb_exit':
            exits[x[1]] += 1
    buys = [x for x in L if x[0] == 'buy_bond']
    unb = [x for x in L if x[0] == 'unbuy']
    for x in buys:
        stage_bought[x[1]] += x[4]
    if unb:
        nhb += 1
        # map unbuys to the purchase they undo (last-first): which stage
        st = {}
        for x in buys:
            st.setdefault(x[2], []).append(x[1])
        for x in unb:
            stage_undone[st.get(x[1], ['?'])[-1]] += x[3]
        if any(st.get(x[1], ['?'])[-1] == 'key' for x in unb):
            partial_key.append((k, round(sum(x[3] for x in unb)), [(x[1], st.get(x[1])[-1], round(x[3]), x[6]) for x in unb][:6]))
print('rounds per decision:', dict(rounds), 'exits:', dict(exits), 'decisions with unbuys:', nhb)
print('bought by stage (reporting value):', {k: round(v) for k, v in stage_bought.items()}, 'undone by stage:', {k: round(v) for k, v in stage_undone.items()})
print('decisions undoing key-gap purchases:', len(partial_key))
for x in partial_key[:12]:
    print('  ', x)

print('\n== hold-back decisions: idle cash after (liquidity - floor - post buffer), held back, gap left, kept purchases')
idle = []
for k, n in sorted(N.items()):
    if n['purchases_held_back'] > 0:
        idle.append((k, n['purchases_held_back'], n['excess'], B[k]['excess'], n['gap_left_total'], n['bond_purchases_kept'], n['margin_sales']))
idle.sort(key=lambda x: -x[2])
print(len(idle), 'decisions; excess now sum %.0f (a50 %.0f); max now %.1f' % (sum(x[2] for x in idle), sum(x[3] for x in idle), max(x[2] for x in idle)))
for x in idle[:15]:
    print('  ', x[0], 'held back %.1f excess now %.1f a50 %.1f gap %.0f kept %.0f msales %.0f' % x[1:])

print('\n== gap left for the margin room while purchases kept; margin-room gaps overall')
mr = [(k, n['gap_left_total'], n['bond_purchases_kept'], n['purchases_held_back'], n['purchases'], n['margin_sales'], n['excess'])
      for k, n in sorted(N.items()) if 'margin room' in n['gap_cause'].values()]
print(len(mr), 'decisions with a margin-room gap; with purchases kept > 1e-6:', sum(1 for x in mr if x[2] > 1e-6), '; plan purchases > 1:', sum(1 for x in mr if x[4] > 1))
for x in mr[:30]:
    print('  ', x[0], 'gap %.0f kept %.1f held %.1f plan purchases %.1f margin sales %.1f excess %.1f' % x[1:], {kk: N[x[0]]['gap_cause'][kk] for kk in N[x[0]]['gap_left']},
          'a50 gap %.0f a50 margin sales %.0f a50 purchases %.0f' % (B[x[0]]['gap_left_total'], B[x[0]]['margin_sales'], B[x[0]]['purchases']))

print('\n== bid-offer: unbought amounts absent from the plan (diag bidoffer_bonds vs independent)')
worst = 0.0
for k, n in N.items():
    if n['bo_b'] > 0 or n['bo_b_indep'] > 0:
        pass
print('(see bo8.py for the independent bid-offer)')

print('\n== ladder (m3): rule measure and independent; a50 / f23 from rev7 ladder files if present')
ls = [(k, n['ladder_short'], n['fin'].get('ladder_short_indep')) for k, n in N.items()]
pos = [x for x in ls if x[1] > 1e-9]
print('ladder short now: decisions', len(pos), 'sum %.2f worst %.2f' % (sum(x[1] for x in pos), max([x[1] for x in pos] or [0])),
      '| independent at end of rule:', sum(1 for x in ls if (x[2] or 0) > 1e-9), 'sum %.2f' % sum(x[2] or 0 for x in ls))
print('max |rule - indep|', max(abs(x[1] - (x[2] or 0)) for x in ls))
