"""Parity of the three representations (live modelx) with the oracle, on three scenarios that
together exercise every waterfall branch (see coverage.py): base defaults on path 1 (clean-up
call, reserve draws, unpaid interest, step-down pro rata), 15x defaults (trigger fails),
60x defaults (write-downs)."""
import numpy as np
import pytest

from helpers import relerr

import absparams as P
import market as M
import absmodel as MD
import oracle as O
import pool as L

CASES = [(1, 1.0), (1, 15.0), (1, 60.0)]
DATES = ((0, 0), (5, 60))
TOL = 1e-12


@pytest.fixture(scope='module', params=CASES, ids=lambda c: f's{c[0]}x{c[1]:g}')
def case(request):
    s, mult = request.param
    old = P.CDR_BASE
    P.CDR_BASE = old * mult
    pool = L.make_pool(16, seed=3)
    ref = O.run(pool, M.curves(s), dates=tuple(v for _, v in DATES), shocks=(-1, 0, 3))
    yield s, pool, ref
    P.CDR_BASE = old


@pytest.mark.parametrize('rep', ['a', 'b', 'c'])
def test_rep_vs_oracle(case, rep):
    s, pool, ref = case
    m = MD.build_model(rep, pool, name=f'T{rep}')
    try:
        act = s * P.VIEWS_PER_PATH
        rows = m.Pool.rows(act)
        for k, name in enumerate(O.ROWS[:5]):
            assert relerr(rows[k], ref['rows'][name]) < TOL, name
        wf = m.WF[act]
        for j in range(P.N_TR):
            assert relerr([wf.cash(w, j) for w in range(P.NW)], ref['cash'][j]) < TOL
        assert relerr([wf.residual(w) for w in range(P.NW)], ref['resid']) < TOL
        for d, v in DATES:
            for sh in (-1, 0, 3):
                e = ref['cond'][(v, sh)]
                view = m.Views.of(s, d, sh)
                crow = m.Pool.rows(view)
                for k, name in enumerate(O.ROWS[:5]):
                    assert relerr(crow[k], e['rows'][name]) < TOL, (v, sh, name)
                vals = [m.WF[view].pv(j, 0.0) for j in range(P.N_TR)]
                assert relerr(vals, e['values']) < TOL
                if sh == -1:
                    vs = [m.WF[view].pv(j, P.BP) for j in range(P.N_TR)]
                    assert relerr(vs, e['values_spread']) < TOL
                    assert m.Val.value(s, d, 2) == vals[2]
        if rep == 'a':                      # loans -> views -> months equals the per-view rows
            for d, v in DATES:
                rv = np.asarray(m.Pool.rows_date(s, d))
                for x in range(P.VIEWS_PER_DATE):
                    pr = np.asarray(m.Pool.rows(m.Views.of(s, d, x - 1)))
                    assert relerr(rv[x, :5], pr[:5]) < TOL, (d, x)
        if rep == 'c':
            for d, v in DATES:
                rv = np.asarray(m.Kern.run_date(s, d))
                for x in range(P.VIEWS_PER_DATE):
                    pr = np.asarray(m.Pool.rows(m.Views.of(s, d, x - 1)))
                    assert relerr(rv[x, :5], pr[:5]) < TOL, (d, x)
        k = m.Val.risk(s, 5, 1, 0)
        assert abs(k - (ref['cond'][(60, 0)]['values'][1] - ref['cond'][(60, -1)]['values'][1])) < 1e-12
    finally:
        m.close()
