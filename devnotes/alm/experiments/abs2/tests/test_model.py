"""The modelx model (live): state hand-off, no look-ahead, release of a date's views, inputs that
change the projection, user rates from Cells, a revolving pool and adding a tranche, each
against the independent oracle (tests/oracle.py) or the library."""
import numpy as np
import pytest

import market as M
import model as MD
import oracle as O
import params as P
import pool as PL


def rel(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


@pytest.fixture
def pool():
    return PL.make_pool(10, seed=4)


def build(pool, **kw):
    return MD.build_model(pool, name='T', **kw)


def forward_consistent(lnp, v):
    """A path whose market after v is the one implied at v: lnp[t, tau] = c[t-v+tau] - c[t-v]."""
    out = lnp.copy()
    c = lnp[v]
    for t in range(v + 1, P.NW):
        h = t - v
        out[t, :] = c[h:h + out.shape[1]] - c[h] if h + out.shape[1] <= c.size else np.concatenate(
            [c[h:] - c[h], np.full(h + out.shape[1] - c.size, np.nan)])
    return out


def test_state_handoff_restarts_exactly(pool):
    """On a path whose market after the date is the one implied at the date, the date's base view
    continues the path: pool rows and tranche cash after v equal the path's (bit for bit for
    the rows: the loans restart from the states the path run saved)."""
    v, d = 60, 5
    m = build(pool)
    lnp = M.curves(1)
    m.Mkt.override = {7: forward_consistent(lnp, v)}
    p = m.Path[7]
    D = p.Date[d]
    path_rows = p.rows()
    view_rows = D.rows(0)
    assert np.array_equal(view_rows[:, v + 1:], path_rows[:, v + 1:])
    for j in range(4):
        a = [D.View[0].cash(w, j) for w in range(v + 1, P.NW)]
        b = [p.Deal.cash(w, j) for w in range(v + 1, P.NW)]
        assert rel(a, b) < 1e-14
    m.close()


def test_no_look_ahead(pool):
    """Changing the path after the date changes the path's flows but not the date's values."""
    v, d = 60, 5
    m = build(pool)
    a, b = M.curves(1), M.curves(2)
    other = a.copy()
    other[v + 1:] = b[v + 1:]
    m.Mkt.override = {11: a, 12: other}
    fa, fb = m.Book.book(11), m.Book.book(12)
    assert np.array_equal(fa.V[:, :d + 1], fb.V[:, :d + 1])
    assert np.array_equal(fa.K[:, :d + 1], fb.K[:, :d + 1])
    assert not np.array_equal(fa.V[:, d + 1:], fb.V[:, d + 1:])
    assert not np.array_equal(fa.R[:, v + 1:], fb.R[:, v + 1:])
    m.close()


def test_dates_release_their_views(pool):
    """book() collects the dates; each date releases its views as soon as it has valued them, and
    nothing of a date is left once the book is made."""
    m = build(pool)
    m.Book.book(1)
    p = m.Path[1]
    assert len(p.Date.itemspaces) == 0     # private collect items: released after their outputs
    D = p.Date[3]                           # a Direct item for inspection keeps its views
    D.vk()
    assert len(D.View.itemspaces) == 6
    m.close()


def test_changing_a_prepayment_input(pool):
    """A behavioural coefficient is an input: changing it changes the projection, which equals
    the oracle with that coefficient (live model: the edit invalidates what depends on it)."""
    m = build(pool)
    r0 = m.Path[1].rows()
    m.Behaviour.refi_max = 0.5
    r1 = m.Path[1].rows()
    assert not np.array_equal(r0, r1)
    ref = O.run(pool, M.curves(1), O.Standard(prepay={'refi_max': 0.5}), dates=())
    assert max(rel(r1[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS)) < 1e-12
    m.close()


@pytest.mark.parametrize('kw', [dict(prepay_model=2, default_model=2), dict(method=1),
                                dict(method=2)])
def test_every_way_gives_the_library_answer(pool, kw):
    """Rates from Cells encoding the standard model, rate tables per loan or per chunk: the same
    FlowBook as the fused library entry point (bit for bit with one chunk)."""
    m = build(pool)
    base = m.Book.book(1)
    m.close()
    m = build(pool, **kw)
    other = m.Book.book(1)
    for a, b in ((base.R, other.R), (base.V, other.V), (base.K, other.K)):
        assert np.array_equal(a, b)
    m.close()


def test_user_rates_from_cells(pool):
    """A user's CPR / CDR by age written as Cells (Behaviour.user_cpr / user_cdr) reaches the
    engine as a one-row table read at the loan's age; equals the oracle with those curves."""
    m = build(pool, prepay_model=1, default_model=1)
    r = m.Path[1].rows()
    B = m.Behaviour
    cpr = [B.user_cpr(a) for a in range(P.NAGE)]
    cdr = [B.user_cdr(a) for a in range(P.NAGE)]
    ref = O.run(pool, M.curves(1), O.ByAge(cpr=cpr, cdr=cdr), dates=())
    assert max(rel(r[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS)) < 1e-12
    B.user_peak = 0.12                       # the user edits their curve: the projection follows
    assert not np.array_equal(r, m.Path[1].rows())
    m.close()


FIVE = dict(tr_names=('A1', 'A2', 'M', 'B', 'C'), tr_share=(0.40, 0.35, 0.10, 0.07, 0.03),
            tr_float=(1, 1, 0, 0, 0), tr_group=(0, 0, 1, 2, 3),
            tr_coupon=(0.004, 0.006, 0.055, 0.07, 0.09), tr_dspread=(0.006, 0.008, 0.015, 0.025, 0.04))


def test_add_a_tranche(pool):
    """Deal terms are inputs (Terms): a fifth tranche C (3% of the pool, 9% fixed, under B) is a
    change of inputs, and the waterfall equals the oracle's with the same terms."""
    m = build(pool)
    for k, v in FIVE.items():
        setattr(m.Terms, k, v)
    fb = m.Book.book(1)
    assert fb.R.shape[0] == 5 and fb.labels[-1] == 'C'
    saved = {k.upper(): getattr(P, k.upper()) for k in FIVE}
    try:
        for k, v in FIVE.items():
            setattr(P, k.upper(), v)
        ref = O.run(pool, M.curves(1), dates=(60,), shocks=(-1, 0))
    finally:
        for k, v in saved.items():
            setattr(P, k, v)
    for j in range(5):
        assert rel([m.Path[1].Deal.cash(w, j) for w in range(P.NW)], ref['cash'][j]) < 1e-12
    assert rel(fb.V[:, 5], ref['cond'][(60, -1)]['values']) < 1e-12
    m.close()


def test_revolving_pool_against_the_oracle():
    """A pool buying 2-5 templates a month for 18 months, valued at months 12 (inside the
    revolving period) and 60: pool rows, purchases and tranche values equal the oracle's."""
    pool = PL.make_pool(8, seed=3)
    tpl = PL.revolving_template(5)
    sched = PL.purchase_schedule(18, 5)
    m = MD.build_model(pool, tpl, sched, name='T')
    ref = O.run_revolving(pool, tpl, sched, M.curves(1), dates=(12, 60), shocks=(-1, 0))
    p = m.Path[1]
    r = p.rows()
    assert max(rel(r[k], ref['rows'][nm]) for k, nm in enumerate(O.ROWS)) < 1e-12
    assert rel([p.purchase(c) for c in sched], [ref['A'][c] for c in sched]) < 1e-12
    fb = m.Book.book(1)
    for v in (12, 60):
        d = P.VDATES.index(v)
        assert rel(fb.V[:, d], ref['cond'][(v, -1)]['values']) < 1e-12
        assert rel(p.Date[d].rows(1), [ref['cond'][(v, 0)]['rows'][nm] for nm in O.ROWS]) < 1e-12
    m.close()


def test_default_rate_cells_ignore_the_market(pool):
    """The default rate a loan's Cells give is the same on two different market paths."""
    m = build(pool, prepay_model=2, default_model=2)
    a = [m.Path[1].Rates[3].mdr(w) for w in range(1, 120)]
    b = [m.Path[2].Rates[3].mdr(w) for w in range(1, 120)]
    assert a == b
    m.close()


def _oracle_loan(L, i, v0, state, mr, idx, beh, k=0):
    rr, states = O.loan_rows(L, i, v0, state, mr, idx, beh, P.LAG, k, want_states=True)
    rate = [O.state_of(states, w)[1] if w >= v0 else 0.0 for w in range(P.NW)]
    return np.array([rr[r] for r in O.ROWS] + [rate]), states


@pytest.mark.parametrize('kw', [{}, dict(prepay_model=1, default_model=1), dict(prepay_model=2)])
def test_loan_rows_inspection(pool, kw):
    """Path.loan_rows(i) and Date.loan_rows(i, x): one loan's balance, note rate, principal,
    interest, defaults, recoveries and losses by month, against the oracle (on the path and in
    every view at month 60); not live at the date -> zeros."""
    m = build(pool, **kw)
    s, v = 3, 60
    d = P.VDATES.index(v)
    lnp = M.curves(s)
    B = m.Behaviour
    if kw.get('prepay_model') == 1:
        beh = O.ByAge(cpr=[B.user_cpr(a) for a in range(P.NAGE)],
                      cdr=[B.user_cdr(a) for a in range(P.NAGE)])
    else:
        beh = O.Standard()
    loans = O.loans_of(pool)
    mr, idx, _ = M.view(lnp, -1)
    p = m.Path[s]
    D = p.Date[d]
    for i in (0, 4, 9):
        st0 = (pool['bal0'][i], pool['cpn0'][i], 0.0, [0.0] * P.LAG)
        e, states = _oracle_loan(loans[i], i, 0, st0, mr, idx, beh)
        assert rel(p.loan_rows(i), e) < 3e-13
        sv = O.state_of(states, v)
        if i not in D.live():
            assert not D.loan_rows(i, 0).any()
            continue
        for x in range(P.N_VIEWS):
            cmr, cidx, _ = M.view(lnp, v, x - 1)
            e = _oracle_loan(loans[i], i, v, sv, cmr, cidx, beh, x)[0]
            assert rel(D.loan_rows(i, x), e) < 3e-13
    m.close()


def test_project_once_discount_many():
    """All loans fixed with rates by age and fixed tranche coupons: the date projects the loans
    once, the key-rate views re-discount the base view's tranche cash (no waterfall re-run);
    values and key-rate risks equal the oracle's (which runs every view). With floating
    tranches the views still run their own waterfalls."""
    pool = PL.make_pool(12, seed=6)
    pool['kind'][:] = 0
    m = build(pool, prepay_model=1, default_model=1)
    m.Terms.tr_float = (0, 0, 0, 0)
    B = m.Behaviour
    beh = O.ByAge(cpr=[B.user_cpr(a) for a in range(P.NAGE)],
                  cdr=[B.user_cdr(a) for a in range(P.NAGE)])
    fb = m.Book.book(1)
    d = P.VDATES.index(60)
    D = m.Path[1].Date[d]
    assert all(D.same_wf(x) for x in range(1, P.N_VIEWS))
    for x in (1, 3):                 # re-discounting = the view's own waterfall, bit for bit
        for j in range(4):
            assert D.pv_x(x, j, 0.0) == D.View[x].pv(j, 0.0)
    saved = P.TR_FLOAT
    try:
        P.TR_FLOAT = (0, 0, 0, 0)
        ref = O.run(pool, M.curves(1), beh, dates=(60,), shocks=range(-1, P.N_KR))
    finally:
        P.TR_FLOAT = saved
    base = ref['cond'][(60, -1)]['values']
    assert rel(fb.V[:, d], base) < 1e-12
    for k in range(P.N_KR):
        e = np.subtract(ref['cond'][(60, k)]['values'], base)
        assert np.abs(fb.K[:, d, k] - e).max() / max(abs(x) for x in base) < 1e-12
    m.Terms.tr_float = (1, 1, 0, 0)
    assert not any(m.Path[1].Date[d].same_wf(x) for x in range(1, P.N_VIEWS))
    m.close()
