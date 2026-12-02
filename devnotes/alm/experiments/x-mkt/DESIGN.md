# X-MKT design — `scenariolib` schema and `marketlib` MarketContext

**Status:** prototype, 2026-12-01. Code in this directory (`scenariolib/`, `marketlib/`,
`assetkern.py`, `model/`), tests in `tests/`, measurements in `REPORT.md`.
Subject: ARCHITECTURE §4.1. Owner decisions used: five key-rate shocks at 2/5/10/20/30 years
(D-M0); align with lifelib-assets' conventions (D-UPSTREAM).

## 1. Split of responsibilities

| Layer | Holds | Behaviour |
|---|---|---|
| `scenariolib.schema.ScenarioSet` | labels + a *source* of paths | none: `path(s)` returns arrays |
| `scenariolib.{g2pp, derived, bondportfolio}` | generators, derived sets, oracle adapter | pure functions of a set |
| `marketlib.make_context` | — | one (path, month, shock) → `MarketContext` |
| `marketlib.MarketContext` | one observed node (shocked), history view, FX, cash | interpolation, spreads, forwards, fixings, FX forwards |
| kernels (`assetkern`), modelx `Market` | — | read contexts |

A set never prices; a context never generates. A modelx model sees a set only through a
`Scenarios` Space and contexts only through `Market[as_of_month, scen_id, shock]`.

## 2. The schema (plain arrays plus labels)

```python
ScenarioSet:
  base_date: int                 # QuantLib serial of month 0 (used only for date-based oracles)
  months: int32[T]               # time nodes, whole months from base_date, increasing
  grid: float64[G]               # tenor nodes in years, grid[0] = 0, shared by all curves
  roles: tuple[CurveRole]        # one per curve axis
  currencies: tuple[str]; reporting_ccy: str
  n_scen: int
  source: s -> ScenarioPath      # dense array, memory map, generator or derived view
  interp: 'linear_zero' | 'loglinear_df';  extrap: 'flat_forward'
  fixings: tuple[FixingHistory]  # published fixings before month 0, per index
  credit_labels: {name: bucket labels}   # optional credit inputs (migration, default intensity)
ScenarioPath:                    # one scenario, all arrays time-major
  months int32[T]; zero float64[T, C, G]; fx float64[T, K]; cash float64[T, K];
  credit {name: float64[T, B]}
CurveRole(name, kind, ccy, csa=None, index=None, index_tenor_months=0, bucket=None,
          base=None, spread_comp=CONTINUOUS, spread_freq=-1)
```

| Role kind | Name pattern | Key | Stored in `zero[..., c, :]` |
|---|---|---|---|
| `disc` | `USD.OIS` | (ccy, csa = own) | continuous zero rate |
| `disc` | `EUR.USDcsa` | (ccy, csa ≠ ccy): **carries the cross-currency basis** | continuous zero rate |
| `proj` | `USD.IDX3M` | index, index tenor | continuous zero rate of the projection curve |
| `spread` | `A.CORP.USD` | (bucket, ccy), `base` = a disc role | zero **spread** in (`spread_comp`, `spread_freq`) |

`fx[s, i, k]` is reporting-currency units per unit of currency k; `cash[s, i, k]` is the
continuously compounded rate earned from month `months[i]` to the next. Credit migration or
default inputs are optional named arrays `[T, buckets]` per path (labels in `credit_labels`);
the prototype defines the slot but generates none (creditlib is a later package).

**What is stored: continuously compounded zero rates.** Alternatives: log discount factors
(equivalent: `ln P = -z tau`; zero rates are the quantity QuantLib's `ZeroCurve` and
BondPortfolio's `curve_nodes.csv` take, and shocks are defined on them) and forwards
(need integration for every df; rejected). Spreads are stored as spreads, not as spreaded
curves, so a base-curve shock moves credit curves automatically and a spread shock moves only
the bucket.

## 3. Conventions

| Item | marketlib | QuantLib | BondPortfolio (lifelib-assets) | dv01_sec scalar `Market` |
|---|---|---|---|---|
| Zero-rate compounding | Continuous | `ZeroCurve(..., Continuous)` | `curve_params.compounding` (any; converted to continuous at node 0 with dt = 1/365) | annual (`P**(-12/tenor) - 1`) |
| Time | `tau` years from the context date: Act/365F for dated flows, `m/12` for whole months | day counter of the curve | `curve_params.day_counter` from `val_date` | `t_i = i/12` |
| Interpolation | linear in zero rate (default) or log-linear df | `Linear` / `LogLinear` | linear in zero rate | exact G2++ closed form (no grid) |
| Extrapolation | flat instantaneous forward after the last node | `enableExtrapolation()` | `extrapolate = 1` | ESG curve ends at 150y, no extrapolation |
| Spread | `ZeroSpreadedTermStructure` in explicit (comp, freq) | same | same (one spread per id, per (scen, t)) | additive annual bump (CS01) |
| Key-rate shock | triangular in tenor, on nodes, `continuous` (default) or `annual` | — | — | triangular on annual rate, 12 keys |
| Signs | value(shocked) − value(base) | | | DV01 = base − shocked (dv01's own) |
| FX | reporting units per unit of currency | | | |
| Flows on the context date | excluded (QuantLib's reference-date default) | same | per its R/T/F flags | |

Parity, measured (REPORT): discount factors and fixed-bond NPVs against QuantLib ≤ 1e-12
relative for ZeroCurve-Linear, DiscountCurve-LogLinear, ZeroSpreaded (Continuous, Compounded
Annual/Semiannual, Simple); NPV against BondPortfolio **bit-equal** on 90/90 bond-points when the
grid nodes are whole days (`day_grid`). Deviation from lifelib-assets: one canonical stored
convention (continuous, Act/365F) instead of per-(scenario, date) compounding and day counter;
any BondPortfolio curve with nodes on whole days maps to it exactly (rates are converted at
input), and the adapter writes it back as `Continuous`/`Actual365Fixed`.

## 4. Grids, interpolation in tenor and in time

* Tenor grid: one per set. `standard_grid()` has 30 nodes (0, 1/2/3/6/9 months, 1-12y, 15, 20,
  25, 30, 35, 40, 50, 60, 70, 80, 90, 100y) including the five key tenors. `monthly_grid(n)` has
  every whole month. Key-rate tenors must be grid nodes (checked).
* **Grid accuracy is a property of the source, not of the schema.** lifelib's G2++ initial curve
  has piecewise-flat forwards with jumps at annual knots; a coarse grid misses them as soon as
  the knots no longer sit on nodes (`results/grid_error.json`, 40 paths x 9 dates):

  | Grid (interp) | nodes | bytes / path / curve | max zero err | max 1y fwd err | mean 5y fwd err |
  |---|---:|---:|---:|---:|---:|
  | standard (linear zero) | 30 | 144 KB | 11.8 bp | 30.3 bp | 1.30 bp |
  | standard (log-linear df) | 30 | 144 KB | 9.4 bp | 39.1 bp | 0.84 bp |
  | dense short end (log-linear) | 107 | 514 KB | 0.30 bp | 8.0 bp | 0.05 bp |
  | monthly to 100y | 1,201 | 5.8 MB | 1e-11 bp | 7e-12 bp | 2e-13 bp |

  So: **for model-generated sets, generate paths lazily on the monthly grid** (exact at whole
  months; 50 ms per path, nothing stored); store coarse grids only for smooth curves (market
  data, prescribed paths from a smooth curve). The liability parity in REPORT §3 uses the monthly
  grid; on the 30-node grid dv01_sec's liability PV moves by 1e-4 relative.
* Time: contexts exist only at time nodes (`make_context` raises otherwise). Derived sets
  generate monthly nodes directly (prescribed paths: the template's rule applied at a monthly
  step, its note 5), so no interpolation in time is needed in the prototype. A set with sparse
  nodes would interpolate linearly in zero rate between nodes (not implemented; flagged).
* Derived (forward-implied) curves are evaluated exactly at grid nodes and re-interpolated
  between them (≤ 5e-4 relative df error at off-node tenors on the standard grid in the test).

## 5. Memory, layout, file format, lazy access

| Quantity | Formula | 1,000 scen x 601 months x 6 curves x 30 tenors |
|---|---|---|
| zero | S·T·C·G·8 | 865 MB (432 MB float32) |
| fx + cash (2 ccy) | 2·S·T·K·8 | 19 MB |
| one path | T·(C·G + 2K)·8 | 0.87 MB |
| one context | C·G·3·8 + tables (C·n_table·8, filled per curve used) | 13 KB (30 nodes) or 47 KB (1,201 nodes, 1 curve) + 4-10 KB table, measured |

* Layout is **scenario-major** (`[s, t, c, g]`): one path is one contiguous slice, so a
  worker processing scenario s touches only its block.
* File format: a directory with `labels.json` and one `.npy` per array (`zero`, `fx`, `cash`);
  `read(..., mmap=True)` maps them read-only; a context's history is a view into the map. No
  extra dependency (HDF5/Zarr would add chunk compression; not needed for the access pattern).
* Sources: `DenseSource` (arrays or maps), generator sources (`g2pp.one_currency`,
  `g2pp.two_currency`: a path is computed on `path(s)`, from 9.6 MB of factors per currency for
  1,000 x 600), derived sources (below). A modelx `Scenarios.path(scen_id)` Cell caches one path
  per scenario.

## 6. Derived sets without copying

| Derived set | Constructor | Source computes, on `path(k)` | Copies |
|---|---|---|---|
| Conditional view from (s, v) | `derived.conditional(base, s, v, H)` | history = base path up to v; nodes v+1..v+H forward-implied from the curve at v; FX = FX forwards; cash = 1-month forwards; spreads held | history (≤ v nodes, once per derived path) |
| Shocked set | `derived.shocked(base, shock)` | every node shocked | none stored (per path on read) |
| Nine SBA paths | `derived.prescribed(base, s, v, H, roles=None, fx='forward')` | conditional view + additive shift to the **annually compounded** spot rate | as conditional |

SBA rules (R1 §2; BMA rules ¶28(7)-(8); checked against the BMA template of 6 May 2026, whose
ReadMe also gives the anchors of (g)-(i) that R1 left open): ramp to the full shift at year 10
then constant, or to year 5 and back by year 10; anchors 1/10/30y, linear between anchors, the
30y shift beyond 30y; **below 1y the 1y shift** [U: the template has no tenor < 1y]; no floor;
linear in calendar time at the monthly step. Shifts apply to every disc and proj curve of every
currency at once and FX follows the forwards of the unshifted curves by default [both U: R1
open question 3]; spreads are not shifted. X-SBA's placeholder anchors for (g)-(i) were in a
different order than the template (same set of paths, different labels).

## 7. MarketContext API (Cython pure-Python mode, `context.pxd`)

```python
ctx = marketlib.make_context(info, path, as_of, shock=None, n_table=0)   # info = SetInfo(set)
ctx.df(c, tau) / ctx.logdf(c, tau) / ctx.zero_rate(c, tau)      # any role; spread role -> spreaded
ctx.df_spread(c, tau, extra, comp, freq)        # ZeroSpreaded, explicit compounding (comp<0: role's)
ctx.df_month(c, m)  /  ctx.df_table(c)          # per-month table, filled on first use per curve
ctx.fwd_rate(c, t1, t2, comp, freq)             # forwards for fixings
ctx.fixing(c, month, tenor_m, comp, freq)       # observed (unshocked) rate at month <= as_of
ctx.annual_rate_months(c, tenor_m, fwd_m)       # dv01_sec's Market.rate, unchanged semantics
ctx.past_fixing(index, month)                   # published fixings before month 0
ctx.fx_spot(k, j); ctx.fx_forward(k, j, tau)    # F = S * P_k^{csa j} / P_j  (basis in the curve)
ctx.hist (read-only view [<= as_of, C, G]), ctx.hist_month, ctx.zero, ctx.fx, ctx.cash, ctx.shock
```

* Immutable: the node is copied (C·G doubles) and shocked once; the history is a read-only view
  ending at `as_of` (**no look-ahead by construction**: there is no reference to later nodes);
  the only mutable state is the per-month table, filled deterministically.
* Compiled, every hot method is a C function with no Python API call (audit:
  `bench/audit_c.py`); a kernel typed with `MarketContext` (`cython.cimports`) calls them
  directly; from Python or a compiled modelx Cell they are ordinary method calls.
* Uncompiled, the same file runs as Python (tests run both ways).

## 8. Shocks

`Shock(kind, size, key, keys, ccy, roles, bucket, compounding, parts)`, plain data:
`keyrate` (triangular weights, `KEY_TENORS = (2, 5, 10, 20, 30)`, flat below the first and
above the last key), `parallel`, `spread` (by bucket), `fx` (relative, by currency), `basis`
(the csa ≠ ccy discount curves), `composite`. Applied to the context's node (copy) before
slopes are computed. `continuous` bumps add to z; `annual` bumps `ln(e^z + w b)` (dv01_sec's
convention). Rate shocks hit disc and proj roles of the currency (all currencies by default);
credit curves follow through ZeroSpreaded. `standard_set(info)` = base, five key rates,
parallel, one per spread bucket, FX per currency, basis (11 contexts for two currencies).

## 9. Adapters

* **G2++ → set** (`scenariolib.g2pp`): factors read from lifelib's `ESG` Cells
  (`G2ppFactors.from_esg`) or simulated by a NumPy restatement that is bit-equal to them;
  `one_currency` (role `<CCY>.OIS`), `two_currency` (6 curves: DOM.OIS, DOM.IDX3M, FOR.OIS,
  FOR.DOMcsa, A.CORP.DOM, BBB.CORP.DOM). Modelled: two independent G2++, a constant basis beta in
  the FOR.DOMcsa curve, lognormal FX with drift `r_dom - r_for - beta` (exact monthly steps from
  the bank accounts), so `D_dom S` is `S0 D_for e^{-beta t}` times a mean-one martingale — interest
  parity with basis holds path by path in expectation (tested by Monte Carlo). Placeholders:
  correlations (0), FX vol, the projection basis, flat deterministic credit spreads.
* **Set → BondPortfolio** (`scenariolib.bondportfolio.write_curve_inputs`): `valuation_dates`,
  `curve_params` (ZeroCurve, Actual365Fixed, Continuous, extrapolate), `curve_nodes` (by date),
  `spreads` (bucket = spread_id). Exact when grid nodes are whole days and spreads flat in tenor;
  the function reports both.

## 10. modelx `Market` over the context

```python
# Space Scenarios (static): factors(), scenario_set(), info(), path(scen_id), shock_def(shock),
#                           context_for(as_of_month, scen_id, shock)
# Space Market[as_of_month, scen_id, shock=-1]    (dv01_sec's key and Space formula unchanged)
def context():                         return Scenarios.context_for(as_of_month, scen_id, shock)
def price(maturity_month):             return context().df_month(0, maturity_month - as_of_month)
def rate(tenor_month, forward_month):  return context().annual_rate_months(0, tenor_month, forward_month)
```

Naming caveat: in live modelx a Cell named `info` is shadowed for callers outside the model by
the `Space.info` property (formulas still see the Cell; export and compiled expose it); the
Cells should be renamed (`set_info`) in a library version.

**The liability formulas need no change**: `Actual`, `Valuation`, `contract` and `Outer` call
`Market(...).price` and `.rate` with the same arguments and get the same numbers (monthly grid).
Optional changes that would pay: `Valuation.pv()` could take `market().context().df_table(0)` once
and dot it with the cash flows instead of one `price` call per month; DV01 key tenors would come
from the set's shock list rather than `shock_steps.csv`.

## 11. Alternatives considered

| Choice | Taken | Rejected, why |
|---|---|---|
| Market representation | context object per (s, month, shock) built from arrays | scalar Cells per maturity (X-SKEL: the largest asset-side cost; dense caches 1.8 MB per item) |
| Stored quantity | continuous zero rates | log dfs (equivalent; less natural for shocks and QuantLib inputs); forwards (integration per df) |
| Curve model | grid + interpolation, generic | factor-model contexts computing P from (x, y) exactly (exact and tiny, but generator-specific; kept possible as a source producing a monthly grid lazily) |
| Basis | carried by a discount curve per (ccy, csa) | a separate basis-spread array (one more lookup per FX forward and per CSA discount) |
| Shock application | on nodes, then interpolate | on interpolated values per maturity (dv01_sec): identical when keys are nodes, more work per call |
| File format | npy directory, memory-mapped | HDF5/Zarr (dependency; no need for compression at 0.9 MB/path); Parquet long format (8x size, no O(1) path access) |
| Context mutability | immutable + lazy deterministic tables | caches keyed by tau (unbounded memory, X-SKEL defect 8) |
| Time interpolation | none: contexts only at nodes; derived sets generate monthly | interpolating stored annual curves monthly (the template applies the rule at the model step instead) |
