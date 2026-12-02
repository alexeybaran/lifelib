"""Speed guard: one cold decision with the new layer may not be more than 10% slower than
with X-OPT2's layer (ref/almopt_xopt2), measured back to back in one process on the same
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
def test_new_layer_not_slower_than_xopt2(N, M, k0, reps):
    from almopt import decision as dc, xmandate as xn
    from almopt_xopt2 import xmandate as xo
    inst = dc.Instance(N, M)
    lt, mk = inst.target(), inst.mkt()
    ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
    st = inst.state()
    mn, mo = xn.default_mandate(), xo.default_mandate()
    run = {'new': lambda: xn.decide(mn, st, ca, lt, mk, pricing=k0),
           'xopt2': lambda: xo.decide(mo, st, ca, lt, mk, pricing=k0)}
    plans = {k: f() for k, f in run.items()}                  # warm-up
    a, b = plans['new'].diagnostics, plans['xopt2'].diagnostics
    assert (a['rows'], a['cols'], a['nnz']) == (b['rows'], b['cols'], b['nnz'])
    assert abs(a['iters']['simplex'] - b['iters']['simplex']) <= max(5, 0.05 * b['iters']['simplex'])
    # the VM's speed drifts within seconds: a real regression shows in every attempt
    for attempt in range(3):
        ts = {'new': [], 'xopt2': []}
        for i in range(reps):
            for k in (('new', 'xopt2') if i % 2 == 0 else ('xopt2', 'new')):
                t = time.perf_counter()
                run[k]()
                ts[k].append(time.perf_counter() - t)
        ratio = min(ts['new']) / min(ts['xopt2'])
        print(f'{N}/{M} k0={k0}: new {1e3 * min(ts["new"]):.1f} ms, xopt2 '
              f'{1e3 * min(ts["xopt2"]):.1f} ms, ratio {ratio:.3f}')
        if ratio <= 1.10:
            break
    assert ratio <= 1.10, (ratio, np.round(1e3 * np.array(ts['new']), 1),
                           np.round(1e3 * np.array(ts['xopt2']), 1))


@pytest.mark.parametrize('N,M', [(5000, 1000), (10000, 10000)])
def test_parametric_path_is_faster_than_update_in_place(N, M):
    """Funding trials at one date: after recording, the parametric update (no expression
    building, no compilation) must beat update in place, and give the cold optimum."""
    from dataclasses import replace
    from almopt import decision as dc, xmandate as xn
    inst = dc.Instance(N, M)
    lt, mk = inst.target(), inst.mkt()
    ca = dc.evaluate_pool(inst.prepare(), inst.path, 0, inst.edges)
    st = inst.state()
    md = xn.default_mandate()
    seq = [replace(st, q=st.q * b, free=st.free * b, cash=st.cash * b)
           for b in np.tile(np.linspace(0.9, 1.1, 10), 2)]
    for attempt in range(3):
        ts = {}
        for mode in ('warm', 'param'):
            d = xn.Decider(md, mode=mode, declare=xn.DECLARE_TRIALS if mode == 'param' else None)
            out = []
            for s2 in seq:
                t = time.perf_counter()
                p = d.decide(s2, ca, lt, mk)
                out.append(time.perf_counter() - t)
            ts[mode] = float(np.median(out[2:]))
            ref = xn.decide(md, seq[-1], ca, lt, mk)
            assert abs(p.objective - ref.objective) <= 1e-9 * abs(ref.objective)
        print(f'{N}/{M} trials: warm {1e3 * ts["warm"]:.1f} ms, parametric {1e3 * ts["param"]:.1f} ms')
        if ts['param'] <= 0.9 * ts['warm']:
            break
    assert ts['param'] <= 0.9 * ts['warm'], ts
