"""Calls into the interpreter in the callgrind regions (cg_all.sh), per month (/600) and per run,
and the difference between form K linked (KL) and N1's form K (K, captured References) in the
same region at the same N: what the link adds.  'scipy_cblas_ddot64_' (OpenBLAS) is excluded from
the totals, as in N1.  -> results/pycalls.json, and results/cg/*.json (the per-region summaries)."""
import json
import shutil
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
CG = Path('/root/alm_build/m2/n3/cg')
(HERE / 'results' / 'cg').mkdir(exist_ok=True)
REG = {'KL': {1: 'liability', 2: 'link_path', 3: 'first', 4: 'repeat'}, 'K': {1: 'first', 2: 'repeat'}}
EXCL = ('scipy_cblas_ddot64_',)
out = {}
prof = {}
for p in sorted(CG.glob('*.json')):
    tag, i = p.stem.rsplit('.', 1)
    form = tag.split('_')[0]
    reg = REG[form][int(i)]
    shutil.copy(p, HERE / 'results' / 'cg' / p.name)
    d = json.load(open(p))
    cross = Counter({k: v for k, v in d['cross_into_python'].items() if k not in EXCL})
    prof[(tag, reg)] = (d, cross)
    out[f'{tag}/{reg}'] = dict(
        total_ir=d['total_ir'], python_self_share=d['python_self_share'],
        cross_per_run=sum(cross.values()), cross_per_month=sum(cross.values()) / 600,
        watched_per_month={k: v / 600 for k, v in d['watched_calls'].items()},
        cross_from_link=d['cross_from_link'])
for n in (100, 5000):
    for reg in ('first', 'repeat'):
        a = prof.get((f'KL_sec14_{n}', reg))
        b = prof.get((f'K_cap_{n}', reg))
        if a and b:
            diff = Counter(a[1])
            diff.subtract(b[1])
            out[f'diff_KL_sec14_vs_K_{n}/{reg}'] = dict(
                ir_diff=a[0]['total_ir'] - b[0]['total_ir'],
                cross_diff_per_run={k: v for k, v in diff.items() if v},
                cross_diff_total=sum(diff.values()))
(HERE / 'results' / 'pycalls.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    if k.startswith('diff'):
        print(k, v)
    else:
        print(k, v['total_ir'], f"py {v['python_self_share']:.4f}", f"cross/run {v['cross_per_run']}",
              f"cross/month {v['cross_per_month']:.2f}", 'from_link', v['cross_from_link'] or 0)
