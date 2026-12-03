import json, collections
def ld(f):
    out = collections.defaultdict(dict)
    for l in open(f):
        d = json.loads(l)
        out[(d['s'], d['r'], d['t'])][d['v']] = d
    return out
def diff(p, q):
    mx, setd = 0.0, False
    for k in ('b', 's', 'f'):
        a, b = p[k], q[k]
        for kk in set(a) | set(b):
            u, v = a.get(kk, 0.0), b.get(kk, 0.0)
            if (kk in a) != (kk in b): setd = True
            mx = max(mx, abs(u - v))
    return mx, setd
for name in ('new', 'old', 'new_nolex', 'old_nolex'):
    D = ld(f'/home/user/alm_build/rev9-scratch/relax9_{name}.jsonl')
    moved, worst, setc, stat = 0, 0.0, 0, collections.Counter()
    det = []
    for k, vs in sorted(D.items()):
        b = vs['base']
        for v, d in vs.items():
            stat[d.get('status', 'error')] += 1
        mm = [diff(b['plan'], d['plan']) for v, d in vs.items() if v != 'base' and 'plan' in d]
        mxk = max(x[0] for x in mm); sd = any(x[1] for x in mm)
        if mxk > 1e-9:
            moved += 1; det.append((k, round(mxk, 9), sd))
        worst = max(worst, mxk); setc += sd
    print(f'{name:10s} decisions {len(D)} moved(>1e-9 units) {moved} worst {worst:.3e} set-changes {setc} statuses {dict(stat)}')
    print('    ', det[:20])
N, O = ld('/home/user/alm_build/rev9-scratch/relax9_new.jsonl'), ld('/home/user/alm_build/rev9-scratch/relax9_old.jsonl')
print('\nphase objectives (base seed) new vs old:   p1 = weighted relaxation at the final plan, p1opt = phase 1 optimum, p2 = cost+tb')
fall = collections.Counter()
for k in sorted(N):
    n, o = N[k]['base']['phases'], O[k]['base']['phases']
    fall[(tuple(n['nrows']) if n else None)] += 0
    fb = any(r == n['mrow'] + 1 for r in n['nrows'])   # a capped row (fallback)
    fall['fallback' if fb else 'face'] += 1
    print(k, 'new p1-p1opt %.3e (rel %.1e)  old p1-p1opt %.3e   p2 new-old %.3e (rel %.1e)  dplan %.2e  calls new %s old %s  bviol %.1e' % (
        n['p1'] - n['p1opt'], (n['p1'] - n['p1opt']) / max(abs(n['p1opt']), 1e-300), o['p1'] - o['p1opt'],
        n['p2'] - o['p2'], (n['p2'] - o['p2']) / max(abs(o['p2']), 1e-300), diff(N[k]['base']['plan'], O[k]['base']['plan'])[0],
        n['nrows'], o['nrows'], n['bound_viol']))
print('fallbacks', dict(fall))
# phase 1 degradation across all variants
w = max((d['phases']['p1'] - d['phases']['p1opt']) / max(abs(d['phases']['p1opt']), 1e-300) for vs in N.values() for d in vs.values())
print('max relative p1 degradation over all variants (new):', w)
