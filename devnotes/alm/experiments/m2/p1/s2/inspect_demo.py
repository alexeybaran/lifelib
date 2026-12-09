"""Inspection in N1, N2, N3 after R1 (and the funding Cells of r1_f).  -> results/inspect.txt
Run from this directory: PYTHONPATH=.:../s1:../s1/user python inspect_demo.py"""
import contextlib
import io
import runpy

import numpy as np

np.set_printoptions(precision=2, linewidth=100, threshold=12)
S = {'n1': 'R1[0]', 'n2': 'Run[0]', 'n3': 'm.Run[0]'}
buf = io.StringIO()
for opt, sp in S.items():
    ns = runpy.run_path(f'user/{opt}/r1.py')
    print(f'===== {opt}', file=buf)
    for e in (f'{sp}.result()["cash"][137]',
              f'{sp}.result()["value_by"][137], {sp}.result()["labels"]["value_by"]',
              f'{sp}.state(600).last_decision',
              f'{sp}.month(85).cash, {sp}.month(85).floor',
              f'core.prorata_funding({sp}.month(85))[:6]' if opt != 'n1' else
              f'R1[0].core.prorata_funding({sp}.month(85))[:6]'):
        print(f'>>> {e}', file=buf)
        with contextlib.redirect_stdout(buf):
            print(repr(eval(e, ns)))
ns = runpy.run_path('user/n3/r1_f.py')
print('===== n3, funding as Cells (r1_f)', file=buf)
for e in ('m.Run[0].need(85), m.Run[0].net(85), m.Run[0].s(85)', 'm.Run[0].s.precedents(85)'):
    print(f'>>> {e}', file=buf)
    print(repr(eval(e, ns)), file=buf)
open('results/inspect.txt', 'w').write(buf.getvalue())
print(buf.getvalue())
