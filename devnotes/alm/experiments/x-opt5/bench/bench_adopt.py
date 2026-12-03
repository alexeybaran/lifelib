"""Time spent adopting expressions into the problem while the standard mandate is built
(PuLP 4 spelling: variables created on the problem), with the skip of ``Model.adopt`` for the
problem's own expressions ('after') and with every expression walked as before ('before'),
alternating, fresh decision data per build.

    python bench_adopt.py N M builds
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE)]
from almopt import decision as dc, xmandate as xn          # noqa: E402
from almopt.model import Model                              # noqa: E402

N, M, K = (int(a) for a in sys.argv[1:4])
inst = dc.Instance(N, M)
lt, mk = inst.target(), inst.mkt()
ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
st = inst.state()
md = xn.default_mandate()
after = Model.adopt


def before(self, e):                       # the walk of every expression (no skip)
    if e is None:
        return
    for p in e.parts.values():
        if p.ix is not None and self.spaces.get(p.ix.space) is not p.ix:
            self.register(p.ix)
        for t in p.terms:
            b = t.blk
            if self.blocks.get(b.name) is not b:
                self._adopt_block(b)


acc = {'before': [0.0, 0, 0], 'after': [0.0, 0, 0]}
build = {'before': [], 'after': []}
for r in range(K):
    for lab in (('before', 'after') if r % 2 else ('after', 'before')):
        f = before if lab == 'before' else after

        def timed(self, e, f=f, a=acc[lab]):
            t = time.perf_counter()
            out = f(self, e)
            a[0] += time.perf_counter() - t
            a[1] += 1
            a[2] += f is after and e is not None and e.m is self
            return out
        Model.adopt = timed
        D = xn.decision_data(md.params, st, ca, lt, mk)
        t = time.perf_counter()
        md.build(D)
        build[lab].append(time.perf_counter() - t)
Model.adopt = after
for lab in ('before', 'after'):
    a = acc[lab]
    print(f'{N}/{M} {lab:6s}: adoption calls per build {a[1] / K:.0f} (skipped {a[2] / K:.0f}), '
          f'time in adoption {1e3 * a[0] / K:.3f} ms, build median {1e3 * np.median(build[lab]):.3f} ms')
