"""Export form K, C or K+ (``w6alm.build``) and compile it with modelx-cython.

usage: python build.py FORM OUTDIR [N_SAMPLE [NUMAX]]
OUTDIR/W6<FORM>_nomx (exported; PathTab Reference None, set by w6alm.attach after import),
OUTDIR/cy (sample, spec, compiled package W6<FORM>_nomx_cy).  The sample runs Run[0.0] on the
N_SAMPLE-instrument book (default 100), months in order, and reads every detail Cell.  NUMAX:
declared maximum of the instrument index (default 5,441: one build for 100 and 5,000).
Compiler: modelx-cython from W6_MXCY (default N1's worktree with c2), kernels from ALM_NATIVE.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import nenv  # noqa: F401
import ref
import w6alm

HERE = Path(__file__).resolve().parent


def sample_text(form, n):
    extra = ''
    if form == 'KP':
        extra = f'''
for t in (0, 11, 137, 599):
    for i in range(s.nopen + s.nq(t)):
        s.units(i, t); s.trade(i, t); s.value_d(i, t); s.units_k(i, t)
        [s.receipt(i, k, t) for k in range(2)]
'''
    return f'''import sys, threading
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{str(HERE)!r}]
import nenv, ref, w6alm
import numpy as np
path, spec, S, mis, info = ref.setup({n})
refs, tb = w6alm.path_arrays(path, spec, S)
w6alm.fill(tb, 1)
from W6{form}_nomx import mx_model as m
w6alm.attach(m, refs, tb)
s = m.Run[0.0]
w6alm.run_months(s)
t = 137
[s.class_value(g, t) for g in range(9)]
[s.units(i, t) for i in (0, 1, {n}, {n} + 1)]
[s.value_i(i, t) for i in (0, {n})]
[s.trade_i(i, 11) for i in (0, {n})]
s.sold(t); s.sold(30)
[s.buy_x(g, 11) for g in range(9)]
{extra}
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def main(form, out, n=100, numax=5441):
    out = Path(out).resolve()
    name = 'W6' + form
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = w6alm.path_arrays(path, spec, S)
    m = w6alm.build(form, refs, tb, name=name, export=True)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / f'{name}_nomx')
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / f'{name}_nomx', cy / f'{name}_nomx')
    (cy / 'sample.py').write_text(sample_text(form, n))
    (cy / 'spec.py').write_text(repr(w6alm.spec(form, numax)))
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([nenv.MXCY, '/home/user/alm_build/m2-modelx',
                                   os.environ['ALM_NATIVE'], '/root/alm_build/core1/pkg',
                                   str(HERE)])
    a = time.perf_counter()
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    print(form, 'modelx_cython exit', r.returncode, 'seconds', round(time.perf_counter() - a, 1),
          'log', out / 'build.log')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100,
         int(sys.argv[4]) if len(sys.argv) > 4 else 5441)
