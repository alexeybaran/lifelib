# X-INT — block interfaces as built

Every signature below is the code in `almcore/` and `model/` on this branch. "Cell" means a
modelx Cell; everything else is a plain Python / Cython function. Sign and naming conventions
are ARCHITECTURE §2.1 (cash received > 0; asset value > 0; liability value > 0 for an
obligation; sensitivity = value(shocked) − value(base); gap = assets − liabilities).

## 0. Calendar: one time base for months and dates

| Concept | Definition | Where |
|---|---|---|
| node `m` | the last day of calendar month `m` after `base_date` (2024-12-31); `scenariolib.node_date(base, m)` | schema |
| model month `t` | the period from node `t` to node `t + 1`; its close is node `t + 1` | portfolio, liabilities |
| `cf_month` of a flow | `u` with `node u < date <= node u + 1` (`month_of_date`) | assetlib |
| `tau` of a dated flow | `(date − node_date) / 365` (Act/365F) | kernel |
| `tau` of a whole-month tenor | `k / 12` | liabilities (`df_month`) |

The two `tau`s meet on one context: liabilities read whole-month tenors (exact on the monthly
grid), assets read day tenors (interpolated between monthly nodes).

## 1. scenariolib → marketlib

```python
ScenarioSet(base_date, months[T], grid[G], roles: tuple[CurveRole], currencies, reporting_ccy,
            n_scen, source: s -> ScenarioPath, interp, extrap, fixings, credit_labels, meta)
ScenarioPath(months[T], zero[T, C, G] (continuous; spread roles: spread), fx[T, K], cash[T, K])
meta['fx']           'today' (generators: value today of one unit) | 'quote' (quote for spot)
meta['spread_paths'] True when the set supplies spread paths
g2pp.two_currency(dom, for, grid, TwoCcyParams, months, base_date)   # 7 roles, below
derived.conditional(base, s, v, H, spread_view) / shifted(base, s, v, H, shift, n_paths, ...) / shocked(base, shock)
derived.stressed(base, shock, from_month) / forward_path(base, H, spread_view)
SpreadView(mode='auto'|'graded'|'flat'|'forward'|'scenario', long_term=((bucket, level),..), grade_months)
```

Roles of the two-currency set (order is a contract with the prepared books): `USD.OIS`,
`USD.IDX3M`, `EUR.OIS`, `EUR.USDcsa` (EUR collateralised in USD: carries the basis),
`EUR.IDX3M`, `A.CORP.USD`, `BBB.CORP.USD` (continuous spreads over `USD.OIS`).

## 2. marketlib → kernels (the market contract)

```python
info = SetInfo(sset, spot_days=int | array[node] | callable(serial)->serial, memo_days=11700, fx=None)
fix  = fixings.build(info, path, indices: tuple[IndexDef], start_serial, end_serial) -> FixingTable
ctx  = make_context(info, path, as_of_node, shock: Shock | None, n_table, fix) -> MarketContext
IndexDef(name, role, ccy, cal, fixing_days, months, dc, bdc, eom, lag_days, tenor_days, basis)
Shock(kind: none|keyrate|parallel|spread|fx|basis|composite, size, key, keys=(2,5,10,20,30),
      ccy, roles, bucket, compounding='continuous'|'annual', parts, label)
```

`MarketContext` (immutable except lazy, idempotent tables; `.pxd` for typed callers):

| Member | Meaning |
|---|---|
| `as_of`, `date`, `spot_day` | node index, its serial, days to the FX spot date |
| `df(c, tau)`, `df_month(c, m)`, `df_day(c, day)`, `df_table(c)` | discount factors (spread roles: ZeroSpreaded); `df_day` memoised per (curve, day) |
| `df_spread(c, tau, extra, comp, freq)` | instrument spread in explicit compounding |
| `fxq[k]` | **quoted spot for the spot date**, from the unshocked node; fixed under rate shocks; FX shocks bump it |
| `fx_today(k)` | `fxq[k] · P_rep(spot) / P_k^{csa rep}(spot)` |
| `fix[ix, serial − fix_base]`, `fix_n`, `fixing_at(ix, serial)` | observed fixings, a view ending at `date` (later dates raise) |
| `crv_ccy`, `crv_basis`, `crv_bucket`, `rep`, `rep_curve` | curve attributes the leg kernel reads |
| `cash[k]` | continuously compounded cash rate from this node to the next |
| `annual_rate_months`, `fixing`, `hist` | dv01_sec's `rate`, curve-history fixings |

## 3. assetlib: contracts → books → unit economics

```python
labels = Labels(currencies, role_names, indices, base_date, reporting)   # = the set's codes
book   = prepare(contracts: list[dict], labels) -> LegBook     # BondPortfolio schedules (cached)
take(book, rows) / concat(books) / reprice(book, rates[, spreads]) -> LegBook
plan   = RiskPlan(shocks: list[Shock], info[, force_context]) # route[j] = 'analytic'|'context'
values(book, ctx) -> UnitValues(lv, pv, pvc, pvd)
value_risk(book, ctx, plan, shocked=lambda j: ctx_j) -> UnitValues(+ lk, pk, pkd, labels)
receipts(book, fix, m0, nm) -> R[leg, month]                   # leg currency, path fixings
```

Contract dict: `type` ∈ BOND, FRN, IRS, FXFWD, FXSWAP, XCCY, PKG(`parts=[(contract, ratio)]`);
`ccy`, `disc` (role name), `index` (IndexDef name), schedule terms (BondPortfolio names),
`zs`, `netting_set` (−1 none), `liq_rank`, `family`, `label`.

`LegBook` arrays (BondPortfolio names where the concept is the same): `cf_lo` (CSR by leg),
`cf_date`, `cf_amount`, `cf_nominal`, `cf_accrual_period`, `cf_kind`, `cf_month`,
`cf_gearing`, `cf_spread`, `cf_fixing_date`, `cf_index_start`, `cf_index_end`,
`cf_index_tau`; `lg_ccy`, `lg_disc`, `lg_proj`, `lg_index`, `lg_zs`; packages `pk_lo`,
`pk_leg`, `pk_ratio`, `pk_deriv_ratio`, `pk_cash_ratio`, `pk_netting`, `pk_last_pay`,
`pk_family`, `pk_ccy`, `pk_liq_rank`; `leg_units(q)`.

`UnitValues` (per unit held, at one context): `lv[leg]` leg currency; `pv`, `pvc` (cash
instruments), `pvd` (derivative legs) per package in the reporting currency; `pk`, `pkd`
`[pkg, J]` for the plan's columns.

## 4. Unit economics ↔ portfolio

| Portfolio reads | From | Shape |
|---|---|---|
| receipts of cohort d | `cohort_R(d)` = `Assets.opening_R()` (d = 0) or `receipts(cohort(d), fix, 0, T)` | `[leg, month]` |
| values at any month | `val(d, t)` = `Assets.opening_val(t)` or `values(cohort(d), ctx(t))` | `UnitValues` |
| risk at decisions | `rval(d, t)` = `value_risk(..., Assets.plan())` | `UnitValues` with K |
| candidates | `Assets.candidate_eval(t)` (uncached) | `(LegBook, UnitValues)` at par |

## 5. portfoliolib (stateless)

```python
CSA(netting_set, name, ccy, rate_ccy, threshold, mta, eligible, haircuts, settlement_lag_days, reuse)
CSATable(rows)                     # v1 reads ccy and rate_ccy only
receipts_ccy(book, R, q, m, C) / trade_cash(book, dq, uv, C) / by_ccy(book, leg_amounts, C)
mtm_by_netting(book, q, uv, NS) / risk_by_netting(book, q, pkd_col, NS)
apply(prev, dq, books, date)       # matured packages zeroed, empty cohorts dropped
priority_sale(q, enc, books, vals, need, cost) -> (dq, raised, cost)   # free units only
fx_convert(amount, k, rep, rate, cost, C) / coll_matrix(by_ns, csa, C) / buffer(dmtm, 'net'|'gross')
value_by(book, q, uv, C) / value_by_family(book, q, uv)
```

## 6. Portfolio ↔ strategy (Cells of `Portfolio[scen_id]`)

State: `qty(t)` {cohort: units}, `enc(t)` {cohort: encumbered units}, `cash(t)` [C],
`coll(t)` [NS] (collateral held; v1 cash in the CSA currency). Accounting Cells (generic):
`acc`, `receipts`, `liab_payment`, `cash_pre`, `coll_pre`, `mtm_pre`, `mtm_post`, `vm`,
`call_pre`, `liquidity_pre`, `fund(t, floor)`, `trades(t)` → `{dq, trade_cash, conv, cost,
cost_trades, cash}`, `cash`, `shortfall`, `value`, `value_pre`, identities `id_cash`,
`id_units`, `id_value`, `id_parts`, `id_collateral`.

Strategy rules (policy, replaceable Cells; parameters in the static Space `Strategy`):
`stressed_dmtm(t, sign)`, `overlay_dmtm(t)`, `buffer(t)`, `floor(t)`, `decision_sale(t)`,
`gap(t)`, `gap_before(t)`, `fx_delta(t)`, `rebalance(t)` → `{book, units, rows, floor, sale,
budget, cost, gap_pre, gap_post, buffer, ...}`. The accounting reads only `rebalance(t)`'s
`book`, `units`, `sale['dq']` and `cost`, and `fund(t, Strategy.min_cash)` in other months.

## 7. Portfolio ↔ liabilities (one-way)

`Liabilities[scen_id]`: `payment(t)` (> 0 paid), `value(v, shock)` (> 0 obligation; v a
close, read on `Market[v + 1, scen_id, shock]`), `sensitivity(v, j)`, `sensitivities(v)`
[5 USD keys], `expected_flows(v)`. Shock index j is the same `Shock` object list the assets
use (`Scenarios.shock_list`, columns 0-4 = USD key rates, continuous).

`Market[as_of_month, scen_id, shock=-1]` (dv01_sec's key order): `context()`, `price(m)`,
`rate(tenor, forward)`.

## 8. What a framework layer calls (framework-neutral; ARCHITECTURE §4.6a)

A regulatory framework (Bermuda EBS, later VM-22 or Solvency II) is a separate model build
on these components. It consumes the core through five calls. The table says where the
integrated code offers each and where it does not.

| # | Call | Offered by | Status |
|---|---|---|---|
| 1 | **Build a scenario set from the market at a node** | `scenariolib.conditional(base, s, v, H, spread_view)` (forward-implied view); `shifted(base, s, v, H, shift, n_paths, compounding, roles, fx)` (prescribed paths: the framework supplies `shift` and names, e.g. `frameworks/bermuda_sba.py`); `stressed(base, shock, from_month)`; `shocked(base, shock)`; instantaneous shocks as `marketlib.Shock` lists | **Offered** for deterministic and prescribed sets and shocks. **Not offered:** a stochastic set re-simulated from (s, v) (G2++ adapters start at t0 only); relative (multiplicative) rate shocks and shocks defined on other quantities than zero rates (a new `Shock.kind`, context route only). |
| 2 | **Run a joint asset-liability projection on a path from a given opening portfolio under a given strategy; read cash, shortfalls, values, state by month** | `Portfolio[scen_id]`: `cash(t)`, `shortfall(t)`, `value(t)`, `mv(t)`, `qty(t)`, `enc(t)`, `coll(t)`, `vm(t)`, `trades(t)`; `Results[scen_id].month_row(t)`; `Liabilities[scen_id].payment(t)` | **Partly.** The path must be a `scen_id` that `Scenarios.path` dispatches to (a framework's set is wired in by adding ids); the opening portfolio and the strategy are References (`Assets.opening_book`, `opening_weights`, `Strategy.*`), not arguments, so a second opening portfolio or strategy needs a fresh exported/compiled instance (or clearing in live modelx). The run always starts at node 0 (no projection starting at node v from the outer run's state). A run parameterised by opening amount `b` (a trial) needs P-SCOPE. |
| 3 | **Revalue assets and liabilities at a node under a shock** | assets: `assetlib.values` / `value_risk(book, Market[v + 1, s, j].context(), plan)` for any `Shock` list (`RiskPlan` routes analytic vs context); liabilities: `Liabilities[s].value(v, j)`, `sensitivity(v, j)` | **Offered** for assets with any shock. Liabilities only for shocks in `Scenarios.shock_list` (the shock is an index of `Market`'s key), on the curve role `Market.price` / `rate` read (`USD.OIS`, index 0). |
| 4 | **Solve for a scalar over (2) or (3)** | `solverlib.root` / `least_feasible` / `root_affine` → `Result(x, fx, lo, hi, evaluations, status)`, never raising | **Offered** over (3) (e.g. a spread or a premium on revaluations). Over (2) it needs repeated runs with a different opening portfolio, which (2) does not offer yet. |
| 5 | **Aggregate across paths, shocks and blocks** | `Results[s]` per path; `portfoliolib.buffer(..., 'net' / 'gross')` across netting sets | **Not offered** as a construct: no Space over paths or shocks (a `collect` over `scen_id` would do it), no notion of a block (fungible unit), no max/quantile/expectation reductions. |

Generic mechanisms a framework plugs data into, and their status:

| Mechanism | Status |
|---|---|
| derived scenario sets (`conditional`, `shifted`, `stressed`, `shocked`), spread views | built |
| shocks (`Shock`, `RiskPlan`), compounding as an attribute | built |
| strategy rules (replaceable `Portfolio` Cells, `Strategy` parameters) | built |
| haircuts on receipts and on sale proceeds (default / downgrade costs) | **not built**: needs a per-package haircut column read by `receipts_ccy` and `priority_sale` |
| eligibility and limit constraints on purchases and holdings | **not built**: candidates are offered unconstrained; NNLS has no constraint rows except the budget |
| discount-curve adjustments for liabilities | **not built**: liabilities read curve 0; an adjusted role in the set plus a role argument to `Market.price` would carry it |
| book-value / statutory accounting columns | **not built** (market value only, C16) |

## 9. Where the integrated code assumes something specific to one framework

* **Removed from the core in X-INT:** the nine Bermuda SBA paths and their conventions
  (shift on the annually compounded spot rate, ramp/hump profiles, 1/10/30y anchors, the 1y
  shift below 1y, all currencies at once) were in `scenariolib.derived.prescribed`; they are
  now `frameworks/bermuda_sba.py` on the generic `shifted`.
* **Still framework-flavoured, in the model (not the packages):**
  * the liabilities are valued on `USD.OIS` with no curve adjustment (dv01_sec's
    `Market.price` reads curve index 0);
  * the five key rates 2/5/10/20/30y (owner's choice for EBS; a different framework needs a
    different `Scenarios.shock_list`, which changes the liability `Market` key range);
  * "shortfall = any negative cash" (no borrowing) is the projection's only liquidity test;
  * the liquidity buffer is a mandate rule (two-sided parallel stress), not a regulatory one.
* **Core assumptions a framework could need changed:** market-value accounting only; one
  reporting currency; monthly steps with flows bucketed by calendar month; cash variation
  margin only; liabilities one-way coupled.
