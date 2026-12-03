"""FW-1 funding solve on synthetic trials (no model): the answer is the predicate's least
feasible b to the tolerance, whatever the residual guide does; every status is reachable.

Mutations that make these fail: ``frameworks/bermuda/bench/mutations.py`` (results in
``frameworks/bermuda/results/mutations.json``)."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import almcore_path  # noqa: E402,F401

from frameworks.bermuda.solve import TrialSummary, funding_solve, scan  # noqa: E402


def make_trial(bstar, slope_lo=1.3, slope_hi=1.0, shift=0.0, pred=None, calls=None):
    """A trial whose predicate is b >= bstar (or ``pred``) and whose residual is piecewise
    linear with a root at bstar + shift."""
    def trial(b):
        if calls is not None:
            calls.append(b)
        r = b - (bstar + shift)
        r = r * (slope_hi if r >= 0 else slope_lo)
        f = pred(b) if pred else b >= bstar
        return TrialSummary(b=b, feasible=bool(f), first_fail=-1 if f else 5, peak_shortfall=0.0,
                            min_liquidity=0.0, end_value=r, end_liability=0.0, residual=r)
    return trial


@pytest.mark.parametrize('b0', [50.0, 97.0, 100.0, 103.0, 400.0])
def test_converges_to_least_feasible(b0):
    bstar = 101.23456789
    r = funding_solve(make_trial(bstar), b0, xtol=1e-6)
    assert r.status == 'converged', r
    assert bstar <= r.x <= bstar + 1e-6 and r.lo < bstar
    assert r.trials <= 14, (r.trials, r.phases)


def test_bracket_independent_answers():
    """Different starting points and an explicit bracket give the same answer to xtol."""
    bstar = 7.5e7 * (1 + 1 / 3)
    t = make_trial(bstar, slope_lo=2.0, slope_hi=0.7)
    xs = [funding_solve(t, b0, xtol=10.0).x for b0 in (5e7, 1e8, 2e8)]
    xs.append(funding_solve(t, None, xtol=10.0, lo=5e7, hi=2e8).x)
    assert max(xs) - min(xs) <= 10.0 and min(xs) >= bstar


def test_residual_root_offset():
    """The residual's root 1% above the switch: the answer is still the predicate's."""
    bstar = 1000.0
    r = funding_solve(make_trial(bstar, shift=10.0), 900.0, xtol=1e-4)
    assert r.status == 'converged' and bstar <= r.x <= bstar + 1e-4


def test_residual_useless():
    """A residual with the wrong sign everywhere: bracket by geometric steps, then bisect."""
    def trial(b):
        f = b >= 333.0
        return TrialSummary(b, f, -1, 0, 0, 1.0, 0, 1.0)
    r = funding_solve(trial, 100.0, xtol=1e-6, max_bracket=20)
    assert r.status == 'converged' and 333.0 <= r.x <= 333.0 + 1e-6
    assert 'residual_sign' in r.flags


def test_each_b_once():
    calls = []
    r = funding_solve(make_trial(55.5, calls=calls), 50.0, xtol=1e-7)
    assert r.status == 'converged'
    assert len(calls) == len(set(calls)) == r.trials


def test_non_monotone_detected_by_verify():
    """Infeasible on (100.5, 101] above a first switch at 100: a verification trial there
    finds it."""
    def pred(b):
        return b >= 100.0 and not (100.5 < b <= 101.0)
    r = funding_solve(make_trial(100.0, pred=pred), 99.0, xtol=1e-6, verify=(0.008,))
    assert r.status == 'non_monotone'


def test_non_monotone_hole_found_by_verify_below():
    """Infeasible on a hole (150, 160] above the true switch at 100, the start inside it (a
    mid-horizon shortfall with a positive terminal surplus: the residual disagrees with the
    predicate, so it is not used): the bisection settles on the hole's upper edge; a
    verification trial 30% below it is feasible -> non_monotone.  Without such a probe the
    points seen are consistent and the error is invisible to the solver -- the grid scan
    (bench/monotonicity.py) is the check of record."""
    def pred(b):
        return b >= 100.0 and not (150.0 < b <= 160.0)
    t = make_trial(100.0, pred=pred)
    r0 = funding_solve(t, 155.0, xtol=1e-6)
    # 'converged' on the points visited -- a wrong answer, and the result says it is not
    # certified (review m2): no step below the answer was verified
    assert r0.status == 'converged' and abs(r0.x - 160.0) < 1e-5
    assert r0.monotonicity_verified is False
    r = funding_solve(t, 155.0, xtol=1e-6, verify=(-0.3,))
    assert r.status == 'non_monotone' and r.monotonicity_verified is False
    ok = funding_solve(make_trial(100.0), 155.0, xtol=1e-6, verify=(-0.3, -0.01, 0.01))
    assert ok.status == 'converged' and ok.monotonicity_verified is True


def test_bracket_not_found():
    never = make_trial(1e300, pred=lambda b: False)
    r = funding_solve(never, 1.0, xtol=1e-6, max_bracket=8)
    assert r.status == 'bracket_not_found' and math.isnan(r.x)
    always = make_trial(0.0, pred=lambda b: True)
    r2 = funding_solve(always, 1.0, xtol=1e-6, max_bracket=60, b_min=0.0)
    assert r2.status == 'bracket_not_found'
    r3 = funding_solve(never, 1.0, xtol=1e-6, b_max=1.5, max_bracket=60)
    assert r3.status == 'bracket_not_found'


def test_max_iter():
    r = funding_solve(make_trial(101.0), 50.0, xtol=1e-9, max_trials=4)
    assert r.status == 'max_iter' and r.trials == 4
    r2 = funding_solve(make_trial(101.0), 50.0, xtol=1e-9, narrow=False, maxiter=3)
    assert r2.status == 'max_iter'


def test_scan_monotone():
    t = make_trial(10.0)
    s = scan(t, [8, 9, 9.99, 10, 11, 12])
    assert s['monotone'] and s['switches'] == [2]
    t2 = make_trial(10.0, pred=lambda b: b >= 10 and b != 11)
    s2 = scan(t2, [8, 9, 10, 11, 12])
    assert not s2['monotone'] and s2['switches'] == [1, 2, 3]


# ---------------------------------------------------------------- the trial's predicate

class _StubRun:
    """A finished run as ``summarise`` reads it: cash by month (one currency), the value
    after the last month, no sales."""
    def __init__(self, cash, end_value):
        import numpy as np
        self._cash = [np.array([c]) for c in cash]
        self._end = end_value

    def v0(self):
        return 0

    def last(self):
        return len(self._cash) - 1

    def cash(self, t):
        return self._cash[t]

    def shortfall(self, t):
        return max(0.0, -float(self._cash[t][0]))

    def value(self, t):
        return self._end

    def plan(self, t):
        from types import SimpleNamespace
        return SimpleNamespace(sell_units=())


def _summ(run, liab_end=0.0, **cfg):
    import numpy as np
    from frameworks.bermuda import assumptions as A, model as FM
    s = FM.summarise(run, 100.0, A.TrialConfig(**cfg), lambda t: np.ones(1),
                     lambda t: np.array([1.0]), liab_end, 0.0)
    return TrialSummary.from_tuple(s)


def test_predicate_borrowing_mid_horizon():
    """Borrowing in month 2 fails the trial although the end is solvent (no roll-forward of
    a deficit, S1 ¶28(34)(d)-(e)); round-off below cash_tol_rel x b does not."""
    s = _summ(_StubRun([5.0, 1.0, -0.5, 3.0, 10.0], 10.0))
    assert not s.feasible and s.first_fail == 2 and s.peak_shortfall == 0.5
    ok = _summ(_StubRun([5.0, 1.0, -0.5e-7, 3.0, 10.0], 10.0))      # 5e-8 < 1e-9 x 100
    assert ok.feasible and ok.first_fail == -1


def test_predicate_terminal_condition():
    """No borrowing, but the end value below the liability value then owed: infeasible
    ('runoff'), feasible when the condition is off ('none')."""
    run = _StubRun([5.0, 4.0, 3.0], 8.0)
    s = _summ(run, liab_end=9.0)
    assert not s.feasible and s.first_fail == 3 and s.residual == -1.0
    assert _summ(run, liab_end=9.0, terminal='none').feasible
    assert _summ(run, liab_end=7.5).feasible


def test_probe_below_borrowing_tolerance():
    """Review m3: the predicate switches delta = 1e-6 b below the residual's root (a
    borrowing tolerance of 1e-6 b): with xtol = 1e-9 b the narrowing probes at +-4 xtol landed
    feasible and the whole bracket was bisected (27 trials in the review's case).  Now the
    probes step down until infeasible (or start at ``probe_min``); inside the tolerance band
    the residual carries no information, so ~log2(delta / xtol) bisections remain -- the model
    therefore never asks for xtol below the borrowing tolerance (``sba_solve``), where the
    solve takes 9 trials."""
    bstar = 541_593.93
    delta = 1e-6 * bstar
    t = make_trial(bstar, pred=lambda b: b >= bstar - delta)
    for kw in ({}, {'probe_min': delta}):
        r = funding_solve(t, 583_978.18, xtol=1e-9 * bstar, **kw)
        assert r.status == 'converged' and bstar - delta <= r.x <= bstar - delta + 1e-9 * bstar
        assert r.trials <= 23, (kw, r.trials, r.phases)
        r = funding_solve(t, 583_978.18, xtol=delta, **kw)        # the model's clamp
        assert r.status == 'converged' and bstar - delta <= r.x <= bstar
        assert r.trials <= 10, (kw, r.trials, r.phases)


def test_close_fewer_trials():
    """F2: a curved residual like W1's (slope 1.2 at the root, rising away from it) and a
    switch a borrowing tolerance below the root.  By default the narrowing stops on the
    predicate's bracket and closes it with one trial across a settled root estimate: fewer
    trials in total than Brent to its own tolerance (``close=False``), never more on any
    start, the same answer to xtol, and the predicate bracketed within xtol."""
    bstar = 546_142.295
    delta = 1e-9 * bstar
    xtol = 1e-7 * 583_978.18

    def trial(b):
        d = b - bstar
        r = d * (1.2 + 0.3 * d / bstar) * (1.0 + 0.05 * math.tanh(d / 1e3))
        f = b >= bstar - delta
        return TrialSummary(b=b, feasible=bool(f), first_fail=-1 if f else 5,
                            peak_shortfall=0.0, min_liquidity=0.0, end_value=r,
                            end_liability=0.0, residual=r)
    n_on = n_off = 0
    for b0 in (583_978.18, 560_000.0, 530_000.0, 600_000.0, 547_000.0):
        on = funding_solve(trial, b0, xtol=xtol, probe_min=delta)
        off = funding_solve(trial, b0, xtol=xtol, probe_min=delta, close=False)
        for r in (on, off):
            assert r.status == 'converged'
            assert bstar - delta <= r.x <= bstar - delta + xtol and r.x - r.lo <= xtol
        assert on.trials <= off.trials, (b0, on.history, off.history)
        # no trial once the predicate's bracket is within xtol
        lo_, hi_ = -math.inf, math.inf
        for i, (b, f, *_) in enumerate(on.history):
            assert hi_ - lo_ > xtol, (b0, i, on.history)
            lo_, hi_ = (lo_, min(hi_, b)) if f else (max(lo_, b), hi_)
        n_on += on.trials
        n_off += off.trials
    assert n_on < n_off, (n_on, n_off)


# W1 (exact) paths 2000 and 2004: the (b, residual) of every trial of a solve before F2
W1_RESIDUALS = {
    2000: [(536206.650318, -11600.81732), (545549.211568, -752.7535472),
           (546140.779901, -1.941467076), (546142.257326, -0.04838785485),
           (546142.295058, -4.611756038e-05), (546142.309658, 0.01978695837),
           (546187.42947, 59.3602233), (583978.177772, 47717.90143)],
    2004: [(556432.042749, -7658.435769), (562433.942484, -350.4711591),
           (562703.587657, -1.259559286), (562704.496289, -0.06944837911),
           (562704.549118, -0.0002519455303), (562704.563717, 0.01993556253),
           (562718.154766, 18.93359135), (583978.177772, 27490.48625)]}


@pytest.mark.parametrize('path', sorted(W1_RESIDUALS))
def test_close_on_w1_residual(path):
    """F2 on W1's own residual (piecewise linear through the trials of a solve before F2; 8
    trials each then): the narrowing stops when the predicate's bracket is within xtol, and
    the solve takes 7 trials; without ``close``, 8 and 9."""
    import bisect
    pts = W1_RESIDUALS[path]
    xs, rs = [x for x, _ in pts], [r for _, r in pts]

    def res(b):
        i = min(max(bisect.bisect(xs, b), 1), len(xs) - 1)
        return rs[i - 1] + (rs[i] - rs[i - 1]) * (b - xs[i - 1]) / (xs[i] - xs[i - 1])
    lo, hi = xs[0], xs[-1]
    for _ in range(200):
        lo, hi = ((lo + hi) / 2, hi) if res((lo + hi) / 2) < 0 else (lo, (lo + hi) / 2)
    root, b0 = hi, 583978.177772
    xtol, delta = 1e-7 * b0, 1e-9 * hi

    def trial(b):
        f = b >= root - delta
        return TrialSummary(b=b, feasible=bool(f), first_fail=-1 if f else 5,
                            peak_shortfall=0.0, min_liquidity=0.0, end_value=res(b),
                            end_liability=0.0, residual=res(b))
    on = funding_solve(trial, b0, xtol=xtol, probe_min=delta)
    off = funding_solve(trial, b0, xtol=xtol, probe_min=delta, close=False)
    assert on.status == off.status == 'converged'
    assert root - delta <= on.x <= root - delta + xtol
    assert on.trials == 7 and off.trials > on.trials, (on.trials, off.trials, on.phases)


def test_candidate_modes():
    """F3: the candidate mode is a configuration setting; 'predefined' is refused at build
    (it needs the core's path-level pool, CORE-1), never run silently as 'adhoc'."""
    from frameworks.bermuda import assumptions as A, model as FM
    assert A.TrialConfig().candidates == 'adhoc'
    with pytest.raises(ValueError, match='candidates'):
        A.TrialConfig(candidates='shared')
    cfg = A.TrialConfig(candidates='predefined')

    class _M:                       # extend refuses before touching the model
        pass
    with pytest.raises(NotImplementedError, match=r'Path\.pool_struck\(dm, key\)'):
        FM.extend(_M(), (cfg,), 1.0)


def test_no_decisions_is_a_diagnostic_only():
    """'none' (no decisions) is a diagnostic configuration, not an offered inner strategy."""
    from frameworks.bermuda import assumptions as A, diagnostics as DG
    c = DG.no_decisions()
    assert c.strategy.kind == 'none' and c.name.startswith('diag/')
    assert 'none' not in A.INNER
    assert all(x.strategy.kind != 'none' for x in A.default_configs())


def test_bel_table_incomplete():
    """Review m6: a path that did not converge makes the BEL 'incomplete' (a lower bound over
    the converged paths), named, never NaN-poisoned or order-dependent; ties bind the lowest
    path id."""
    from frameworks.bermuda import run as RUN
    def r(x, st='converged'):
        return {'sba': {0: {'x': x, 'status': st, 'trials': 5, 'xtol': 0.1}}}
    for order in ((2000, 2001, 2002, 2003), (2003, 2002, 2001, 2000)):
        per = {s: v for s, v in zip(order, [None] * 4)}
        base = {2000: r(10.0), 2001: r(math.nan, 'bracket_not_found'), 2002: r(12.0),
                2003: r(12.0)}
        per = {s: base[s] for s in order}
        tab = RUN.bel_table(per)
        assert tab['bel'] == 12.0 and tab['binding'] == 2002
        assert tab['status'] == 'incomplete' and tab['not_converged'] == [2001]
        assert tab['monotonicity_verified'] is False
    tab = RUN.bel_table({2000: r(10.0), 2001: r(11.0)})
    assert tab['status'] == 'converged' and tab['bel'] == 11.0


def test_dd_coverage_and_eligibility():
    """Review m5: every rating of the BMA table has a cost (BB and below too); a package the
    table does not cover and that is not local-currency government of a listed issuer is
    refused; AAA is eligible (investment grade)."""
    import numpy as np
    import pytest as _pt
    from almcore.assetlib import books
    from model import universe as U
    from frameworks.bermuda import assumptions as A
    hc = A.dd_haircuts()
    def bond(rating, issuer):
        return dict(type='BOND', ccy='USD', disc='USD.OIS', tenor='6M', dc='Thirty360.BondBasis',
                    coupon=0.05, zs=0.0, effective=U.serial(2024, 6, 28),
                    termination=U.serial(2030, 6, 28), liq_rank=4, issuer=issuer, rating=rating,
                    sector='CORP', par=('pvc', 1.0), label=f'{rating} bond', **U.USD_KW)
    bk = books.prepare([bond(r, 'X') for r in A.RATINGS_DD] + [bond('GOV', 'UST')],
                       U.conventions())
    A.check_dd_coverage(bk)
    rates = hc.rates(bk, 'receipts', held=np.full(bk.npkg, 13))
    assert np.all(rates[:-1] > 0) and rates[-1] == 0.0
    assert rates[A.RATINGS_DD.index('BB')] == _pt.approx(A.dd_cumulative('BB')[1])
    for bad in (bond('GOV', 'ITALY'), bond('NR', 'X'), bond(None, 'X')):
        with _pt.raises(ValueError, match='no default'):
            A.check_dd_coverage(books.prepare([bad], U.conventions()))
    assert 'AAA' in dict(A.SBA_PARAMS)['eligible'][0][1]
