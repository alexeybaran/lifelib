# CORE-1 — the reference core (REPORT)

**Status:** 2026-12-02, one session alone on a 4-core machine (Xeon 2.1 GHz, 15 GB). CPython
3.13 and free-threaded 3.14t, Cython 3.3.2, QuantLib 1.44 (oracle), modelx / modelx-cython at
the owner's `claude/lifelib-asset-alm-library-s3l80l` (modelx `cf0da32`: release of a child
item, parent reference, nested collect). Builds outside the repository (`~/alm_build/core1`).
Interfaces as built: [`INTERFACES.md`](INTERFACES.md); how to build and run: [`README.md`](README.md);
`rerun.sh` reproduces the tests and the headline numbers from built artifacts.

## What was built

`almcore/` (X-INT's packages, restructured): **names on books** with `attach` (assetlib),
`FlowBook` rows from Cell-modelled assets, derivative-only views, cohort `merge` with stable
origin ids and a price-paid column; `portfoliolib` with the CSA table by name, collateral as
`[netting set, currency]`, haircuts, funding sales (priority / pro rata, encumbrance), the run
specification (`RunSpec`, `Position`, `Scaled`, `FromRun`, `MergePolicy`, `StrategySpec`),
`TradePlan`, framework-neutral **decision inputs** and the **strategy interface**;
`almcore/mandate` (X-OPT2's algebra layer, LP and rule behind two functions); `aggregate`;
`scenariolib.short_dense_grid`.

`model/`: one modelx model laid out by levels — static `Scenarios`, `Universe`, `Strategy`,
`Runs`, `Compression`; per path `Market[s, v, shock]`, `Liabilities[s]` (dv01_sec MYGA through
collect), `Supplier[s]` (a toy Cell-modelled ABS), `Path[s]`; per run `Path[s].Run[r]` whose
input is `run_spec()`; per decision `Path[s].Run[r].Decision[dm]` (released after use);
aggregation by `Path.collect()`. Plus export / compile drivers, an independent replay, and the
benchmarks in `bench/`.

## Traceability: every item and owner decision

| Item / decision | Implemented in | Tested by |
|---|---|---|
| 1 `Market[s, v, shock]`, §2.1 names, one sign convention | `model/cells_market.py`, `build._key_none` | `test_market_key_and_shared_shocks` |
| 1 five key rates per currency, continuous default, compounding a shock attribute | `universe.shock_list`, `marketlib.Shock` | `test_market_key_and_shared_shocks`, `test_annual_shock_routes_to_context` |
| 1 FX quote fixed under rate shocks | `marketlib.make_context` | `test_fx_quote_fixed_under_rate_shock`, model test |
| 1 monthly grid on demand (model sets); 107-node grid (stored sets) | `Scenarios.g2_set`, `scenariolib.short_dense_grid` | `test_short_dense_grid_and_spread_auto` |
| 2 names on books, resolved once on attach, missing name raises, cohorts checked on creation | `assetlib/attach.py`, `Decision.new_cohort`, `Run.merged` | `test_names_resolved_by_name_not_position`, `test_missing_name_raises`, `test_cohorts_checked_on_creation` |
| 3 projection from any node, opening position and strategy as inputs, any scenario set; levels; read-backs | `Path[s].Run[r]` (`run_spec`), `views.forward_id`, `build.derive_run` | `test_forward_view_from_node`, `test_explicit_position_and_supplier_rows`, `test_trial_space_derived_from_run` |
| 4 aggregation over scenarios with declared outputs, workers, reductions | `Path.set_collect`, `almcore.aggregate`, `bench/parallel.py` | `test_collect_aggregates_and_releases`, `test_reduce_across_paths`; workers: measurements |
| 5 decision as a child Space (pool, values, risk cached; released) | `model/cells_decision.py`, `Run.decision` | `test_collect_aggregates_and_releases` (no decision item survives), `test_decision_child_released_and_cohorts` |
| 5 cohort merging with stable ids, replay exact | `assetlib.merge`, `Run.merge_ids / merged / qty`, `replay` | `test_merge_keeps_values_and_origins`, `test_merging_same_results`, `test_replay_exact[3]`; measurements |
| 6 valuation modes 'all' / 'selective', same results where they overlap | `RunSpec.valuation`, `Run.dval / valued`, `LegBook.deriv_view` | `test_selective_valuation_same_results`, `test_deriv_view_equals_derivative_part`; timings |
| 7 cash VM per netting set; CSA table; collateral position vector; encumbrance respected | `portfoliolib/csa.py`, `Run.coll / vm / enc`, `funding_sale` | `test_collateral_position_vector`, `test_explicit_position_and_supplier_rows`, `test_funding_sale_respects_encumbrance_and_modes` |
| 7 buffer from named combined stresses (revaluation), net default, gross setting, linear × multiplier setting | `Run.stress_dmtm / buffer / held_buffer / funding_need`, mandate `vm.s{k}` rows, rule `vm_need` | `test_buffer_named_stresses_net_gross`, `test_buffer_policies`, `test_margin_call_met_from_buffer[9001]` |
| 8 spreads: scenario when supplied, graded by default, flat / forward settings | `SpreadView('auto')`, `Scenarios.spread_view` | `test_spread_views`, `test_short_dense_grid_and_spread_auto` |
| 9 haircuts on receipts and sale proceeds (attribute, time since purchase) | `portfoliolib/haircuts.py`, `RunSpec.haircuts`, `Run.haircut_rates` | `test_haircut_rules`, `test_haircuts_in_the_run`, `test_replay_exact[13]` |
| 9 eligibility and limits for both strategies | strategy params `eligible`, `limits` | `test_eligibility_both_strategies` |
| 9 liability discount-curve role; reserved book-value columns | `liab_disc_role`, `Market.price`; `LegBook.pk_cost` | `test_liability_discount_role_setting`, `test_decision_child_released_and_cohorts` |
| 10 one strategy interface → TradePlan; rule (priority / pro rata, rebalancing, ladder, swap overlay); mandate (grouped default, per-unit option); hedges | `portfoliolib/strategy.py`, `almcore/mandate`, `universe.candidate_contracts` | `test_strategy_interface_plans`, run variants 0, 1, 11, 12 |
| Owner (2026-12-02): optimiser at every decision / never / first decision of a run; reproducibility exact or fast | `Strategy.optimiser_at / decide_any`, `Run.first_decision`, kind 'select' | `test_optimiser_selection_policy` |
| 11 liabilities through collect, shocks from the market library; compression as an option with its error reported | `cells_liabilities.py`, `Compression`, `Calib*` Spaces | `test_compression_option`; measurements |
| 12 Cell-modelled rows as opening holdings or candidates | `assetlib/flowbook.py`, `cells_supplier.py`, `Decision.flow_pool` | `test_flowbook_rows`, `test_explicit_position_and_supplier_rows`, `test_flow_candidates_bought` |
| 13 identities by currency incl. collateral; independent replay; QuantLib parity t0 and later; no look-ahead; live == exported == compiled; stress paths | `Run.id_*`, `model/replay.py`, `tests/oracle.py`, `bench/parity.py` | `test_identities[*]`, `test_replay_exact[*]`, `test_value_parity_quantlib`, `test_risk_routes_agree_and_match_quantlib`, `test_no_lookahead_*`, `test_margin_call_met_from_buffer`; parity: measurements |
| Owner: P-SCOPE withdrawn; levels and release of children | `Path → Run → Decision`, `del Decision[t]` | `test_collect_aggregates_and_releases` |
| Owner: candidate pools ~1,000 (up to 10,000) | W1 pools of 1,006 per decision | W1 |
| Owner: regulatory content outside the core | `frameworks/bermuda_sba.py` (data + `register`) | `test_framework_layer_plugs_into_shifted_paths`, `test_projection_on_prescribed_paths` |
| Owner: non-cash margining and separate CSAs later | reserved fields (`CSA`, `CollateralUnits`, encumbrance) | — (structure only, as decided) |

Deferred, with reasons: a stochastic scenario set re-simulated from a node (generators start
at t0); per-call liability discount roles (one role per build); amortised-cost accounting
(only the price-paid column is kept); compiled free-threaded workers (measured on the exported
model, see below); the funding solve itself (FW-1).

MEASUREMENTS_PLACEHOLDER

## What changed in the interfaces relative to X-INT, and why

INTERFACES §9 has the full table. In short: `Market[s, v, shock]` (owner: §2.1 names); names on
books resolved by `attach` (owner; X-INT's silent role-order coupling); the projection is
`Path[s].Run[r]` with one input Cell `run_spec()` instead of References to an opening book and a
strategy (item 3: any node, position, strategy and path; a framework's trial derives from it);
the decision is a child Space with cached pool, values and risk (owner; platform defect 12: an
uncached Cell evaluated the pool two or three times); the strategy returns a `TradePlan` through
one interface with X-OPT2's rule and LP behind it; collateral is a `[netting set, currency]`
position with a CSA table by name; the buffer is revalued under named stresses and held between
decisions; haircuts are run data (`RunSpec.haircuts`); decisions see held units in the order of
their stable origin ids, so merging cohorts cannot change a plan.

## Platform gaps (reproducers in `repro/`)

| Gap | Effect here | Reproducer / workaround |
|---|---|---|
| A Space derived (`bases=`) from a child Space does not get the base's child Spaces, and a relative Reference set on the base resolves to the static parent Space in the derived Space's items | a framework's `Trial` derived from `Run` had no `Decision` and read the static `Path` | `repro/repro_derived_child.py`; `build.derive_run` creates the child and sets the References |
| A Cell cannot return None | optional results return 0 (`flow_pool`, `new_cohort`) | known |
| modelx-cython tracing holds every traced value | the W1 trace (600 months, 5,000 units) peaked at ~6 GB; compiling took COMPILE_W1 | sample the full horizon only when needed |
| (build note) a Cython kernel without `freethreading_compatible=True` re-enables the GIL on 3.14t, silently serialising workers | first parallel run was serial | `repro/repro_freethreading_gil.py`; `build_ext.py` sets the directive |
| (harness) a script that puts the source tree first on `sys.path` after `almcore_path` imports the Python kernels silently | early live timings were pure Python (correct, ~100x slower) | `almcore_path.setup()` re-asserts the compiled copy; `test_compiled_kernels_in_use` |
| (solver) HiGHS dual simplex without presolve ends 'Unknown' on an infeasible mandate | the LP raised | `lp.solve_model` retries with presolve, then explains by elastic relaxation (row named) |

## Open questions for the owner

1. **W1's strategy.** A book that stays at ~5,000 live instruments needs ~200 new names a year;
   the LP buys 10-20 rows per decision and the X-OPT2 rule a handful. W1 here uses the rule
   with a reinvestment setting (200 names, 19-30-year bonds, no rebalancing, pro-rata funding).
   Is that the intended W1, or should W1 be defined on the optimiser with a smaller live count?
2. **Liability valuation closes** are declared at build (the product model keeps its opening
   states there). Monthly decisions therefore need monthly closes (memory of the opening states
   x 12). Accept, or should the adapter restate a policy at any month on demand?
3. **Buffer between decisions**: liability flows may not consume the held margin buffer; a
   margin call may. Is that the intended policy (the alternative is a buffer only at decisions)?
4. **Merging policy default** (measured below): off, at decisions, or a threshold.
5. **Valuation mode default** (measured below).
6. **Supplied rows (FlowBook)**: a plan column the supplier does not provide raises, except
   other currencies' rate shocks (zero). Should suppliers instead be allowed to omit columns?
7. Should `derive_run`'s workaround be replaced by a modelx change (derived Spaces inherit child
   Spaces and resolve relative References as the base does)?
