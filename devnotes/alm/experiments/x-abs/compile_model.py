"""Export and compile one X-ABS representation with modelx-cython (the dv01_sec pattern).

usage: python compile_model.py {a,b,c} [N_SAMPLE]

Writes BUILD/<rep><tag>/: model/ (export of an N_SAMPLE-loan snapshot used by the sample),
spec.py, sample.py, compile.log (mx2cy --log-level INFO), model_cy/ (compiled), build.json.
The interpreter running this script is the one compiled for (3.13 or 3.14t).
"""
import json
import shutil
import subprocess
import sys
import time

import env

env.use_kernel(True)
import absmodel as MD       # noqa: E402
import pool as L            # noqa: E402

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

COMMON = {
    'Data': {'cells_param_size': {'i': 65536}},
    'Views': {'cells_param_size': {'view': 1024, ('s', 'd', 'sh'): ((0, 8), (0, 32), (-1, 8))}},
    'Pool': {'cells_param_size': {('view', 'c'): (1024, 64), ('s', 'd'): (8, 32)}},
    'Val': {'cells_param_size': {('s', 'd', 'j'): (8, 32, 8), ('s', 'd', 'j', 'k'): (8, 32, 8, 8),
                                 ('s', 'j', 'w'): (8, 8, 361), ('s', 'd'): (8, 32)}},
    # dense, not the native hash store: on free-threaded Python a hash-cache hit takes a lock,
    # and every loan-month reads Mkt.mr / Mkt.idx (X-ABS finding; results/gdb_workers_hashcache.txt)
    'Mkt': {'cells_param_size': {('view', 'w'): (1024, 361), 's': 8}, 'max_dense_entries': 400000},
    'WF': {'cells_param_size': {'w': 361, ('w', 'j'): (361, 8), ('w', 'k'): (361, 8), 'j': 8,
                                ('k', 'j'): (8, 8)}},
}
# Model level: every Space's path (s) and view arguments; per Space below. A cache the spec does
# not size is sized from the sample (40 loans), and a larger pool then raises IndexError.
TOP = {'s': 8, 'view': 1024}
SPECS = {
    'a': {'cells_param_size': TOP, 'spaces': dict(COMMON, Loan={'cells_param_size': {'w': 361, 'k': 16, 'q': 270}},
                         NewLoan={'cells_param_size': {'w': 361, 'k': 16, 'q': 270}},
                         LoanV={'cells_param_size': {'w': 361, 'k': 16, 'q': 2166, 'x': 8,
                                                     ('w', 'x'): (361, 8)}},
                         TData={'cells_param_size': {'i': 4096}},
                         Hist={'cells_param_size': {('s', 'd'): (8, 32)}},
                         NHist={'cells_param_size': {('s', 'c', 'd'): (8, 64, 32), ('s', 'c'): (8, 64)}})},
    'b': {'cells_param_size': TOP, 'spaces': dict(COMMON)},
    'c': {'cells_param_size': TOP, 'spaces': dict(COMMON, Kern={'cells_param_size': {('s', 'd'): (8, 32)}})},
}
LOCKED = {'a': ['Data', 'TData', 'Views', 'Mkt', 'Hist', 'NHist'], 'b': ['Views', 'Mkt', 'VHist', 'NVHist'], 'c': []}

SAMPLE = """
import sys
sys.setrecursionlimit(20_000)
from model import mx_model as m
vpp, s = {vpp}, 1
m.Pool.rows(s * vpp)
fb = m.Val.flowbook(s)                      # every date, base + 5 key rates + spread, all tranches
for d in (0, 5):
    for sh in (-1, 0, 4):
        v = m.Views.of(s, d, sh)
        w = m.WF[v]
        [w.cash(u, j) for u in range(361) for j in range(4)]
        [w.residual(u) for u in range(361)]
        w.pv(0, 0.0); w.pv(3, 1e-4)
w = m.WF[s * vpp]
[w.cash(u, j) for u in range(361) for j in range(4)]
[w.residual(u) for u in range(361)]
[m.Pool.purchase(m.Views.of(s, 0, 0), c) for c in range(1, 7)]
for name in ('path', 'loc', 'is_actual', 'date', 'shock', 'vdate', 'actual'):
    getattr(m.Views, name)(vpp + 7)
m.Mkt.ldf(vpp + 7, 30)
{extra}
"""
EXTRA = {
    'a': """
l = m.Loan[3, s * vpp]
for u in range(1, 40):
    l.o_ni(u); l.o_pr(u); l.o_rc(u); l.o_ls(u); l.o_bl(u); l.smm(u); l.mdr(u); l.cum(u); l.rate(u)
l.o_st(13); l.last(); l.sev(); l.hazard()
l = m.Loan[5, m.Views.of(s, 5, 2)]
for u in range(61, 100):
    l.o_ni(u); l.o_rc(u); l.dlag(u)
m.Hist.date_state(s, 2)
l = m.NewLoan[2, 3, s * vpp]
for u in range(4, 40):
    l.o_ni(u); l.o_pr(u); l.o_rc(u); l.o_ls(u); l.o_bl(u); l.smm(u); l.mdr(u); l.cum(u); l.rate(u)
l.o_st(13); l.last(); l.sev(); l.hazard(); l.cpn0()
l = m.NewLoan[1, 2, m.Views.of(s, 5, 2)]
for u in range(61, 100):
    l.o_ni(u); l.o_rc(u); l.dlag(u)
m.NHist.date_state(s, 3, 2)
m.Pool.rows_date(s, 5)
m.Pool.rows_date(s, 0)
l = m.LoanV[4, s, 5]
for u in range(61, 100):
    l.o_ni(u + 361); l.o_rc(u); l.smm(u, 2); l.mdr(u); l.cum(u, 3); l.rate(u, 1); l.dlag(u, 0)
""",
    'b': "m.VHist.states(s)\nm.NVHist.states(s)\n",
    'c': "m.Kern.pool()\nm.Kern.run_date(s, 5)\n",
}


def main(rep, n=40):
    tag = env.TAG
    out = env.BUILD / f'{rep}{tag}'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    t0 = time.perf_counter()
    model = MD.build_model(rep, L.make_pool(n, seed=3), template=L.revolving_template(4), revolve=6)
    try:
        model.export(out / 'model', locked_spaces=LOCKED[rep])
    finally:
        model.close()
    t_export = time.perf_counter() - t0
    (out / 'spec.py').write_text(repr(SPECS[rep]) + '\n')
    (out / 'sample.py').write_text(SAMPLE.format(vpp=MD.P.VIEWS_PER_PATH, extra=EXTRA[rep]))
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
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40))
