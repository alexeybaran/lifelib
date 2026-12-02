# X-MKT report — standard market scenarios (`scenariolib`) and a vector `MarketContext` (`marketlib`)

**Status:** done, 2026-12-02, one session alone on the machine (4 cores, load 0.8-1.0).
Timings: fresh process per repeat, `taskset -c 0`, CPython 3.13.18, Cython 3.3.2, owner's
modelx / modelx-cython branches; min / median of 7 processes (`results/summary.md`, raw JSON
in `results/raw/`). `rerun.sh` reproduces the headline numbers in 1.5 minutes once the builds
exist (`results/rerun_check.txt`). Design and conventions: `DESIGN.md`.

## What was built

* **`scenariolib`**: `ScenarioSet` = labels + a source of per-scenario paths
  (`zero[t, curve, tenor]` continuous zero rates; `fx`, `cash`; roles `disc` per (ccy, csa) so
  the cross-currency basis lives in a curve, `proj` per index, `spread` per (bucket, ccy));
  dense / memory-mapped / generated sources; `.npy` directory format; derived sets without
  copying the base (conditional view from (s, v), shocked set, the nine Bermuda SBA paths).
* **Adapters**: lifelib's G2++ ESG → set (factors read from the ESG Cells; a NumPy restatement
  is bit-equal to them), one currency and two currencies (6 curves, constant basis, lognormal
  FX consistent with interest parity); set → BondPortfolio `curve_params` / `curve_nodes` /
  `spreads` / `valuation_dates`.
* **`marketlib.MarketContext`** (Cython pure-Python mode + `.pxd`, runs uncompiled too):
  discount factors per flow and from per-month tables, ZeroSpreaded spreads with explicit
  compounding, forwards, fixings from the observed history only, FX forwards with basis;
  shocks: five key rates (2/5/10/20/30y), parallel, spread by bucket, FX, basis, composite.
* **`assetkern`**: a fixed-flow kernel typed on `MarketContext` (direct C calls).
* **modelx**: dv01_sec with `Market[as_of_month, scen_id, shock]` rebuilt over the context
  (`model/build_mkt.py`); `Actual`, `Valuation`, `Outer` unchanged; compiled in four variants.
* **Tests** (22, pass uncompiled and compiled; `tests/`).

## Parity

| Check | Result |
|---|---|
| df vs QuantLib `ZeroCurve` (Linear, Continuous, Act/365F, extrapolated), 5,215 dates | bit-equal |
| df vs `DiscountCurve` (LogLinear); ZeroSpreaded (Continuous, Compounded Annual / Semiannual, Simple); fixed-rate bond NPV (4 schedules / day counts, with and without spread) | ≤ 1e-12 relative |
| assetkern NPV vs BondPortfolio (live modelx) on G2++ curves written by the adapter, 2 scenarios x 5 dates x 13 bonds | **bit-equal, 90 / 90** (uncompiled and compiled) |
| G2++ adapter vs `ESG.P_t_T`; NumPy simulation vs ESG Cells | ≤ 1.2e-15; bit-equal |
| FX forward replication (receive 1 EUR, pay F USD) | 0 to 1e-15 of spot; basis factor exp(−βτ) to 1e-13 |
| Two-currency G2++: E[D_USD·S] vs S0·P_EUR·e^{−βt}, 1,000 paths | within 4 standard errors at 5, 10, 30 years |
| Nine SBA paths vs the BMA template (6 May 2026), 1,845 values | ≤ 3.1e-15 absolute |
| SBA paths at a monthly step vs a hand calculation from R1's rule text | ≤ 2e-14 absolute |
| Five key-rate bumps together vs parallel (both compoundings); bump then unbump | ≤ 1e-15 on nodes; ≤ 5e-16 |
| No look-ahead: changing every node after t leaves every result of a context at t unchanged; fixings after t raise | holds |
| dv01_sec liability PV and DV01s, context Market (monthly grid) vs scalar Market | 2.1e-16 relative, live, exported and compiled |

## Market cost (dv01_sec, 480 Market items, 361-month curve each)

| Runtime | Market | ms per curve (361 `price` calls) | ms via one table call | memory per item | liability s | peak RSS |
|---|---|---:|---:|---:|---:|---:|
| compiled | scalar, dense `rate` (A) | 0.68 / 0.72 | — | 403 KB | 0.066 | 392 MB |
| compiled | scalar, hashed (B) | 0.64 / 0.65 | — | 129 KB | 0.069 | 260 MB |
| compiled | context, monthly grid | **0.24 / 0.26** | **0.0045** | 73 KB | 0.055 | 446 MB |
| compiled | context, 30-node grid | 0.17 / 0.18 | 0.0045 | 68 KB | 0.058 | 292 MB |
| exported | scalar | 1.14 / 1.18 | — | 112 KB | 0.85 | 328 MB |
| exported | context, monthly | 0.28 / 0.31 | 0.0045 | 55 KB | 0.81 | 485 MB |
| live | scalar | 21.8 / 23.3 | — | 1.74 MB | 30.2 | 3.56 GB |
| live | context, monthly | 3.25 / 3.56 | 0.013 | 0.49 MB | 30.5 | 3.02 GB |

* "Liability" = `base_liability_pv(11, 1)` + three DV01s on the shipped 14-point book; values
  identical across runtimes. X-SKEL's figure for the scalar market was 0.91 ms per curve.
* A context alone (build + 361-month table): 31 µs (monthly grid, 1,201 nodes: 47 KB + 4 KB
  table) or 21 µs (30 nodes: 13 KB + 10 KB). `make_context` alone: 12.7 µs (20.6 µs with a
  key-rate shock). Context-variant setup per scenario (factors + path): 0.09 s, +77 MB.
* The cost per curve through `price` Cells is now the modelx cell-call overhead (~0.5-0.7 µs
  per call compiled); the table call removes it.

## Asset kernel on the context (compiled; 10,000 bonds, 314,138 live flows, W2 shape)

| Measure | ms | ns / flow |
|---|---:|---:|
| context build | 0.009 | |
| valuation, per-month table (6 curves, 2/3 of bonds on spread roles) | 0.94 | 3.0 |
| valuation, per-flow interpolation, plain discount curve | 4.9 | 15.5 |
| valuation, per-flow interpolation, mixed (ZeroSpreaded per flow) | 27.0 | 86 |
| dated flows, instrument spread, Compounded Annual | 34.7 | 111 |
| **risk set: base + 5 key rates + parallel + 2 spreads + FX + basis (11 contexts)** | **12.2** | |

Table and per-flow results are bit-equal at whole months. **W2 (≤ 25 ms) is met** with the
table form. Uncompiled (plain Python) the table kernel is ~190x slower per flow (1,000 bonds: 18 ms).
The sum of the five key-rate DV01s differs from the parallel DV01 by 2.7e-4 relative
(second-order: separate bumps vs one).

## Scenario sets

* Path generation from G2++ factors: 1.0 ms (1 curve) / 2.5 ms (6 curves) on 30 nodes; 33 / 78 ms
  on the monthly grid (5.8 MB per curve per path, not stored).
* Dense 1,000 x 601 x 6 x 30 (+ FX, cash): 885 MB, written in 3.7 s; one path read through the
  memory map: 31 µs (warm cache); equal to the generated path.
* **Grid accuracy against the exact G2++ curve** (40 paths x 9 dates): the 30-node grid is off by
  up to 12 bp in zero rates and 30 bp in 1-year forwards (mean 1.3 bp on 5-year forwards); on the
  30-node grid dv01_sec's liability PV moves by 1.0e-4 relative. Cause: lifelib's initial curve
  has flat forwards with jumps at annual knots. A 107-node grid dense at the short end cuts this
  to 0.3 bp / 8 bp (mean 0.05 bp); the monthly grid is exact.

## What the liability and asset sides need

* **Liabilities: no formula changes.** `price` and `rate` keep their names, arguments and
  numbers. Optional: `Valuation.pv()` could dot cash flows with `context().df_table(0)` once,
  and key tenors should come from the shock list (the owner's five) instead of `shock_steps.csv`.
* **Assets:** kernels take a `MarketContext`, read `df_month` (or the table) per curve role
  and `df_spread` for instrument spreads; one context per (scenario, date, shock).
* Compile spec: keep `Market.price`/`rate` out of dense storage (X-SKEL defect 8).

## Open questions

*Owner:* (1) grid policy: monthly lazily for model-generated sets and a short-dense stored grid
for files? (2) key-rate bumps in continuous (default) or annual compounding (dv01_sec's)?
(3) SBA: below-1y tenors take the 1y shift; shifts apply to all currencies at once with FX on
the forwards — both unverified (R1 Q3). (4) credit curves in conditional views held flat?
*Upstream (fumitoh):* one canonical stored convention (continuous, Act/365F) with conversion at
input, rather than per-(scenario, date) compounding; nodes by date give bit-equality; spread
curves by tenor (BondPortfolio has scalars); a set → `curve_nodes` adapter in lifelib-economic?

## What failed, what was not run

* Failed then fixed: a modelx Cell cannot return `None` (shock definition); the compiler's
  sample cannot use `Space.cells` on exported Spaces; in live modelx a Cell named `info` is
  shadowed for outside callers by `Space.info`; Cython's shadow module cannot resolve a dotted
  `cimports` when running uncompiled (worked around with `if cython.compiled`).
* Not run: free-threaded 3.14 / workers; an outer projection at W1 size on the context Market;
  time interpolation for sparse sets; credit migration inputs (slot only); FX with stochastic
  basis or rate/FX correlation; floating-leg fixings in a kernel (the API exists:
  `fixing`, `fwd_rate`); a QuantLib FX-forward oracle (replication used instead).
* Context memory is high on the monthly grid (47 KB); slopes and log dfs could be computed
  lazily per curve.
