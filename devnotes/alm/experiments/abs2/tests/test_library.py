"""The library on its own: the generic engine fed by the standard formulas equals the fused entry
point bit for bit, equals the oracle, does not depend on threads, and takes user rates."""
import numpy as np
import pytest

import market as M
import oracle as O
import params as P
import pool as PL
from loanlib import api

CP = np.array([P.PREPAY[k] for k in P.PREPAY_ORDER])
CD = np.array([P.DEFAULT[k] for k in P.DEFAULT_ORDER])
CS = np.array([P.SEVERITY[k] for k in P.SEVERITY_ORDER])


def rel(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


@pytest.fixture(scope='module')
def case():
    pool = PL.make_pool(14, seed=5)
    lnp = M.curves(2)
    mr, idx, _ = M.view(lnp, -1)
    return pool, lnp, mr[None, :].copy(), idx[None, :].copy()


@pytest.mark.parametrize('cdr_mult', [1.0, 30.0])
def test_fused_equals_tables_and_oracle(case, cdr_mult):
    pool, lnp, mr1, idx1 = case
    cd = CD.copy()
    cd[0] *= cdr_mult
    st = api.fresh_state(pool, P.LAG)
    f = api.project_fused(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    s = api.project_split(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    c = api.project_chunked(pool, 0, st, mr1, idx1, CP, cd, CS, P.LAG, save_v=P.VDATES, chunk=4)
    for a, b in zip(f, s):
        assert np.array_equal(a, b)
    for a, b in zip(f, c):
        assert np.array_equal(a, b)
    ref = O.run(pool, lnp, O.Standard(default={'cdr_base': cd[0]}), dates=(60,), shocks=range(-1, 5))
    assert max(rel(f[0][0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12
    # the six views of a date in one pass, from the states the path run saved
    q = P.VDATES.index(60)
    live = ref['cond'][(60, -1)]['live']
    views = M.date_views(lnp, 60)
    sub, stv = api.take(pool, live), api.state_at(f[1], f[2], q, live)
    mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
    a = api.project_fused(sub, 60, stv, mrv, idxv, CP, cd, CS, P.LAG, chunk=3)[0]
    b = api.project_split(sub, 60, stv, mrv, idxv, CP, cd, CS, P.LAG, chunk=3)[0]
    assert np.array_equal(a, b)
    for k in range(6):
        e = ref['cond'][(60, k - 1)]['rows']
        assert max(rel(a[k, 0, j], e[r]) for j, r in enumerate(O.ROWS)) < 1e-12


def test_threads_do_not_change_bits(case):
    pool, lnp, mr1, idx1 = case
    st = api.fresh_state(pool, P.LAG)
    one = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=3)
    four = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=3,
                             threads=4)
    for a, b in zip(one, four):
        assert np.array_equal(a, b)


def test_user_rates_by_age_and_per_loan(case):
    """A user's CPR/CDR by age (one table row, column = age) and a per-loan table."""
    pool, lnp, mr1, idx1 = case
    n = len(pool['bal0'])
    st = api.fresh_state(pool, P.LAG)
    cpr = [0.10 * min(1.0, a / 24.0) for a in range(P.NAGE)]
    cdr = [0.01 * min(1.0, a / 48.0) for a in range(P.NAGE)]
    smm = np.array([[[1 - (1 - c) ** (1 / 12) for c in cpr]]])
    mdr = np.array([[[1 - (1 - c) ** (1 / 12) for c in cdr]]])
    sev = api.severity(pool, CS)
    zero = np.zeros(n, np.int64)
    rows, _ = api.project_tables(pool, 0, st, idx1, smm, mdr, sev, P.LAG, zero, pool['age0'],
                                 zero, pool['age0'])
    ref = O.run(pool, lnp, O.ByAge(cpr=cpr, cdr=cdr), dates=())
    assert max(rel(rows[0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12
    # per-loan tables (here: random rates) through the oracle's Tables model
    rng = np.random.default_rng(1)
    t_smm = rng.uniform(0, 0.02, (n, 1, P.NW))
    t_mdr = rng.uniform(0, 0.002, (n, 1, P.NW))
    rows, _ = api.project_tables(pool, 0, st, idx1, t_smm, t_mdr, sev, P.LAG)
    ref = O.run(pool, lnp, O.Tables([t_smm[:, 0].tolist()], t_mdr[:, 0].tolist()), dates=())
    assert max(rel(rows[0, 0, k], ref['rows'][r]) for k, r in enumerate(O.ROWS)) < 1e-12


def test_default_rates_do_not_react_to_the_market(case):
    """The standard default rates have no market input: the same table whatever the views."""
    pool, lnp, mr1, idx1 = case
    st = api.fresh_state(pool, P.LAG)
    a = api.rate_tables(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG)
    views = M.date_views(M.curves(3), 0)
    b = api.rate_tables(pool, 0, st, np.ascontiguousarray(views[:, 0]),
                        np.ascontiguousarray(views[:, 1]), CP, CD, CS, P.LAG)
    assert a[1].shape[1] == 1 and np.array_equal(a[1], b[1])      # default: one shared row
    assert not np.array_equal(a[0][:, 0], b[0][:, 1])             # prepayment does react


def _oracle_loan(L, i, v0, state, mr, idx, beh, k=0):
    """[8, nw] of the oracle: its rows and the note rate from its states."""
    rr, states = O.loan_rows(L, i, v0, state, mr, idx, beh, P.LAG, k, want_states=True)
    rate = [O.state_of(states, w)[1] if w >= v0 else 0.0 for w in range(P.NW)]
    return np.array([rr[r] for r in O.ROWS] + [rate])


def test_loan_rows_against_the_oracle(case):
    """Per-loan rows (opt-in) on the path and in each view of a date: every row of every chosen
    loan against the oracle; tables equal fused bit for bit; all loans add up to the pool."""
    pool, lnp, mr1, idx1 = case
    n = len(pool['bal0'])
    loans, beh = O.loans_of(pool), O.Standard()
    st = api.fresh_state(pool, P.LAG)
    assert api.LOAN_ROWS[:7] == O.ROWS and api.LOAN_ROWS[7] == 'rate'
    sel = [0, 3, 7, 13]
    a = api.loan_rows_fused(pool, sel, 0, st, mr1, idx1, CP, CD, CS, P.LAG)
    mask = np.zeros(n, bool)
    mask[sel] = True
    assert np.array_equal(a, api.loan_rows_fused(pool, mask, 0, st, mr1, idx1, CP, CD, CS, P.LAG))
    smm, mdr, sev, _ = api.rate_tables(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG)
    assert np.array_equal(a, api.loan_rows_tables(pool, sel, 0, st, idx1, smm, mdr, sev, P.LAG))
    ostates = {}
    for m, i in enumerate(sel):
        e = _oracle_loan(loans[i], i, 0, (pool['bal0'][i], pool['cpn0'][i], 0.0, [0.0] * P.LAG),
                         mr1[0], idx1[0], beh)
        assert rel(a[m], e) < 3e-13
        ostates[i] = O.loan_rows(loans[i], i, 0, (pool['bal0'][i], pool['cpn0'][i], 0.0,
                                                  [0.0] * P.LAG), mr1[0], idx1[0], beh)[1]
    whole = api.loan_rows_fused(pool, np.arange(n), 0, st, mr1, idx1, CP, CD, CS, P.LAG)
    pool_rows = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG)[0][0, 0]
    assert rel(whole[:, :7].sum(axis=0), pool_rows) < 1e-14
    # a date: the loans restart from the states the path run saved, in each of the six views
    q, v = P.VDATES.index(60), 60
    f = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES)
    stv = api.state_at(f[1], f[2], q)
    views = M.date_views(lnp, v)
    mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
    for k in range(6):
        b = api.loan_rows_fused(pool, sel, v, stv, mrv, idxv, CP, CD, CS, P.LAG, view=k)
        for m, i in enumerate(sel):
            e = _oracle_loan(loans[i], i, v, O.state_of(ostates[i], v), views[k, 0], views[k, 1],
                             beh, k)
            assert rel(b[m], e) < 3e-13


@pytest.mark.parametrize('rounded', [True, False])
def test_shared_prepayment_keys_bit_for_bit(rounded):
    """Prepayment rates filled once per exact key and read by the generic engine give the
    per-loan fused result bit for bit: path with saved states, a date's six views from them,
    and purchases with start months and cohorts (unrounded coupons: fewer shared keys)."""
    pool = PL.make_pool(400, seed=8, rounded=rounded)
    lnp = M.curves(2)
    mr, idx, _ = M.view(lnp, -1)
    mr1, idx1 = mr[None, :].copy(), idx[None, :].copy()
    st = api.fresh_state(pool, P.LAG)
    a = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=64,
                          share=False)
    b = api.project_fused(pool, 0, st, mr1, idx1, CP, CD, CS, P.LAG, save_v=P.VDATES, chunk=64,
                          share=True, threads=3)
    for x, y in zip(a, b):
        assert np.array_equal(x, y)
    views = M.date_views(lnp, 60)
    mrv, idxv = np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1])
    q = P.VDATES.index(60)
    live = np.nonzero(a[1][:, q, 0] > 0)[0]
    sub, stv = api.take(pool, live), api.state_at(a[1], a[2], q, live)
    g, rep = api.prepay_keys(sub, np.full(len(live), 60), stv, CP[1])
    assert len(rep) < len(live) / 4 if rounded else len(rep) > len(live) / 2
    x = api.project_fused(sub, 60, stv, mrv, idxv, CP, CD, CS, P.LAG, share=False)[0]
    y = api.project_fused(sub, 60, stv, mrv, idxv, CP, CD, CS, P.LAG, share=True)[0]
    assert np.array_equal(x, y)
    starts = np.random.default_rng(3).integers(1, 25, len(pool['bal0']))
    kw = dict(save_v=P.VDATES, start=starts, coh=starts - 1, ncoh=24, chunk=50)
    tpl = dict(pool, age0=np.zeros_like(pool['age0']))
    st0 = api.fresh_state(tpl, P.LAG)
    c = api.project_fused(tpl, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, share=False, **kw)
    d = api.project_fused(tpl, 0, st0, mr1, idx1, CP, CD, CS, P.LAG, share=True, **kw)
    for x, y in zip(c, d):
        assert np.array_equal(x, y)


def _six_views(pool, lnp, v=60, cp=CP):
    mr, idx, _ = M.view(lnp, -1)
    st = api.fresh_state(pool, P.LAG)
    f = api.project_fused(pool, 0, st, mr[None].copy(), idx[None].copy(), cp, CD, CS, P.LAG,
                          save_v=P.VDATES, share=False)
    q = P.VDATES.index(v)
    live = np.nonzero(f[1][:, q, 0] > 0)[0]
    views = M.date_views(lnp, v)
    return (api.take(pool, live), api.state_at(f[1], f[2], q, live),
            np.ascontiguousarray(views[:, 0]), np.ascontiguousarray(views[:, 1]))


def test_project_once_rate_independent_loans():
    """Fixed loans whose rate tables have no view axis (user CPR / CDR by age) are projected once
    and added to every view: bit for bit the per-view projection (the same tables repeated over
    the views); floating loans of the same pool still run per view."""
    pool = PL.make_pool(300, seed=9)
    lnp = M.curves(2)
    sub, stv, mrv, idxv = _six_views(pool, lnp)
    n = len(sub['bal0'])
    smm = np.array([[[1 - (1 - 0.08 * min(1.0, a / 24.0)) ** (1 / 12) for a in range(P.NAGE)]]])
    mdr = np.array([[[1 - (1 - 0.004 * min(1.0, a / 36.0)) ** (1 / 12) for a in range(P.NAGE)]]])
    zero, sev = np.zeros(n, np.int64), api.severity(sub, CS)
    once = api.project_tables(sub, 60, stv, idxv, smm, mdr, sev, P.LAG, zero, sub['age0'], zero,
                              sub['age0'], save_v=(60, 72), chunk=40)
    per = api.project_tables(sub, 60, stv, idxv, np.repeat(smm, 6, axis=1),
                             np.repeat(mdr, 6, axis=1), sev, P.LAG, zero, sub['age0'], zero,
                             sub['age0'], save_v=(60, 72), chunk=40)
    for a, b in zip(once, per):
        assert np.array_equal(a, b)
    fixed = sub['kind'] == 0
    assert 0 < fixed.sum() < n
    r = once[0][:, 0]
    assert not np.array_equal(r[1], r[0])           # the floating loans differ by view
    only = api.take(sub, np.nonzero(fixed)[0])
    s2 = {k: np.asarray(v)[fixed] for k, v in stv.items()}
    z2 = np.zeros(len(only['bal0']), np.int64)
    r2 = api.project_tables(only, 60, s2, idxv, smm, mdr, api.severity(only, CS), P.LAG, z2,
                            only['age0'], z2, only['age0'])[0][:, 0]
    assert all(np.array_equal(r2[k], r2[0]) for k in range(6))


def test_project_once_refinancing_off():
    """The standard model with the refinancing term off: fixed loans have no rate input; fused
    (per loan and shared keys) and the tables give the per-view projection bit for bit and
    equal the oracle."""
    cp = CP.copy()
    cp[P.PREPAY_ORDER.index('refi_max')] = 0.0
    pool = PL.make_pool(200, seed=10)
    lnp = M.curves(4)
    sub, stv, mrv, idxv = _six_views(pool, lnp, cp=cp)
    n = len(sub['bal0'])
    full = np.zeros((n, 6, P.NW))                # per-view tables, filled the long way
    T = api.tape_arrays(sub)
    from loanlib import behaviour
    behaviour.fill_prepay(*(T[k] for k in api.TERMS[:8]), np.full(n, 60, np.int64), stv['rate'],
                          stv['cum'], mrv, idxv, cp, P.LAG, full, np.zeros(0, np.int64),
                          np.zeros((n, 0)))
    mdr = api.default_table(sub, 60, CD, P.NW)
    per = api.project_tables(sub, 60, stv, idxv, full, mdr, api.severity(sub, CS), P.LAG)[0]
    for share in (False, True):
        a = api.project_fused(sub, 60, stv, mrv, idxv, cp, CD, CS, P.LAG, share=share)[0]
        assert np.array_equal(a, per)
    assert np.array_equal(api.project_split(sub, 60, stv, mrv, idxv, cp, CD, CS, P.LAG)[0], per)
    ref = O.run(pool, lnp, O.Standard(prepay={'refi_max': 0.0}), dates=(60,), shocks=range(-1, 5))
    for k in range(6):
        e = ref['cond'][(60, k - 1)]['rows']
        assert max(rel(per[k, 0, j], e[r]) for j, r in enumerate(O.ROWS)) < 1e-12
