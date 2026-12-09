"""N3: export form K linked (nlink.build_kl) and compile it with modelx-cython against the compiled
liability package, which is read, never written (sha256 of its files before and after).

usage: python build_asset.py OUTDIR [--edit] [--cc clangO0|O3]
OUTDIR/NKL_nomx (exported; ``tb`` and ``Liab.src`` None, set by nlink.attach_kl after import),
OUTDIR/cy (sample, spec, compiled package NKL_nomx_cy), OUTDIR/build.json (seconds, digests).
The sample runs run 0 on the 100-instrument book with the 14-policy SEC liabilities of
$N3_LIAB, reads every detail Cell, the Liab Cells and liab(t).
--edit: the edited model (one formula changed: target's ``ratio * liab_pv()`` written
``liab_pv() * ratio``, the same product), to time a rebuild after an asset edit.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import nenv
import numpy as np
from nenv import ref
import nalm
import nlink

HERE = nenv.HERE
B_SEQ = json.load(open(nenv.N1 / 'results' / 'b_sequence.json'))
AMOUNTS = [0.0] * 5 + list(B_SEQ)
N = 100

SAMPLE = '''import sys, threading
_p0 = sys.path[0]
sys.setrecursionlimit(100000)
sys.path[:0] = [{here!r}]
import nenv, nalm, nlink
from nenv import ref
path, spec, S, mis, info = ref.setup({n})
refs, tb = nalm.path_arrays(path, spec, S)
L = nlink.load_sec({liab!r}, {book!r})
from NKL_nomx import mx_model as m
nlink.attach_kl(m, refs, tb, L.Valuation, {amounts!r})
m.Liab.pv()
for t in range(600):
    m.Liab.cf(t)
s = m.Run[0]
nalm.run_months(s)
nalm.read_details(s, 'K', {n})
s.liab_pv()
for t in range(600):
    s.liab(t)
sys.path.remove(_p0)
sys.path.insert(0, _p0)
'''


def digest(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}


def main(out, edit, cc):
    out = Path(out).resolve()
    liab = nenv.LIAB_BUILD
    before = digest(liab)
    t0 = time.perf_counter()
    path, spec, S, mis, info = ref.setup(N)
    refs, tb = nalm.path_arrays(path, spec, S)
    t1 = time.perf_counter()
    m = nlink.build_kl(refs, tb, AMOUNTS, None, export=True)
    if edit:
        m.Run.target.formula = 'def target():\n    return amounts[r] if amounts[r] > 0 else liab_pv() * ratio\n'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    m.export(out / 'NKL_nomx')
    m.close()
    cy = out / 'cy'
    cy.mkdir()
    shutil.copytree(out / 'NKL_nomx', cy / 'NKL_nomx')
    (cy / 'sample.py').write_text(SAMPLE.format(here=str(HERE), n=N, liab=str(liab),
                                                book=str(nenv.BOOKS[14]), amounts=AMOUNTS))
    (cy / 'spec.py').write_text(repr(nlink.spec_kl()))
    t2 = time.perf_counter()
    env_ = dict(os.environ)
    env_['PYTHONPATH'] = ':'.join([nenv.MXCY, nenv.MODELX, os.environ['ALM_NATIVE'],
                                   '/root/alm_build/core1/pkg', str(HERE)])
    env_.pop('CFLAGS', None)
    env_.pop('CC', None)
    if cc == 'clangO0':
        import sysconfig
        env_['CFLAGS'] = sysconfig.get_config_var('CFLAGS') + ' -O0'
        env_['CC'] = 'clang -pthread'
    with open(out / 'build.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'modelx_cython', 'NKL_nomx', '--jobs', '2'],
                           cwd=cy, env=env_, stdout=log, stderr=subprocess.STDOUT)
    t3 = time.perf_counter()
    after = digest(liab)
    rec = dict(returncode=r.returncode, edit=edit, cc=cc, liab=str(liab),
               seconds=dict(path_arrays=t1 - t0, export=t2 - t1, compile=t3 - t2,
                            build=t3 - t1),
               liability_files=len(before), liability_unchanged=before == after,
               c_lines={p.name: sum(1 for _ in open(p, 'rb'))
                        for p in (cy / 'NKL_nomx_cy').glob('*.c')})
    (out / 'build.json').write_text(json.dumps(rec, indent=1))
    print(json.dumps(rec))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], '--edit' in a, a[a.index('--cc') + 1] if '--cc' in a else 'O3')
