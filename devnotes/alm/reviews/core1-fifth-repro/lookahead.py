import json
rows = [json.loads(l) for l in open('m2.jsonl')]
idx = {(d['s'], d['r'], d['t']): d for d in rows}
for s2 in (9003, 9004):
    for r in (29, 30, 41, 42, 43, 44, 62):
        first_any, first_tgt, n = None, None, 0
        for t in range(0, 36):
            a, b = idx.get((0, r, t)), idx.get((s2, r, t))
            if a is None or b is None: continue
            if first_any is None and (a['liq_pre'] != b['liq_pre'] or a['buf_cur'] != b['buf_cur'] or a['value'] != b['value']):
                first_any = t
            if 'target_buffer' in a:
                n += 1
                if first_tgt is None and a['target_buffer'] != b['target_buffer']:
                    first_tgt = t
        print(f'path 0 vs {s2} run {r}: first month any state differs {first_any}, first month target differs {first_tgt} ({n} reinvestment months compared)')
