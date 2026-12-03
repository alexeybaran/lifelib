"""PREM-1: premium calibration on the core (live modelx; the 'short' fixture: one bond at month
35 backing a 96-month annuity, base path 0).

Mutations that make these fail: ``frameworks/bermuda/bench/mutations.py`` (results in
``frameworks/bermuda/results/mutations.json``)."""
import pytest

import fw1_fixture as F
from almcore.portfoliolib import StrategySpec
from frameworks.pricing import model as PM, targets as TG
from frameworks.bermuda import model as FM, run as RUN
from model import universe as U

LEAN = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
HOLD = StrategySpec('none', LEAN)
RULE = StrategySpec('rule', LEAN)
LP = StrategySpec('mandate', LEAN + (('reproducibility', 'exact'),))
CFGS = (PM.PricingConfig('hold/npv/root', HOLD), PM.PricingConfig('hold/npv/affine', HOLD, solver='affine'),
        PM.PricingConfig('rule/npv/root', RULE), PM.PricingConfig('rule/npv/affine', RULE, solver='affine'),
        PM.PricingConfig('lp/npv/root', LP), PM.PricingConfig('lp/npv/affine', LP, solver='affine'),
        PM.PricingConfig('rule/margin/root', RULE, target='margin'),
        PM.PricingConfig('rule/irr/root', RULE, target='irr'))
K = {c.name: i for i, c in enumerate(CFGS)}


@pytest.fixture(scope='module')
def priced():
    T, ann, book, w = F.case_book('short')
    m = PM.build_model(T, pricing=CFGS, sba=F.configs(), xtol=1e-4, opening_book=book,
                       opening_weights=w, templates=U.template_books(T, n_issuers=1),
                       liabilities='annuity', annuity=ann, model_name='PREM1')
    res = PM.solve(m, range(len(CFGS)))
    yield m, res, T
    m.close()


def test_root_hits_the_target(priced):
    """Each root's premium meets its target, recomputed from a fresh projection at that
    premium (a Direct item): NPV at 10% = 0; margin: NPV at 8% = 5% of the premium."""
    m, res, T = priced
    P = m.Path[PM.BASE_PATH]
    for name in ('hold/npv/root', 'rule/npv/root', 'lp/npv/root', 'rule/margin/root'):
        r = res[K[name]]
        assert r['status'] == 'converged', (name, r)
        cfg = CFGS[K[name]]
        S_T = P.prem_case(r['x'], K[name])[0]
        K0 = cfg.capital * r['lv0']
        if cfg.target == 'npv':
            assert abs(TG.npv(K0, S_T, 0.10, T)) < 1e-6 * K0
        else:
            assert abs(TG.npv(K0, S_T, 0.08, T) - 0.05 * r['x']) < 1e-6 * K0
        # the residual changes sign across the final bracket
        assert P.prem_resid(r['lo'] - 1.0, K[name]) < 0 < P.prem_resid(r['hi'] + 1.0, K[name])


def test_affine_only_where_affine(priced):
    """Held to the end (no trades), the shareholders' surplus is affine in the premium: the
    affine shortcut (3 projections) matches Brent to its tolerance.  With trades -- the rule
    investing the surplus at decisions, the LP -- it is not: the third evaluation's check fails
    and root is needed."""
    m, res, T = priced
    a, r = res[K['hold/npv/affine']], res[K['hold/npv/root']]
    assert a['status'] == 'converged' and a['evaluations'] == 3
    assert abs(a['x'] - r['x']) <= CFGS[K['hold/npv/root']].xtol + 1e-9 * r['x']
    for name in ('rule/npv/affine', 'lp/npv/affine'):
        assert res[K[name]]['status'] == 'affine_check_failed', res[K[name]]
        root = res[K[name.replace('affine', 'root')]]
        assert abs(res[K[name]]['x'] - root['x']) > 1e-3        # the shortcut would be wrong


def test_irr_and_npv_same_root(priced):
    """For the two-flow stream IRR = 10% and NPV at 10% = 0 are the same premium."""
    m, res, T = priced
    a, b = res[K['rule/irr/root']], res[K['rule/npv/root']]
    assert a['status'] == b['status'] == 'converged'
    assert abs(a['x'] - b['x']) <= 2e-6 + 1e-10 * a['x']


def test_bel_based_price(priced):
    """premium = FW-1 BEL x (1 + margin): FW-1's answer on the same liabilities, then a closed
    form (no root)."""
    m, res, T = priced
    m.Path.prem_keys = ()
    out, _ = RUN.solve_paths(m, tuple(range(2000, 2009)))
    tab = RUN.bel_table(out)
    assert tab['all_converged']
    p = TG.bel_price(tab['bel'], 0.05)
    assert p == pytest.approx(tab['bel'] * 1.05, rel=1e-15)
    # the BEL-based price pays for the worst path; the NPV target on the base path asks less
    assert p > res[K['rule/npv/root']]['x']


def test_horizon_short_of_runoff_keeps_liabilities_owed():
    """Review m1: a pricing horizon that does not end on a valuation close silently dropped the
    liabilities still owed (horizon 30 of a 96-month annuity: 66 payments).  The build now
    values the liabilities at every configuration's last close, and the surplus is net of
    them."""
    T, ann, book, w = F.case_book('short')
    cfg = PM.PricingConfig('rule/npv/h30', RULE, horizon=30, lo=0.01)
    m = PM.build_model(T, pricing=(cfg,), sba=F.configs(), xtol=1e-4, opening_book=book,
                       opening_weights=w, templates=U.template_books(T, n_issuers=1),
                       liabilities='annuity', annuity=ann, model_name='PREM1h30')
    try:
        P = m.Path[PM.BASE_PATH]
        assert 29 in m.Path.closes
        owed = P.liab_value(29)
        assert owed > 60 * 1000 * 0.8
        p = 1.2 * P.liab_value(-1)
        S_T, peak, end = P.prem_case(p, 0)
        assert S_T == pytest.approx(end - owed, rel=1e-12)
    finally:
        m.close()
    # the pricing layer on a model whose closes miss the horizon: refused, never dropped
    m = PM.extend(FM.build_model(T, configs=F.configs(), xtol=1e-4, opening_book=book,
                                 opening_weights=w, templates=U.template_books(T, n_issuers=1),
                                 liabilities='annuity', annuity=ann, model_name='PREM1h30b'),
                  (cfg,))
    try:
        P = m.Path[PM.BASE_PATH]
        assert 29 not in m.Path.closes
        with pytest.raises(Exception, match='needed at close 29'):     # (modelx wraps it)
            P.prem_case(1.2 * P.liab_value(-1), 0)
    finally:
        m.close()
