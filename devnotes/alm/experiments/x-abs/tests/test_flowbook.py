"""The hand-off: tranche rows of a FlowBook equal the waterfall Cells (receipts, value, risk),
and the book concatenates with library-style rows valued on the same views."""
import numpy as np

import absparams as P
import absmodel as MD
import flowbook as FB
import pool as L
from portfolio_demo import bond_book


def test_flowbook_rows_match_cells():
    pool = L.make_pool(30, seed=5)
    m = MD.build_model('c', pool, name='FBT')
    try:
        s = 1
        fb = m.Val.flowbook(s)
        P0 = float(pool['bal0'].sum())
        act = s * P.VIEWS_PER_PATH
        for j in range(P.N_TR):
            cash = np.array([m.WF[act].cash(w, j) for w in range(P.NW)]) / (P.TR_SHARE[j] * P0)
            assert np.array_equal(fb.R[j], cash)
        for d in (0, 7, 29):
            for j in range(P.N_TR):
                assert fb.V[j, d] == m.Val.value(s, d, j)
                assert np.array_equal(fb.K[j, d], [m.Val.risk(s, d, j, k) for k in range(P.N_SHOCK)])
        book = FB.concat(fb, bond_book(s))
        qty = np.arange(book.n, dtype=float)
        assert abs(FB.value(book, qty, 3) - (qty[:4] @ fb.V[:, 3] + qty[4:] @ book.V[4:, 3])) < 1e-9
        # a bond's spread risk is -duration x 1bp x value, roughly
        assert book.K[4, 0, P.N_KR] < 0
    finally:
        m.close()
