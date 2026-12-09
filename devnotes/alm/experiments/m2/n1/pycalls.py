"""Python C-API calls per month in the monthly region (callgrind, cg_run.py): every call from
compiled code into the interpreter binary, by callee, divided by 600; plus the watched names
(PyObject_Call*, PyNumber_*, PyFloat_FromDouble, PyLong_From*, _PyEval_EvalFrameDefault, lock
calls) from any caller.  -> results/pycalls.json"""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
CG = Path('/root/alm_build/m2/n1/cg')
out = {}
for tag in ('base', 'c2'):
    for form in ('K', 'C'):
        for n in (100, 5000):
            for run in ('first', 'repeat'):
                p = CG / f'{tag}_{form}{n}_{run}.json'
                if not p.exists():
                    continue
                d = json.load(open(p))
                out[f'{tag}/{form}/{n}/{run}'] = dict(
                    total_ir=d['total_ir'], python_self_share=d['python_self_share'],
                    cross_per_month={k: v / 600 for k, v in d['cross_into_python'].items() if v},
                    watched_per_month={k: v / 600 for k, v in d['watched_calls'].items() if v},
                    cross_total_per_month=sum(d['cross_into_python'].values()) / 600)
(HERE / 'results' / 'pycalls.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    top = sorted(v['cross_per_month'].items(), key=lambda x: -x[1])[:6]
    print(k, v['total_ir'], f"py {v['python_self_share']:.4f}", f"calls/month {v['cross_total_per_month']:.1f}",
          [(a, round(b, 2)) for a, b in top])
