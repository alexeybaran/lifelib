"""The revolving pool (new loans bought monthly with principal collections) in each
representation (live modelx) against the oracle: path rows, purchases, tranche cash, and
conditional views from a date inside (month 0) and after (month 60) the revolving period."""
import numpy as np
import pytest

from helpers import relerr

import absparams as P
import absmodel as MD
import market as M
import oracle as O
import pool as L

REV = 6
TOL = 1e-12


@pytest.fixture(scope='module')
def ref():
    pool = L.make_pool(12, seed=3)
    tpl = L.revolving_template(4)
    return pool, tpl, O.run_revolving(pool, tpl, M.curves(1), REV, dates=(0, 60), shocks=(-1, 0, 3))


@pytest.mark.parametrize('rep', ['a', 'b', 'c'])
def test_revolving(ref, rep):
    pool, tpl, r = ref
    m = MD.build_model(rep, pool, name=f'R{rep}', template=tpl, revolve=REV)
    try:
        act = P.VIEWS_PER_PATH
        assert relerr([m.Pool.purchase(act, c) for c in range(1, REV + 1)],
                      [r['A'][c] for c in range(1, REV + 1)]) < TOL
        rows = np.asarray(m.Pool.rows(act))
        for k, name in enumerate(O.ROWS[:5]):
            assert relerr(rows[k], r['rows'][name]) < TOL, name
        for j in range(P.N_TR):
            assert relerr([m.WF[act].cash(w, j) for w in range(P.NW)], r['cash'][j]) < TOL
        for d, v in ((0, 0), (5, 60)):
            for sh in (-1, 0, 3):
                e = r['cond'][(v, sh)]
                view = m.Views.of(1, d, sh)
                assert relerr([m.Pool.purchase(view, c) for c in range(1, REV + 1)],
                              [e['A'][c] for c in range(1, REV + 1)]) < TOL
                crow = np.asarray(m.Pool.rows(view))
                for k, name in enumerate(O.ROWS[:5]):
                    assert relerr(crow[k], e['rows'][name]) < TOL, (v, sh, name)
                assert relerr([m.WF[view].pv(j, 0.0) for j in range(P.N_TR)], e['values']) < TOL
    finally:
        m.close()
