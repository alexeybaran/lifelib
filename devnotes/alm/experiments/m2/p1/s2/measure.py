"""N1, N2, N3: identical numbers (across options, against S1's E2, and exported), user lines
and tokens, lines changed per variant.  Run from this directory:
PYTHONPATH=.:../s1:../s1/user python measure.py -> results/measure.json"""
import importlib
import json
import os
import runpy
import shutil
import sys
import traceback

import modelx as mx

import compare as s1c                 # S1's counting functions (same rules)

OPTS = {'n1': 'R1', 'n2': 'Run', 'n3': 'Run'}
VARS = ('r1', 'r1_a', 'r1_b', 'r1_c', 'r1_d', 'r1_f')
EXP = 'results/_export'


def exported(opt, v, model, ref):
    name = f'{opt}_{v}_nomx'
    try:
        mx.export_model(model, os.path.join(EXP, name))
        pkg = importlib.import_module(name)
        sp = getattr(pkg.mx_model, OPTS[opt])
        refs = ref if isinstance(ref, list) else [ref]
        r = [sp[p].result() for p in range(len(refs))]
        return bool(s1c.same(r, refs))
    except Exception as e:
        return f'{type(e).__name__}: {e}'[:300] + ' | ' + traceback.format_exc().splitlines()[-2]


def main():
    shutil.rmtree(EXP, ignore_errors=True)
    os.makedirs(EXP)
    sys.path.insert(0, EXP)
    os.chdir('.')
    out = dict(identical_across_options={}, identical_to_s1_e2={}, exported_identical={},
               user_code={}, variant_changes={})
    res = {}
    for opt in OPTS:
        for v in VARS:
            g = runpy.run_path(f'user/{opt}/{v}.py')
            res[opt, v] = g['res']
            out['exported_identical'][f'{opt}/{v}'] = exported(opt, v, g['m'], g['res'])
    os.chdir('../s1')
    s1 = {v: s1c.result('e2', v) for v in VARS[:-1]}
    os.chdir('../s2')
    for v in VARS:
        out['identical_across_options'][v] = all(s1c.same(res['n1', v], res[o, v]) for o in OPTS)
        ref = s1['r1'] if v == 'r1_f' else s1[v]
        out['identical_to_s1_e2'][v] = s1c.same(res['n1', v], ref)
    for opt in OPTS:
        f = f'user/{opt}/r1.py'
        out['user_code'][opt] = dict(lines=len(s1c.code_lines(f)), tokens=s1c.tokens(f))
        out['variant_changes'][opt] = {v: s1c.changed(f, f'user/{opt}/{v}.py') for v in VARS[1:]}
    json.dump(out, open('results/measure.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
