"""Can each style's R1 model be exported with mx.export_model as it stands, and does the export
give the same numbers?  (Plan 2a: the assembly as an exported Python package.)  Light: one run
each.  Run from this directory: PYTHONPATH=.:user python export_try.py -> results/export.json"""
import importlib
import json
import os
import runpy
import shutil
import sys
import traceback

import modelx as mx
import numpy as np

import lib_e3

OUT = 'results/_export_r1'


def attempt(name, model, space, ref):
    try:
        mx.export_model(model, os.path.join(OUT, name))
        sys.path.insert(0, OUT)
        pkg = importlib.import_module(name)
        sp = getattr(pkg.mx_model, space)
        if isinstance(ref, list):
            r = [sp[p].result() for p in range(len(ref))]
        else:
            r, ref = [sp.result()], [ref]
        same = all(np.array_equal(x[k], y[k]) for x, y in zip(r, ref) for k in y)
        return dict(exported=True, identical=bool(same))
    except Exception as e:
        tb = traceback.format_exc().strip().splitlines()
        return dict(exported=False, error=f'{type(e).__name__}: {e}'[:400], last=tb[-3:])


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    out = {}
    for v in ('r1', 'r1_a', 'r1_c', 'r1_d'):
        g = runpy.run_path(f'user/e1/{v}.py')
        out[f'e1/{v}'] = attempt(f'e1_{v}_nomx', g['m'], 'R1', g['res'])
        g = runpy.run_path(f'user/e2/{v}.py')
        out[f'e2/{v}'] = attempt(f'e2_{v}_nomx', g['m'], 'Run', g['res'])
        m = lib_e3.build(f'user/e3/{v}.toml')
        out[f'e3/{v}'] = attempt(f'e3_{v}_nomx', m, 'Run', lib_e3.run(f'user/e3/{v}.toml'))
    with open('results/export.json', 'w') as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
