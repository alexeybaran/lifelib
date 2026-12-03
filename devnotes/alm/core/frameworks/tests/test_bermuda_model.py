"""FW-1 on the core (live modelx, small books with known answers).

Mutations that make these fail: ``bench/mutations.py`` (applied, run, restored; results in
``frameworks/bermuda/results/mutations.json``)."""
import gc
import math

import numpy as np
import pytest

import fw1_fixture as F
from frameworks.bermuda import assumptions as A, model as FM, run as RUN

PATHS = tuple(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS))
DOWN = (2001, 2003, 2005, 2006)        # b, d, f, g: rates lower than the base on the path
UP = (2002, 2004, 2007, 2008)          # c, e, h, i


@pytest.fixture(scope='module')
def matched():
    m = F.build('matched', configs_=F.configs('scale') + F.configs('cash'))
    yield m
    m.close()


def _solve(m, paths=PATHS, keys=(0,)):
    out, _ = RUN.solve_paths(m, paths, keys)
    return out


def test_matched_book_bel_is_market_value(matched):
    """No reinvestment risk: every path's requirement is the matched book's market value (to
    the solver tolerance plus the borrowing tolerance), under both controls; the market value
    agrees with the closed form sum N_i P(0, T_i) from the context's discount factors."""
    m = matched
    mv = F.matched_mv(m)
    assert abs(mv - F.matched_closed_form(m)) <= 1e-9 * mv
    out = _solve(m, keys=(0, 1))
    xtol = m.Path.sba_xtol
    for key in (0, 1):
        tab = RUN.bel_table(out, key)
        assert tab['all_converged']
        for s, name, x, status, trials, xt in tab['rows']:
            tol = xt + 2e-9 * mv          # solver tolerance + twice the borrowing tolerance
            assert abs(x - mv) <= tol, (key, s, x - mv)
            assert trials <= 12
        assert abs(tab['bel'] - mv) <= xtol + 2e-9 * mv
    assert out[PATHS[0]]['v0'] == pytest.approx(mv, rel=1e-12)   # cash control: book as is


@pytest.mark.parametrize('case,higher,lower,binding', [
    ('short', DOWN, UP, 2003),        # cash reinvested from month 35: lower rates need more
    ('long', UP, DOWN, 2004),         # a 30-year bond sold to pay: higher rates need more
])
def test_known_ordering(case, higher, lower, binding):
    """Assets shorter than the liabilities: every falling-rate path needs more than the base
    and every rising-rate path less; the binding path is d (rates lowest, -1.5% at year 5,
    over the reinvestment window of years 3-8).  Assets longer: the reverse; e binds (+1.5% at
    year 5 while the bond is being sold)."""
    m = F.build(case)
    try:
        out = _solve(m)
        tab = RUN.bel_table(out)
        assert tab['all_converged']
        x = {s: r[2] for s, r in zip(PATHS, tab['rows'])}
        base = x[2000]
        assert all(x[s] > base for s in higher), x
        assert all(x[s] < base for s in lower), x
        assert tab['binding'] == binding and tab['bel'] == max(x.values())
    finally:
        m.close()


def _trial_items(name):
    from modelx.core.space import ItemSpaceImpl
    gc.collect()
    n = 0
    for o in gc.get_objects():
        if isinstance(o, ItemSpaceImpl):
            try:
                nm = getattr(o._dynbase, 'name', '') if hasattr(o, '_dynbase') else ''
            except Exception:
                nm = ''
            if nm == name:
                n += 1
    return n


def test_trials_released(matched):
    """Inside the collect item every finished trial is deleted with its tree (decisions
    included) before the next one starts: counted after each trial, during the solve (a spy
    around the solver's trial callable), the live Trial items never grow; none survives."""
    from types import SimpleNamespace
    from frameworks.bermuda import solve as fws
    m = matched
    before = (_trial_items('Trial'), _trial_items('Decision'))
    counts = []

    def spy(trial, b0, **kw):
        def counted(b):
            out = trial(b)
            counts.append((_trial_items('Trial'), _trial_items('Decision')))
            return out
        return fws.funding_solve(counted, b0, **kw)
    m.Path.fws = SimpleNamespace(funding_solve=spy, TrialSummary=fws.TrialSummary)
    try:
        out = _solve(m, paths=PATHS[:2])
    finally:
        m.Path.fws = fws
    assert sum(out[s]['sba'][0]['trials'] for s in out) == len(counts) >= 10
    assert max(counts) == before, (counts, before)
    assert (_trial_items('Trial'), _trial_items('Decision')) == before


def test_trial_order_independence():
    """The answer does not depend on the order of the paths, on a path solved before, or on
    the bracket (to the tolerance); the same trial inputs give bit-identical trials."""
    m = F.build('short')
    try:
        a = _solve(m)                                  # in order
        b = _solve(m, paths=tuple(reversed(PATHS)))    # reversed
        c = _solve(m, paths=(2004, 2003))              # 2003 after another path
        for s in PATHS:
            assert a[s]['sba'][0]['x'] == b[s]['sba'][0]['x']
            assert a[s]['sba'][0]['history'] == b[s]['sba'][0]['history']
        assert c[2003]['sba'][0]['history'] == a[2003]['sba'][0]['history']
        # a different bracket: explicit (lo, hi) far from b0
        m.Path.sba_solve_opts = (('lo', 0.5 * a[2000]['liab0']), ('hi', 2.0 * a[2000]['liab0']))
        d = _solve(m, paths=(2000, 2003, 2008))
        for s in (2000, 2003, 2008):
            assert abs(d[s]['sba'][0]['x'] - a[s]['sba'][0]['x']) <= m.Path.sba_xtol
            assert d[s]['sba'][0]['history'] != a[s]['sba'][0]['history']
        m.Path.sba_solve_opts = ()
        # bit-identical trials: one b of path 2003's history, run directly after all this
        b0, feas, res, _, dig = a[2003]['sba'][0]['history'][3]
        direct = m.Path[2003].sba_trial(b0, 0)
        assert direct[1] == feas and direct[7] == res        # feasible, residual: bit-equal
        assert direct[9] == dig                              # every month's cash: bit-equal
        m2 = F.build('short', model_name='FW1short2')        # and in a fresh model, cold
        try:
            cold = m2.Path[2003].sba_trial(b0, 0)
            assert cold[:-1] == direct[:-1]                  # all but the seconds
        finally:
            m2.close()
    finally:
        m.close()


def test_status_reporting_in_model(matched):
    """The statuses reach the collect result: no bracket below b_max; the trial budget."""
    m = matched
    m.Path.sba_solve_opts = (('b_max', 1000.0),)
    out = _solve(m, paths=(2000,))
    assert out[2000]['sba'][0]['status'] == 'bracket_not_found'
    assert math.isnan(out[2000]['sba'][0]['x'])
    m.Path.sba_solve_opts = (('max_trials', 3),)
    out = _solve(m, paths=(2000,))
    assert out[2000]['sba'][0]['status'] == 'max_iter' and out[2000]['sba'][0]['trials'] == 3
    m.Path.sba_solve_opts = ()


def test_solve_xtol_at_least_borrowing_tolerance(matched):
    """Review m3: asked for an xtol far below the borrowing tolerance, the model solves to the
    borrowing tolerance (below it the residual says nothing about the switch) -- in about as
    many trials as at its own xtol, not a long bisection."""
    m = matched
    xt0 = m.Path.sba_xtol
    try:
        m.Path.sba_xtol = -1e-15
        r = _solve(m, paths=(2000,))[2000]['sba'][0]
        btol = m.Path.sba_configs[0].cash_tol_rel * m.Path[2000].sba_b0()
        assert r['status'] == 'converged'
        assert r['xtol'] == btol and r['trials'] <= 12, (r['xtol'], btol, r['trials'])
    finally:
        m.Path.sba_xtol = xt0


def test_dd_haircuts_applied():
    """The BMA D&D costs through the core's haircut schedule: a BBB coupon bond's receipts in
    projection year k lose 1 - (1 - c_k)^k (year 1: 0.28%, year 2: 0.62% -- the BMA's
    example), and the requirement rises."""
    from almcore.assetlib import books
    from model import universe as U
    T = 48
    bbb = dict(F.zcb(2028, 12), coupon=0.05, rating='BBB', issuer='B1', sector='CORP',
               disc='BBB.CORP.USD', label='BBB 5%')
    book = books.prepare([bbb], U.conventions())
    ann = dict(amount=30.0, decay=0.0, term=T)
    # no mandate limits: the core's default caps BBB at 25% and would sell the bond
    nolim = A.inner_strategy('rule', base=(('limits', ()),))
    cf = (A.TrialConfig(strategy=nolim), A.TrialConfig(strategy=nolim, haircuts=A.dd_haircuts()))
    m = FM.build_model(T, configs=cf, xtol=1e-4, opening_book=book, opening_weights=np.ones(1),
                       templates=U.template_books(T, n_issuers=1), liabilities='annuity',
                       annuity=ann, model_name='FW1dd')
    try:
        P = m.Path[2000]
        b = 1.5 * P.sba_b0()
        R0, R1 = P.Trial[b, 0], P.Trial[b, 1]
        sch = A.dd_cumulative('BBB')
        assert sch[0] == pytest.approx(0.0028, abs=1e-12) and \
            sch[1] == pytest.approx(1 - (1 - 0.0031) ** 2, abs=1e-12)
        seen = 0
        for t, k in ((5, 0), (11, 0), (17, 1), (23, 1)):     # coupon months, years 1 and 2
            rec0, lost0 = R0.receipts_detail(t)
            rec1, lost1 = R1.receipts_detail(t)
            assert rec0[0] > 0 and rec1[0] > 0 and lost0[0] == 0.0
            # the share of the scheduled receipt lost (the trials hold different units: the
            # haircut trial sells more to pay)
            assert lost1[0] / (rec1[0] + lost1[0]) == pytest.approx(sch[k], rel=1e-9)
            seen += 1
        assert seen == 4
        out = _solve(m, paths=(2000,), keys=(0, 1))
        x0, x1 = out[2000]['sba'][0]['x'], out[2000]['sba'][1]['x']
        assert x1 > x0
    finally:
        m.close()


def test_cash_control_differs_from_scale():
    """Review m4: the 'cash' control keeps the opening book as it is and adds cash b - V0;
    with one bond maturing at month 35 under a 96-month annuity, scaling the bond and adding
    cash need different amounts.  A trial of the cash control holds the book's own units."""
    m = F.build('short', configs_=F.configs('scale') + F.configs('cash'), model_name='FW1ctl')
    try:
        out = _solve(m, paths=(2000, 2004), keys=(0, 1))
        for s in (2000, 2004):
            xs, xc = out[s]['sba'][0]['x'], out[s]['sba'][1]['x']
            assert out[s]['sba'][1]['status'] == 'converged'
            assert abs(xs - xc) > 10.0, (s, xs, xc)
        P = m.Path[2000]
        R = P.Trial[1.1 * P.sba_b0(), 1]
        # (the core scales the book to b - cash by its own V0, which agrees with sba_v0 to ~1e-11)
        np.testing.assert_allclose(R.qty(-1)[0], np.asarray(m.Universe.opening_weights, float),
                                   rtol=1e-9, atol=0)
        assert float(R.opening_cash() @ P.fxv(-1)) == pytest.approx(1.1 * P.sba_b0() - P.sba_v0())
    finally:
        m.close()
