"""Reproducer (modelx-cython): a memoryview return type in a parent item Space's vtable breaks the
C of its child Space's module.

Path[s] has a Cells ``prows()`` returning a 2-D float array that its child Deal reads
element-wise, so mx2cy types it ``const double[:, :]`` (usage analysis). Path[s].Date[d].View[x]
(a grandchild module, _m_Path._m_Date) cimports Path's class; its generated C declares the
cimported vtable of _c_Path with a ``__Pyx_memviewslice`` member before that type is defined
("unknown type name '__Pyx_memviewslice'"); every vtable member after it is then missing ("has no
member named ..."). Workaround in ABS-2: ``return_type: object`` for such Cells (build.py
SPEC) and a Cells in the reading Space that copies the array once.

The small model below does NOT reproduce it (it compiles); the ABS-2 model does:
``--abs2`` builds ABS-2 as it was before the workaround (View.p reads ``D.wf_rows(x)[k, w]``
directly; no return_type override) and prints the first C errors (about 10 minutes).

usage: python repro_memview_vtab.py [--workaround | --abs2]   (builds in BUILD/repro_memview)
"""
import shutil
import subprocess
import sys

import numpy as np

import env


def build():
    import modelx as mx
    m = mx.new_model('RM')
    p = m.new_space('Path', formula=lambda s: None)
    p.np = np
    p.new_cells('x0', lambda: float(s))
    p.new_cells('prows', lambda: np.ones((5, 10)) * s)     # read element-wise by Deal
    de = p.new_space('Deal')
    de.P = p
    de.new_cells('q', lambda w: float(P.prows()[1, w]))
    d = p.new_space('Date', formula=lambda d: None)
    d.np = np
    d.new_cells('v', lambda: 12 * d)
    d.new_cells('rows', lambda x: np.ones((5, 10)) * (x + v()))
    w = d.new_space('View', formula=lambda x: None)
    w.D = d
    w.new_cells('p', lambda w, k: float(D.rows(x)[k, w]))
    w.new_cells('tot', lambda: sum(p(i, 1) for i in range(10)) + D.v())
    b = d.new_space('Buy', formula=lambda c: None)       # a child with a child of its own
    bl = b.new_space('Loan', formula=lambda t: None)
    bl.D = d
    bl.new_cells('y', lambda: D.v() + c + t)
    return m


SAMPLE = ("from model import mx_model as m\nm.Path[1].Date[2].View[3].tot()\nm.Path[1].Deal.q(3)\n"
          "m.Path[1].Date[2].Buy[1].Loan[2].y()\n")

def build_abs2():
    env.use_lib(True)
    import copy
    import build as B
    import model as MD
    import pool as PL
    m = MD.build_model(PL.make_pool(12, seed=3), template=PL.revolving_template(5),
                       sched=PL.purchase_schedule(6, 5))
    m.Path.Date.View.p.formula = lambda w, k: float(D.wf_rows(x)[k, w])
    spec = copy.deepcopy(B.SPEC)
    del spec['spaces']['Path']
    return m, B.SAMPLE, spec


if __name__ == '__main__':
    out = env.BUILD / 'repro_memview'
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    if '--abs2' in sys.argv:
        m, SAMPLE, spec = build_abs2()
        m.export(out / 'model')
        (out / 'sample.py').write_text(SAMPLE)
        (out / 'spec.py').write_text(repr(spec))
        entry = ("import sys\nsys.setrecursionlimit(20000)\nsys.path.insert(0, %r)\n"
                 "from modelx_cython.cli import entry_point_main\n"
                 "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n" % str(env.HERE))
        r = subprocess.run([sys.executable, '-c', entry, 'model', '--sample', 'sample.py',
                            '--spec', 'spec.py'], cwd=out, capture_output=True, text=True)
        errs = [x for x in (r.stdout + r.stderr).splitlines() if 'error:' in x]
        print('ABS-2 without the workaround: mx2cy exit', r.returncode, '; first C errors:')
        print('\n'.join(errs[:6]))
        sys.exit()
    m = build()
    print('live:', m.Path[1].Date[2].View[3].tot())
    m.export(out / 'model')
    (out / 'sample.py').write_text(SAMPLE)
    spec = {}
    if '--workaround' in sys.argv:
        spec = {'spaces': {'Path': {'cells': {'prows': {'return_type': 'object'}}}}}
    (out / 'spec.py').write_text(repr(spec))
    entry = ("import sys\nfrom modelx_cython.cli import entry_point_main\n"
             "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
    r = subprocess.run([sys.executable, '-c', entry, 'model', '--sample', 'sample.py', '--spec',
                        'spec.py'], cwd=out, capture_output=True, text=True)
    errs = [x for x in (r.stdout + r.stderr).splitlines() if 'error:' in x]
    print('mx2cy exit', r.returncode, '; first C errors:')
    print('\n'.join(errs[:4]))
