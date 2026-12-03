import json, numpy as np
b = {(x['s'], x['r'], x['t']): x for x in json.load(open('cash_before.json'))}
a = {(x['s'], x['r'], x['t']): x for x in json.load(open('cash_after.json'))}
runs = sorted({k[1] for k in a}); paths = sorted({k[0] for k in a})
print('run | path | mean cash share before -> after (all months) | months 12-22 | months 23-35 | (cash-floor)/value after decision 23 before -> after | decisions turnover sum before -> after | bidoffer sum before -> after')
for r in runs:
    for s in paths:
        ks = [k for k in a if k[0] == s and k[1] == r]
        if not ks: continue
        def sh(d, lo=-99, hi=99):
            v = [d[k]['cash'] / d[k]['value'] for k in ks if k in d and lo <= k[2] <= hi]
            return np.mean(v) if v else float('nan')
        def dsum(d, f):
            return sum(d[k].get(f, 0) for k in ks if k in d and d[k]['dec'])
        x23b = b.get((s, r, 23)); x23a = a.get((s, r, 23))
        e = lambda x: (x['cash'] - x['floor'] - x.get('buf_after', 0)) / x['value'] if x and x['dec'] else float('nan')
        print(f"{r:3d} | {s:5d} | {100*sh(b):6.2f}% -> {100*sh(a):6.2f}% | {100*sh(b,12,22):6.2f}% -> {100*sh(a,12,22):6.2f}% | {100*sh(b,23,35):6.2f}% -> {100*sh(a,23,35):6.2f}% | "
              f"{100*e(x23b):6.2f}% -> {100*e(x23a):6.2f}% | {100*dsum(b,'turnover_share'):6.2f}% -> {100*dsum(a,'turnover_share'):6.2f}% | {dsum(b,'bidoffer'):8.1f} -> {dsum(a,'bidoffer'):8.1f}")
