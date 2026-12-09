"""Export form K or C and compile it with modelx-cython.

usage: python build.py K|C OUTDIR [N_SAMPLE [N_INDEX]]
N_INDEX (form C): size the compiled instrument index for that opening book.
OUTDIR/<NAME>_nomx (exported, PathTab Reference left None: set after import), OUTDIR/cy (the
sample, the spec, the compiled package <NAME>_nomx_cy).  The sample runs run 0 on the
N_SAMPLE-instrument book (default 100) and reads every detail Cell once.
Needs PYTHONPATH with the modelx and modelx-cython forks, the N1 native build and core1/pkg
(the kernel cimports almcore.marketlib.context).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import nenv  # noqa: F401
import numpy as np
import ref
import nalm

HERE = Path(__file__).resolve().parent
B_SEQ = json.load(open(HERE / 'results' / 'b_sequence.json'))


def amounts():
    return [0.0] + list(B_SEQ)


def sample_text(form, name, n):
    return f'''import sys, threading
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{str(HERE)!r}]
import nenv, ref, nalm
import numpy as np
path, spec, S, mis, info = ref.setup({n})
refs, tb = nalm.path_arrays(path, spec, S)
from {name}_nomx import mx_model as m
nalm.attach(m, refs, tb)
s = m.Run[0]
nalm.run_months(s)
nalm.read_details(s, {form!r}, {n})
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def main(form, out, n=100, nspec=None):
    out = Path(out).resolve()
    name = 'N' + form
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm.path_arrays(path, spec, S)
    m = (nalm.build_k if form == 'K' else nalm.build_c)(refs, tb, amounts(), name=name, export=True)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / f'{name}_nomx')
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / f'{name}_nomx', cy / f'{name}_nomx')
    (cy / 'sample.py').write_text(sample_text(form, name, n))
    spec_ = nalm.spec_k() if form == 'K' else nalm.spec_c(refs, tb, nspec)
    (cy / 'spec.py').write_text(repr(spec_))
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([os.environ.get('N1_MXCY', '/home/user/alm_build/m2-mxcy'),
                                   '/home/user/alm_build/m2-modelx',
                                   os.environ['ALM_NATIVE'], '/root/alm_build/core1/pkg',
                                   str(HERE)])
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    print('modelx_cython exit', r.returncode, 'log', out / 'build.log')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100,
         int(sys.argv[4]) if len(sys.argv) > 4 else None)
