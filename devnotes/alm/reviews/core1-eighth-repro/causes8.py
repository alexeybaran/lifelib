"""Independent check of gap_cause (rule_now2.jsonl): for each gap key the stated cause's cap on the
par swap (recomputed on the final book) and whether it binds (< half the units that would close the
gap to half the band); the 'ladder' keys from the `cut` branch (this decision's own trade's undo
capped) and whether held swaps nearest the key could be unwound within the ladder (cash included)."""
import json, collections
R = [json.loads(l) for l in open('/home/user/alm_build/rev8-scratch/rule_now2.jsonl')][:-1]
J = 5
KM = {3: 0, 24: 0}
stat = collections.Counter(); bad = []; cutrows = []
for r in R:
    k = (r['s'], r['r'], r['t'])
    fk = r['fin']['keys']; cut = set(r['fin']['cut_cols'])
    for kk, v in r['gap_left'].items():
        why = r['gap_cause'][kk]; rec = fk[kk]
        if rec.get('swap') is None:
            ok = why == 'no swap'; stat[(why, 'no swap' if ok else 'swap exists')] += 1
            if not ok: bad.append((k, kk, round(v), why, 'no swap'))
            continue
        need = rec['need_units']
        caps = dict(ladder=rec['lad_cap'], notional=rec['not_cap'], **{'margin room': rec['margin_cap']})
        binding = sorted(c for c, x in caps.items() if x < 0.5 * need)
        if why in caps:
            ok = why in binding
        else:
            ok = None
        stat[(why, 'stated binds' if ok else ('stated NOT binding' if ok is False else f'binding={binding}'))] += 1
        if ok is False:
            bad.append((k, kk, round(v), why, binding, {c: round(x, 2) for c, x in caps.items()}, round(need, 2)))
        cc, km = kk.split(':')
        if why == 'ladder':
            col = int(cc) * J + [3, 24, 60, 120, 240, 360].index(int(km)) if False else None
            cutrows.append((k, kk, round(v), rec['unwind_capacity'], rec['unwind_capacity_ladder_ok'], len(cut) > 0))
for a, c in sorted(stat.items(), key=lambda x: -x[1]):
    print(f'{a[0]!r:14s} {a[1]:40s} {c}')
print('\nstated cause not binding by the independent caps:')
for b in bad:
    print('  ', b)
print('\nladder keys where held swaps nearest the key could be unwound within the ladder (risk units; gap):')
n = 0; tot = 0.0
for x in cutrows:
    if x[4] > 1e-6:
        n += 1; tot += min(x[2], x[4])
        print('  ', x)
print(n, 'keys; gap closable by such unwinds (min(gap, capacity)) sum', round(tot))
