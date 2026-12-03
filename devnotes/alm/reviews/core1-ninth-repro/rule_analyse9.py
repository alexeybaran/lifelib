import json, collections
def ld(f):
    out = {}
    for l in open(f):
        d = json.loads(l)
        if 'cash_share' in d: continue
        out[(d['s'], d['r'], d['t'])] = d
    return out
N = ld('/home/user/alm_build/rev9-scratch/rule9.jsonl')
O = ld('/home/user/alm_build/rev8-scratch/rule_now.jsonl')
print('decisions now', len(N), 'old', len(O), 'common', len(set(N) & set(O)), 'only now', sorted(set(N) - set(O))[:5], 'only old', sorted(set(O) - set(N))[:5])
print('re-decided identically:', sum(d['same'] for d in N.values()), 'of', len(N))
tg = sum(d['gap_left_total'] for d in N.values()); print('total gap now %.0f old %.0f' % (tg, sum(d['gap_left_total'] for d in O.values())))
causes = collections.Counter(c for d in N.values() for c in d['gap_cause'].values()); print('causes', causes)
gap_by_cause = collections.Counter()
for d in N.values():
    for k, v in d['gap_left'].items(): gap_by_cause[d['gap_cause'][k]] += v
print('gap by cause', {k: round(v) for k, v in gap_by_cause.items()})
mr = [(k, d['bond_purchases_kept']) for k, d in N.items() if 'margin room' in d['gap_cause'].values()]
print('margin room decisions', len(mr), 'with purchases kept >1e-9:', [x for x in mr if x[1] > 1e-9])
print('hold_back rounds', collections.Counter(d['hb_rounds'] for d in N.values()), 'capped', sum(bool(d['hb_capped']) for d in N.values()))
hb = [d for d in N.values() if d['purchases_held_back'] > 1e-9 or any(x[0] == 'unbuy' for x in d['log'])]
print('decisions with hold-back (net > 0 or any unbuy):', len(hb), 'net held back sum %.0f' % sum(d['purchases_held_back'] for d in N.values()),
      'given back sum %.0f' % sum(d['given_back'] or 0 for d in N.values()))
ex = [(k, d['excess']) for k, d in N.items() if d['purchases_held_back'] > 1e-9 or any(x[0] == 'unbuy' for x in d['log'])]
print('idle (liq - floor - post buffer) in hold-back decisions: sum %.1f max %s' % (sum(max(e, 0) for _, e in ex), max(ex, key=lambda x: x[1]) if ex else None))
exo = [(k, d['excess']) for k, d in O.items() if d['purchases_held_back'] > 1e-9]
print('   old (62db253) sum %.1f max %s' % (sum(max(e, 0) for _, e in exo), max(exo, key=lambda x: x[1]) if exo else None))
neg = [(k, round(d['excess'], 3)) for k, d in N.items() if d['excess'] < -1e-6 * d['base']]
print('decisions short of floor+buffer (excess < -1e-6 base):', len(neg), neg[:8])
ov = collections.Counter(max([x[1] for x in d['log'] if x[0] == 'overlay'] or [-1]) + 1 for d in N.values())
print('overlay rounds used', ov)
last_trading = [(k, [x[2] for x in d['log'] if x[0] == 'overlay']) for k, d in N.items() if [x for x in d['log'] if x[0] == 'overlay' and x[1] == 5 and x[2] > 0]]
print('6th overlay round still trading:', len(last_trading), last_trading[:5])
print('restrike', [(k, d['restrike']) for k, d in N.items() if d['restrike']][:5], 'two dirs', [(k, d['two_dirs']) for k, d in N.items() if d['two_dirs']][:5])
print('unwind and buy at a key (any direction)', sum(bool(d['unw_and_buy_any']) for d in N.values()))
me = [(k, d['margin_excess']) for k, d in N.items() if (d['margin_excess'] or 0) > 1e-6 * d['base']]
print('margin_excess > 1e-6 base', me[:5], 'max', max((d['margin_excess'] or 0) / d['base'] for d in N.values()))
# independent cause check
bad = []; agree = collections.Counter()
for k, d in N.items():
    for key, cause in d['gap_cause'].items():
        f = d['fin']['keys'].get(key)
        if f is None:
            bad.append((k, key, cause, 'no fin')); continue
        if f.get('swap') is None:
            ok = cause == 'no swap'; agree[(cause, 'no swap')] += 1
            if not ok: bad.append((k, key, cause, 'indep no swap'))
            continue
        need = f['need_units']
        caps = dict(ladder=f['lad_cap'], notional=f['not_cap'], **{'margin room': f['margin_cap']})
        binding = sorted((v / need, c) for c, v in caps.items() if v < need * 0.999)
        b = binding[0][1] if binding else 'none'
        agree[(cause, b)] += 1
        if cause in caps and caps[cause] >= need * 0.5:
            bad.append((k, key, cause, {c: round(v / need, 3) for c, v in caps.items()}, round(f['beyond'])))
print('stated cause vs tightest independent cap', dict(agree))
print('stated cap not binding (< 0.5 need):', len(bad), bad[:8])
# per run comparison with 62db253
runs = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])
for k in set(N) & set(O):
    n, o = N[k], O[k]
    a = runs[(k[0], k[1])]
    a[0] += n['purchases'] + n['sales']; a[1] += o['purchases'] + o['sales']
    a[2] += n['bidoffer']; a[3] += o['bidoffer']; a[4] += n['gap_left_total']; a[5] += o['gap_left_total']; a[6] += 1
inc = [(k, round(v[0] - v[1]), round(v[2] - v[3], 1), round(v[4] - v[5])) for k, v in sorted(runs.items())
       if v[0] - v[1] > 1e-6 * max(v[1], 1) or v[2] - v[3] > 1e-6 * max(v[3], 1) or v[4] - v[5] > 1]
print('run/paths with an increase (traded, bid-offer, gap) vs 62db253:', len(inc), 'of', len(runs))
for x in inc: print('   ', x)
dec = sum(1 for k, v in runs.items() if v[4] < v[5] - 1)
print('run/paths with a lower gap:', dec)
tot = [sum(v[i] for v in runs.values()) for i in range(6)]
print('totals traded now %.0f old %.0f; bid-offer now %.1f old %.1f; gap now %.0f old %.0f' % tuple(tot))
