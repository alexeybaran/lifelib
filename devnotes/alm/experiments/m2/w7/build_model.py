"""Export a W6 form (K, C or KP) and compile it with modelx-cython against the INSTALLED kernel
wheels (``cenv``: almcore, nkern, k17 and modelx from site-packages), as W6's ``build.py`` does
against its kernel build directory.

usage: PYTHON build_model.py FORM OUTDIR [N_SAMPLE [NUMAX]]
  PYTHON   the build venv (/root/alm_build/m2/w7/venv-build/bin/python): kernels, modelx, Cython
           installed; modelx-cython from W7_MXCY (default the W7 worktree) on PYTHONPATH
OUTDIR/W6<FORM>_nomx (exported), OUTDIR/cy (sample, spec, compiled package W6<FORM>_nomx_cy),
OUTDIR/build.log.  The compiled package records, in ``_w7_kernels.json``, the nkern version and
ABI stamp (``nkern._abi``) it was compiled against.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cenv  # noqa: F401
import ref
import w6alm
import build as w6build          # W6's build.py: sample_text

HERE = Path(__file__).resolve().parent
MXCY = os.environ.get('W7_MXCY', '/home/user/alm_build/m2-w7-mxcy')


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
    sample = w6build.sample_text(form, n).replace('import nenv, ref, w6alm', 'import cenv, ref, w6alm')
    sample = sample.replace(f'sys.path[:0] = [{str(w6build.HERE)!r}]', f'sys.path[:0] = [{str(HERE)!r}]')
    (cy / 'sample.py').write_text(sample)
    (cy / 'spec.py').write_text(repr(w6alm.spec(form, numax)))
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([MXCY, str(HERE)])
    a = time.perf_counter()
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', f'{name}_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    sec = time.perf_counter() - a
    import nkern._abi as abi
    pkg = cy / f'{name}_nomx_cy'
    if pkg.is_dir():
        (pkg / '_w7_kernels.json').write_text(json.dumps(dict(nkern=abi.VERSION, abi=abi.ABI,
                                                              variant=abi.VARIANT), indent=1))
    print(form, 'modelx_cython exit', r.returncode, 'seconds', round(sec, 1), 'log', out / 'build.log')
    return r.returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100,
                  int(sys.argv[4]) if len(sys.argv) > 4 else 5441))
