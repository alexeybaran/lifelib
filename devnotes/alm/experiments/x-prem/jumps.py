"""Characterise the 'jump' roots: margin just either side of the calibrated premium."""
import json, sys
sys.path.insert(0, '.')
from bench import load
from model_refs import set_refs
d = [json.loads(l) for l in open('results/compiled_results.jsonl')]
d = [x for x in d if x.get('shape') == 'calib' and x['variant'] == 1 and x['target'] == 0][0]
base = load('compiled', '/home/user/alm_build/x-prem/b313i')
rows = []
for k, (x, fx, st, ev) in d['results'].items():
    if st != 'jump':
        continue
    m = type(base)(); set_refs(m, variant=1)
    lo, hi = m.PricingS[int(k), x - 1e-6], m.PricingS[int(k), x + 1e-6]
    rows.append(dict(point=int(k), premium=x, evaluations=ev, margin_below=lo.margin(), margin_above=hi.margin(),
                     J_below=lo.jump_ratio(), J_above=hi.jump_ratio(), shock_below=lo.shock_lapse_rate(), shock_above=hi.shock_lapse_rate()))
import statistics
gaps = [abs(r['margin_above'] - r['margin_below']) for r in rows]
print(json.dumps(dict(n=len(rows), margin_gap_min=min(gaps), margin_gap_median=statistics.median(gaps), margin_gap_max=max(gaps),
                      evaluations_median=statistics.median(r['evaluations'] for r in rows), examples=rows[:3]), indent=1))
