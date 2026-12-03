"""Speed guard: one cold decision with the PuLP surface may not be more than 5% slower than
with X-OPT4's surface (ref/almopt_xopt4), measured back to back in one process on the same
inputs, alternating, min of several repeats (the min is the least noisy statistic on a shared
machine); up to three attempts, since this VM's speed drifts within seconds.  Also checks that both layers build the same LP (rows, columns, non-zeros) and that
HiGHS takes the same number of iterations.  Set ALMOPT_SKIP_SPEED=1 to skip (e.g. under
coverage, which slows the new layer only)."""
import os
import sys
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'ref')]

pytestmark = pytest.mark.skipif(os.environ.get('ALMOPT_SKIP_SPEED') == '1' or
                                'coverage' in sys.modules, reason='timing under coverage')


@pytest.mark.parametrize('N,M,k0,reps', [(5000, 1000, 0, 15), (10000, 10000, 0, 5),
                                         (10000, 10000, 300, 7)])
def test_new_layer_not_slower_than_xopt4(N, M, k0, reps):
    from almopt import decision as dc, xmandate as xn
    from almopt_xopt4 import xmandate as xo
    inst = dc.Instance(N, M)
    lt, mk = inst.target(), inst.mkt()
    ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
    st = inst.state()
    mn, mo = xn.default_mandate(), xo.default_mandate()
    run = {'new': lambda: xn.decide(mn, st, ca, lt, mk, pricing=k0),
           'xopt4': lambda: xo.decide(mo, st, ca, lt, mk, pricing=k0)}
    plans = {k: f() for k, f in run.items()}                  # warm-up
    a, b = plans['new'].diagnostics, plans['xopt4'].diagnostics
    assert (a['rows'], a['cols'], a['nnz']) == (b['rows'], b['cols'], b['nnz'])
    assert abs(a['iters']['simplex'] - b['iters']['simplex']) <= max(5, 0.05 * b['iters']['simplex'])
    # the VM's speed drifts within seconds: a real regression shows in every attempt
    for attempt in range(3):
        ts = {'new': [], 'xopt4': []}
        for i in range(reps):
            for k in (('new', 'xopt4') if i % 2 == 0 else ('xopt4', 'new')):
                t = time.perf_counter()
                run[k]()
                ts[k].append(time.perf_counter() - t)
        ratio = min(ts['new']) / min(ts['xopt4'])
        print(f'{N}/{M} k0={k0}: new {1e3 * min(ts["new"]):.1f} ms, xopt4 '
              f'{1e3 * min(ts["xopt4"]):.1f} ms, ratio {ratio:.3f}')
        if ratio <= 1.05:
            break
    assert ratio <= 1.05, (ratio, np.round(1e3 * np.array(ts['new']), 1),
                           np.round(1e3 * np.array(ts['xopt4']), 1))

