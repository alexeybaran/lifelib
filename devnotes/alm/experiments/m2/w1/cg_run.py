"""Driver for callgrind on the compiled W1 model: the path-and-tape table and the model set
up outside the regions; then two runs, each in two regions between client requests (cgctl):
``Run[b].value(0)`` (opening and month 0) and ``value(T - 1)`` (months 1 .. T - 1): 'first'
(b = 0: the value table filled lazily) and 'repeat' (b = 1: table hits).

usage: OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=OUT \\
           python cg_run.py TAPE
"""
import os
import sys
sys.path.insert(0, '/root/alm_build/m2/n1/cgctl')
import wenv  # noqa: F401
import nalm_w1 as nw
import cgctl  # noqa: E402
from pathlib import Path

BUILD = Path(os.environ.get('W1_BUILD', '/root/alm_build/m2/w1/cybuild'))
sys.setrecursionlimit(100000)
tape = sys.argv[1]
rec = nw.load_tape(tape)
meta = rec['meta']
path = nw.open_path(meta['run'], meta['n'])
refs, tb = nw.path_tab(path, rec)
nw.kernel()
sys.path.insert(0, str(BUILD / 'cy'))
import NW1_nomx_cy
m = NW1_nomx_cy.mx_model
nw.attach(m, refs, tb)
T = meta['T']
for b, name in ((0.0, 'first'), (1.0, 'repeat')):
    s = m.Run[b]
    cgctl.zero()
    s.value(0)
    cgctl.dump(name + '_m0')
    s.value(T - 1)
    cgctl.dump(name + '_m1')
print('done', tape)
