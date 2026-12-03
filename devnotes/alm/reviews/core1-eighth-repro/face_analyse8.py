"""Compare face_<mode>.json: per run (42/65 'decision' source; 62/64/1/44/66 controls), per path,
decisions whose plan differs between faces / seeds; turnover share differences; end value rel diff;
first decision where plans differ and growth afterwards (amplification)."""
import json, sys, collections, os
import numpy as np
O = '/home/user/alm_build/rev8-scratch'
modes = [m for m in ('new', 'old', 'seed7', 'old_seed7', 'nolex') if os.path.exists(f'{O}/face_{m}.json')]
D = {m: json.load(open(f'{O}/face_{m}.json')) for m in modes}
print('modes', modes)


def keydiff(a, b):
    """sum |du| and max |du| between two keyed plans (list of dicts)."""
    s = mx = 0.0
    npos = 0
    for x, y in zip(a, b):
        for k in set(x) | set(y):
            d = abs(x.get(k, 0.0) - y.get(k, 0.0))
            if d > 1e-9:
                npos += 1
            s += d; mx = max(mx, d)
    return s, mx, npos


def cmp(m1, m2):
    A, B = D[m1], D[m2]
    print(f'\n== {m1} vs {m2}')
    for r in (42, 65, 62, 64, 1, 44, 66):
        for s in (0, 1, 9003):
            ks = sorted((k for k in A if k.startswith(f'{s}:{r}:') and not k.endswith('value_end')),
                        key=lambda k: int(k.split(':')[2]))
            rows = []
            for k in ks:
                a, b = A[k], B[k]
                sd, mx, npos = keydiff(a['key'], b['key'])
                rows.append((int(k.split(':')[2]), sd, mx, npos, a['ts'], b['ts'], abs(a['base'] - b['base']) / max(abs(a['base']), 1e-12),
                             a['status'], a['lex'], b['lex']))
            ve = abs(A[f'{s}:{r}:value_end'] - B[f'{s}:{r}:value_end']) / abs(A[f'{s}:{r}:value_end'])
            ndiff = sum(1 for x in rows if x[1] > 1e-6)
            first = next((x[0] for x in rows if x[1] > 1e-6), None)
            print(f'run {r:2d} path {s:5d}: decisions {len(rows)}, plans differ {ndiff}, first at {first}, '
                  f'value_end rel {ve:.2e}; ts sum {sum(x[4] for x in rows):.4f} vs {sum(x[5] for x in rows):.4f}')
            for x in rows:
                if x[1] > 1e-6:
                    print(f'     t={x[0]:2d} sum|du| {x[1]:.4g} max {x[2]:.4g} npos {x[3]} ts {x[4]:.5f} {x[5]:.5f} base rel {x[6]:.1e} {x[7]} lex {x[8]}/{x[9]}')


pairs = [('new', 'seed7'), ('old', 'old_seed7'), ('new', 'old'), ('new', 'nolex')]
for a, b in pairs:
    if a in D and b in D:
        cmp(a, b)
st = collections.Counter((v['status'], v['lex']) for k, v in D['new'].items() if isinstance(v, dict))
print('\nnew status/lex', dict(st))
