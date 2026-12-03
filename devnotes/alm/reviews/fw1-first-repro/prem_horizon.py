"""PREM-1: a pricing configuration with a horizon whose last month is not a valuation close
silently drops the liabilities still owed (prem_case: lend = 0 when last not in closes) --
FW-1's sba_liab_end raises in the same situation.  'short' fixture (T = 108; closes 11, 23,
..., 107), hold strategy, NPV target, horizon 30 (last month 29) vs horizon 36 (last 35, a close).
usage: ALMCORE_PURE=1 python prem_horizon.py CORE_DIR"""
import sys
sys.path.insert(0, sys.argv[1] + '/frameworks/tests')
import fw1_fixture as F  # noqa
from almcore.portfoliolib import StrategySpec
from frameworks.pricing import model as PM
from model import universe as U
LEAN = (('operating_cash', 0.0), ('buffer_method', 'none'), ('ladder_buffer', -1.0))
HOLD = StrategySpec('none', LEAN)
CF = (PM.PricingConfig('hold/npv/H30', HOLD, horizon=30), PM.PricingConfig('hold/npv/H36', HOLD, horizon=36),
      PM.PricingConfig('hold/npv/H30/wide', HOLD, horizon=30, lo=0.01))
T, ann, book, w = F.case_book('short')
m = PM.build_model(T, pricing=CF, sba=F.configs(), xtol=1e-4, opening_book=book, opening_weights=w,
                   templates=U.template_books(T, n_issuers=1), liabilities='annuity', annuity=ann,
                   model_name='PREMH')
try:
    P = m.Path[PM.BASE_PATH]
    print('closes', tuple(m.Path.closes)[:6], '...', '29 in closes:', 29 in m.Path.closes)
    res = PM.solve(m, (0, 1, 2))
    for k, r in res.items():
        print(CF[k].name, 'premium', round(r['x'], 4), r['status'], 'LV0', round(r['lv0'], 4))
    # what the 30-month projection actually owes after month 29: remaining annuity payments
    owed = sum(1000.0 for t in range(30, 96))
    print('undiscounted annuity payments still owed after month 29:', owed,
          )
finally:
    m.close()
