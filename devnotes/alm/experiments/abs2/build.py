"""Build ABS-2 outside the repository: the library and the exported and compiled model.

usage: python build.py lib            compile loanlib for this interpreter  -> BUILD/lib<tag>
       python build.py model          export + mx2cy compile the model       -> BUILD/model<tag>
       python build.py export         the export alone (package abs2x)       -> BUILD/model<tag>
BUILD = $ABS2_BUILD or ~/alm_build/abs2; tag 313 or 314t (the running interpreter).
The model package is the export of a small revolving sample model; runtime.py binds the real
tape and choices on a fresh instance before any calculation.
"""
import json
import shutil
import subprocess
import sys
import time

import env

SPEC = {
    'cells_param_size': {'s': 8, 'w': 361, 'x': 6, 'j': 8, 'k': 16, 'q': 2166, 'c': 64,
                         'd': 32, 'i': 65536, 't': 4096, 'part': 2, 'a': 512,
                         ('x', 'j', 'w'): (6, 8, 361), ('j', 'w'): (8, 361),
                         ('w', 'k'): (361, 16), ('w', 'x'): (361, 6), ('k', 'x'): (16, 6),
                         ('k', 'j'): (16, 8), ('x', 'c'): (6, 64), ('c', 't'): (64, 4096)},
    'spaces': {'Data': {'cells': {'tape': {'return_type': 'object'},
                                  'new_tape': {'return_type': 'object'},
                                  'starts': {'return_type': 'object'}}},
               # a memoryview return type in Date's vtable breaks the C of its child Spaces'
               # module (__Pyx_memviewslice undeclared there): repro_memview_vtab.py
               'Path': {'spaces': {'Date': {'cells': {'wf_rows': {'return_type': 'object'}}}}}},
}

SAMPLE = '''
import sys
sys.setrecursionlimit(20_000)
from model import mx_model as base
import numpy as np
CONFIGS = [dict(), dict(method=1), dict(method=2), dict(method=3), dict(reference=1),
           dict(prepay_model=2, default_model=2), dict(prepay_model=1, default_model=1),
           dict(prepay_model=1, default_model=0, method=3)]
for kw in CONFIGS:
    m = type(base)()
    for k, v in kw.items():
        setattr(m.Behaviour, k, v)
    p = m.Path[1]
    if not kw or kw.get('reference'):
        fb = m.Book.book(1)
    p.rows(); p.receipt(0, 5); [p.mr_w(w) for w in (0, 5)]; p.ix_w(3)
    if kw.get('reference') or kw.get('prepay_model') == 2:
        l = p.Loan[2, 0]
        for u in range(1, 40):
            l.o_ni(u, 0); l.o_sp(u, 0); l.o_up(u, 0); l.o_rc(u, 0); l.o_ls(u, 0); l.o_bl(u, 0); l.o_df(u, 0)
        l.o_st(13); l.smm_row(0); l.mdr_row(); l.cum_at(); l.sev(); l.hazard(); l.last()
        d = p.Date[2]
        l = d.Loan[3, 0]
        for u in range(25, 60):
            l.o_ni(u, 1); l.o_rc(u, 2); l.dlag(u, 0); l.smm(u, 3)
        l.smm_row(1); l.mdr_row()
        b = p.Buy[2].Loan[base.Data.bought(2)[0], 0]
        for u in range(3, 40):
            b.o_ni(u, 0); b.o_bl(u, 0); b.o_rc(u, 0); b.o_st(13 if u < 5 else 14)
        b.smm_row(0); b.cum_at()
        b = d.Buy[3].Loan[base.Data.bought(3)[0], 0]
        for u in range(25, 60):
            b.o_ni(u, 1); b.o_bl(u, 0); b.o_rc(u, 2)
        b.smm_row(0); b.mdr_row()
    d = p.Date[1]
    d.vk(); d.mkt(0, 0, 3); d.purchase(2, 5); d.rows(1); d.unit(1, 2)
    w = d.View[1]
    w.pv(0, 0.0); w.pv(3, 1e-4); [w.cash(u, j) for u in range(361) for j in range(4)]
for c in range(1, 7):
    base.Data.bought(c); base.Data.weight(c, base.Data.bought(c)[0]); base.Data.flat(c, base.Data.bought(c)[0])
for t in range(5):
    [f(t) for f in (base.Data.ukind, base.Data.ucpn0, base.Data.umargin, base.Data.urfreq, base.Data.ufloor,
                    base.Data.ucap, base.Data.uterm, base.Data.uio, base.Data.ufico, base.Data.ultv, base.Data.usfee)]
for a in range(0, 500, 7):
    base.Behaviour.user_cpr(a); base.Behaviour.user_cdr(a)
'''

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {lib!r})
sys.path.insert(1, {here!r})
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""


def build_lib():
    out = env.BUILD / f'lib{env.TAG}'
    subprocess.run([sys.executable, str(env.HERE / 'build_lib.py'), str(out)], check=True)


def sample_model(n=12):
    env.use_lib(True)
    import model as MD
    import pool as PL
    return MD.build_model(PL.make_pool(n, seed=3), template=PL.revolving_template(5),
                          sched=PL.purchase_schedule(6, 5))


def export_only():
    """The export as package abs2x (the runtime 'export'; 'model' would clash with model.py)."""
    out = env.BUILD / f'model{env.TAG}'
    out.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(out / 'abs2x', ignore_errors=True)
    m = sample_model()
    try:
        m.export(out / 'abs2x', locked_spaces=['Data', 'Behaviour', 'Mkt'])
    finally:
        m.close()


def build_model(n=12):
    out = env.BUILD / f'model{env.TAG}'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    t0 = time.perf_counter()
    m = sample_model(n)
    try:
        m.export(out / 'model', locked_spaces=['Data', 'Behaviour', 'Mkt'])
    finally:
        m.close()
    export_only()
    t_export = time.perf_counter() - t0
    (out / 'spec.py').write_text(repr(SPEC) + '\n')
    (out / 'sample.py').write_text(SAMPLE)
    entry = _ENTRY.format(lib=str(env.BUILD / f'lib{env.TAG}'), here=str(env.HERE))
    t1 = time.perf_counter()
    with open(out / 'compile.log', 'w') as log:
        done = subprocess.run([sys.executable, '-c', entry, 'model', '--sample', 'sample.py',
                               '--spec', 'spec.py', '--log-level', 'INFO'], cwd=out,
                              stdout=log, stderr=subprocess.STDOUT)
    info = {'tag': env.TAG, 'n_sample': n, 'export_s': t_export,
            'compile_s': time.perf_counter() - t1, 'returncode': done.returncode,
            'load': env.load()}
    (out / 'build.json').write_text(json.dumps(info, indent=1))
    print(info)
    return done.returncode


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'lib':
        build_lib()
    elif what == 'export':
        export_only()
    else:
        sys.exit(build_model())
