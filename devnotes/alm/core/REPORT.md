# CORE-1 — the reference core (REPORT)

**Status:** 2026-12-02, one session alone on a 4-core machine (Xeon 2.1 GHz, 15 GB). CPython
3.13 and free-threaded 3.14t, Cython 3.3.2, QuantLib 1.44 (oracle), modelx / modelx-cython at
the owner's `claude/lifelib-asset-alm-library-s3l80l` (modelx `cf0da32`: release of a child
item, parent reference, nested collect). Builds outside the repository (`~/alm_build/core1`).
Interfaces as built: [`INTERFACES.md`](INTERFACES.md); how to build and run: [`README.md`](README.md);
`rerun.sh` reproduces the tests, runtime parity and the headline numbers from built artifacts (10 min). Raw measurements: `results/final/`.

## What was built

`almcore/` (X-INT's packages, restructured): **names on books** with `attach` (assetlib),
`FlowBook` rows from Cell-modelled assets, derivative-only views, cohort `merge` with stable
origin ids and a price-paid column; `portfoliolib` with the CSA table by name, collateral as
`[netting set, currency]`, haircuts, funding sales (priority / pro rata, encumbrance), the run
specification (`RunSpec`, `Position`, `Scaled`, `FromRun`, `MergePolicy`, `StrategySpec`),
`TradePlan`, framework-neutral **decision inputs** and the **strategy interface**;
`almcore/mandate` (X-OPT4's `almopt` with CORE-1's additions, behind `Decisions`, `lp_decide`, `rule_decide`); `aggregate`;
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
| 7 buffer from named combined stresses (revaluation), net default, gross setting, linear × multiplier setting | `Run.stress_dmtm / buffer / held_buffer / funding_need`, mandate `vm.s{k}` / `vm.g{k}` rows, rule `_Margin` | `test_buffer_named_stresses_net_gross`, `test_buffer_policies`, `test_margin_call_met_from_buffer[9001]` |
| 8 spreads: scenario when supplied, graded by default, flat / forward settings | `SpreadView('auto')`, `Scenarios.spread_view` | `test_spread_views`, `test_short_dense_grid_and_spread_auto` |
| 9 haircuts on receipts and sale proceeds (attribute, time since purchase) | `portfoliolib/haircuts.py`, `RunSpec.haircuts`, `Run.haircut_rates` | `test_haircut_rules`, `test_haircuts_in_the_run`, `test_replay_exact[13]` |
| 9 eligibility and limits for both strategies | strategy params `eligible`, `limits` | `test_eligibility_both_strategies` |
| 9 liability discount-curve role; reserved book-value columns | `liab_disc_role`, `Market.price`; `LegBook.pk_cost` | `test_liability_discount_role_setting`, `test_decision_child_released_and_cohorts` |
| 10 one strategy interface → TradePlan; rule (priority / pro rata, rebalancing, ladder, swap overlay); mandate (grouped default, per-unit option); hedges | `portfoliolib/strategy.py`, `almcore/mandate`, `universe.candidate_contracts` | `test_strategy_interface_plans`, run variants 0, 1, 11, 12 |
| Owner (2026-12-02): optimiser at every decision / never / first decision of a run; reproducibility exact or fast | X-OPT4's predicate `use_optimiser(trial, k, as_of)` (`mandate.Decisions`), `Run.trial_id / decision_index`, `xmandate.Decider` | `test_optimiser_selection_policy`, `test_decisions_policy_and_reproducibility`, `test_trial_space_derived_from_run` |
| Review finding 6: one floor (floor + post-plan buffer, both strategies; gap reported) | `DecisionInputs` floor contract, `Decision.floor`, mandate rows `mincash` / `vm.*`, rule targets | `test_floor_binding_both_strategies[*]`, `test_floor_unreachable_sells_free_units_and_reports_gap[*]`, `test_cash_floor_ratio_changes_the_plan[*]` |
| Review finding 8: neutral rule (reporting index, any number of currencies, forwards by legs); fixed issuers and BMA citations outside almcore; strategy registry | `rules.decide`, `universe.FIXED_ISSUERS`, `frameworks/bermuda_sba.py`, `strategy.Registry` | `test_fx_hedge_three_currencies_permuted_reporting[*]`, `test_strategy_registered_by_a_framework` |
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

## Measurements

One core (`taskset -c 0`) unless workers are stated; min / median over the repeats shown; raw
JSON lines in `~/alm_build/core1/final`, reproduced by `bench/measure_all.sh` (headlines by
`rerun.sh`). **W1**: 600 months, opening book of 5,000 units (government and AA-BBB
corporate bonds of 60 issuers per rating, FRNs, asset swaps, EUR bonds hedged by FX forwards, USD and
EUR swaps; remaining terms 1-30 years), a pool of 1,006 candidates at each of 49 annual decisions; live
instruments 4,248-5,203 (median 4,667), 8,800 created, 13,800 in all; rule strategy (below,
question 1); liabilities 1,000 MYGA policies valued at 50 annual closes with five key rates.

**W1 by component and runtime** (seconds; *run* is the projection, decisions included;
*package* the share of *run* spent in almcore calls, the rest is the Cell layer):

| Runtime | Run variant | Repeats | Market | Liabilities | Run (package) | Total | Peak RSS |
|---|---|---|---|---|---|---|---|
| compiled | 0 rule, valuation 'all' | 7 | 0.65 / 0.74 | 1.98 / 2.38 | 8.33 / 9.42 (8.1) | **11.26 / 12.78** | 1.54 GB |
| compiled | 1 rule, valuation 'selective' | 7 | 0.65 / 0.74 | 1.88 / 2.08 | 6.16 / 6.81 (5.7) | 9.10 / 10.02 | 1.37 GB |
| compiled | 2 mandate (LP) | 3 | 0.65 / 0.66 | 2.02 / 2.06 | 7.06 / 7.27 (6.2) | 10.10 / 10.68 | 1.29 GB |
| compiled | 3 rule, merged at decisions | 3 | 0.63 / 0.64 | 2.04 / 2.04 | 12.27 / 12.65 | 15.17 / 15.47 | 3.68 GB |
| exported | 0 'all' | 3 | 0.62 / 0.72 | 52.1 / 53.5 | 8.43 / 9.03 | 61.6 / 63.5 | 1.51 GB |
| exported | 1 'selective' | 3 | 0.62 / 0.62 | 51.8 / 52.3 | 6.49 / 6.86 | 60.2 / 60.3 | 1.35 GB |
| exported | 3 merged at decisions | 3 | 0.61 / 0.80 | 48.4 / 49.3 | 12.47 / 12.53 | 61.9 / 62.8 | 3.67 GB |
| live | 0, 120 months (live liabilities 143 s) | 1 | 0.29 | 143.1 | 2.86 | 146.4 | 0.92 GB |

Run phase by package, compiled run 0 (median): values 2.51, decision unit tables 2.45,
reprice 1.19, value_risk 0.75, receipts 0.31, rule_decide 0.30, VM by netting set 0.16 s. The Cell layer costs ~1.2 s of the run; compiling the model mainly removes the
liability cost (53 s → 2 s); the run itself is the same in exported and compiled form because
its Cells are few and call almcore. Identities hold to 1.1e-11 (cash) and 9.8e-10 (value) on a
balance of 1.27e6 in every W1 run. The LP variant (run 2) bought few rows, so its live count
fell to a median of 159 (2,162 created). After the review fixes (question 1; exported W1,
`bench/w1.py DIR core_model 2`, one core): X-OPT4 layer + floor contract 199 / 2,362; with
`cash_drag` 0.005 146 / 2,437; with `cash_drag` and W1's own `buy_names` (200) binding the LP
too **590 / 9,939** (run 7.3 s -> 44.6 s: 1,006 extra rows per decision).

**Valuation modes** (item 6): 'selective' (derivatives every month, the full book at decisions
and read-backs) gives the same cash, units and decisions as 'all' (`test_selective_valuation_same_results`)
and saves 28% of the run (9.42 → 6.81 s); the remaining time is decisions. **Recommendation:
'selective' as the default when monthly asset values are not reported.**

**Decisions** (5,000 held; one decision; median of 3; compiled kernels):

| Strategy | Candidates | Total | of which pool (par pricing) | plan | Bought / sold rows |
|---|---|---|---|---|---|
| rule | 1,006 | 0.105 s | 0.023 | 0.004 | 0 / 4,120 (funding) |
| rule | 10,024 | 0.406 s | 0.233 | 0.008 | 0 / 4,120 |
| LP (mandate) | 1,006 | 0.135 s | 0.022 | 0.039 | 9 / 810 |
| LP (mandate) | 10,024 | 0.546 s | 0.290 | 0.106 | 9 / 810 |

**Cohorts and merging** (item 5; 240 monthly decisions, small book, annuity liabilities;
3 repeats; value at the end identical, 55,014.014070, in every policy):

| Policy | Run (s) | Cohorts max / end | Peak RSS |
|---|---|---|---|
| no merging | 7.71-8.36 | 66 / 66 | 1.23 GB |
| merge at every decision | 6.25-6.86 | 1 / 1 | 1.64 GB |
| merge above 12 cohorts | **4.88-5.26** | 12 / 6 | 1.21 GB |
| merge above 48 cohorts | 7.15-7.53 | 48 / 18 | 1.21 GB |
| merge above 120 cohorts | 7.57-8.24 (never merges) | 66 / 66 | 1.23 GB |

Merging pays from about a dozen live cohorts: below that the per-cohort Cells are cheap, above it
the fold costs less than carrying the cohorts. With W1's annual decisions (31 cohorts at most)
merging at every decision costs time (run 9.4 → 12.7 s compiled) and memory (take / merge of the
5,000-row book each year). **Recommendation: `MergePolicy(threshold=12)`; off by default is
also defensible.** Results are bit-identical with and without merging (`test_merging_same_results`).

**Liabilities** (item 11; 1,000 policies, 50 closes, base and five key rates, compiled product
model; 3 repeats):

| Setting | Points | Valuation | Calibration + selection | Total | Error at close −1 |
|---|---|---|---|---|---|
| full precision (default) | 1,000 | 131.7-143.3 s | 0.03 s | 134.1-145.8 s | — |
| compression 10× | 100 | 12.8-14.2 s | 50.2-51.7 s (one-off) | 63.8-65.1 s | value 0.51%, key rates 0.88% of parallel |

The W1 run above uses the same product model with its own (smaller) close set: 1.98 s.

**Scenarios in parallel** (item 4; free-threaded 3.14t, GIL off, exported W1-size model with
annuity liabilities, 4 G2++ paths through `Path.collect()`; checksums identical):

| Workers | Time (3 repeats) | Speed-up | Peak RSS |
|---|---|---|---|
| 1 | 38.6-40.0 s | 1.00× | 3.4 GB |
| 2 | 24.2-24.6 s | 1.63× | 3.8 GB |
| 4 | 15.9-17.2 s | 2.45× | 4.6 GB |

**Runtime parity** (item 13; T = 36, 3 paths × 4 runs): live == exported bit-equal on cash,
value, collateral, units, liability values and key rates; exported vs compiled bit-equal except
liability key-rate sensitivities (worst relative 5.2e-13, the compiled product model's
summation order). Stress path 9001: a margin call is met from the held buffer with no forced
sale; without the buffer the same call forces sales (`test_margin_call_met_from_buffer`).

**Build times**: kernels 1 min; W1 export 12 s; W1 trace + compile 17 min (72 traced months; full-horizon tracing peaked at ~6 GB); T = 36 parity compile 17 min.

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

**X-OPT4 adopted** (review): `almcore/mandate` is now X-OPT4's `almopt` (its xo-based pool
kernel, `decision` / `fastev` / `pool` / `kernel`, is not ported: the core's unit tables come
from assetlib). CORE-1's additions were ported onto it, each marked `CORE-1` and tested in
`tests/test_mandate.py`; the earlier X-OPT2 copy needed these five: margin rows per named
stress (`vm.s{k}`, `policy_buffer`) instead of one linear VM row; the sale haircut in proceeds;
`buy_names` / `rest_tenor` in the rule (to sustain W1's book); a presolve retry, then an
elastic relaxation, when HiGHS ends 'Unknown'; tie hashes on issuer names and origin ids (so
merging and code assignment cannot change a plan).

## Platform gaps (reproducers in `repro/`)

| Gap | Effect here | Reproducer / workaround |
|---|---|---|
| A Space derived (`bases=`) from a child Space does not get the base's child Spaces, and a relative Reference set on the base resolves to the static parent Space in the derived Space's items | a framework's `Trial` derived from `Run` had no `Decision` and read the static `Path` | `repro/repro_derived_child.py`; `build.derive_run` creates the child and sets the References |
| A Cell cannot return None | optional results return 0 (`flow_pool`, `new_cohort`) | known |
| modelx-cython tracing holds every traced value | the W1 trace (600 months, 5,000 units) peaked at ~6 GB; compiling took 17 min | sample the full horizon only when needed |
| modelx-cython accepts a spec entry for a Space that does not exist at that level (a nested Space declared at the top) without a warning | `Run`'s `d` (merge ids) was sized from the 72-month trace; compiled W1 run 3 failed with "argument index out of range" | `repro/repro_spec_unknown_space.py`; `compile.spec` nests `Run` under `Path` |
| (build note) a Cython kernel without `freethreading_compatible=True` re-enables the GIL on 3.14t, silently serialising workers | first parallel run was serial | `repro/repro_freethreading_gil.py`; `build_ext.py` sets the directive |
| (harness) a script that puts the source tree first on `sys.path` after `almcore_path` imports the Python kernels silently | early live timings were pure Python (correct, ~100x slower) | `almcore_path.setup()` re-asserts the compiled copy; `test_compiled_kernels_in_use` |
| (solver) HiGHS dual simplex without presolve ends 'Unknown' on an infeasible mandate | the LP raised | `solve.outcome` retries with presolve, then explains by elastic relaxation (row named) |

## Open questions for the owner

1. **W1's strategy.** Ruling: fix the mandate (reinvestment / cash-drag term), not the
   workload. Done: `cash_drag` (idle liquidity after the plan costs 0.5% in the objective) and
   `buy_names` binding the LP. Measured (above): the LP now creates ~200 rows a decision
   (9,939 in all, the rule 8,800), but its live count median is 590, not ~4,700, for two reasons
   the drag does not touch: at month 59 the liability outflows (the ladder) force a sale of
   ~490k, which the LP takes as whole sell groups (3,800 units closed; the rule sells pro rata,
   keeping every unit live), and it buys the tenors with the best carry, not the rule's
   19-30-year window. The cash drag itself changes little on W1: the LP's cash after a decision
   is mostly what the ladder and the turnover limit hold. Open: whether W1's LP variant should
   sell pro rata across the book and carry a tenor preference.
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
