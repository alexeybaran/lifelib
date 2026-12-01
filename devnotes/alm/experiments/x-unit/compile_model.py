"""Export and compile one X-UNIT representation with modelx-cython (the dv01_sec pattern).

usage: python compile_model.py {a,b,c} [N]

Writes BUILD/<rep><tag>/: model/ (export, N-instrument snapshot used by the sample), spec.py,
sample.py, compile.log (mx2cy --log-level INFO), model_cy/ (compiled), build.json (seconds).
The interpreter running this script is the one compiled for (3.13 or 3.14t).
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import env
import book as B

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {here!r})
sys.path.insert(0, {kern!r})
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SPECS = {
    'a': {'spaces': {'Assets': {'cells_param_size': {'d': 50, 'c': 50, 'e': 50}}}},
    'b': {'spaces': {
        'Data': {'cells_param_size': {'i': 65536}},
        'Market': {'cells_param_size': {('t', 'j'): (600, 31), 'j': 31, 'mm': 1000, 'd': 50}},
        'Bond': {'cells_param_size': {'k': 100, 'd': 50, 'm': 600, 'q': 700, 'j': 14,
                                      ('d', 'k'): (50, 100), ('d', 'j'): (50, 14)}},
        'Val': {'cells_param_size': {'k': 100, 'd': 50, 'm': 600, 'q': 700, 'j': 14,
                                     ('d', 'k'): (50, 100), ('d', 'j'): (50, 14)}},
        'Book': {'cells_param_size': {'part': 4}}}},
    'c': {'spaces': {'Arr': {'cells_param_size': {'m': 600, 'd': 50, 'j': 14, 'c': 50, 'e': 50,
                                                  ('d', 'j'): (50, 14), ('c', 'd'): (50, 50)}}}},
}

LOCKED = {'a': [], 'b': ['Data', 'Market'], 'c': []}

SAMPLES = {
    'b': """
import sys
sys.setrecursionlimit(20_000)
from model import mx_model
book, val = mx_model.Book, mx_model.Val
for part in (0, 1, 2, 3):
    book.outputs(part)
    book.outputs_rows(part)
rows = val.rows
for e in (0, 10, 25, 49):
    val.collect(e)
val.rows = tuple(rows[::2])
val.collect(25)
val.rows = rows
b = mx_model.Bond[3]
b.value(10); b.risk(10, 4); b.receipt(30)
""",
    'a': """
from model import mx_model
a = mx_model.Assets
a.R(); a.V(); a.K(); a.R_all(); a.VK()
for e in (0, 25):
    a.cohort_vk(0, e)
    a.cohort_vk(1, e)
    a.vk_at(e)
a.cohort_R(0); a.cohort_R(3)
""",
    'c': """
from model import mx_model
a = mx_model.Arr
a.R(); a.V(); a.K()
for e in (0, 25):
    a.vk_at(e)
    a.cohort_vk(0, e)
    a.cohort_vk(1, e)
""",
}


def main(rep, n=100):
    tag = env.TAG
    out = env.BUILD / f'{rep}{tag}'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    t0 = time.perf_counter()
    mod = __import__(f'model_{rep}')
    model = mod.build_model(B.make_contracts(n), B.market())
    try:
        model.export(out / 'model', locked_spaces=LOCKED[rep])
    finally:
        model.close()
    t_export = time.perf_counter() - t0
    (out / 'spec.py').write_text(repr(SPECS[rep]) + '\n')
    (out / 'sample.py').write_text(SAMPLES[rep])
    entry = _ENTRY.format(here=str(env.HERE), kern=str(env.BUILD / f'kern{tag}'))
    t1 = time.perf_counter()
    with open(out / 'compile.log', 'w') as log:
        done = subprocess.run([sys.executable, '-c', entry, 'model', '--sample', 'sample.py',
                               '--spec', 'spec.py', '--log-level', 'INFO'], cwd=out,
                              stdout=log, stderr=subprocess.STDOUT)
    t_compile = time.perf_counter() - t1
    info = {'rep': rep, 'tag': tag, 'n_sample': n, 'export_s': t_export, 'compile_s': t_compile,
            'returncode': done.returncode, 'load': env.load()}
    (out / 'build.json').write_text(json.dumps(info, indent=1))
    print(info)
    return done.returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100))
