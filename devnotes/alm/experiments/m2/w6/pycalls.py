"""Python C-API calls per month in the monthly region (cg_run.py; months 1 .. 599, /599):
every call from compiled code into the interpreter binary by callee, and the watched names of
section 7 from any caller.  -> results/pycalls.json"""
import glob
import json
import os
from pathlib import Path

import cgparts

HERE = Path(__file__).resolve().parent
CG = '/root/alm_build/m2/w6/cg'
out = {}
for f in ('K', 'C', 'KP'):
    for n in (100, 5000):
        base = f'{CG}/{f}_{n}.out'
        for run in ('first', 'repeat'):
            for reg, months in (('m1_599', 599), ('m0', 1)):
                fs = [p for p in glob.glob(base + '.*') if f'Client Request: {run}_{reg}\n' in open(p).read(4000)]
                if not fs:
                    continue
                d = cgparts.summary(fs[0])
                out[f'{f}/{n}/{run}/{reg}'] = dict(
                    total_ir=d['total_ir'], python_self_share=d['python_self_share'],
                    cross_per_month={k: v / months for k, v in d['cross_into_python'].items() if v},
                    watched_per_month={k: v / months for k, v in d['watched_calls'].items() if v},
                    watched_callers=d['watched_callers'],
                    cross_total=sum(d['cross_into_python'].values()),
                    kernel_self_ir=d['kernel_self_ir'], cell_self_ir=dict(list(d['cell_self_ir'].items())[:25]))
(HERE / 'results' / 'pycalls.json').write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(k, v['total_ir'], f"py {v['python_self_share']:.5f}", 'cross total', v['cross_total'],
          {a: round(b, 3) for a, b in v['watched_per_month'].items()})
