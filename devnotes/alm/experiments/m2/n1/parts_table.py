"""Per asset part: time of form K and form C, first run and repeat, at 100 and 5,000 (stock
compiler build).  Time of a part = its share of the region's Ir (parts.py) x the configuration's
median wall time (results/summary.json).  -> results/parts.json and a printed table."""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CG = Path('/root/alm_build/m2/n1/cg')
S = json.load(open(HERE / 'results' / 'summary.json'))
PK = {'K': '/root/alm_build/m2/n1/K/cy/NK_nomx_cy', 'C100': '/root/alm_build/m2/n1/C100/cy/NC_nomx_cy',
      'C5000': '/root/alm_build/m2/n1/C5000/cy/NC_nomx_cy'}
PARTS = ['valuation', 'receipts_margin', 'book_update', 'decision_funding', 'month_layer',
         'runtime_and_unattributed']
out = {}
for n in (100, 5000):
    for form in ('K', 'C'):
        pkg = PK['K'] if form == 'K' else PK[f'C{n}']
        for w, run in ((1, 'first'), (2, 'repeat')):
            prof = CG / f'base_{form}{n}.out.{w}'
            if not prof.exists():
                continue
            d = json.loads(subprocess.run([sys.executable, str(HERE / 'parts.py'), str(prof), pkg],
                                          capture_output=True, text=True, check=True).stdout)
            wall = S[f'{form}/cy/{n}/base'][f'{run}_med']
            out[f'{form}/{n}/{run}'] = dict(wall_s=wall, total_ir=d['total_ir'],
                                           ms={p: d['share'].get(p, 0) * wall * 1e3 for p in PARTS})
(HERE / 'results' / 'parts.json').write_text(json.dumps(out, indent=1))
print('part'.ljust(26), ' '.join(f'{n}/{r}'.rjust(22) for n in (100, 5000) for r in ('first', 'repeat')))
for p in PARTS:
    cols = []
    for n in (100, 5000):
        for r in ('first', 'repeat'):
            k, c = out.get(f'K/{n}/{r}'), out.get(f'C/{n}/{r}')
            if k and c:
                a, b = k['ms'][p], c['ms'][p]
                cols.append(f'{a:8.2f} {b:8.2f} {b / a if a else float("nan"):5.1f}x')
            else:
                cols.append(' ' * 22)
    print(p.ljust(26), ' '.join(cols))
