# Milestone II: the single market layer (design note)

Written 2026-12-09 for owner decision D1 (`../PLAN-M2.md`, "Owner decisions taken on 2026-12-09").
It is written from what exists. Nothing in it is built unless it says so. Register rows #16 and
#17 in `M2-architecture.md` point here.

## Summary

- **What was decided.** One market layer that belongs to neither the asset side nor the
  liability side.
  - Scenarios arrive as plain arrays.
  - One market object per scenario is built from them.
  - Shocks and stresses are defined once, on that layer.
  - Assets read it through kernels, as a typed object (`NMarket`) built from the arrays.
    Liability models read it through their Market Cells, which become a thin reading layer over
    the same arrays: they read array rows, not the asset side's object.
  - The DV01 model keeps its own economic scenario generator (ESG, a G2++ model) only as one
    supplier of arrays and for its existing test.
- **Most of it exists.**
  - The array format is Milestone I's ScenarioSet (`core/almcore/scenariolib/schema.py`).
  - The asset side already builds its market from those arrays, natively since W15 (`NMarket`).
  - The shock definitions already exist (`core/almcore/marketlib/shocks.py`), including
    "annual" compounding and a key-tenor list, which is the DV01 model's convention.
  - Milestone I already fed the DV01 liability formulas from the asset-side market through a
    two-Cell adapter (`core/model/cells_market.py:127-150`).
- **What is new.**
  - A liability reading layer that reads the arrays in compiled form, with no Python per call.
  - The liability stresses moved from the liability's own shock axis onto the layer.
  - The DV01 key-rate axis restated as layer shocks.
  - A test that the layer route equals the ESG route to tolerance.
  - WL-C re-run with liabilities on stochastic paths.
- **Size.** About M to L in all: seven pieces, each S or M (section 9). No platform change is
  needed. The reading layer relies on one current-stack feature: a zero-argument Cell returning
  an array is read as a typed array (`w7` §7b).
- **Main open questions.**
  - Which curve the liabilities discount on and quote from (today USD.OIS for both).
  - Whether the DV01 test constant must stay bit-equal on the new route. It cannot, because of
    a logarithm and exponential round trip. It should stay within the test's tolerance.
  - The regulator's stress list.
  - The extension points of section 10, which the layer does not yet cover: equity indices,
    volatility and inflation for the SEC products other than fixed annuities; a real-world or
    risk-neutral label on a scenario set; lapse and other non-market stresses; memory per
    scenario at large outer counts.

Marks used: **[M]** measured, **[R]** read from code, **[I]** inferred. Sizes: **S** up to about
60 lines, **M** about 60 to 300, **L** more. These follow W7's usage (`w7` summary table). Record
names such as `w15` mean `../experiments/m2/w15/RECORD.md`.

## 1. What exists today

| Piece | Where | What it does | Status |
|---|---|---|---|
| Scenario arrays (ScenarioSet) | `core/almcore/scenariolib/schema.py` | Zero curves, FX and cash rates by month node, per scenario; dense, memory-mapped or generated on read through `source(s)` | Built (Milestone I) |
| Asset market object, Python | `core/almcore/marketlib/context.py`, `.pxd` | `MarketContext`: discount factors, zero and forward rates, annual rates, fixings, FX spot and forward, at one node of one path; `make_context(info, path, as_of, shock)` is the only constructor | Built (Milestone I) |
| Asset market object, native | `m2/native/nkern/kreal.pyx:525` (`NMarket`) | The same discount arithmetic in C, built from the arrays in place: zero `[N, R, G]`, FX `[N, K]`, node dates, spot lags, fixing table | Built (W15) [R] |
| Shock definitions | `core/almcore/marketlib/shocks.py` | `Shock` kinds: none, keyrate, parallel, spread, basis, fx, composite. Applied to the nodes of the arrays; key tenors are a parameter; "continuous" or "annual" compounding | Built (Milestone I) |
| DV01 market | `lifelib/libraries/uslib/products/fixed_deferred_annuity/dv01_sec/market.py` | `Market[as_of_month, scen_id, shock]`: `price(maturity)` and `rate(tenor, forward)` read the G2++ ESG path; key-rate bump on annual rates | Built (lifelib) |
| DV01 generator | `dv01_sec/model.py` (`ESG`, copied from `economic/CashValue_ME_G2PP`) and `core/almcore/scenariolib/g2pp.py` | G2++ paths; the NumPy restatement is "checked equal to the Cells in tests" | Built |
| Milestone I liability adapter | `core/model/cells_market.py:127-150` | `Path[s].Market[v, shock]`: `price(m) = context().df_month(liab_curve, m − v)`; `rate = context().annual_rate_months(liab_rate_curve, tenor, forward)`; roles `USD.OIS` for both (`core/model/build.py:123`) | Built (Milestone I), Python |
| W14 stresses | `m2/w14path.py` (assets, `STRESS`); `experiments/m2/w14/build_liab14.py` (liabilities, `STRESSES`) | Assets: parallel ±1 % annual, spread +100 bp on AA, A and BBB, FX EUR −25 %. Liabilities: their own Market shock axis with weight 1.0 and `shock_bps` ±0.01; lapse ×1.5 | Built (W14); two definitions of the same rate stress |

What does not exist:
- a compiled liability Market that reads the arrays;
- one shock list that both sides read;
- any linked run on a path other than path 0 with consistent markets. On G2++ path 1 the
  policies' projection differs from the linked vector by up to 16.5 % a month [M, `n3`
  Element 11]. The two sources agree to 2 ulp on path 0 only [M, `n3`].

## 2. The scenario arrays: contents and conventions

All from `schema.py` [R] unless marked.

| Array | Shape | Meaning |
|---|---|---|
| `zero[s, i, c, g]` | scenario, node, role, tenor | Continuously compounded zero rate of role `c`, observed at node `months[i]`, for tenor `grid[g]` years. A spread role holds a zero spread over its base role, in its own compounding (QuantLib `ZeroSpreadedTermStructure`) |
| `fx[s, i, k]` | scenario, node, currency | Value in the reporting currency of one unit of currency `k` |
| `cash[s, i, k]` | scenario, node, currency | Continuously compounded rate from this node to the next month |
| `months[i]` | node | Whole months from `base_date` |
| `grid[g]` | tenor | Years; `grid[0] = 0` |
| Fixing history | before t0 | Index fixings observed before the first node |

Conventions:
- **Compounding.** Zero rates are continuous. Annual rates (the DV01 convention) are derived:
  `R = e^z − 1` for a one-year rate, and in general `(1/df)^(12/m) − 1` for a tenor of `m`
  months.
- **Day count.**
  - Tenors given in months use `m/12` years.
  - Tenors from dates use Actual/365 Fixed.
  - The liability side uses months only. The asset kernels use dates for coupons and months for
    the monthly grid.
- **Interpolation.** Linear in the zero rate or log-linear in the discount factor, chosen per
  set. Flat forward beyond the last tenor.
- **Grids.**
  - Milestone I uses `monthly_grid(600)`: 601 tenors, 0 to 600 months
    (`core/model/cells_market.py:50`).
  - `standard_grid` (30 tenors) and `short_dense_grid` (107 tenors) exist.
  - On the monthly grid every liability tenor is a grid node, so no interpolation enters the
    liability side [I, from the grid definition].
- **Month grid of nodes.** One node per month, 601 nodes for a 600-month projection.
- **Roles.** Named `<CCY>.<what>` with a kind of disc, proj or spread.
  - W14's set has 8 roles: USD.OIS, USD.IDX3M, EUR.OIS, EUR.USDcsa, EUR.IDX3M, and AA, A and
    BBB CORP.USD spreads.
  - W14's arrays are zero `[601, 8, 601]`, FX `[601, 2]` and cash `[601, 2]` [R, `w14` item 6].
- **Derived, not stored.** Fixings, accrual `acc[t] = exp(cash[t]/12)` and FX by month are
  derived from the arrays [R, `w14`].
- **Size per scenario** [I, arithmetic]. `601 × 8 × 601` doubles is 23.1 MB per scenario on the
  monthly grid; 1,000 scenarios would be 23 GB. This is why `source(s)` allows memory-mapped and
  generated sources. A 30-tenor grid would make it 1.2 MB.

## 3. The market object and what it offers each side

One market object per scenario, built from that scenario's arrays and one shock.

| Offers | Asset side (exists) | Liability side (new) |
|---|---|---|
| Discount factor by month | `df_month(role, m)` in `MarketContext`; `ndf` in `NMarket` | `price(maturity)` = discount factor from node v to `maturity`, on the liability discount role |
| Discount factor by day | `df_day`, `df` | Not needed |
| Spread discount | `df_spread` | Not needed today |
| Rates | `zero_rate`, `fwd_rate`, `annual_rate_months` | `rate(tenor, forward)`: annual rate, observed curve before the cut, node-v curve after |
| Fixings | `fixing` (no look-ahead) | Not needed |
| FX | `fx_spot`, `fx_forward`, `fx_today` | Not needed (USD liabilities) |
| Cash accrual | `cash` array; `acc` derived | Not needed |
| Form | Typed object (`NMarket`) passed to kernels | Arrays read by Cells: one zero row per (node, role) |

The liability reading layer replaces the three Cells of DV01's `Market` that touch the ESG:
- `base_price(maturity)` = `exp(−z[v, r, maturity − v] × (maturity − v) / 12)`, where `r` is the
  liability discount role. On the monthly grid this is a direct read.
- `price` keeps DV01's formula when the shock is applied inside the liability, and reads the
  shocked arrays when the shock is applied by the layer (section 4).
- `rate(tenor, forward)`:
  - for `forward < v`: the curve observed at node `forward`, as DV01 reads
    `ESG.P_t_T_path(forward, ·)` today;
  - else `(price(forward) / price(forward + tenor))^(12/tenor) − 1`.
  - This is Milestone I's `annual_rate_months` [R, `cells_market.py:148-150`].

**How the liability reads the arrays without Python per call** [current stack]. A zero-argument
cached Cell that returns an array is compiled as a typed memoryview (`w7` §7b; L42). A Reference
holding the array is read as Python objects, and the compiler now warns about it (modelx-cython
7fd7f33). So the layer exposes `zero_row()` style Cells, not Reference indexing.

## 4. Shocks defined once, applied to both sides

A shock is a `marketlib.Shock` value. The layer applies it to the scenario's arrays once:
- `shocks.apply` copies the shocked roles only;
- W15 already shares the unchanged rows with the base for asset stresses [R, `w15` §2].

Both sides then read the same shocked arrays.

| Stress | Today, assets | Today, liabilities | On the layer |
|---|---|---|---|
| Parallel rate ±100 bp | `parallel`, ±0.01, annual: `z' = ln(e^z + size)`, cash by `ln(e^cash + size)` [R, `m2/w14path.py`] | Own `Market` axis, `shock_bps` ±0.01, weight 1.0 on every tenor, applied to annual factors [R, `w14/build_liab14.py:36-58`] | One `Shock('parallel', size=±0.01, compounding='annual')`. The two are the same formula [I: DV01's `(P^(−12/m) + b)^(−m/12)` equals `ln(e^z + b)` on z]. Today they are applied to different curves |
| Key rate | `Shock('keyrate', key=j)`, default keys 2, 5, 10, 20, 30 years | DV01: 12 keys at 12, 24, ..., 120, 180, 240 months (`dv01_sec/shock_steps.csv`); triangular weights, flat at both ends; bump 1e-4 on annual factors (`model.py:204`) | `Shock('keyrate', size=1e-4, key=j, keys=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20), compounding='annual')`. `keyrate_weight` is documented as "dv01_sec's rule" [R, `shocks.py:51-68`]. The keys are grid nodes on the monthly grid, as `apply` requires |
| Credit spread | `Shock('spread', size=0.01, bucket=...)` on AA, A and BBB | None | Same; the liabilities do not read spread roles |
| FX | `Shock('fx', size=−0.25, ccy='EUR')` | None | Same |
| Lapse ×1.5 | Not a market shock | `lapse_mults` on `Valuation` | Not a market shock. It stays a liability assumption, keyed by the stress name |
| DV01's "CS01" | — | Base cash flows re-discounted on the key-rate-shocked market (`outer.py:46-51`) [R] | A key-rate shock with cash flows held fixed. Despite its name it is not a credit-spread shock |

**The DV01 shock axis mapped onto the layer.**
- `Market[as_of, scen_id, shock]` keeps its signature.
- `shock = −1` means no shock. `shock = j ≥ 0` names the j-th entry of a shock list that the
  layer holds, so the axis indexes the list instead of a key-rate number.
- The DV01 model's 12-key list is one such list. W14's `ir_up`, `ir_down` and `lapse_up` is
  another, with `lapse_up` carrying `Shock('none')` and its lapse multiplier.

**Arithmetic differences** [I, from code]:
- The layer bumps zero nodes, then reads `exp(−z·t)`. DV01 bumps prices directly.
- A logarithm and exponential round trip separates the two. The difference is about 1 ulp per
  factor, not bit equality.
- `shocks._bump` leaves untouched tenors bit-equal (`w == 0`). DV01's `affected` does the same.

## 5. What changes in the DV01 model, and its test constant

**Changes.** A build option selects the market source:
- `market_source='esg'`, the default: today's `market.py`, unchanged;
- `market_source='arrays'`: a new `market_layer.py` module with the same Cell names
  (`price`, `rate`, `unshocked`, `affected`) reading arrays given by Reference (or by a
  zero-argument Cell).

`Actual`, `Valuation`, `Outer` and `report.py` call only `Market(...)`, `price` and `rate`
[R, `grep Market(` in `dv01_sec`]. So they do not change.

**The test constant.**
- `lifelib/libraries/uslib/tests/test_fixed_deferred_annuity_us_sec_dv01.py` pins `DV01_TOTAL = 1213.0078861005604` and
  `CS01_TOTAL = 1532.7233241095673`, with `RTOL = 1e-10` and `ATOL = 1e-7`.
- It runs on the default route, so it does not move.
- A new test builds arrays from the same ESG (through `scenariolib/g2pp.py`, already checked
  equal to the Cells) and runs the arrays route. It compares with the same constants to the
  same tolerance. Expected difference: about 1e-15 relative [I, from the round trip in section
  4]. This is not yet run.
- **Conflict to note.** The compiled reports give CS01 1532.7233241098002 [M, `w7` proof list;
  `w15` `report_full_w15.json`], against the test's …95673. The difference is 2.3e-10 absolute, 1.5e-13 relative,
  inside the test's `RTOL` of 1e-10. DV01 agrees in all digits.

## 6. How generators plug in

A generator is anything that writes a ScenarioSet. It must:
- give the roles, grid, nodes and base date in `info`;
- give `zero`, `fx` and `cash` per scenario through `source(s)` (dense array, memory map, or a
  function called per scenario);
- give fixings before t0;
- pass a check: shapes, finite values, `grid[0] = 0`, and the key tenors of every shock list as
  grid nodes. The check is new: S.

Suppliers that exist [R]:
- Milestone I's two-currency G2++ (`g2_set`, `cells_market.py:48-52`);
- the DV01 ESG through `scenariolib/g2pp.py`;
- W14's capture of the base and its stand-in annual random walk (60 bp and 8 % FX).

None is calibrated for the owner's use. Calibration is outside the library.

## 7. What is shared between valuations

| Level | Shared | Paid per valuation | Source |
|---|---|---|---|
| Per scenario | Base arrays (read only); the asset `NMarket`; the liability's base zero rows | — | W15 `NMarket` built in place [R] |
| Per shock | Unshocked roles and unaffected tenors (copied only where `w ≠ 0`) | Shocked roles: about 0.02 s for a rate stress at 5,000 (`item:shock` 0.018 s) [M, `w15` summary] | `w15/results/summary.json` |
| Per forward date v | Nodes before v, shared with the outer path (W14's derived scenario) | Nodes from v | `w14` B [R] |
| Liability | One liability Market item per (v, scenario, shock), reading rows | The liability collect: 0.023 s base, 0.004 s rate stress at 14 policies [M, `w15` summary] | `w15` |
| Across processes | Arrays as a memory map (not tried) | — | [I] |

With the layer, a rate stress for assets and liabilities is one array copy, not two curve
definitions. A lapse stress shares the whole base scenario item, as it does today
(0.135 s at 5,000, solve only) [M, `w15` summary].

## 8. Open questions

| # | Question | Who | Why it matters |
|---|---|---|---|
| Q1 | Which role the liabilities discount on and read their crediting and competitor rates from. Milestone I used `USD.OIS` for both | Owner or actuary | Sets the liability's sensitivity to spreads |
| Q2 | Is tolerance-equality of the DV01 constant on the arrays route enough, given that the default route stays bit-equal? | Owner (in line with D8, decided 2026-12-09: results checked to a stated tolerance) | Test design |
| Q3 | The regulator's stress list: sizes, compounding (annual or continuous), key tenors, and whether spread stresses touch liabilities | Owner | WL-A definition; `w14` item 5 says the stresses are unverified |
| Q4 | Tenor grid for many scenarios: the monthly grid (23 MB per scenario) or a coarser one with interpolation on the liability side | Orchestrator, with a measurement | Memory against exactness; options in section 10, E4 |
| Q5 | Liabilities in force at a forward date v: the layer gives the market at v; the liability's state at v is still the base flows (`w14` item 4) | Owner (D12) | Separate gap; the layer does not close it |
| Q6 | Is the fixing history on the liability side needed (rates before the cut read past nodes, not a fixing table)? | Orchestrator | Small; affects the reading layer only |

## 9. Work to build it

| # | Piece | Size | Depends on | Neutral or current stack |
|---|---|---|---|---|
| L1 | Write the array contract down as a check function (`validate(info, source)`) with a test | S | — | Platform-independent |
| L2 | Shock lists as data: the DV01 12-key list and W14's stress list as `Shock` tuples; a test that the 12 key-rate shocks applied together equal the parallel shock (as `shocks.py` already tests for 5 keys) | S | L1 | Platform-independent |
| L3 | Liability reading layer `market_layer.py`: `base_price`, `price`, `rate`, `unshocked`, `affected` over a zero row; selected by `market_source`; Milestone I's adapter is the precedent | M (100 to 200 lines with tests) | L1, L2 | Formulas platform-independent; the zero-argument array Cell is current stack |
| L4 | Arrays from the DV01 ESG (`g2pp.py` to a monthly-grid ScenarioSet) and the tolerance test against the default route on DV01 and CS01 | S to M | L3 | Platform-independent |
| L5 | The compiled lite liability built with `market_source='arrays'`, keyed by scenario handle; liability collect timed per scenario at 14 and 1,050 policies | M (build scripts as in W14 and W15; one quiet timing) | L3 | Current stack (modelx-cython build) |
| L6 | Workloads: W14's liability stresses replaced by layer shocks; WL-A and WL-B re-run and compared with W15 to tolerance | S | L2, L5 | Current stack for timing |
| L7 | WL-C re-run with liabilities on the stochastic outer paths (each outer's liability collect from its own arrays), timed and checked against path 0 | M | L5, L6 | Current stack for timing |

Expected cost per valuation [I, from W15]:
- The liability collect at 14 policies is 0.023 s per scenario.
- WL-C today projects no liabilities at all: its outers carry captured liability flows and the
  liability package is not loaded [R, `w15/batch_w15.py:91-98`]. L7 would add one liability
  collect per outer, about 0.02 s against 0.88 s of outer run at 5,000 [I, from `w15` summary
  for both parts], and one per forward valuation if the liabilities are re-projected there (D12).
- At 1,050 policies the lite collect is 0.181 s [M, `w7` §5].

Not in this work:
- liabilities re-projected in force at a forward date (Q5, D12);
- reacting liabilities (#15, D5);
- calibration of any generator.

## 10. Extension points: open design items

The layer as designed carries rates, spreads, FX and fixings, which is what the fixed deferred
annuity and the asset side read. The following are not designed. Each is open, with options;
none is sized.

| # | Gap | Why it matters | Options |
|---|---|---|---|
| E1 | **Equity indices, volatility and inflation.** The representative SEC products in `../NEEDS.md` (variable annuity, fixed indexed annuity, registered index-linked annuity, indexed and variable universal life) need equity index levels or returns, volatility surfaces for option-style crediting and guarantees, and inflation for expenses or indexed benefits | Without them the layer serves only rate-driven products, and the platform question is to be analysed on the SEC models | (a) More roles in the same `zero`-style arrays: an index level array `[s, i, k]` and a volatility array `[s, i, tenor, strike]`, read by the same layer; (b) a separate array family per risk driver with its own `source(s)`; (c) leave each product's own generator in place and only align rates (narrower than D1's "align market source and definitions") |
| E2 | **Real-world against risk-neutral.** A scenario set carries no label of its measure | Valuation (risk-neutral) and projection of outer paths (real-world) must not be mixed silently; nested runs use both | (a) A required `measure` field in `info` (`"real_world"`, `"risk_neutral"`), checked by the validator (L1) and by each reader; (b) separate set types; (c) a convention only, documented |
| E3 | **Lapse and other liability stresses relative to the layer.** Market shocks move to the layer (section 4); lapse ×1.5 stays a liability assumption keyed by the stress name. Mortality, expense and other non-market stresses have no home | A regulator's stress list mixes market and non-market stresses; both sides must read one list | (a) A stress registry beside the layer: each named stress is a market `Shock` plus liability assumption multipliers, read by both sides; (b) the liability model keeps its own assumption axis, keyed by the same names; (c) non-market stresses outside the library |
| E4 | **Memory per scenario at large outer counts.** On the monthly grid `zero[601, 8, 601]` is 23.1 MB per scenario [I]. 100 outers held at once is 2.3 GB, 1,000 (the 330,000-valuation case) 23 GB; each forward stress derives a further scenario from v | Memory, not time, may bound many-scenario batches; the extrapolated memory column of the run-time budget counts workers, not arrays | (a) Generate or memory-map per scenario through `source(s)`, holding only the scenarios in flight; (b) a coarser tenor grid with interpolation (30 tenors: 1.2 MB) (Q4); (c) float32 storage (halves it, breaks bit-equality with the capture); (d) share nodes before v with the outer path, as W14's derived scenario already does |

Smallest steps: E2 and E3 are small additions to L1 and L2 (S each) once their option is chosen;
E4 needs one measurement, the resident memory of WL-C with 100 generated outers held at once
against generated per scenario; E1 needs a design note per risk driver before any build.
