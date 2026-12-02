"""assetlib: contracts -> prepared leg books (packages of legs) -> unit economics.

* ``books``   contract dicts -> ``LegBook`` (BondPortfolio schedules via ``sched``);
  ``take`` / ``concat`` / ``reprice`` for cohorts and candidate pools.
* ``legkern`` the one leg kernel (values, sparse analytic risk, receipts, package FX).
* ``risk``    the bridge from marketlib shocks to kernel columns; ``value_risk`` /
  ``values`` / ``receipts``: the unit-economics entry points (R, V, K).
"""
from . import books, legkern, risk
from .books import Labels, LegBook, prepare, take, concat, reprice
from .risk import RiskPlan, values, value_risk, receipts, UnitValues
