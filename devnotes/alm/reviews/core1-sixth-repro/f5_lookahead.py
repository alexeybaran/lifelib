import json
rows=[json.loads(l) for l in open('f5.jsonl')]
idx={(d['s'],d['r'],d['t']):d for d in rows}
for s2 in (9003,9004):
    for r in (47,49,64,29,62):
        fa=ft=None
        for t in range(36):
            a,b=idx.get((0,r,t)),idx.get((s2,r,t))
            if a is None or b is None: continue
            if fa is None and (a['liq_pre']!=b['liq_pre'] or a['value']!=b['value']): fa=t
            if ft is None and 'target' in a and a['target']!=b.get('target'): ft=t
        print(f'path 0 vs {s2} run {r}: first state difference {fa}, first target difference {ft}')
