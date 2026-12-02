# X-INT — the integrated asset / derivative / cash / portfolio core (REPORT)

**Status:** done, 2026-12-02, one session alone on a 4-core machine. CPython 3.13.18, Cython
3.3.2, numpy 2, QuantLib 1.44 (oracle), modelx / modelx-cython at the owner's
`claude/lifelib-asset-alm-library-s3l80l` (P-FIX merged). Builds in `~/alm_build/x-int`.
Raw numbers: `results/`; `rerun.sh` reproduces the headline from built artifacts.
Interfaces as built: [`INTERFACES.md`](INTERFACES.md).

## What was built

* **`almcore/`** (one package, one set of conventions, ~2,900 lines): `scenariolib` (X-MKT's
  schema, G2++ adapters, derived sets; + node dates, spread views, stressed and forward
  paths, a foreign projection curve), `marketlib` (X-MKT's `MarketContext` + dates, FX quote,
  fixing table, per-day memo; shocks; `IndexDef`), `assetlib` (X-DERIV's leg books and leg
  kernel re-based on the context; `RiskPlan`; `values` / `value_risk` / `receipts`),
  `portfoliolib` (reductions, trade application, free-unit sales, CSA table, collateral, net /
  gross buffer), `solverlib` (X-SBA + X-PREM reconciled, never raising). Kernels (`context`,
  `legkern`) in Cython pure-Python mode; `build_ext.py` compiles them in a copy outside the
  repository; `ALMCORE_PURE=1` runs everything as Python.
* **One modelx model** (`model/build.py`): `Scenarios` → `Market[as_of_month, scen_id, shock]`
  → `Assets[scen_id]` (cohort 0, candidate pools at par) → `Liabilities[scen_id]` (dv01_sec
  MYGA_US_SEC through the adapter, shipped 14 model points, reading the same contexts) →
  `Portfolio[scen_id]` (cohorts incl. derivative packages, cash per currency, collateral per
  netting set, encumbrance, identity Cells, strategy rules) → `Results[scen_id]`. Two
  currencies (USD reporting, EUR), seven curve roles, two CSAs. Paths: deterministic forward
  path (0), G2++ (1..1000, lifelib's ESG for USD + a NumPy G2++ for EUR, lognormal FX, OU
  credit spreads supplied by the scenario), a stress path (9001). Horizons 120 and 360 months.
* **Opening book** (shipped size, 18 units): USD government and A/BBB credit bonds, FRNs, an
  asset-swapped bond (bond + payer IRS), an EUR bond hedged by an XCCY (one unit), an EUR
  bond + 1y FX forward (one unit), portfolio USD/EUR swaps. Scaled books of 10,000 units in
  the same family mix for W1/W2.
* **Strategy** (annual, policy Cells): sell to the liquidity floor (cash floor + margin
  buffer); invest the excess from a 27-candidate pool (15 USD bonds on three credit roles,
  the hedged EUR bond package, USD and EUR par swaps, an FX forward) by NNLS on the USD
  key-rate gap with a budget row; hedge the residual EUR FX delta with FX forward packages;
  close each currency's five key-rate gaps with par swaps; monthly: sell only if short.

PLACEHOLDER_RESULTS
