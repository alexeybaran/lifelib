"""Reproducer (modelx-cython): a nested collect in a compiled model accumulates its outputs in
the export's pure-Python Accumulator, a top-level collect natively.

The same item Space twice: ``Top[i]`` collected at the top level, and ``Path[s].Loan[i]``
collected inside the Path item (nested collect). Outputs: a 'sum' dict of 361 monthly values
(the X-ABS style), or one 361-array. Compiled, 2,000 items: the nested dict form spends its time
in _mx_collect.py (_add, prepare_output); the array form or the top-level form does not.
ABS-2 measured 1.53 s -> 0.21 s per 1,000 reference loans by switching to arrays.

usage: python repro_nested_accumulate.py      (builds in BUILD/repro_nested; ~2 minutes)
"""
import shutil
import subprocess
import sys

import env

N = 2000

MODEL = '''
import numpy as np, modelx as mx
def body(sp):
    sp.np = np
    sp.new_cells('a', lambda w: (i + 1) * 0.001 * w)
    sp.new_cells('arr', lambda: np.array([a(w) for w in range(361)]))
    sp.nitems = %(n)d
    sp.new_cells('ids', lambda: tuple(range(nitems)))
def out_dict():
    return {'sum': {'x': {w: a(w) for w in range(361)}}}
def out_arr():
    return {'sum': {'x': arr()}}
m = mx.new_model('RN')
for name, out in (('TopD', out_dict), ('TopA', out_arr)):
    t = m.new_space(name, formula=lambda i: None)
    body(t)
    t.set_collect(over={'i': 'ids'}, outputs=out)
p = m.new_space('Path', formula=lambda s: None)
for name, out in (('LoanD', out_dict), ('LoanA', out_arr)):
    l = p.new_space(name, formula=lambda i: None)
    body(l)
    l.set_collect(over={'i': 'ids'}, outputs=out)
p.new_cells('nd', lambda: LoanD.collect().sum.x[360])
p.new_cells('na', lambda: float(LoanA.collect().sum.x[360]))
m.export(%(out)r)
'''

SAMPLE = '''
from rn import mx_model as m
m.TopD.nitems = m.TopA.nitems = m.Path.LoanD.nitems = m.Path.LoanA.nitems = 3
m.TopD.collect(); m.TopA.collect()
m.Path[1].nd(); m.Path[1].na()
'''

TIME = '''
import sys, time
sys.path.insert(0, %(dir)r)
from rn_cy import mx_model as base
for label, f in (('top-level, dict of 361', lambda m: m.TopD.collect().sum.x[360]),
                 ('top-level, array', lambda m: m.TopA.collect().sum.x[360]),
                 ('nested,    dict of 361', lambda m: m.Path[1].nd()),
                 ('nested,    array', lambda m: m.Path[1].na())):
    m = type(base)()
    t = time.perf_counter(); v = f(m); t = time.perf_counter() - t
    print('%%-24s %%d items: %%.3f s (%%.1f us per item)' %% (label, %(n)d, t, 1e6 * t / %(n)d))
'''

if __name__ == '__main__':
    out = env.BUILD / 'repro_nested'
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    subprocess.run([sys.executable, '-c', MODEL % {'n': N, 'out': str(out / 'rn')}], check=True)
    (out / 'sample.py').write_text(SAMPLE)
    (out / 'spec.py').write_text('{}')
    entry = ("import sys\nfrom modelx_cython.cli import entry_point_main\n"
             "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
    r = subprocess.run([sys.executable, '-c', entry, 'rn', '--sample', 'sample.py', '--spec',
                        'spec.py'], cwd=out, capture_output=True, text=True)
    print('mx2cy exit', r.returncode)
    subprocess.run([sys.executable, '-c', TIME % {'dir': str(out), 'n': N}], check=True)
