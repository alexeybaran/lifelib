# What FW-1 and PREM-1 read from the core

Every core Cell, Reference, Space, attribute and function the frameworks
(`frameworks/bermuda/`, `frameworks/pricing/`) use today, and where. Requested by the
orchestrator on 2026-12-03 so that CORE-1 keeps them available through its restructuring.
"Documented" means INTERFACES §4a / §8 or the listed Path Cells. Anything else is a reach-in,
and REPORT lists those (review m8). Bench scripts are listed separately at the end.

## Run-time: Cells and References read by framework Cells

| Core name | Kind | Read by (framework) | Use |
|---|---|---|---|
| `Path.liab_value(t)` | Path Cell | `sba_b0`, `sba_liab_end`, `prem_k0`, `prem_case` | bracket start (t = −1); liability value owed at the horizon close |
| `Path.liab_payment(t)` | Path Cell | compile sample only | the month-0 premium (it sizes the funding twin) |
| `Path.opening_val(-1).pv` | Path Cell | `sba_v0` | opening book's value per unit |
| `Path.ctx(t)` | Path Cell | `sba_v0k` | market context at the opening (values the trace position) |
| `Path.fxv(t)` | Path Cell | `sba_trial` → `summarise` | cash in the reporting currency |
| `Path.acc(t)` | Path Cell | `sba_trial` → `summarise` | deflator of the residual (reporting-currency cash account) |
| `Path.horizon`, `Path.closes` | References | `sba_liab_end`, `prem_case`, `_trial_run_spec` | default horizon; the closes the liability value exists at |
| `Path.path_ids` | Reference | `run.solve_paths`, `pricing.solve` | the paths a collect runs over |
| `Path.Run` (via `build.derive_run`) | Space | `Trial` (FW-1), `Pricing` (PREM-1) | a trial is a derived Run with its own RunSpec |
| `Universe.opening_weights`, `Universe.opening_book`, `Universe.templates`, `Universe.csas` | References | `sba_v0`, `sba_v0k`, `build_model` (D&D coverage check) | opening book and weights; candidate templates; CSAs to attach a position |
| `Scenarios.set_info()` | Cell | `sba_v0k` | attach the trace position |
| `Run.v0()`, `Run.last()` | Run Cells | `summarise`, `prem_case` | month range |
| `Run.cash(t)` | Run Cell | `summarise` | monthly cash by currency (digest, min liquidity) |
| `Run.shortfall(t)` | Run Cell | `summarise`, `prem_case` | the predicate (borrowing) |
| `Run.value(t)` | Run Cell | `summarise`, `prem_case` | terminal net value |
| `Run.plan(t).sell_units` | Run Cell + TradePlan attribute | `summarise` | counts months with a funding sale (`sale_months`; a reach-in) |

## Build-time: functions, constants, mechanisms

| Core name | Where used | Use |
|---|---|---|
| `model.build.build_model(horizon=, views_=, strategies=, specs=, closes=, opening_book=, opening_weights=, templates=, supplier=, liabilities=, annuity=, model_name=, ...)` | `bermuda.model.build_model`, `pricing.model.build_model` | the core model |
| `model.build.derive_run(m, name, key, run_spec, refs=, trial_id=)` | `bermuda.model.extend`, `pricing.model.extend` | the Trial / Pricing Spaces |
| `model.build.default_specs`, `N_RISK`, `STRESS_ID`, `PRODUCT` | `bermuda.compile` | the compile's spec and sample |
| `Path.new_cells`, `Path.set_collect(over=, outputs=)`, `Path.collect()` | `extend` (both), `run.solve_paths` | framework Cells; the declared outputs (`set_collect` redeclared: a reach-in) |
| `m._mx_collect_workers` | `run.solve_paths` | collect worker threads (a reach-in) |
| `model.export.export / load`, `PKG`, `LOCKED` | `bermuda.model.export`, `run`, `compile`, bench | export and load |
| `model.compile.SAMPLE` (text spliced), `_ENTRY`, `_trace_seconds`, `check_declared`, `check_coverage`, `trace_specs`, `spec` | `bermuda.compile` | compile with the framework's trace (reach-ins; CORE-1's `compile_model(ranges_T=)` + `bind` replaces the local copy on rebase) |
| `frameworks.bermuda_sba` (`register`, `SBA_SCENARIOS`, `STRATEGIES`: kind `'llsba'`) | `bermuda.model` | the nine paths; the LLSBA rule as a strategy kind |
| `almcore.portfoliolib`: `RunSpec`, `Scaled(amount=, cash=)`, `Position(books=, units=, cash=)`, `MergePolicy(threshold=)`, `StrategySpec`, `HaircutRule`, `Haircuts(rules, clock='run')` (and `Haircuts.rates` in a test) | `trial_spec`, `run_spec`, `assumptions` | trial openings, strategies, D&D |
| `almcore.assetlib`: `attach`, `values`, `take`; `assetlib.books.prepare` (tests) | `sba_v0k`, `compile.small_position`, tests | trace position |
| `almcore.solverlib`: `least_feasible`, `root`, `root_affine` | `solve.funding_solve`, `pricing.prem_solve` | the solves |
| `almcore.aggregate.reduce(..., 'max')` | `run.bel_table` | BEL over the paths |
| book attributes `pk_cash_ratio`, `pk_lo`, `contracts` (`rating`, `issuer`, `label`, `type`), `pk_family`, `npkg` | `assumptions.check_dd_coverage`, `compile.small_position` | D&D coverage; trace book |
| strategy params `operating_cash`, `min_cash`, `operating_base`, `buffer_method`, `ladder_buffer`, `between`, `eligible`, `llsba_code`, `reproducibility` | `assumptions.SBA_PARAMS`, `inner_strategy` | the SBA overrides |

## Compile sample only (trace coverage; mirrors the core's own sample)

Run Cells `coll`, `enc`, `qty`, `month_row`, `call_pre`, `is_decision`, `buffer`, `buffer_after`,
`reinvest_sold`, `position`, `id_opening`, `live_flows`, `saa_drift`; `Decision[t]`
`plan`, `gap_pre`, `gap_post`, `n_offered`, `new_flow_cohort`, `new_cohort`, `new_units`,
`new_flow_units`, `pool_values`.

## Bench scripts only

`bench/runlib.instrument` / `package_seconds` (`split.py`); the exported package's Cell methods
`_f_<cell>` by name (`profile_trial.py`: `decision`, `pool_*`, `cands`, `held`, `rval`,
`liab_kr`, `new_cohort`, `val`, `dval`, `receipts_detail`, `cohort_R`, `trades`, `plan`,
`merged`, `haircut_rates`, `liab_payment`); core `bench/w1_build.py` (`W1`, `N_OPEN`,
`N_ISSUERS`) and `model.prepare_books.get_book / get_templates` (`w1_fw1.py`).
