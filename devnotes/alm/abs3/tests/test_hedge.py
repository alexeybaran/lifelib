"""Par swaps hedging a tranche (item 5): their key-rate risk offsets the tranche's
prepayment-adjusted key rates in the core's own unit tables (what a decision reads).

The M tranche of opening deal -1 at node 0 (fixed 5.5 %, prepayment reacting to rates) is
hedged by USD payer par swaps at the five key tenors, struck at par on the node's market with
the core's own contracts (``universe.irs``) and valued by the leg kernel; the notionals solve
the five key-rate equations on the tranche's K (flows re-projected under each shock).
Asserted: the residual key-rate risk of tranche + swaps is zero to 1e-12 of the tranche's at
every key; the swaps' value is zero (par); notionals sized on the risk of the flows held fixed
(no prepayment response) leave a residual of more than 10 % of the tranche's risk at some key.
Balance-linked (amortising-with-the-pool) swaps are a reserved route (INTERFACES.md), not built.

Mutation (``bench/mutations.py``): the rate columns of K computed on the base flows (no
re-projection) in ``cells_node.risk`` is run against this file and the oracle revaluation; the
oracle test fails first (pytest -x).  Here the last assertion targets it: the two hedges would
coincide."""
import numpy as np

from almcore import assetlib
from almcore.assetlib import books
from almcore.portfoliolib import decision as dec
from model import universe as U

KEYS = (2, 5, 10, 20, 30)


def test_par_swaps_offset_tranche_key_rates(m):
    P = m.Path[0]
    info = m.Scenarios.set_info()
    ctx = P.ctx(-1)                                   # node 0
    plan = P.risk_plan()
    fb = P.Supplier.flowbook(-1)
    att = assetlib.attach(fb, info, m.Universe.csas)
    st = dec.Settings(kr_cols=np.arange(10), J=5, edges=np.array([12]), codes=m.Universe.codes)
    tr = dec.unit_table(att, assetlib.value_risk(att, ctx, plan), ctx, st)
    j = 2                                             # tranche M
    eff = U.spot_date(U.node_date(0))
    tpl = books.prepare([U.irs('USD', eff, y, 0.0, True, 'CPTY2') for y in KEYS], U.conventions())
    a0, a1 = (assetlib.attach(books.reprice(tpl, [x] * 5), info, m.Universe.csas) for x in (0.0, 1.0))
    r = U.par_rates(tpl, assetlib.values(a0, ctx), assetlib.values(a1, ctx))
    sw = assetlib.attach(books.reprice(tpl, r), info, m.Universe.csas)
    usw = assetlib.value_risk(sw, ctx, plan, shocked=lambda k: P.ctx_shock(-1, k))
    assert np.abs(usw.pv).max() < 1e-12                       # struck at par
    swt = dec.unit_table(sw, usw, ctx, st)
    A = swt.kr[:, :5].T                                        # [key, swap]
    k_tr = tr.kr[j, :5]
    n = np.linalg.solve(A, -k_tr)
    resid = k_tr + A @ n
    assert np.abs(resid).max() < 1e-12 * np.abs(k_tr).max(), resid
    assert np.all(n * np.sign(k_tr) != 0)
    # the hedge sized on the flows held fixed (no prepayment response) misses
    N = P.Supplier.Deal[-1].Node[0]
    bk = assetlib.attach(N.book(0), info)
    held = np.asarray(assetlib.value_risk(bk, ctx, plan).lk)[:, :5].reshape(-1, 2, 5).sum(axis=1)[j]
    n_static = np.linalg.solve(A, -held)
    miss = k_tr + A @ n_static
    assert np.abs(miss).max() > 0.10 * np.abs(k_tr).max(), (miss, k_tr)
