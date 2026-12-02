# X-INT — the integrated asset / derivative / cash / portfolio core (REPORT)

**Status:** done, 2026-12-02, one session alone on a 4-core machine (load 0.4-1.3 during
timings). CPython 3.13.18, Cython 3.3.2, QuantLib 1.44 (oracle only), modelx / modelx-cython
at the owner's `claude/lifelib-asset-alm-library-s3l80l`. Builds outside the repository
(`~/alm_build/x-int`). `rerun.sh` reproduces the headline from built artifacts in ~30 s
(`results/rerun_check.txt`). Interfaces as built: [`INTERFACES.md`](INTERFACES.md).

## What was built

* **`almcore/`** (3,400 lines, one set of conventions): `scenariolib` (X-MKT + dates, spread
  views, stressed/forward paths), `marketlib` (X-MKT context + date, FX quote, fixings, day
  memo), `assetlib` (X-DERIV legs and kernel on the context; `RiskPlan`), `portfoliolib`
  (reductions, trades, sales, CSA table, collateral, buffer), `solverlib` (X-SBA + X-PREM). Kernels in Cython pure-Python mode,
  compiled by `build_ext.py`; `ALMCORE_PURE=1` runs everything as Python (tests pass both ways).
* **One modelx model** (`model/`, 1,700 lines): `Scenarios` → `Market[as_of_month, scen_id,
  shock]` → `Assets[scen_id]` → `Liabilities[scen_id]` (dv01_sec MYGA_US_SEC, **shipped 14
  model points**, reading the same contexts) → `Portfolio[scen_id]` → `Results[scen_id]`;
  `Strategy` holds parameters. USD (reporting) + EUR, seven curve roles, two CSAs. Paths:
  deterministic forward path (0), G2++ (1..1000: lifelib's ESG for USD, NumPy G2++ for EUR,
  lognormal FX, OU spreads supplied by the scenario), stress path 9001 (path 0, then from node
  30 USD −150bp, EUR −100bp, EUR +8%, spreads +50bp). Horizons 120 and 360 months, 9 and 29
  annual decisions.
* Opening book: 18 units in 6 families (USD government / A / BBB bonds, FRNs, an asset swap,
  an EUR bond + XCCY, an EUR bond + FX forward, USD/EUR swaps); scaled books of 10,000
  (run-off) and 5,000 (long terms) units in the same mix.
* Strategy (annual): sell to a floor (1% of liabilities + margin buffer); invest the excess
  from a 27-candidate pool (NNLS on the USD key-rate gap with a budget row); hedge residual
  EUR FX delta with FX forwards; close each currency's key-rate gap with par swaps.

## Verification

| Check | Result |
|---|---|
| QuantLib parity, 12 instruments (fixed bonds on OIS / spread role / foreign CSA curve, FRN, 4 IRS incl. pay lag and single-curve, FX forward, XCCY, two packages), t0 and a later date with fixings | worst 2.2e-16 per unit |
| Risk: analytic kernel columns vs shocked contexts (14 shocks × 12 × 2 dates); vs QuantLib on shocked nodes | 1.4e-15; 5.9e-16 |
| Identities by currency incl. collateral, every month (cash / value / sum of parts / collateral = MTM / units) | ≤ 3e-17 / 3e-16 / 1.1e-15 / 2e-17 of balance / exact |
| Independent plain-Python replay (cash, units, collateral) | ≤ 1.2e-14 rel / exact / exact |
| No look-ahead: kernel (later fixings and nodes corrupted); model (stress path vs path 0) | values unchanged; all months closing before the jump bit-identical, first difference in month 29 |
| live == exported == compiled (T=120, three paths) | bit-equal on paths 0 and 9001; G2++ path: liability PV 9e-17, key-rate sensitivities 4e-13, swap units 4e-12 (compiled collect sums in C, amplified by differences and a linear solve) |
| Tests | 9 pass compiled, 9 pass pure Python |

**Stress path** (margin call in month 29; buffer sized at decision 23):

| Buffer | Buffer @23 | Call m29 | Liability payment m29 | Liquidity before sales | Sold m29 | Sold m29-33 |
|---|---:|---:|---:|---:|---:|---:|
| none | 0 | −55,412 | 21,032 | −58,722 | 52,206 | 129,882 |
| 1.0 × net | 36,001 | −54,096 | 21,032 | −21,421 | 19,678 | 106,617 |
| 1.0 × gross | 35,954 | −54,131 | 21,032 | −21,505 | 19,756 | 106,670 |
| 1.5 × net | 53,976 | −53,439 | 21,032 | −2,797 | 2,570 | 95,001 |

With 1.5× the call is met from the buffer; with none it forces 52k of sales. The 1.0× linear
rates-only estimate under-sizes the call by a third (the stress also moves FX and spreads).

## Performance (compiled, one core, fresh process, 7 repeats, min)

| Run (360 months, 29 decisions, path 0) | market | liabilities (14 pol.) | cohort 0 | portfolio run (packages) | report | peak RSS |
|---|---:|---:|---:|---:|---:|---:|
| shipped book, 18 units | 0.36 s | 0.67 s | 0.04 s | 0.48 (0.42) s | 0.16 s | 539 MB |
| 10,000 units run-off (10,000 → 2,567 → 1,027 → 173 live at 0/10/20/30y; 542k live flows max) | 0.35 | 0.66 | 1.08 | 1.11 (1.01) | 1.13 | 935 MB |
| 5,000 units, long terms (5,000 → ~1,250-1,570 live after year 10: funding sales) | 0.36 | 0.65 | 1.71 | 1.19 (1.11) | 0.96 | 790 MB |

* Assets + portfolio (market + cohort 0 + run): **2.5 s** (10,000 run-off) and **3.3 s**
  (5,000 long) for 360 months, against W1's 5 s for 600 months. Valuation costs 15-19 ns per
  live flow-month; it is 70-80% of asset time because **every cohort is valued every month**
  (variation margin needs derivative MTM monthly; sales need cash-part values). The modelx
  Cell layer is ~0.1 s of the run. Not reached: a sustained 5,000 active units for 600 months
  (the 14-policy liability book runs off and the strategy sells), and 10,000 policies.
* **W2** (10,000 mixed units, 513k live flows, 7 analytic columns: 5 KR + spread + FX):
  **23.6 ms** (median 24.0); 16 columns 32.3 ms; value only 6.0 ms. Budget 25 ms: met.
* By runtime (T=120, shipped book): total live 129.5 s / exported 11.6 s / compiled 0.76 s;
  liabilities are 99.5% / 96% / 46% of it; assets + portfolio 0.49 / 0.43 / 0.38 s.
* Cached per run (10,000 units): scenario data 134 MB; per month a context (6 KB + 24 KB
  memo) and a `UnitValues` per cohort (344 KB for cohort 0: 124 MB over the run); R block
  39 MB. Nothing is retained for unselected candidates.

## What did not fit together (the main finding)

1. **Two markets.** X-DERIV priced on its own `Market` (log-linear DF on a day grid, own
   fixing table, FX quote with spot date); X-MKT's context had no calendar date, no spot lag,
   FX as "value today", fixings from curve history. The context gained a node date, a spot
   day, the **quote** (computed from the unshocked node, fixed under rate shocks), a cut view
   of a fixing table and a per-day memo; the kernel reads the context directly (typed
   `cimport`). Interpolation is X-MKT's linear-in-zero (QuantLib `ZeroCurve`), not X-DERIV's
   `DiscountCurve`; parity was re-established on the new curve.
2. **Two shock mechanisms.** X-MKT shocks nodes and builds one context per shock; X-DERIV
   applies analytic per-flow deltas in one pass. They agree (1.4e-15) only for continuous
   compounding, linear-zero interpolation, key tenors on grid nodes and continuous spread
   roles. Annual compounding (now an attribute of the shock) cannot be analytic. `RiskPlan`
   routes each shock; one `Shock` list now serves assets and liabilities.
3. **Two spread notions.** Instrument z-spread (X-DERIV, continuous) vs bucket spread curves
   (X-MKT, generator default *annual*). A rate shock passes through an annual spread role
   non-linearly, breaking the fast path: the generator default became continuous; both kept.
4. **Two time bases on one context.** Liabilities count `m/12`, assets Act/365F days; the
   schema had no dates. Node `m` is now a month-end date and a flow's month is
   `node u < date ≤ node u+1`. QuantLib parity needs whole-day nodes, so the oracle runs on a
   day-grid set.
5. **Indices defined three times** (X-MKT role labels, X-DERIV `INDICES`, the fixing model):
   merged into one `IndexDef`. The two-currency generator had **no foreign projection curve**
   (EUR floaters, XCCY need one): added, changing the role layout from 6 to 7.
6. **Labels couple books and sets.** Books carry integer codes for currency, curve role and
   index; a book prepared against one role order is silently wrong on another set. `Labels`
   is taken from the set; there is no runtime check yet.
7. **`Market` key order**: ARCHITECTURE `Market[s, v, shock]` vs dv01_sec
   `Market[as_of_month, scen_id, shock]`, called positionally by liability formulas: dv01's
   kept. The §2.1 names (`s`, `v`) are not what the liability library uses.
8. **R and V/K have different rows.** Receipts are per **leg** (currency is a leg attribute);
   values and risk per **package** (the tradable unit). ARCHITECTURE §3's single index `i`
   for R, V and K does not hold with derivatives.
9. **"V at decision dates" is not a default with collateral**: VM needs every derivative
   cohort valued monthly, and that monthly valuation dominates asset time and memory.
10. **Strategy cannot be its own Space**: rules read the run's state, and a `Strategy[s]`
    referring to `Portfolio[s]` and back needs mutual item references. Rules are replaceable
    Cells inside `Portfolio`; parameters live in `Strategy`.
11. The margin buffer needs both stress directions and the overlay bought at the same
    decision; evaluating the pool twice re-hits defect 12 (uncached Cells cannot share).
12. Solvers: X-SBA raised `BracketError`, X-PREM returned status: unified as status only.
13. Schedules are prepared before the run (a Cell cannot drive BondPortfolio); par rates are
    set in the run by an affine reprice.

## Generic core vs policy vs framework

Regulatory content is kept out of the core (ARCHITECTURE §4.6a): the nine Bermuda SBA paths
moved from `scenariolib` to `frameworks/bermuda_sba.py` on a generic `shifted` set.
INTERFACES §8-9 map the five framework-neutral calls to the code (offered / missing:
projection with an opening portfolio as an argument, aggregation, haircuts, eligibility) and
list what is still framework-flavoured.


Generic: `almcore`; `Portfolio`'s accounting Cells; `Market`, `Assets`, the `Liabilities`
adapter. Policy: `Strategy` parameters and the rule Cells `buffer`, `floor`, `rebalance`,
sale priority, FX sweep. **New instrument family**: a `_legs` builder in `assetlib/books.py` (3-17 lines per
family in X-DERIV; no kernel code). **New currency**: roles and an `IndexDef` in the set,
a CSA row; the strategy's column map. **New strategy rule**: replace `rebalance(t)` (it must
return `book`, `units`, `sale`, `cost`).

## Platform gaps (reproducers)

* A Cell named `info` is shadowed by `Space.info` for outside callers (again; renamed).
* modelx-cython's sample runner asserts `sys.path[0]` is its own: a sample that prepends a
  path fails with a bare `AssertionError` (worked around in `model/compile.py`).
* Compiled Space parameters are sized from the trace: an un-sampled `scen_id` raises at run
  time unless the spec declares it (`results/spec120.py`).
* No release of per-month valuations (P-SCOPE); no cache inventory in compiled models.
  Compile: 12-16 min per horizon.

## Not built / not run

Sustained W1 (5,000 active, 600 months, 10,000 policies); worker runs; a funding solve over
prescribed paths (INTERFACES §8; needs the recursion as a reusable trial, i.e. P-SCOPE);
non-cash collateral, thresholds, IM (structure reserved); overnight legs; pre-t0 fixings.

## Open questions for the owner

1. Keep dv01_sec's `Market` key and names, or rename the liability library to §2.1's?
2. Should monthly valuation be restricted to derivative legs (VM) with cash instruments valued
   only in sale months — at the price of a second valuation path?
3. Buffer policy: is a linear rates-only estimate with a multiplier acceptable, or should the
   buffer be sized on the full composite stress by revaluation?
4. Should books carry their `Labels` and be checked against the set at valuation?
