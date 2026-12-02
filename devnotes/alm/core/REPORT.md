# CORE-1 — the reference core (REPORT)

**Status:** 2026-12-02, revised after the independent review of `30e0f88` and four owner
decisions. One session on a 4-core machine (Xeon 2.1 GHz, 15 GB); CPython 3.13 and
free-threaded 3.14t, Cython 3.3.2, QuantLib 1.44 (oracle), modelx / modelx-cython at the
owner's `claude/lifelib-asset-alm-library-s3l80l`. Builds outside the repository
(`~/alm_build/core1`, `ALM_BUILD`). Interfaces: [`INTERFACES.md`](INTERFACES.md); build and
run: [`README.md`](README.md); `rerun.sh --full` reproduces the tests, parity and the numbers
below (21 min, `--full`); raw measurements in `results/final/`.

## What was built

`almcore/`: names on books resolved by `attach`; `FlowBook` rows from Cell-modelled assets
(realised receipts, expectations, values and risk as of each node); cohort `merge` with stable
origin ids; `portfoliolib` (CSA table, collateral `[netting set, currency]`, haircuts, funding
sales, run specification, `TradePlan`, decision inputs with one floor contract, the strategy
interface and registry, the SAA and monthly reinvestment); `almcore/mandate` = X-OPT4's
`almopt` with CORE-1's additions.

`model/`: one modelx model by levels — static `Scenarios`, `Universe`, `Strategy`, `Runs`,
`Compression`; **per path `Path[s]` and everything below it**: `Market[v, shock]`,
`Liabilities`, `Supplier`, `Run[r]` and `Decision[dm]`; aggregation by `Path.collect()`.

## Review of 30e0f88: response

Each fix has a test that fails on `30e0f88` (checked in a scratch worktree with the test
restated on that commit's Cells) unless stated.

| # | Finding | Status, change | Test |
|---|---|---|---|
| 1 | margin call in a decision month ignored | fixed: `DecisionInputs.cash` is after the month's call; the funding rule runs after the decision plan below the floor | `test_margin_call_in_a_decision_month_is_funded[5,20,21]` (30e0f88: shortfalls 206k / 137k / 90k) |
| 2 | opening collateral without its cash | fixed: collateral adds equally to cash and to collateral owed; net opening value = stated amount; `id_opening` | `test_opening_net_value_is_stated[0,5,15]` |
| 3 | memory grows with every path | fixed: Market, Liabilities (product Spaces), Supplier, scenario path and fixings are below `Path[s]` | `test_collect_releases_everything_per_path` (30e0f88: 204 Market, 6 Liabilities items left); RSS below |
| 4 | identities and replay weak | fixed: `id_collateral` removed, `id_cash` relabelled bookkeeping; the replay recomputes MTM, VM and collateral from leg values, rebuilds the opening and checks units ≥ 0, sold ≤ free | `test_replay_exact[*]`, `test_collateral_position_vector` (the new replay fails on 30e0f88: opening) |
| 5 | non-reporting-currency CSA | fixed: sweep after VM; EUR CSA (CPTY3) in the test universe | `test_foreign_currency_csa_swept_after_margin[0,1]` |
| 6 | decision floor dead | fixed: one `cash_floor` for decisions, the funding rule after them and funding months; both strategies honour floor + post-plan buffer, gap reported | `test_one_cash_floor_every_month[*]`, `test_floor_binding_both_strategies[*]`, `test_cash_floor_ratio_changes_the_plan[*]` |
| 7 | supplied rows leak the future | fixed: FlowBook `E[row, node, month]` expectations as of the node; the ladder reads `E`; the toy supplier is path-dependent | `test_no_lookahead_on_supplied_rows[15,16]` |
| 8 | rule tied to two currencies, template order; UST/BUND, BMA in almcore; closed registry | fixed (port) | `test_fx_hedge_three_currencies_permuted_reporting[*]`, `test_strategy_registered_by_a_framework` |
| 9 | vacuous tests | fixed: `or True`, the Space-less trial test, the always-skipped case, the shape-only collateral test, 100% compression tolerance; merged vs unmerged is equal to 2.3e-10 on 1e6 (summation order), not bit-identical: wording corrected | as listed (fixture tag covers almcore) |
| 10 | minors | fixed: `FromRun.t ≠ v0 − 1` raises; colliding view id raises; funding sales net of the sweep cost; dead helpers removed | `test_fromrun_node_and_view_ids_checked` |
| 11 | conventions | `v` node / `c` close renamed; left: `dm`, `r` (Space parameters, not market names), `plan.cost` positive when paid (documented) | — |
| 12 | performance / fragility | fixed: haircut masks per cohort; closed-form decision lookups; `books.prepare` locked; schedule cache versioned; the compiled copy records its source tree; supplier work bounded by the deal's life. Left: caches of merged-away cohorts (released with the run item) | `test_haircut_rules`, `test_prepare_is_thread_safe` (the race does not reproduce under the GIL on 30e0f88), `test_sched_cache_is_versioned` |
| 13 | platform gaps | confirmed and kept (table below) | — |

**X-OPT4 adopted.** `almcore/mandate` is X-OPT4's `almopt`; CORE-1's additions are ported and
tested in `tests/test_mandate.py`: margin rows per named stress, the sale haircut in proceeds,
`buy_names` / `rest_tenor`, the presolve retry and relaxation (now in `solve.outcome`, so the
warm path has it), holdings identified by origin ids. Did not port cleanly: X-OPT4's sell
tie-break keyed sells by (cohort, row), which re-blocking changes (switched to origin ids); its
xo-based pool kernel is not used (the core's unit tables come from assetlib). The selection
policy is X-OPT4's predicate `use_optimiser(trial, k, as_of)` with `reproducibility` exact /
fast; CORE-1's `optimiser_at` is gone.

## Owner decisions after the review

* **Buffer between decisions, option B** (default `buffer_use='cash'`): the buffer sized at a
  decision is ordinary cash until the next decision rebuilds it; one measure, one floor.
  `'margin'` (reserved) and `buffer_method='none'` are settings.
  `test_buffer_used_as_cash_between_decisions`: an outflow covered by the buffer sells nothing
  (the reserved setting sells); the stress call is met from it, a later call with it spent
  forces a sale; the next decision rebuilds it as far as free units allow (gap reported).
* **Monthly reinvestment in the SAA** (`between='reinvest'`; default off, results unchanged).
  Choices made: buckets currency × family × tenor (3 bands); target = the operating cash +
  the buffer below, recomputed monthly; the representative candidate per bucket
  (pro rata a setting); the pool is the latest decision's template repriced monthly (one row per
  bucket, not 1,006); a bucket the pool does not offer is skipped and the rest renormalised;
  no derivatives; limits are enforced at decisions only. Tests:
  `test_monthly_reinvestment_in_the_saa[29,30]`, `test_reinvestment_merged_equals_unmerged`,
  identities and replay on runs 29-31.
* **The cash buffer** (owner's final wording after three refinements, each acknowledged):
  `buffer(v) = operating_cash × assets(v) + max(0, −[Σ 12 months' expected asset receipts
  (non-derivative legs) − liability payments + min(0, worst instantaneous stressed change of the
  derivatives' value at v)])`, net across netting sets (gross, linear × multiplier settings);
  the stress acts on the derivatives' value only. Choices: liability payments are the product
  model's expected flows at the latest valuation close, shifted to the window (expectations as
  of the node, up to 11 months old between closes); `operating_cash` (2%) of the positions'
  market value, cash excluded (at a decision the positions held at its close; between
  decisions the latest decision's value, held) replaces `cash_floor_ratio` (× liability value)
  and `reinvest_cash_share` and is the cash floor; the bracket is the decision's buffer and,
  recomputed every month (both parts: the stressed revaluation of the derivative legs is cheap),
  the reinvestment target's. The instantaneous call alone (`'stress'`, `'linear'`) and
  `'none'` remain settings. Tests: `test_net_outflow_buffer_rules` ((i), (ii), (v), net /
  gross), `test_buffer_ignores_derivative_settlements` (iii), `test_buffer_no_lookahead` (iv).
* **Compilation on a designed sample, ranges declared** (below).
* **Working answers**: W1 stays on the rule, with the LP as a second reference (run 2, and run 4
  with reinvestment); liability closes declared at build (a missing close raises); merging above
  12 cohorts is the `RunSpec` default; the model's outer runs value selectively (the `RunSpec`
  default stays `'all'`: `'selective'` reports NaN in months it does not value); FlowBook columns
  R, V required (attach raises), E, K optional; `derive_run` kept, the modelx limitation filed.

## Traceability: every item and owner decision

| Item / decision | Implemented in | Tested by |
|---|---|---|
| 1 `Path[s].Market[v, shock]`, §2.1 names, one sign convention | `model/cells_market.py`, `build._key_vshock` | `test_market_key_and_shared_shocks` |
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
| 7 buffer from named combined stresses (revaluation), net default, gross setting, linear × multiplier setting; used as cash between decisions (option B) | `Run.stress_dmtm / buffer / held_buffer / funding_need`, mandate `vm.s{k}` / `vm.g{k}` rows, rule `_Margin` | `test_buffer_named_stresses_net_gross`, `test_buffer_policies`, `test_margin_call_met_from_buffer[9001]`, `test_buffer_used_as_cash_between_decisions` |
| 8 spreads: scenario when supplied, graded by default, flat / forward settings | `SpreadView('auto')`, `Scenarios.spread_view` | `test_spread_views`, `test_short_dense_grid_and_spread_auto` |
| 9 haircuts on receipts and sale proceeds (attribute, time since purchase) | `portfoliolib/haircuts.py`, `RunSpec.haircuts`, `Run.haircut_rates` | `test_haircut_rules`, `test_haircuts_in_the_run`, `test_replay_exact[13]` |
| 9 eligibility and limits for both strategies | strategy params `eligible`, `limits` | `test_eligibility_both_strategies` |
| 9 liability discount-curve role; reserved book-value columns | `liab_disc_role`, `Market.price`; `LegBook.pk_cost` | `test_liability_discount_role_setting`, `test_decision_child_released_and_cohorts` |
| 10 one strategy interface → TradePlan; rule (priority / pro rata, rebalancing, ladder, swap overlay); mandate (grouped default, per-unit option); hedges | `portfoliolib/strategy.py`, `almcore/mandate`, `universe.candidate_contracts` | `test_strategy_interface_plans`, run variants 0, 1, 11, 12 |
| Owner (2026-12-02): optimiser at every decision / never / first decision of a run; reproducibility exact or fast | X-OPT4's predicate `use_optimiser(trial, k, as_of)` (`mandate.Decisions`), `Run.trial_id / decision_index`, `xmandate.Decider` | `test_optimiser_selection_policy`, `test_decisions_policy_and_reproducibility`, `test_trial_space_derived_from_run` |
| Review finding 6: one floor (floor + post-plan buffer, both strategies; gap reported) | `DecisionInputs` floor contract, `Decision.floor`, mandate rows `mincash` / `vm.*`, rule targets | `test_floor_binding_both_strategies[*]`, `test_floor_unreachable_sells_free_units_and_reports_gap[*]`, `test_cash_floor_ratio_changes_the_plan[*]` |
| Review finding 8: neutral rule (reporting index, any number of currencies, forwards by legs); fixed issuers and BMA citations outside almcore; strategy registry | `rules.decide`, `universe.FIXED_ISSUERS`, `frameworks/bermuda_sba.py`, `strategy.Registry` | `test_fx_hedge_three_currencies_permuted_reporting[*]`, `test_strategy_registered_by_a_framework` |
| 11 liabilities through collect, shocks from the market library; compression as an option with its error reported | `cells_liabilities.py`, `Path[s].Liabilities`, `Compression`, `Calib*` Spaces (built with compression) | `test_compression_option`; measurements |
| 12 Cell-modelled rows as opening holdings or candidates; expectations as of each node; required / optional columns | `assetlib/flowbook.py`, `cells_supplier.py`, `Decision.flow_pool` | `test_flowbook_rows`, `test_flowbook_required_columns`, `test_explicit_position_and_supplier_rows`, `test_flow_candidates_bought`, `test_no_lookahead_on_supplied_rows` |
| 13 identities by currency; independent replay (recomputes margin and collateral); QuantLib parity t0 and later; no look-ahead; live == exported == compiled; stress paths | `Run.id_*`, `model/replay.py`, `tests/oracle.py`, `bench/parity.py` | `test_identities[*]`, `test_replay_exact[*]`, `test_value_parity_quantlib`, `test_risk_routes_agree_and_match_quantlib`, `test_no_lookahead_*`, `test_margin_call_met_from_buffer`; parity: measurements |
| Owner: P-SCOPE withdrawn; levels and release of children | `Path → Run → Decision`, `del Decision[t]` | `test_collect_aggregates_and_releases` |
| Owner: candidate pools ~1,000 (up to 10,000) | W1 pools of 1,006 per decision | W1 |
| Owner (after review): monthly reinvestment in the SAA | `portfoliolib/saa.py`, `Strategy.reinvest`, `Run.saa / cash_target / reinvest_pool / reinvest / saa_drift` | `test_monthly_reinvestment_in_the_saa[*]`, `test_reinvestment_merged_equals_unmerged` |
| Owner (after review): compile on a designed sample, declared ranges | `model/compile.py` (`SAMPLE`, `trace_specs`, `check_coverage`, `check_declared`, `spec`) | W1 / T = 36 compiles and parity (measurements) |
| Owner: regulatory content outside the core | `frameworks/bermuda_sba.py` (data + `register`) | `test_framework_layer_plugs_into_shifted_paths`, `test_projection_on_prescribed_paths` |
| Owner: non-cash margining and separate CSAs later | reserved fields (`CSA`, `CollateralUnits`, encumbrance) | — (structure only, as decided) |

Deferred, with reasons: a stochastic scenario set re-simulated from a node (generators start
at t0); per-call liability discount roles (one role per build); amortised-cost accounting
(only the price-paid column is kept); compiled free-threaded workers (measured on the exported
model, see below); the funding solve itself (FW-1).

## Measurements

One core (`taskset`) unless stated; min / median. **W1**: 600 months, 5,000-unit opening book
(government, AA-BBB corporates of 60 issuers per rating, FRNs, asset swaps, FX-hedged EUR bonds,
swaps), 1,006 candidates at 49 annual decisions, 1,000 MYGA policies at 50 annual closes.

**W1 compiled, before (30e0f88) and after the review and owner changes**:

| Run | Total before | Total after | Run phase after | Live median / created after | Cohorts max |
|---|---|---|---|---|---|
| 0 rule, all (7 repeats) | 11.26 / 12.78 | 10.50 / 10.58 | 8.51 (decisions 0.34) | 4,935 / 9,200 | 31 |
| 1 rule, selective | 9.10 / 10.02 | 8.91 | 6.96 | 4,935 / 9,200 | 31 |
| 2 LP | 10.68 | 52.28 | 50.12 (LP 42.3) | 1,291 / 10,175 (before 159 / 2,162) | 31 |
| 3 rule, merged at decisions | 15.47 | 14.86 | 12.93 | 4,935 / 9,200 | 1 |
| 4 LP + monthly reinvestment, merged > 12 | — | 40.64 | 38.55 (LP 25.6, buffer ladders ~5) | 1,280 / 9,990 | 12 |

The LP's cost is the ported `buy_names` binding (200 names a decision); its live count stays
low because it closes whole sell groups when the ladder forces sales and buys best-carry tenors
(question 1). Reinvestment (run 4 against run 2): 108 reinvestment months, cohorts capped at 12,
the LP's time −40% (less left for it to place); cash after decisions median 1.7% → 2.0% of
assets (the target), mean 10.6% → 10.1%. **The buffer** (run 0, at decisions): median 2.0% of
assets (the operating cash), mean 5.4%; the cash-flow / stress part is positive at 9 of 49
decisions (late, when liability outflows exceed the shrinking book's receipts; up to 69%).
Recomputing it every month (run 4) costs ~5 s of 38.6 (the held book's ladders, 9 ms a month,
and a stressed revaluation of the derivative legs): monthly refresh kept. Identities hold to
3e-11 (cash) and 2e-9 (value) on 1.26e6 in every W1 run.

**Compilation** (owner: a small representative trace sample; ranges declared):

| Model | Trace sample | Trace | Trace + compile | Peak RSS | Generated C | Undeclared ranges |
|---|---|---|---|---|---|---|
| T = 36, before | every month of 4 runs | — | 1,018-1,037 s | 3.0 GB | 1.24 M lines | not checked |
| T = 36, after | designed (13 trace runs, 6 policies) | 192 s | 689 s | 1.7 GB | 0.94 M | none |
| W1, before | 72 months of runs 0, 1, 3 (600 killed at ~6 GB) | — | 1,051 s | ~6 GB | 1.17 M | `d` missed (run 3 failed) |
| W1, after | designed | 318 s | 813 s | 4.2 GB | 0.94 M | none |

The sample (`model/compile.py`, coverage argument in its docstring) runs registered trace runs
(ids 900-912, 37 months, small books) on the base, stress and forward paths, the supplier,
the liabilities on one representative policy per stratum and an aggregation; `check_coverage`
fails the trace if a core Cell was not visited (the product model's unvisited Cells are listed:
41 of 177 Actual, 52 of 172 Valuation); `check_declared` fails the compile if a numeric
argument's range was inferred (it caught Supplier `n`, `Runs.state`, `Run.saa`'s `dm`,
`asset_value`'s `u`).
**Full-horizon W1 parity: exported vs compiled bit-equal on every month of runs 0-4 and every
liability value and key rate**; asking for month T + 10 raises
`IndexError: Path.Run.cash: argument index out of range. Expected t in [-1, 601)` (the
platform raises clearly; no reproducer needed). T = 36: live == exported bit-equal; exported
vs compiled bit-equal except liability key rates (5.2e-13) and the LP run on path 1
(9e-17).

What resisted a small sample: the toy supplier's expectations at every monthly node over 600
months (first W1 attempt: 512 s trace, 7.1 GB) — W1 builds it with yearly nodes; the product
model projects every valuation over the full horizon — 6 policies, fewer closes and paths;
collect releases its items, hiding coverage — one direct item of each is read; the compression
branch needs the calibration pair — built only with compression.
**Where the C comes from** (W1 before): the product model's four Spaces 59% (Actual /
Valuation 28%, their calibration copies 30%), `Path` 19%, `Data` 7%, `ESG` 5%. Cut by layout:
the calibration pair only with compression (−30% of the product's code); further, the product
Cells no core output calls could be left out at build (about a quarter of it).

**Memory per path** (finding 3; exported, T = 240, 2,000 units): peak RSS collecting 4 paths
794 MB, 16 paths 802 MB (flat; 30e0f88 kept every path's markets and liabilities).

**Scenarios in parallel** (3.14t, GIL off, exported W1-size model, annuity liabilities, 4
paths, identical checksums): 1 worker 34.2 s, 4 workers 11.8 s (2.90×; 2.45× before).
**Cohorts** (240 monthly decisions, identical end values): no merging 19.1 s (240 cohorts),
at every decision 16.2 s, above 12 **8.3 s**, above 48 10.2 s: merging above 12 is the default.

Not re-measured (unchanged code): decisions and liability compression (first report).

## Platform gaps (reproducers in `repro/`)

| Gap | Effect here | Reproducer / workaround |
|---|---|---|
| A Space derived (`bases=`) from a child Space does not get the base's child Spaces, and a relative Reference set on the base resolves to the static parent | a framework's `Trial` had no `Decision` and read the static `Path` | `repro/repro_derived_child.py`; `build.derive_run` |
| modelx-cython ignores a spec entry for a Space that does not exist at that level, without a warning | a nested Space's range was inferred from the trace; compiled W1 run 3 failed | `repro/repro_spec_unknown_space.py`; spec nests Spaces; calibration Spaces declared only when built; `check_declared` |
| A Cell cannot return None | optional results return 0 | known |
| modelx-cython tracing holds every traced value | a long trace exhausts memory | the designed sample (above) |
| (build) a kernel without `freethreading_compatible=True` re-enables the GIL on 3.14t | serial workers | `repro/repro_freethreading_gil.py`; `build_ext.py` |

## Open questions for the owner

1. **The LP on W1** sells whole sell groups when the ladder forces sales and buys best-carry
   tenors: should W1's mandate sell pro rata and carry a tenor preference (live count 599)?
2. **Reinvestment and the SAA's buckets**: the SAA holds families the candidate pool never
   offers (asset swaps, FRNs, hedged EUR bonds in the opening book), so their weight is
   redistributed and the allocation drifts (~0.22 on T = 36). Should the pool offer every
   bucket, or the SAA be measured over offerable buckets only? Limits at reinvestment?
3. **Liability closes on demand** (target) versus declared at build (now).
4. **Pruning the product model** at build to the Cells the core reads (generated code −25%)?
