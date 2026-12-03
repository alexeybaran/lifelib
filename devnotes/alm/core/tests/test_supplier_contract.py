"""Core changes made for ABS-3 (ABS on the core), each with the test that fails before it.

1. ``books.dated_book``: a supplier hands the leg kernel the flows it projects (an ABS
   tranche's expected interest and principal as of a node) as a book of FIXED dated flows
   built from arrays, so that its value and risk come from the kernel every other asset uses,
   not from a valuation routine of its own.  Before: no public constructor took arrays
   (``prepare`` takes contract dicts and BondPortfolio schedules; ``LegBook.__init__`` takes a
   Python tuple per flow), so a supplier had to call the private ``_from_arrays``.
"""
import numpy as np

import oracle
import oracle_set as os_
from almcore import marketlib as mkl
from almcore.assetlib import books, risk


def _bond_book():
    sset, info, path, fix, labels = os_.setup()
    c = oracle.contracts()['BOND 10y USD, z 60bp']
    return info, path, fix, labels, books.prepare([c], labels)


def test_dated_book_equals_the_contract_it_restates():
    """A bond restated as dated flows (its own dates and amounts, its discount role and
    z-spread) has the bond's value and analytic risk bit for bit, at t0 and later."""
    info, path, fix, labels, bond = _bond_book()
    a = bond.a
    db = books.dated_book([dict(type='FLOWS', label='restated bond')], labels,
                          leg_pkg=[0], ccy=['USD'], disc=['USD.OIS'], zs=[float(a['lg_zs'][0])],
                          cf_lo=[0, len(a['cf_date'])], cf_date=a['cf_date'],
                          cf_amount=a['cf_amount'])
    assert db.npkg == 1 and db.nleg == 1 and db.nflows == bond.nflows
    assert np.array_equal(db.a['cf_month'], bond.a['cf_month'])
    assert np.array_equal(db.pk_last_pay, bond.pk_last_pay)
    plan = risk.RiskPlan((mkl.Shock('keyrate', 1e-4, key=2, ccy='USD'),
                          mkl.Shock('parallel', 1e-4, ccy='USD'),
                          mkl.Shock('spread', 1e-4, bucket='A.CORP')), info)
    for node in (0, oracle.LATER):
        ctx = mkl.make_context(info, path, node, None, fix=fix)
        u, w = risk.value_risk(bond, ctx, plan), risk.value_risk(db, ctx, plan)
        assert np.array_equal(u.pv, w.pv) and np.array_equal(u.pk, w.pk)


def test_dated_book_packages_and_names():
    """Several packages of several legs, two currencies and discount roles: names resolved by
    attach, each package the sum of its legs, take / concat as for any book."""
    info, path, fix, labels, _ = _bond_book()
    d = [books.sched.serial(2026, 1, 15), books.sched.serial(2027, 1, 15),
         books.sched.serial(2028, 1, 15)]
    db = books.dated_book(
        [dict(type='FLOWS', label='p0'), dict(type='FLOWS', label='p1')], labels,
        leg_pkg=[0, 0, 1], ccy=['USD', 'USD', 'EUR'], disc=['USD.OIS', 'A.CORP.USD', 'EUR.OIS'],
        zs=[0.0, 0.002, 0.001], cf_lo=[0, 2, 3, 5], cf_date=[d[0], d[1], d[2], d[0], d[2]],
        cf_amount=[0.05, 0.05, 1.0, 0.03, 1.03])
    assert db.npkg == 2 and list(db.pk_lo) == [0, 2, 3]
    assert db.names['ccy'] == ('USD', 'EUR')
    ctx = mkl.make_context(info, path, 0, None, fix=fix)
    u = risk.values(db, ctx)
    ex = [ctx.df_day(info.role_index['USD.OIS'], d[0] - ctx.date) * 0.05
          + ctx.df_day(info.role_index['USD.OIS'], d[1] - ctx.date) * 0.05,
          ctx.df_day(info.role_index['A.CORP.USD'], d[2] - ctx.date)
          * np.exp(-0.002 * (d[2] - ctx.date) / 365.0)]
    assert abs(u.lv[0] - ex[0]) < 1e-15 and abs(u.lv[1] - ex[1]) < 1e-15
    assert abs(u.pv[0] - (u.lv[0] + u.lv[1])) < 1e-15
    t = books.take(db, [1])
    assert np.array_equal(risk.values(t, ctx).pv, u.pv[[1]])


def _twin_flowbooks(labels, last=None):
    """Two rows supplied on two paths that share the history up to node 10: the same E, V and
    K as of every node <= 10 and the same receipts before it, but on the second path the
    tranche is repaid early (no receipts after month 14)."""
    from almcore.assetlib import FlowBook
    T, N = 30, 31
    R = np.full((1, T), 0.01)
    R2 = R.copy()
    R2[0, 15:] = 0.0
    V = np.full((1, N), 0.9)
    E = np.zeros((1, N, T))
    for v in range(N):
        E[0, v, v:] = 0.01
    kw = {} if last is None else dict(last=last)
    return [FlowBook([dict(type='FLOWS', label='tranche', rating='AA', sector='SPV')], ('USD',),
                     r, V, labels, E=E, **kw) for r in (R, R2)]


def test_flowbook_maturity_is_not_read_from_the_realised_path():
    """2. ``FlowBook(last=)``: the row's last possible payment month, stated by the supplier
    (a legal final maturity: path-independent, as a bond's maturity is), is the row's maturity
    (``pk_last_pay``).  Before, it was the last month with a realised receipt, so a decision at
    a node read the row's tenor -- and its life -- from the path after the node (ABS-3: on a
    path whose rates fall after node 30 a candidate tranche bought at node 12 showed a tenor
    of 33 instead of 36 months, and the optimiser's plan changed).  Fails before: no ``last``."""
    from almcore.assetlib import attach
    from almcore.portfoliolib import decision as dec
    sset, info, path, fix, labels = os_.setup()
    a, b = _twin_flowbooks(labels, last=np.array([359]))
    assert np.array_equal(a.pk_last_pay, b.pk_last_pay)
    assert a.pk_last_month.tolist() == [359]
    ctx = mkl.make_context(info, path, 10, None, fix=fix)
    st = dec.Settings(kr_cols=np.zeros(10, np.int64), edges=np.array([12]))
    plan = risk.RiskPlan((mkl.Shock('parallel', 1e-4, ccy='USD'),), info)
    ua, ub = (dec.unit_table(attach(x, info), risk.value_risk(attach(x, info), ctx, plan), ctx, st)
              for x in (a, b))
    for k in ('last', 'tenor', 'live', 'lad', 'v'):
        assert np.array_equal(getattr(ua, k), getattr(ub, k)), k
    # take / concat keep it
    from almcore.assetlib import flowbook as fbm
    assert fbm.take(a, [0]).pk_last_month.tolist() == [359]
    assert fbm.concat([a, b]).pk_last_month.tolist() == [359, 359]


def test_flowbook_tenor_at_a_node_is_its_expected_life():
    """3. At a node where the supplier hands its expectations (E), a supplied row's tenor and
    last month in a decision's unit table (and its SAA tenor bucket) are those of its last
    expected receipt as of the node -- an amortising tranche expected to repay within two
    years is a two-year instrument there, not one of its legal final (30 years).  Without E at
    the node, the stated maturity.  Before: the stated maturity (or the realised end), so the
    rule's purchases by key tenor never chose a tranche (ABS-3, run 3)."""
    from almcore.assetlib import attach, FlowBook
    from almcore.portfoliolib import decision as dec, saa
    sset, info, path, fix, labels = os_.setup()
    T, N = 30, 31
    E = np.full((1, N, T), np.nan)
    E[0, 10, 10:] = 0.0
    E[0, 10, 10:21] = 0.1                                # as of node 10: repaid by month 20
    fb = FlowBook([dict(type='FLOWS', label='tranche', rating='AA', sector='SPV')], ('USD',),
                  np.full((1, T), 0.1), np.full((1, N), 1.0), labels, E=E, last=np.array([359]))
    assert fb.expected_last(10).tolist() == [20]
    assert fb.expected_last(11).tolist() == [359]        # no expectation at node 11: stated
    ctx = mkl.make_context(info, path, 10, None, fix=fix)
    st = dec.Settings(kr_cols=np.zeros(10, np.int64), edges=np.array([12]))
    plan = risk.RiskPlan((mkl.Shock('parallel', 1e-4, ccy='USD'),), info)
    at = attach(fb, info)
    u = dec.unit_table(at, risk.value_risk(at, ctx, plan), ctx, st)
    assert u.last.tolist() == [20] and u.tenor.tolist() == [11]
    key = saa.bucket_keys(fb, ctx.date, edges=(36, 120), attrs=('tenor',))
    assert key == [(0,)]                                 # bucket of < 36 months


def test_flowbook_restate_keeps_ids_and_price():
    """4. A run opening on one path from a run on another re-supplies its carried supplied
    rows on its own path (``Run.resupplied``: rows with a ``supply_key``, through
    ``Supplier.resupply``), keeping their stable ids and the price paid
    (``flowbook.restate``).  The model-level test is ABS-3's ``tests/test_forward_view.py``
    (fails before: the forward view of a G2++ path held its base path's rows, whose receipts
    after the node are that path's future)."""
    from almcore.assetlib import flowbook as fbm
    sset, info, path, fix, labels = os_.setup()
    a, b = _twin_flowbooks(labels, last=np.array([359]))
    a = a.with_origin(7).with_cost(np.array([0.98]))
    r = fbm.restate(b, a)
    assert np.array_equal(r.pk_origin, a.pk_origin) and np.array_equal(r.pk_cost, a.pk_cost)
    assert np.array_equal(r.R, b.R)
    import pytest
    with pytest.raises(ValueError):
        fbm.restate(fbm.concat([b, b]), a)


def test_flowbook_missing_risk_raises():
    """5. A decision reading a supplied row's risk at a node where the supplier gave none (K
    NaN there) raises, as a missing value (V) or expectation (E) does.  Before: NaN risk
    reached the decision's key-rate rows silently."""
    import pytest
    from almcore.assetlib import attach, FlowBook
    from almcore.assetlib.attach import LabelError
    sset, info, path, fix, labels = os_.setup()
    K = np.full((1, 31, 1), np.nan)
    K[0, 4, 0] = -0.01
    fb = FlowBook([dict(type='FLOWS', label='a')], ('USD',), np.zeros((1, 30)),
                  np.ones((1, 31)), labels, K=K, k_labels=('kr5y.USD',))
    plan = risk.RiskPlan([mkl.Shock('keyrate', 1e-4, key=1, ccy='USD', label='kr5y.USD')], info)
    at = attach(fb, info)
    assert risk.value_risk(at, mkl.make_context(info, path, 4, None, fix=fix), plan).pk[0, 0] == -0.01
    with pytest.raises(LabelError, match='no risk'):
        risk.value_risk(at, mkl.make_context(info, path, 5, None, fix=fix), plan)


def test_flowbook_tenor_stated_by_the_supplier_is_independent_of_the_horizon():
    """Review of ABS-3's change 3 (M1, m2): a supplied row's tenor at a node is the supplier's
    statement ``L[row, node]`` (the model month of its last expected receipt as of the node),
    whatever the model's horizon -- read from E it was truncated at the horizon (one deal at node
    12: tenor 36 at T = 48, 108 at T = 120, true 234).  Without L, the fallback from E counts a
    receipt only beyond 1e-12 of the row's largest (a residue of 4.9e-19 made a tenor 29 where
    receipts end at 25)."""
    from almcore.assetlib import FlowBook
    sset, info, path, fix, labels = os_.setup()
    out = {}
    for T in (48, 120):
        N = T + 1
        E = np.full((1, N, T), np.nan)
        E[0, 12, 12:] = 0.01                             # expectations stop at the horizon
        L = np.full((1, N), np.nan)
        L[0, 12] = 234.0                                  # the deal's own expected last month
        mk = lambda **k: FlowBook([dict(type='FLOWS', label='tranche', rating='AA', sector='SPV')],
                                  ('USD',), np.full((1, T), 0.01), np.full((1, N), 1.0), labels,
                                  E=E, last=np.array([359]), **k)
        out[T] = (mk(L=L).expected_last(12)[0], mk().expected_last(12)[0])
    assert out[48][0] == out[120][0] == 234             # stated: independent of the horizon
    assert out[48][1] == 47 and out[120][1] == 119      # the fallback is truncated (documented)
    # m2: a residue is not a receipt
    T, N = 40, 41
    E = np.full((1, N, T), np.nan)
    E[0, 10, 10:] = 0.0
    E[0, 10, 10:26] = 0.1                                # receipts end at month 25
    E[0, 10, 26:30] = 4.9e-19
    fb = FlowBook([dict(type='FLOWS', label='tranche')], ('USD',), np.full((1, T), 0.1),
                  np.full((1, N), 1.0), labels, E=E)
    assert fb.expected_last(10).tolist() == [25]
