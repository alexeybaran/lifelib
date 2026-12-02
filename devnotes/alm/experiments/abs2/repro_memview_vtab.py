"""Reproducer (modelx-cython): a memoryview return type in a parent item Space's vtable breaks the
C of its child Space's module.

In ABS-2, Path[s] has a zero-argument Cells ``wf_rows()`` returning a 2-D float array that
its child Deal reads element-wise, so mx2cy types it ``const double[:, :]`` and caches it in a
memoryview field ``_v_wf_rows`` of the _c_Path object struct. The grandchild module
_m_Path._m_Date (View, Loan, Buy) cimports _c_Path's struct, and its C declares that field
before ``__Pyx_memviewslice`` is defined: "unknown type name '__Pyx_memviewslice'" (C line 3351
of the struct _c_Path), and every struct / vtable member after it is then missing ("has no
member named 'live'"). Workaround in ABS-2: ``return_type: object`` for Date.wf_rows (build.py
SPEC) plus a Cells View.rows() copying it, so that the grandchild module uses a memoryview of
its own and defines the type.

The small model in build() below compiles (it does NOT reproduce the failure, with or without
--workaround); ``--abs2`` builds ABS-2 as it was before the workaround (View.p reads
``D.wf_rows(x)[k, w]``; no return_type override) and prints the first C errors (about 10
minutes; output kept in results/repro_memview_vtab.txt).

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
    w = d.new_space('View', formula=lambda x: None)
    w.D, w.P = d, p
    w.new_cells('p', lambda w, k: P.x0() + w + k)          # scalars only: no memoryview here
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
    # as the usage analysis types ABS-2's Path.wf_rows (here forced, the toy is too small)
    spec = {'spaces': {'Path': {'cells': {'prows': {'return_type': 'memoryview'}}}}}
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
