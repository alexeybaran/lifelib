"""Invoke the production looptool analysis on native formulas for the common cases."""
import csv
import json
from graphlib import CycleError
import runpy
from pathlib import Path
import tempfile
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'gpu-pilot'))
from looptool.schedule import build
check_cycles = runpy.run_path(str(HERE.parents[1]/'p/run.py'))['check_cycles']

def analyze(directory, body):
    cells = dict(proj_len='def proj_len(): return 12',
                 stock='def stock(t): return 1.0 if t == 0 else stock(t-1) + 1.0',
                 ahead='def ahead(t): return stock(t+2) if t < 10 else 0.0',
                 output='def output(t):\n    '+body.replace('\\n','\n    '))
    refused = False
    try:
        check_cycles(cells)
    except CycleError:
        refused = True
    for name,obj in dict(formulas={'S':cells,'_params':{'S':['idx']}},
                         data={},refs={'refs':{},'strings':{}},
                         results=dict(quantities=['output'],calls={'output':['output']},
                                      points=1,T=12,timing_policies=1)).items():
        (directory/(name+'.json')).write_text(json.dumps(obj))
    plan=build(dict(model_dir='.',space='S',time_param='t',item_param='idx',
                    horizon_cell='proj_len',fold_references=True,lookback_bounds={}),directory)
    if refused != any('cycle within one month' in p['what'] for p in plan.problems):
        raise ValueError('capture disagrees with schedule on a direct same-month cycle')
    if plan.problems:
        reasons=[p['what'] for p in plan.problems]
        if any('reads a later month on a cycle' in s for s in reasons):
            return 'positive-cycle'
        if any('cycle within one month' in s for s in reasons):
            return 'same-tick'
        raise ValueError(reasons)
    return ' '.join(f'{plan.insts[k].name}:{plan.delay[k]}:{plan.hist_depth.get(k,0)}'
                    for k in plan.month_order)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work, (HERE/'cases.tsv').open() as stream:
        cases=csv.reader(stream,delimiter='\t')
        next(cases)
        for label,expected,body,_,_ in cases:
            actual=analyze(Path(work),body)
            if actual not in expected.split('|'):
                raise ValueError((label,expected,actual))
            print(label,actual)
