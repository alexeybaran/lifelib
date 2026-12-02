"""almcore: the integrated asset / derivative / cash / portfolio core (X-INT).

Packages (stateless, no caches; kernels in Cython pure-Python mode with a Python fallback):

* ``scenariolib``  ScenarioSet schema, G2++ adapters, derived sets (conditional views,
  shifted paths for prescribed scenarios, stressed paths, the deterministic forward path).
  Nothing regulatory: prescribed shifts, eligibility, haircut tables and capital factors
  are framework-layer data (``frameworks/``) plugged into these mechanisms.
* ``marketlib``    MarketContext (one path node + one shock), shocks, fixing tables.
* ``assetlib``     contracts -> prepared leg books (packages of legs) -> unit economics
  (receipts R, values V, risk K) via one leg kernel.
* ``portfoliolib`` reductions over holdings, trade application, funding sales, collateral.
* ``solverlib``    root / least_feasible / root_affine returning status results.

The compiled build (``build_ext.py``) is a copy of this package outside the repository with
the kernels compiled in place; ``ALMCORE_PATH`` (default ``~/alm_build/x-int/pkg``) selects it
when ``ALMCORE_PURE`` is not set.  Kernel types (``MarketContext``, ``Book``) must all come
from the same copy.
"""
