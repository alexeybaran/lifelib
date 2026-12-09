"""Driver for callgrind on the compiled W0 model (never used for bit-equality: valgrind changes
floating point).  Regions, each between a zero and a dump of the counters (cgctl):
  path        m.Path[0]: the path item (its formula: w0path.make -- path set-up, per path)
  link_path   Path[0].target0(), pay_vec(): the liability link's reads (per path)
  first_item  m.Run[0, 0.0]: the run item (its book; the path item's values copied; per run)
  first_m0    value(0): the opening and month 0
  first_m1    value(599): months 1 .. 599 (the monthly loop)
  repeat_item, repeat_m0, repeat_m1   the same for Run[0, b0] (b0 = the path's amount)

usage: OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=OUT \\
           python cg_run.py simple N FEED | tape TAPE
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, '/root/alm_build/m2/n1/cgctl')
import w0env  # noqa: F401,E402
import w0alm  # noqa: E402
import w0path  # noqa: E402
import cgctl  # noqa: E402

BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O3'))
sys.setrecursionlimit(100000)
a = sys.argv[1:]
if a[0] == 'simple':
    inputs = {0: dict(mode='simple', n=int(a[1]), liab=a[2])}
else:
    inputs = {0: dict(mode='tape', tape=a[1], liab='cap')}
w0path.kernel()
sys.path.insert(0, str(BUILD / 'cy'))
import W0_nomx_cy  # noqa: E402
m = W0_nomx_cy.mx_model
w0alm.attach(m, inputs)
cgctl.zero()
P = m.Path[0]
cgctl.dump('path')
cgctl.zero()
b0 = float(P.target0())
P.pay_vec()
cgctl.dump('link_path')
for b, name in ((0.0, 'first'), (b0, 'repeat')):
    cgctl.zero()
    s = m.Run[0, b]
    cgctl.dump(name + '_item')
    cgctl.zero()
    s.value(0)
    cgctl.dump(name + '_m0')
    cgctl.zero()
    s.value(599)
    cgctl.dump(name + '_m1')
print('done', a, s.value(599))
