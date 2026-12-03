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
