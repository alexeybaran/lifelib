"""No look-ahead on a path-dependent pool (gate).

Path 0 and the core's stress path share every node up to 29; from node 30 every curve is
shocked (USD -150 bp: prepayment of the pools jumps).  Whatever is reported at or before node
29 -- the supplier's expected receipts, values and risk as of each node, the realised receipts
of months closing by then, the decisions (their inputs and plans), cash and value -- must be
bit-identical on the two paths; and the realised receipts after the jump must differ from the
expectation formed before it (the dependence on the path is real).

Mutations (``bench/mutations.py``): the views read the realised rows instead of the node's
forward rows (``abslib.market.view``): ``test_supplied_rows_as_of_each_node`` fails.  A node
reading the loans' state one month ahead is invisible to the path pair (month m's flows are
fixed by the rates observed at node m - 1, so the state after month 30 is the same on both
paths); ``test_expectation_is_realised_on_the_forward_path`` catches it, and E one month late.
"""
import numpy as np
import pytest

import fixture as F

JUMP = 30                     # first node that differs (core: stress_month)
DEALS = (-1, -2, -3, -4, 11, 23)


def _books(m):
    return ({i: m.Path[0].Supplier.flowbook(i) for i in DEALS},
            {i: m.Path[F.STRESS].Supplier.flowbook(i) for i in DEALS})


def test_paths_share_history_and_differ_after(m):
    a, b = m.Path[0].Market, m.Path[F.STRESS].Market
    k = m.Scenarios.set_info().role_index['USD.OIS']
    for v in (0, 12, JUMP - 1):
        assert a[v, -1].context().df(k, 5.0) == b[v, -1].context().df(k, 5.0)
    assert a[JUMP, -1].context().df(k, 5.0) != b[JUMP, -1].context().df(k, 5.0)


@pytest.mark.parametrize('i', DEALS)
def test_supplied_rows_as_of_each_node(m, i):
    """E, V, K and L as of every node <= 29 and R of every month paid by node 29 are bit-identical."""
    fa, fb = m.Path[0].Supplier.flowbook(i), m.Path[F.STRESS].Supplier.flowbook(i)
    for v in range(JUMP):
        assert np.array_equal(fa.V[:, v], fb.V[:, v], equal_nan=True), v
        assert np.array_equal(fa.E[:, v], fb.E[:, v], equal_nan=True), v
        assert np.array_equal(fa.K[:, v], fb.K[:, v], equal_nan=True), v
        assert np.array_equal(fa.L[:, v], fb.L[:, v], equal_nan=True), v
    assert np.array_equal(fa.R[:, :JUMP - 1], fb.R[:, :JUMP - 1])   # month 28 closes at node 29
    # the expectation as of node 29 is the same on both paths; the realised receipts after it
    # are not, and on the stress path they differ from the expectation
    v = JUMP - 1
    assert np.array_equal(fa.E[:, v, v + 1:], fb.E[:, v, v + 1:])
    assert not np.allclose(fb.R[:, JUMP:], fb.E[:, v, JUMP:], rtol=1e-6, atol=1e-9)


def test_expectation_is_realised_on_the_forward_path(m):
    """Path 0 is the deterministic forward path: the market after each node is the one implied
    at it, so the expectation as of a node is what is realised (to the interpolation of the
    stored curves) -- the base view continues the path."""
    fb = m.Path[0].Supplier.flowbook(-1)
    worst = 0.0
    for v in (0, 12, 24, 36):
        e, r = fb.E[:, v, v:], fb.R[:, v:]
        worst = max(worst, float(np.abs(e - r).max()))
    assert worst < 1e-6, worst


@pytest.mark.parametrize('r', [0, 1, 2, 3, 4, 5])
def test_runs_before_the_jump(m, r):
    """Every month closing before the jump, and every decision taken before it (inputs and
    plan), is bit-identical on the two paths, for runs holding and buying tranches."""
    a, b = m.Path[0].Run[r], m.Path[F.STRESS].Run[r]
    for t in range(JUMP - 1):
        assert np.array_equal(a.cash(t), b.cash(t)), t
        assert a.value(t) == b.value(t) or (np.isnan(a.value(t)) and np.isnan(b.value(t)))
        qa, qb = a.qty(t), b.qty(t)
        assert set(qa) == set(qb) and all(np.array_equal(qa[d], qb[d]) for d in qa)
    for dm in (11, 23):
        ha, hb = a.Decision[dm].held(), b.Decision[dm].held()
        for k, x in vars(ha).items():
            y = getattr(hb, k)
            if isinstance(x, np.ndarray) and x.dtype != object:
                assert np.array_equal(x, y, equal_nan=True), (dm, k)
        pa, pb = a.decision(dm)['plan'], b.decision(dm)['plan']
        for k in ('buy_rows', 'buy_units', 'sell_cohort', 'sell_row', 'sell_units', 'cash_delta'):
            assert np.array_equal(np.asarray(getattr(pa, k)), np.asarray(getattr(pb, k))), (dm, k)
    assert not np.array_equal(a.cash(F.T - 2), b.cash(F.T - 2))
