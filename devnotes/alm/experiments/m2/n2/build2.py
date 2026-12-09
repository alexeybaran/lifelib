"""Export form K2 (nform_k2) and compile it with modelx-cython.

usage: python build2.py OUTDIR [N_SAMPLE]
OUTDIR/NK2_nomx (exported, PathTab Reference None: set by nalm2.attach after import),
OUTDIR/cy (sample, spec, the compiled package NK2_nomx_cy).  The sample runs Run[0.0] and one
other amount on the N_SAMPLE-instrument book (default 100) and reads every detail Cell once.
Compiler: modelx-cython from N1_MXCY (default the alm/m2-n1 worktree, with the guard change c2).
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import nenv  # noqa: F401
import ref
import nalm2

HERE = Path(__file__).resolve().parent


def sample_text(n):
    return f'''import sys, threading
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{str(HERE)!r}]
import nenv, ref, nalm2
import numpy as np
path, spec, S, mis, info = ref.setup({n})
refs, tb = nalm2.path_arrays(path, spec, S)
from NK2_nomx import mx_model as m
nalm2.attach(m, refs, tb)
for b in (0.0, 550000.0):
    s = m.Run[b]
    nalm2.run_months(s)
t = 137
[s.cash(k, t) for k in range(2)]
[s.class_value(g, t) for g in range(9)]
[s.units(i, t) for i in (0, 1, {n}, {n} + 1)]
[s.value_i(i, t) for i in (0, {n})]
[s.trade_i(i, 11) for i in (0, {n})]
s.sold(t)
[s.buy_x(g, 11) for g in range(9)]
s.cohorts(t)
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def main(out, n=100):
    out = Path(out).resolve()
    name = 'NK2'
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm2.path_arrays(path, spec, S)
    m = nalm2.build(refs, tb, name=name, export=True)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / f'{name}_nomx')
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / f'{name}_nomx', cy / f'{name}_nomx')
    (cy / 'sample.py').write_text(sample_text(n))
    (cy / 'spec.py').write_text(repr(nalm2.spec()))
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([os.environ.get('N1_MXCY', '/home/user/alm_build/m2-n1-mxcy'),
                                   '/home/user/alm_build/m2-modelx',
                                   os.environ['ALM_NATIVE'], '/root/alm_build/core1/pkg',
                                   str(HERE)])
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    print('modelx_cython exit', r.returncode, 'log', out / 'build.log')


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100)
