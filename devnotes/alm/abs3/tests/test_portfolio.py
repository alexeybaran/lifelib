"""Tranches in the portfolio through the supplied-rows contract alone (item 4).

Held as opening rows and bought as candidates by both strategies; what a decision sees of a
tranche (value, key-rate risk by the five tenors per currency, expected receipts in the
buffer's window, bid-offer, attributes for limits) is the supplier's E / V / K at the node;
sales pay the bid-offer by rating; encumbered units are never sold; the issuer and the
asset-class (sector SPV) limits of the core's generic mechanism bind on tranches.

Mutations (``bench/mutations.py``, ``results/mutations.jsonl``): ``half_spread`` dropped from
``abslib.tranches.contracts`` -- ``test_what_a_decision_sees_of_a_tranche`` fails; the core's
tenor at a node not read from E -- ``test_candidates_bought_by_both_strategies[3]`` fails (the
rule buys nothing).  This file compares what the decision sees with what the supplier hands
over; that the supplier's K and E are right is tested in ``test_known_answer`` and
``test_lookahead``.
"""
import numpy as np
import pytest

import fixture as F
from abslib import params as AP

FLOW_BASE = 500_000


def _abs_rows(tab):
    return np.nonzero(tab.sector == 3)[0]         # Codes.sectors: GOV CORP FIN SPV DERIV


def test_what_a_decision_sees_of_a_tranche(m):
    """Held table at the decision of close 11 (node 12), run 0: each tranche row carries V,
    K (USD key rates; EUR key rates 0), the 12-month expected receipts from E, its rating /
    issuer / sector, and the bid-offer by rating."""
    R = m.Path[0].Run[0]
    D = R.Decision[11]
    h = D.held()
    fb = R.cohort(-1).book
    node = 12
    rows = _abs_rows(h)
    assert len(rows) == len(F.OPENING) * 4
    labs = fb.k_labels
    kr_cols = [labs.index(f'kr{k}y.USD') for k in (2, 5, 10, 20, 30)]
    for i in rows:
        p = int(h.row[i])
        assert h.cohort[i] == -1
        assert h.v[i] == fb.V[p, node]
        assert np.array_equal(h.kr[i, :5], fb.K[p, node, kr_cols])
        assert np.all(h.kr[i, 5:] == 0.0)
        assert abs(h.wcf[i] - fb.E[p, node, node:node + 12].sum()) < 1e-15
        rating = fb.contracts[p]['rating']
        assert h.cost_cash[i] == pytest.approx(AP.TRANCHE['half_spread'][rating] * h.v[i], rel=1e-15)
        assert h.issuer_name[i] == f'SPV{fb.contracts[p]["deal"]}'
    # the decision's key-rate gap counts the tranches' risk (q x K)
    gap = D.gap_pre() + R.P.liab_kr(11)
    assert np.allclose(gap, h.q @ h.kr, rtol=1e-13, atol=1e-9)


def test_tranche_risk_is_prepayment_adjusted(m):
    """The rate columns of K re-project the pool under the shocked market: they differ from
    the risk of the same flows held fixed (the leg kernel's analytic key rates) -- most for the
    fixed tranches, whose value is pulled to par as prepayment speeds up when rates fall."""
    from almcore import assetlib
    N = m.Path[0].Supplier.Deal[-1].Node[12]
    K = N.risk()
    labs = list(m.Path[0].Supplier.k_labels())
    j = labs.index('par.USD')
    info = m.Scenarios.set_info()
    att = assetlib.attach(N.book(0), info)
    plan = assetlib.RiskPlan((m.Scenarios.shock_list[m.Scenarios.shock_index('par.USD')],),
                             info)
    held = np.asarray(assetlib.value_risk(att, N.ctx(0), plan).lk)[:, 0].reshape(-1, 2).sum(axis=1)
    assert np.all(np.abs(K[:, j] - held) > 1e-9)          # prepayment changes every tranche's
    assert abs(K[2, j]) < abs(held[2])                     # M: negative convexity, shorter


@pytest.mark.parametrize('r', [2, 3])
def test_candidates_bought_by_both_strategies(m, r):
    """Run 2 (LP) and run 3 (rule), cash to invest and only tranches eligible: each buys the
    tranches of the deal issued at node 12 at its value there (par at issue); the new flow
    cohort's realised receipts reach cash from the next month."""
    R = m.Path[0].Run[r]
    d = R.decision(11)
    assert len(d['flow_units']) and np.all(d['flow_units'] > 0)
    c = FLOW_BASE + 12
    assert c in R.qty(11)
    fb = R.cohort(c).book
    assert np.allclose(fb.V[:, 12], 1.0, atol=1e-12)
    assert fb.contracts[0]['issuer'] == 'SPV11'
    rec = sum(R.receipts_detail(u)[0][0] for u in range(12, 24))
    assert rec != 0.0


def test_sales_pay_bid_offer_by_rating(m):
    """Run 5 (LP, the SPV sector capped at 5 %) sells live tranches at its first decision (with
    the supplier's tenors L, run 1 holds its live tranches and sells only paid-off A1 rows of
    value 0); their bid-offer (|units| x half-spread
    x value, 15 / 25 / 40 bp by rating AA / A / BBB) is part of the bid-offer the plan reports
    on cash instruments and charges in its fee, and the trades move the run's value by their
    costs only (identity ``id_value``)."""
    R = m.Path[0].Run[5]
    D = R.Decision[11]
    p = R.decision(11)['plan']
    h = D.held()
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
    abs_fee, abs_sold = 0.0, 0.0
    for co, row, u in zip(p.sell_cohort, p.sell_row, p.sell_units):
        i = key[(int(co), int(row))]
        if h.sector[i] == 3:
            abs_sold += abs(u)
            abs_fee += abs(u) * h.cost_cash[i]
            r = R.cohort(int(co)).book.contracts[int(row)]['rating']
            assert h.cost_cash[i] == pytest.approx(AP.TRANCHE['half_spread'][r] * h.v[i], rel=1e-15)
    assert abs_sold > 0 and abs_fee > 0
    assert p.diagnostics['turnover']['bidoffer_bonds'] >= abs_fee
    assert abs(R.id_value(11)) < 1e-6 * R.value(11)


def test_encumbered_tranche_units_never_sold(m):
    """Run 4 (rule): 60 % of each A1 holding is pledged; the rule's sales never go below it."""
    R = m.Path[0].Run[4]
    q0 = R.qty(-1)[-1]
    enc = R.enc(-1)[-1]
    assert np.all(enc[0::4] == 0.6 * q0[0::4])
    sold_any = False
    for t in range(F.T - 1):
        q = R.qty(t).get(-1)
        if q is None:
            continue
        assert np.all(q[0::4] >= enc[0::4] - 1e-9), t
        sold_any |= bool(np.any(q < q0 - 1e-9))
    assert sold_any


def test_issuer_limit_binds_on_tranches(m):
    """Run 1 (LP): after each decision no SPV holds more than the core's issuer limit (3 %
    of the mandate base)."""
    R = m.Path[0].Run[1]
    for dm in (11, 23, 35):
        br = R.limit_breaches(dm)
        assert not any(k.startswith('issuer:SPV') and v > 0.03 + 1e-6 for k, v in br.items()), br


def test_asset_class_limit_binds(m):
    """Run 5 (LP, only tranches eligible, cash to invest): the asset-class limit (sector SPV
    at most 5 %) caps the purchases that run 2 (no such limit) makes."""
    R5, R2 = m.Path[0].Run[5], m.Path[0].Run[2]
    for dm in (11, 23):
        assert not any(k.startswith('sector:SPV') and v > 0.05 + 1e-6
                       for k, v in R5.limit_breaches(dm).items())
    v5 = sum(float(R5.qty(23)[c] @ R5.val(c, 23).pv) for c in R5.qty(23) if c < 0 or c >= FLOW_BASE)
    v2 = sum(float(R2.qty(23)[c] @ R2.val(c, 23).pv) for c in R2.qty(23) if c < 0 or c >= FLOW_BASE)
    assert v5 < v2


def test_tenor_is_the_supplier_L_beyond_the_horizon(m):
    """L[row, node] (the last expected receipt month as of the node) is the deal's own
    projection to its end, not cut at the model's horizon: it is the last month of the node's
    base view with a receipt, it lies beyond T for the long tranches, and decisions read it as
    the row's tenor (``expected_last``); a tranche paid off reads node - 1."""
    T = F.T
    fb = m.Path[0].Supplier.flowbook(-1)
    Nd = m.Path[0].Supplier.Deal[-1].Node[0]
    ci, cp = Nd.cash(0)
    f = ci + cp
    want = np.array([np.nonzero(np.abs(f[j]) > 1e-12 * np.abs(f[j]).sum())[0][-1] - 1.0
                     for j in range(len(f))])
    assert np.array_equal(fb.L[:, 0], want)
    assert fb.L[:, 0].max() > T                   # beyond the horizon (E stops at T)
    assert np.array_equal(fb.expected_last(0), want.astype(np.int64))
    for v in range(1, T + 1):                     # as of each node: never before node - 1
        assert np.all(fb.L[:, v] >= v - 1)
    paid = np.nonzero(fb.V[:, 24] == 0.0)[0]
    assert len(paid) and np.all(fb.L[paid, 24] == 23.0)
