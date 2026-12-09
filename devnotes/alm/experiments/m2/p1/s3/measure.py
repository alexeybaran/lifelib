"""Arrangements (i) bases and (ii) copy: identical numbers (to each other, to S1's E2, to S2's
N3), exported identical, user lines and tokens, lines changed.  Run from this directory:
PYTHONPATH=.:../s2:../s1:../s1/user python measure.py -> results/measure.json"""
import importlib
import json
import os
import runpy
import shutil
import sys

import modelx as mx

import compare as s1c

OPTS = ('bases', 'copy')
VARS = ('r1', 'r1_a', 'r1_b', 'r1_c', 'r1_d', 'r1_f')
EXP = 'results/_export'


def exported(name, model, space, ref):
    try:
        mx.export_model(model, os.path.join(EXP, name))
        sp = getattr(importlib.import_module(name).mx_model, space)
        refs = ref if isinstance(ref, list) else [ref]
        return bool(s1c.same([sp[p].result() for p in range(len(refs))], refs))
    except Exception as e:
        return f'{type(e).__name__}: {e}'[:300]


def main():
    shutil.rmtree(EXP, ignore_errors=True)
    os.makedirs(EXP)
    sys.path.insert(0, EXP)
    out = dict(identical_across={}, identical_to_s1_e2={}, identical_to_s2_n3={},
               exported_identical={}, user_code={}, variant_changes={})
    res = {}
    for o in OPTS:
        for v in VARS + (('r1_c_beside',) if o == 'copy' else ()):
            g = runpy.run_path(f'user/{o}/{v}.py')
            res[o, v] = g['res']
            out['exported_identical'][f'{o}/{v}'] = exported(f'{o}_{v}_nomx', g['m'], 'R1', g['res'])
            if v == 'r1_c_beside':
                out['exported_identical']['copy/r1_c_beside (R1c)'] = exported(
                    'copy_r1_c_beside2_nomx', g['m'], 'R1c', g['res_c'])
                out['identical_across']['r1_c_beside: R1c equals r1_c'] = s1c.same(g['res_c'], res['copy', 'r1_c'])
    os.chdir('../s1')
    s1 = {v: s1c.result('e2', v) for v in VARS[:-1]}
    os.chdir('../s2')
    s2 = {v: runpy.run_path(f'user/n3/{v}.py')['res'] for v in VARS}
    os.chdir('../s3')
    for v in VARS:
        out['identical_across'][v] = s1c.same(res['bases', v], res['copy', v])
        out['identical_to_s1_e2'][v] = s1c.same(res['bases', v], s1['r1' if v == 'r1_f' else v])
        out['identical_to_s2_n3'][v] = s1c.same(res['bases', v], s2[v])
    for o in OPTS:
        f = f'user/{o}/r1.py'
        out['user_code'][o] = dict(lines=len(s1c.code_lines(f)), tokens=s1c.tokens(f))
        vs = VARS[1:] + (('r1_c_beside',) if o == 'copy' else ())
        out['variant_changes'][o] = {v: s1c.changed(f, f'user/{o}/{v}.py') for v in vs}
    json.dump(out, open('results/measure.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
