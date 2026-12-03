# CORE-1 — the reference core (REPORT)

**Status:** 2026-12-03, revised after five reviews (`30e0f88`, `28867b9`, `faaac4e`,
`b11b219`, `c08e6f4`), four checks (sixth to ninth, the last of `7a45005`) and the owner's
decisions; the latest full cycle is the ninth check's (`results/ninth_check/`). One session on a 4-core machine (Xeon 2.1 GHz, 15 GB); CPython 3.13 and
free-threaded 3.14t, Cython 3.3.2, QuantLib 1.44 (oracle), modelx / modelx-cython at the
owner's `claude/lifelib-asset-alm-library-s3l80l`. Builds outside the repository
(`~/alm_build/core1`, `ALM_BUILD`). Interfaces: [`INTERFACES.md`](INTERFACES.md); build and
run: [`README.md`](README.md); `rerun.sh --full` reproduces the tests, parity and the numbers
below (13 min, `--full`); raw measurements in `results/second_review/` (earlier rounds in
`results/final/`).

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

## Second review of 28867b9: response

Each change has a test that fails on `28867b9` (checked in a scratch worktree) unless stated.

| # | Finding | Change | Test (on 28867b9) |
|---|---|---|---|
| N1 | the default buffer was the pre-trade book's; derivative purchases unconstrained; gap reported 0 | the bracket is linear in the post-trade units: `DecisionInputs.window` + per-unit `wcf` (window receipts) + stress columns under `'cashflow'` too. LP: `buf ≥ −(window + wcf·post + agg_k(dvd_k·post))` per stress (`vm.b{k}`); rule: `_Margin` tracks the running window cash flow, derivative caps and sales sized on it (a bond paying out inside the window gives no relief); `post_buffer` measures `buffer_after` / `floor_gap`; funding after a decision raises floor + the post-trade buffer. The 2% term is the decision's number (trades change the total only by costs). Foreign cash counts at the sweep rate in the floor contract (`sweep_cost`), as the model measures it | `test_decision_holds_the_post_trade_buffer[0,9003]` (9003 run 30: 44,920 short, gap 0), `test_cashflow_bracket_on_post_trade_book` |
| N2 | reinvestment into one issuer per bucket; no limits | (a) the pool holds per bucket the median-term row of the 4 issuers with most room (exempt first), the amount spread equally; (b) every purchase clipped by the issuer / rating / sector maxima on current holdings, the remainder re-spread over the bucket's rows with room, what none can take left in cash (`unplaced`); (c) investing received cash is not turnover (`reinvest_turnover` setting); (d) the rule's idle cash came from turnover: 360k of rebalancing sales spent the 25% cap, so nothing was bought. `turnover_basis='net'` (model default; one-sided, as a fund's turnover: sales ≤ cap, purchases ≤ cap + cash above the floor held) — 883k → 98k left at decision 11. Pending the owner with (c) | `test_reinvestment_within_limits[29,30]` (A003 46.5%), `test_rule_decision_does_not_leave_cash_idle` (the 'net' turnover basis and its test were removed with the owner's 2026-12-03 decision: no cap) |
| N3 | `buy_names` rows dense, O(n²) | one auxiliary purchase total: 3 non-zeros per candidate (2.1M → 11k at 1,452 candidates). Same optimum: buy rows equal in 12 synthetic cases, objectives to 1e-12; W1 run 2 plans equal to ≤ 6e-8 units for five decisions, then a near-tie flips (end value 1.4e-5) | `test_lp_buy_names_is_sparse` |
| N4 | vacuous `hasattr` | the month paid more liabilities than it received | in `test_buffer_used_as_cash_between_decisions` |
| N5 | stale operating-cash base | the total portfolio, current every month (`operating_base='current'`, default); `'decision'` holds it for selective runs (W1 run 1) | `test_operating_cash_on_total_portfolio` |
| N6 | tests restating code | liability window against the payments made; reinvestment split from what was bought; exact == fast on sales and FX; the replay compares every month on path 0, stress path 9001 and a forward view | `test_replay_exact[*]` (16 cases) |
| N7 | EUR CSA call included FX translation | the call is `V_s − V·fx_s/fx` per netting set (`stress_fx_ratio`, per unit `unit_dvd`) | `test_foreign_csa_stressed_call_excludes_translation` (run 36) |
| N8 | reinvestment + supplied rows + yearly supplier nodes failed late | refused at build, naming the runs | `test_reinvest_with_sparse_supplier_nodes_fails_at_build` |
| N9 | FX cost of foreign reinvestment not sized | the plan converts the shortfall from reporting cash at `fx_cost`, sized in | `test_reinvest_plan_fx_clip_and_spread` |
| Owner | 2% of the total portfolio incl. cash; derivative gains offset | `operating_base`; `bracket` without the cap (`buffer_cap_gains` setting) | `test_operating_cash_on_total_portfolio`, `test_buffer_derivative_gain_offsets` |
| Q1 | LP sales pro rata, tenor spread | `sell_pro_rata` (one share across sell groups; within a group the LP already sells pro rata), `tenor_max_share` / `tenor_bands`; off by default | `test_lp_pro_rata_sales_and_tenor_spread_settings` |
| Q2 | SAA over offered buckets, limits clipped | `reinvest_skipped='renormalise'` (default) or `'cash'`; clips as N2 | as N2 |

Runs 24/25 now set 70% operating cash: with cash in the base, 80-90% plus the buffer exceeds
what the book can raise (the units left pay out inside the window).

## Third review of faaac4e: response

Each change has a test that fails on `faaac4e` unless stated.

| # | Finding | Change | Test (on faaac4e) |
|---|---|---|---|
| F1 | funding after a decision ended below floor + post-trade buffer, unreported | funding sized on proceeds less the window receipts each sale gives up (`funding_sale(relief=)`); `Run.floor_gap(t)` reports the requirement left after the month on the combined plan | `test_every_decision_holds_floor_and_post_buffer_or_reports_gap[6 paths]`: every decision of every fixture run either meets it or reports the gap with no relief left (9003 run 36 month 23: 12,080 short, unreported) |
| F2 | rule's sales not capped by turnover; rule and LP read it differently | replaced by the owner's decision (2026-12-03, below): **no turnover cap** by default in either strategy; turnover = min(sales, purchases) **reported** per decision by one function for both (`xmandate.turnover_report`), with sales, purchases, forced sales, derivative notional traded and bid-offer paid, as shares of the base; trading restrained by the **bid-offer penalty** instead; an optional linear cap ('traded') remains, default off; 'net' and `free_cash_basis` removed | `test_turnover_is_the_matched_part_and_reported`, `test_turnover_reported_and_optional_cap[0,1,9003]` (ported: the cap via fixture runs 39 rule / 40 LP at 0.25), `test_rule_rebalancing_sales_capped` (run 39) |
| F3 | the LP bought derivatives gaining under every stress to cancel the buffer | owner (2026-12-03): **no clip by default** (`buffer_purchase_gains=True`); the bid-offer penalty restrains such purchases; the clip remains a setting. Evidence below: no feasible fixture decision buys gain-all derivatives at multiplier 1; the infeasible 90% variant still does (only the clip removes them) | `test_purchased_derivative_gains_do_not_cancel_the_buffer` (rewritten: default and clip) |
| F2b | (owner) bid-offer of all trading | half-spread × \|traded\| for bonds and derivatives, both directions, two named objective terms × `bidoffer_mult`; data per family; derivatives struck off-mid (day-one MTM −cost, no fee, posted as VM); unwinds at MTM less the half-spread; funding sales unwind a package's derivative part at that cost | `test_bidoffer_terms_once_and_scaled`, `test_swap_bought_off_mid_value_margin_no_fee`, `test_every_family_pays_a_bid_offer`, identities and replay |
| m1 | cross-currency trade cash split differently by strategy and model | a derivative's value is booked in its CSA's currency at trade (the margin returns it there); strategy and model cash agree per currency; the post-decision funding tolerance back to 1e-9 (the 6.47 residual was this) | `test_optimiser_selection_policy` (run 19 was funded for 3.9), identities, replay |
| m2 | `reinvest_mode`, `reinvest_pool_per_bucket` dead | removed; runs 31/32 use `reinvest_issuers=2` | merged = unmerged on them |
| m3 | drift breaches between decisions unreported | `Run.limit_breaches(t)` monthly in the row, never sold for | `test_limit_breaches_from_drift_reported` |
| m4 | net-sum window ignores timing | documented with its size (INTERFACES): run 29 reinvests 118,544 at month 24 and sells 127k over months 25-33 | — (the owner's definition) |
| m5 | N8 check missed `FromRun` openings | follows them (forward views) | in `test_reinvest_with_sparse_supplier_nodes_fails_at_build` |
| m6 | `names.tot` relaxable | `relax=inf` is a hard group (no slack); both auxiliary totals hard | `test_hard_group_is_never_relaxed` |
| m7 | `unplaced` never positive; FX leftover uncounted | `unplaced` = amount − cash spent; run 38 (issuer limit without exemption) | `test_reinvestment_unplaced_left_in_cash` |

## Owner decisions after the review

* **Buffer between decisions, option B** (default `buffer_use='cash'`): the buffer sized at a
  decision is ordinary cash until the next decision rebuilds it; one measure, one floor.
  `'margin'` (reserved) and `buffer_method='none'` are settings.
  `test_buffer_used_as_cash_between_decisions`: an outflow covered by the buffer sells nothing
  (the reserved setting sells); the stress call is met from it, a later call with it spent
  forces a sale; the next decision rebuilds it as far as free units allow (gap reported).
* **Monthly reinvestment in the SAA** (`between='reinvest'`; default off). Buckets currency ×
  family × tenor (3 bands); target = operating cash + the buffer, recomputed monthly; the pool
  is the latest decision's template repriced monthly (per bucket up to 4 issuers, N2); no
  derivatives; limits clipped (N2). Tests: `test_monthly_reinvestment_in_the_saa[29,30]`,
  `test_reinvestment_within_limits`, `test_reinvestment_merged_equals_unmerged`.
* **The cash buffer** (owner's wording, as amended 2026-12-02):
  `buffer(v) = operating_cash × portfolio(v) + max(0, −[Σ 12 months' expected asset receipts
  (non-derivative legs) − liability payments + worst instantaneous stressed change of the
  derivatives' value at v])`, net across netting sets (gross, linear × multiplier settings). A
  gain under every stress offsets the shortfall (`buffer_cap_gains` restores the earlier cap).
  Liability payments: the product model's expected flows at the latest valuation close,
  shifted to the window. `portfolio(v)`: positions (derivatives' MTM included) + cash
  (received collateral included) − collateral owed back, each counted once, after the month's
  flows and before its trades; current every month (N5). The operating cash is the cash
  floor; the bracket is held by the decision on its post-trade book (N1) and recomputed
  monthly for the reinvestment target. `'stress'`, `'linear'`, `'none'` remain settings.
* **Compilation on a designed sample, ranges declared** (below).
* **Working answers**: W1 stays on the rule, with the LP as a second reference (run 2, and run 4
  with reinvestment); liability closes declared at build (a missing close raises); merging above
  12 cohorts is the `RunSpec` default; the model's outer runs value selectively (the `RunSpec`
  default stays `'all'`: `'selective'` reports NaN in months it does not value); FlowBook columns
  R, V required (attach raises), E, K optional; `derive_run` kept, the modelx limitation filed.

## Owner decisions of 2026-12-03: turnover and bid-offer (replacing F2 / F3)

**What was built.** No turnover cap (rule or LP); turnover = min(sales, purchases) reported
per decision with sales, purchases, forced sales, derivative notional traded and the
bid-offer paid, as shares of the base. The bid-offer of every trade is charged in the LP's
objective (`bidoffer_bonds`, `bidoffer_derivs`, × `bidoffer_mult`, default 1) and paid once:
bonds in cash in the price (the fee the objective charges); derivative-only packages struck
off-mid (value at mid −cost on the trade date, no fee, the cost posted as variation margin in
the CSA currency that month, carried by the LP's cash row); held derivatives sold at MTM less
the half-spread; funding sales of a package unwind its derivative part at that cost. The
purchased-gains clip is a setting, off. An optional linear turnover cap is a setting, off
(fixture runs 39 rule / 40 LP keep the ported cap tests).

**Bid-offer levels, every family**, printed from the data (fourth review m4:
`bench/levels.py` -- fixture decisions 11 and 23 on paths 0, 1 and 9003, every run, the
candidates and the holdings with flows left; the cash part's half-spread on price, the
derivative part's cost per notional on the one measure of m2; `test_every_family_pays_a_bid_offer`):

| family | units seen | cash part, bp of price | derivative part, bp of notional |
|---|---|---|---|
| ASSET_SWAP | 261 | 15.00 | 1.12-1.32 |
| BOND A USD | 21292 | 15.00 | -- |
| BOND AA USD | 20152 | 10.00 | -- |
| BOND BBB USD | 21155 | 25.00 | -- |
| BOND GOV USD | 3797 | 2.00 | -- |
| FRN A USD | 522 | 15.00 | -- |
| FXFWD | 622 | -- | 3.08-3.53 |
| FX_FWD_BOND | 261 | 2.00 | 3.30 |
| HEDGED_FX_BOND | 1093 | 2.00 | 1.99-8.05 |
| IRS | 7144 | -- | 0.20-5.25 |

The rates behind them: bonds by rating (GOV 2bp, AA 10, A 15, BBB 25 on price); an IRS
0.2bp × its fixed leg's annuity, so per notional it grows with the term (0.2bp a year: about
0.2bp at one year, 5bp at thirty); an XCCY 0.5bp × its quoted leg's annuity (2-8bp of
notional over the hedged bonds' 5-20 years); an FX forward 3bp × the delivered amount × DF
(3.1-3.5bp of the notional measured on the other leg).

**Fixture decisions** (`bidoffer_mult` 0 / 1 / 5; clip off; LP):

| decision | turnover (share of base) | derivative notional traded | bought units' stressed change (two stresses) |
|---|---|---|---|
| path 0 run 1 month 23 | 28.8% / 3.5% / 1.2% | 728,490 / 283,203 / 74,625 | mixed at every multiplier (x1: −159, +240) |
| path 0 run 30 month 23 | 30.4% / 3.2% / 1.7% | 732,029 / 263,749 / 88,429 | mixed (x1: +921, −906) |
| path 9003 run 30 month 23 | 30.6% / 6.5% / 1.9% | 735,876 / 329,035 / 101,719 | mixed (x1: −3,796, +5,888) |
| path 0 run 1 month 11 | 29.8% / 23.8% / 8.6% | 306,817 / 513,532 / 734,743 | mixed (swaps replace dearer bonds as k rises) |
| run 25 month 23, floor 90% (relaxed) | 117,861 at every multiplier | 2,352,916 at every multiplier | **gain under both stresses: +12,198, +16,207** |

No feasible decision buys derivatives gaining under every stress at multiplier 1 (or 0, 5).
**The infeasible 90% variant still does, at multiplier 1 as at 0 and 5**: its decision is
relaxed, and the relaxation's slack penalty dominates the bid-offer, so the multiplier has no
effect. Only the clip (`buffer_purchase_gains=False`) removes them there (derivative notional
held after the decision 54,366 against 1,234,645). At 80% and 70% the relaxed decisions buy
mixed-sign derivatives without the clip (+13,426 / −12,656 at 80%) and none that move under
the stresses with it.

**W1, 600 months, path 0** (`bench/w1_trading.py`; shares of the summed decision bases;
"switch" = min(discretionary sales, purchases); "round trips" = cash instruments sold at a
decision that the previous decision bought; the compiled model in the full cycle gives the same
numbers, `results/third_review/w1_trading.jsonl`):

| run | turnover (max decision) | sales / purchases / forced | switch, decisions > 5% | bid-offer paid: bonds / derivs (bp of base) | derivative notional sold / bought / held (mean) | round trips |
|---|---|---|---|---|---|---|
| 0 rule | 0.01% (0.14%) | 5.07 / 6.53 / 5.07% | 0.00%, 0 | 3,342 / 8 (2.0) | 0 / 0 / 18,097 | 7,925 (pro-rata forced sales) |
| 2 LP, x1 | 1.66% (38.3%) | 5.65 / 20.85 / 3.83% | 1.52%, 3 | 6,972 / 452 (4.7) | 3.30M / 4.80M / 253,837 | 77,514 |
| 5 LP, x0 | 8.52% (59.3%) | 11.96 / 21.40 / 3.29% | 8.41%, 9 | 8,680 / 597 (5.7) | 2.50M / 3.90M / 251,342 | 549,911 |
| 6 LP, x5 | 0.32% (12.7%) | 5.71 / 10.89 / 5.16% | 0.32%, 2 | 2,111 / 290 (1.8) | 1.08M / 2.07M / 147,906 | 54,106 |
| 4 LP + reinvest, x1 | 12.52% (53.0%) | 17.50 / 15.61 / 4.90% | **12.37%, 42** | 6,186 / 469 (4.2) | 2.67M / 4.59M / 253,310 | 41,204 |
| 7 LP + reinvest, x0 | 23.71% (64.9%) | 28.48 / 26.79 / 4.74% | 23.54%, 48 | 12,038 / 630 (7.9) | 2.83M / 4.14M / 253,345 | 959,797 |
| 8 LP + reinvest, x5 | 0.63% (19.4%) | 7.39 / 4.04 / 5.94% | 0.63%, 3 | 1,648 / 359 (1.4) | 1.45M / 2.26M / 193,952 | 9,025 |

* **Churn at multiplier 1: run 4 churns.** At 42 of 49 annual decisions the LP sells more
  than 5% of the base at its discretion and buys as much: it sells what the monthly
  reinvestment bought in the SAA's representatives (decision 107: 32,439 sold, 32,105
  bought; 143: 44,142 / 43,581). **Corrected by the fourth review (M2)**: the 'carry'
  explanation given here was wrong; the dominant mechanism is forced -- the monthly target
  (floor + this month's bracket) let the reinvestment spend cash that the window, rolling
  onto liability payments, required by the next decision, which then sold the reinvested
  bonds to rebuild it (fixture run 30: 94k reinvested in month 15, 104k forced at month 23,
  at every multiplier). Fixed by the target's reserve (fourth review section); W1 re-measured
  there.
* Run 2 (LP annually) does not churn at 1: 3 decisions switch more than 5%, the largest
  (38%, month 71) rebuilding the book after month 59's forced sale of 53% of the base.
* **Derivatives** trade at every multiplier: run 2 unwinds 3.30M and strikes 4.80M of
  notional over 49 decisions against 254k held on average (about a quarter of the swaps
  re-struck each year as they roll down the key tenors; liabilities run off). The swap
  bid-offer (0.2bp × DV01) is small next to the key-rate terms: 452 in 600 months (0.3bp of
  the base); at multiplier 5 the unwinds fall to a third (1.08M) and the held notional by 40%.
  Day-one entry costs (struck off-mid, posted as VM): 324 over the run.
* **The rule** (W1 run 0): no discretionary switch -- **true only with W1's
  `rebalance=False`** (fourth review M3; at the model default `rebalance=True` the rule sold
  at month 23 what decision 11 bought: 12-45% of the base a year on the fixture). What
  limits it: it sells at its own discretion only the excess over a group limit (exactly the
  excess) and the key-rate risk beyond its band; it buys only with cash above its target;
  it never sells to buy something better. Since the fourth round key-rate gaps are closed
  with swaps, not bond sales (default `kr_rebalance='swaps'`); the rule's turnover with
  rebalancing on is measured in the fourth review section.

## Fourth round (owner's answers, orchestrator's rulings, 2026-12-03)

Code at 3c25d60 and after; fast suites green (library + mandate 50, model 95); the full
compile cycle held until the orchestrator's go.

| # | Ruling | Change | Evidence / test |
|---|---|---|---|
| (d) | bid-offer levels confirmed | none | -- |
| (a) | a package's derivative part is a derivative: struck off-mid, no fee, margin posted; only the bond's bid-offer in the cash price | `helpers.struck_pool` strikes a package's derivative part on its quoted floating spread (`assetlib.shift_float_spread`: the paid leg -- an XCCY's basis -- else the received leg -- an asset swap's spread) so it is worth −cost at mid; `trade_cash(entry=True)` books no cash for any new derivative leg; the plan's fee holds `cost_cash` of purchases only, the posting `cost_deriv` (LP and rule); `entry_cost` over every new derivative part; the reinvestment pool struck alike (posting in the amount sized); objective terms unchanged (bond part → `bidoffer_bonds`, derivative part → `bidoffer_derivs`); unwinds unchanged (bond at bid, derivative at MTM less half-spread) | `test_package_derivative_struck_off_mid`: an asset swap and a hedged EUR bond struck on the fixture's market (derivative value = −cost, cash at trade = the bond's value only); run 37 buys a hedged EUR bond at month 11: day-one derivative value = −cost, fee = cash parts only, `entry_cost` = the posting, identities and the monthly replay close |
| (b) | the rule closes key-rate gaps with swaps; bonds only where swaps cannot | `kr_rebalance='swaps'` (default; `'bonds'` the earlier rule): where assets are too sensitive beyond the band, par swaps before any purchase, within the notional limit and margin room (`margin_sales`: cash instruments sold for the swaps' stressed margin where the room is short); bonds sold for key rates only for the rest, reported by key (`plan.diagnostics['kr_rebalance']`). **Defect found and fixed**: the swap overlay matched swaps to keys by exact month, and candidate swaps start at the spot date (25/61/121/241/361 months against 24/60/...): it never traded | `test_rule_key_rates_by_swaps[11, 23]`; fixture path 0 run 0: month 11 bid-offer of the decision 1,141 (swaps) vs 1,601 (bonds; 324k of bonds sold for key rates), month 23 185 vs 468; W1 below |
| (c) | relaxed decisions: check the scaling; lexicographic | the elastic LP is now two-phase: least weighted relaxation, then the ordinary objective with it held (`rtol` 1e-9) and the rows it left unrelaxed kept hard (a relative tolerance alone let a light row absorb slack) | `test_relaxation_is_lexicographic`. **The 90% variant still buys the gain-all derivatives** (+12,198 / +16,207 under the two stresses; 2.35M notional; the same at multipliers 0, 1, 5): they are part of the least relaxation itself -- they lower the cash shortfall (`mincash`, weight 1000) from 57,739 to 44,897 at the price of key-rate breaches (weight 1; USD 30y 4.27M, USD 5y 1.06M, EUR 2y 0.87M). The relaxation weights choose them, not the objective; only the clip removes them. **For the owner** |
| churn | monthly reinvestment in the decision's own purchases, as a setting; measure | `reinvest_source='decision'` (the latest decision's bought pool rows, repriced and struck; the SAA pool when it bought none); spread and clipped alike | W1 and fixture below; **recommendation: keep 'saa' the default** |

**W1, 600 months** (`bench/w1_trading.py` on the exported model; raw lines in `results/fourth_round/`;
**superseded** for runs 4, 11, 12 by the fourth review section below -- measured before its
M2 fix, compiled there):

| run | turnover | sales / purchases | switches > 5% | bid-offer paid at decisions (bonds / derivs) | trading cost, all months | key-rate rebalancing |
|---|---|---|---|---|---|---|
| 0 rule (no rebalancing) | 0.01% | 5.07 / 6.53% | 0 | 3,342 / 8 | 3,359 | overlay now trades: 1,075 notional |
| 9 rule, rebalancing, **swaps** | 4.40% | 10.02 / 10.13% | 11 | 5,190 / 301 | **5,499** | swaps 1.81M notional (bid-offer 278), margin sales 306k, bond sales 395k (bid-offer 1,070) |
| 10 rule, rebalancing, **bonds** | 30.01% | 34.47 / 38.44% | 45 | 19,553 / 165 | **19,740** | bond sales 5.24M (bid-offer 8,787), swaps 514k |
| 4 LP + reinvestment, SAA pool | 12.51% | 17.50 / 15.61% | 42 | 6,186 / 469 | 8,559 | reinvested 2.97M in 95 months, unplaced 0; drift mean 0.047, max 0.155; cash 4.1% of value (mean) |
| 11 LP + reinvestment, decision's purchases | 7.66% | 12.34 / 11.20% | 15 | 4,742 / 464 | 8,751 | reinvested 3.15M; 212 months with cash above target, unplaced 1.00M (summed over months: the decision bought its issuers up to their limits, so the clips leave cash); drift mean 0.046, max 0.176; cash 4.6% |
| 12 LP + reinvestment, **hybrid** (decision's purchases, then SAA) | 6.10% | 10.69 / 9.15% | 30 | 4,129 / 457 | 9,251 | reinvested 3.53M in 96 months (1.70M first pass, 1.83M SAA), unplaced 2.5k; drift mean 0.031, max 0.186; cash 3.9% |

* **(b)**: key rates by swaps cost a quarter of key rates by bonds on W1 with rebalancing on
  (5,499 against 19,740 in 600 months; turnover 4.4% against 30.0%); bonds are still sold
  where the swaps cannot close a gap (395k over the run). No separate "weigh the sale
  against its bid-offer" restraint is needed on this evidence.
* **(d)**: buying the decision's own purchases cuts the LP's decision churn (turnover 12.5%
  → 7.7%; 42 → 15 decisions switching more than 5%) but not the total cost (8,751 against
  8,559: the reinvestment buys the decision's dearer names), and it leaves cash idle where
  the decision bought its issuers to their limits (fixture rule run 41: 850k of 921k
  unplaced; W1: cash 4.6% of value against 4.1%). **Recommendation: 'saa' stays the
  default.** Proposed, not built: the decision's purchases first and the SAA
  representatives for what the clips leave -- **built as `reinvest_source='hybrid'`** (W1
  run 12, fixture runs 43 / 44): it halves the turnover of 'saa' (6.1% against 12.5%),
  pays less bid-offer at decisions (4,586 against 6,655), keeps no cash idle (unplaced 2.5k;
  cash 3.9% of value against 4.1%) and drifts less (mean 0.031 against 0.047), but its total
  trading cost is 8% higher (9,251 against 8,559) -- it invests 0.56M more and buys the
  decision's dearer names. By the rule set for it (better on turnover **and** total cost,
  no idle cash) **'saa' stays the default**; the hybrid is the setting to choose if turnover
  matters more than 700 of bid-offer in 600 months. Fixture (36 months): hybrid unplaced 0,
  cash share as 'saa' (rule 17.5% against 17.7%), all-months cost 1,562 against 1,530 (rule)
  and 1,603 against 1,552 (LP).
* Fixture (36 months, two decisions; runs 29/41 rule, 30/42 LP, paths 0, 1, 9003): turnover
  and bid-offer within 7% of each other; the 'decision' source reinvests about half as much
  (clips); drift alike (0.033-0.160).

## Fourth review of b11b219: response

Each change has a test (fixture T = 36) unless stated; W1 numbers are the compiled model's
(`rerun.sh --full`, raw output `results/fourth_review/`). **Superseded by the fifth review's
section** where they differ: its fixture numbers were measured on earlier code without a
result file (fifth review F7); the current ones are in `results/fifth_review/`.

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| M2 | LP + monthly reinvestment round-trips: the decision force-sells what the month's reinvestment bought | the target and the requirement were already one function (at decision 23 of run 30 the target, 140,574, is the decision's need: forced 104,190 + liquidity 36,384; the projection from month 22 differs by the close update and the month's flows, not by a different book or window). The cause is the window rolling onto liability payments **between** decisions: months 12-16 counted a large expected inflow (buffer 0), month 15 reinvested 94k, from month 17 the 12-month window met 46k → 184k of payments and the requirement rose to 160k with liquidity at about 35k, nothing selling until decision 23. Fix: the reinvestment target reserves, with the month's information, the requirement of every month up to the next decision, `max_k [bracket(cf[k:k+H]) − Σ cf[:k]]` (`reinvest_target='next_decision'`, default; 'current' a setting) | `test_reinvestment_target_is_the_decision_requirement[29-32,41-44]`: at every decision the forced need = floor + bracket − liquidity exactly; month m−1's projection of the requirement at m equals the actual one up to `dfloor − (dsum cf + dworst)` exactly where both brackets bind, bounded by their sum always, flows within 5% of the requirement without a new close; run 30 force-sells at decision 23 exactly what run 1 does (12,800 path 0; 27,403 path 9003; 13,361 path 1; was 104,180 / 119,226 / 102,260) |
| M1 | relaxed decisions buy gain-all derivatives; the multiplier inert | `relaxed_purchase_gains` 'count' (default, pending the owner) / 'clip' (re-decide a relaxed decision with purchased gains clipped); the relaxation is lexicographic (fourth round), the purchases come from the relaxation weights | `test_relaxed_decision_purchased_gains_under_each_setting` (replaces the test that asserted the behaviour as correct): count -- shortfall 44,897, key-rate breach 6.2M, gains +12.2k / +16.2k; clip -- 57,739, 1.08M, none; the same at multipliers 1 and 5 |
| M3 | the rule at its default (`rebalance=True`) churns 12-45% | key rates by swaps (fourth round (b)) and the swaps' margin sized once for the set | fixture, every rule run at month 23 (paths 0, 9003): turnover at most 7.7% (was 12-45%) except run 9 (11.6-12.1%: its eligibility admits only GOV / AA / A, so no swap is eligible and the fallback sells 143k of bonds for key rates, 127k of them bought at decision 11 -- reported in `kr_rebalance.bond_sales`) and run 13 ('bonds' kept on purpose: its sale haircuts need sales); run 19's month 23 is an LP decision (16-26%); path 0 run 0 month 23: 7.30% (was 12.40%), nothing of decision 11's purchases sold (was 136,801); what remains is 101k of short government bonds sold for the margin of 653k of swap notional, with 91k of short-key bonds bought (bid-offer 189, against 465 by bond sales). W1 below. REPORT's "no discretionary switch" corrected (W1's `rebalance=False` only) |
| m1 | F1's single pass oversells (to 28k), may undersell | relief = window receipts + the derivative part's change under the worst stress (`dec.post_bracket`); the bracket's slack absorbs relief first (`funding_sale(relief_free=)`, exact); re-measured passes (at most 3); the stressed-margin method too | oversold after funding at a decision: 9003/36/23 0.0 (was 27,992), path 1 runs 6/7 month 11 0.2 (was 12.2k); the undersell case constructed (run 45: asset swaps sold whose swaps gain 5.9-9.1k under the worst stress) -- met exactly (`test_funding_after_decision_counts_package_gains_given_up`); the scan test's tautology replaced by "funding never sells beyond the need" |
| m2 | three bases for a swap's bid-offer | one measure (`dec.deriv_annuity_cost`): IRS 0.2bp × fixed-leg annuity, XCCY 0.5bp × quoted-leg annuity, FX 3bp × delivered amount × DF (the struck amount, a fixed point) -- entry, unwind and funding | in `test_every_family_pays_a_bid_offer`: strike cost = unit-table cost = funding rate × cash value, to 1e-9, every derivative candidate |
| m3 | packages' derivative part paid as a fee | done in the fourth round (a) | `test_package_derivative_struck_off_mid` |
| m4 | levels table wrong | printed from the data (`bench/levels.py`, above) | -- |
| m5 | `fx_cost` not scaled by the multiplier | scaled (a conversion is a trade) | -- |
| m6 | 'forced' means different things | min(sales, `forced_need`) for both | -- |
| m7 | `limit_breaches` incomplete | every limit, maxima and minima, currency included, on the mandate's base | in `test_limit_breaches_from_drift_reported` (run 25: the USD minimum) |
| m8 | the LP raises on a pledged over-limit issuer | the row is kept for the relaxation to name | `test_pledged_over_limit_issuer_is_reported_not_raised` |
| m9 | dust and derivative round trips | not changed (no minimum ticket for decisions); swap round trips measured below | -- |
| m10 | REPORT names a deleted test | corrected | -- |

**W1, 600 months, compiled** (`bench/w1_trading.py`; turnover = min(sales, purchases) /
base summed over decisions; trading cost = every month's bid-offer, FX conversion and
derivative entry):

| run | turnover | decisions switching > 5% | forced | bid-offer at decisions (bonds / derivs) | trading cost, all months | reinvested / unplaced | cash, mean share | drift |
|---|---|---|---|---|---|---|---|---|
| 0 rule (`rebalance=False`) | 0.01% | 0 | 4.6% | 3,342 / 8 | 3,358 | -- | 8.4% | -- |
| 9 rule, rebalancing, key rates by **swaps** | 4.31% | 17 | 5.6% | 5,189 / 313 | **5,510** | -- | 19.0% | -- |
| 10 rule, rebalancing, key rates by **bonds** | 29.75% | 45 | 3.7% | 19,417 / 156 | **19,595** | -- | 15.2% | -- |
| 2 LP | 1.68% | 2 | 3.8% | 6,956 / 466 | 7,432 | -- | 23.6% | -- |
| 4 LP + reinvestment, 'saa' | 12.25% | 42 | 3.8% | 6,221 / 486 | 7,976 | 2.56M / 0 | 5.2% | 0.048 |
| 11 LP + reinvestment, 'decision' | 3.51% | 6 | 3.3% | 4,038 / 467 | 8,068 | 2.41M / 5.49M | 9.2% | 0.049 |
| 12 LP + reinvestment, 'hybrid' | 5.68% | 25 | 3.6% | 3,925 / 465 | 8,194 | 2.99M / 7.5k | 5.4% | 0.034 |

(unplaced summed over months: cash left above the target each month, counted again the next.)

* **M2 on W1**: the reserve took run 4's forced sales from 4.9% to 3.8% of the base, but its
  turnover stays 12.3%: on W1 the churn is **discretionary** -- the LP replaces the SAA
  representatives the reinvestment bought with its own choice at the next decision (the
  forced mechanism the fixture showed is gone). The 'carry' explanation REPORT gave for it
  was an inference about this discretionary part, not a measured mechanism; it is withdrawn.
* **The reinvestment source**: 'decision' cuts the turnover to 3.5% but leaves cash idle (the
  decision bought its issuers to their limits: 9.2% cash against 5.2%); 'hybrid' cuts it to
  5.7% (switches > 5% in 25 decisions against 42), keeps the cash invested (5.4%) and drifts
  least, at a total trading cost 2.7% above 'saa' (8,194 against 7,976). By the rule set for
  the default (better on turnover **and** total cost, no idle cash) **'saa' stays the
  default**; the hybrid is the setting to choose if turnover counts for more than about 220
  of bid-offer in 600 months.
* **M3 on W1**: with rebalancing on, key rates by swaps cost 5,510 against 19,595 by bond
  sales (turnover 4.3% against 29.8%): swaps 1.83M notional, margin sales 167k, fallback bond
  sales 509k where the swaps could not close a gap.

## Fifth review of c08e6f4: response

Code and measurement scripts at `437f45c`. Fast suites only, with no compile cycle: library + mandate 52,
library pure 51 (+1 skipped), model 117, live 5. **Every number in this section is in a
file under `results/fifth_review/`.** `bench/fixture_review5.py` writes the fixture JSON
(T = 36, exported test model). `bench/w1_trading.py` writes the W1 lines (600 months, the
**exported** model, `~/alm_build/core1/w1exp5`; the compiled cycle is held). "Before" is
`c08e6f4`, run by the same scripts from a worktree (`before_commit.txt`).
`bench/report_review5.py` prints the tables from those files into `tables.md`; the full
tables are there, and the rows below are copied from it.

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| F1 | the rule's margin room subtracted the 12-month ladder target and then compared the whole buffer with what was left (ladder + buffer, against max(ladder, floor + buffer) everywhere else): month 23 sold 101,139 for a 6.4k need and bought bonds with the rest | `rules.room()`: cash above the floor, with the other currencies' ladders held. The margin is raised once for the overlay's plan (`plan_margin`), re-measured up to 3 times and raised 1e-9 of the room beyond the measure (rounding must not send a merged and an unmerged book down different branches). The margin the remaining gaps' swaps will need is held back from the purchases. The key-rate risk left beyond the band is reported by key (`kr_rebalance.gap_left`: the notional limit binds) | `test_rule_swap_margin_raised_exactly_and_swaps_netted[0, 9003]` (run 0, month 23: margin sales ≤ 15k, no purchase in a decision that sold for margin, turnover < 0.1%); `test_rule_key_rates_by_swaps[11, 23]` |
| F1b | the overlay opened new swaps at a key where it held the opposite position | before striking a swap at a key, held swaps at that currency and key whose risk runs the other way are unwound, largest first, at the same bid-offer measure. Only then are par swaps struck, within the notional limit (the unwinds' notional is released for them). The unwinds come **before the liquidity sales are sized**, since an unwind changes the buffer. Sized after the sales, the first version left 1.21M of cash idle on the hedged fixture position: it raised the 4M payer's 1.1M buffer and then unwound the payer. An unwind that cannot raise margin may not leave the margin headroom shorter (bisected; the headroom is concave). **'swaps' only**: under 'bonds' (the earlier rule) netting churned with the bond sales (W1 run 10 at 56.6% turnover), so that setting keeps the earlier rule | the property in `test_rule_swap_margin_raised_exactly_and_swaps_netted` (no swap bought at a key while an opposite one there could still be unwound, every rule decision of run 0); `test_rule_unwinds_opposite_swap_before_sizing_sales`. Fixture runs 27 / 28, the buffer test devices, keep the payer (no key-rate band; `model_fixture.py` says why) |
| F2 | the target test passes with an infinite target; reinvestment not shown to happen; the reviewer's 6-monthly case | new `test_reinvestment_happens_and_is_not_force_sold[0, 1, 9003]`: the rule (run 29) reinvests ≥ 5% of the receipts between its decisions on every path, and the next decision sells none of it. The LP every 6 months (run 62, the reviewer's case, now in the fixture) reinvests more than half. No decision force-sells reinvested units beyond 1% of them. Where nothing is reinvested (run 30, path 1), every month's liquidity is within the reinvestment's tolerance of its target. Runs 62-66 (6-monthly: three targets, three sources) and 46-49 (annual 'current' / 'at_next_decision', rule and LP) added | tables below |
| F5 | the target over-reserves for the months between decisions | `reinvest_target='at_next_decision'` (a setting): only the requirement at the next decision date as projected now, `max(0, bracket(cf[K:K+H]) − Σ cf[:K])`. **The default is unchanged** ('next_decision') | tables below |
| F6 | forced sales at decisions persist | **no change**: a property of the owner's policy B (below) | -- |
| F3 | 'clip' acted on every relaxed decision and clipped per unit; the multiplier was inert | (a) 'clip' re-decides only a decision whose relaxation names a cash-requirement row (`mincash`, `vm.*`: `strategy.cash_relaxed`). (b) Not per unit: the re-decision caps the **post-trade book's** stressed term at no gain (`cap_gains`), so a purchased hedge still offsets a held derivative's loss up to zero and no further. (c) `solve.relaxed_range`: the range of a term over the plans phase 2 may choose from. Still a non-default setting | `test_relaxed_decision_purchased_gains_under_each_setting` (rewritten): run 25 at month 23, relaxed on the currency and issuer limits only, is bit-identical under both settings; the 90% variant under each; the bid-offer's range below |
| F4 | pro rata undersold when the slack exceeded the total relief and the need exceeded the proceeds (8.75 of 10) | sell everything in that case | `test_funding_sale_pro_rata_sells_all_when_slack_exceeds_relief` (and the kinked case still exact) |
| F7 | REPORT's fixture numbers not backed by a result file | this section, as above. **The fourth-review section's fixture numbers are superseded** by these files; they were measured on earlier code | -- |
| F8 | `limit_breaches` matched limits by label, so integer codes never reported | both sides coded as the constraint builder codes them (`mh.limit_key`), labelled by name. The reinvestment's caps had the same defect (`saa.limit_caps` by name): limits given by codes are now named for it (`strategy.limits_by_name`) | `test_limits_by_integer_codes_match_names`: run 67 = run 29 with its limits as codes (BBB = 4, A = 3, UST / BUND = 0 / 1) gives the same plans and the same breaches every month |

**F1 / F1b, fixture, the rule at month 23** (default rule, run 0, and run 9, whose eligibility
admits no swap; before = `c08e6f4`):

| path | run | turnover (before) | sales | purchases | margin sales (before) | swaps struck / unwound | bid-offer (before) | key-rate gap left beyond band |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 0.00% (7.30%) | 10,877 | 0 | 7,525 (101,139) | 220,249 / 35,654 | 19.6 (189.3) | 0:24 201,408, 1:60 21 |
| 0 | 9 | 8.06% (11.59%) | 99,743 | 125,447 | 0 (0) | 0 / 0 | 288.8 (395.5) | 0:24 480,330, 0:120 104,063, 0:240 8,046 |
| 9003 | 0 | 0.00% (7.69%) | 75,919 | 1 | 6,911 (103,674) | 280,204 / 63,323 | 43.8 (201.3) | 0:24 158,060, 1:24 21,821, 1:60 36 |
| 9003 | 9 | 8.29% (12.06%) | 105,005 | 127,444 | 0 (0) | 0 / 0 | 297.2 (421.2) | 0:24 527,836, 0:120 75,725 |

What is left in run 0 is the liquidity need (forced) and the margin. The USD 2y gap left open
is the derivative notional limit, not the margin.

**F1 / F1b, W1, the rule** (600 months; turnover = min(sales, purchases) / base over decisions):

| run | | turnover | sales / purchases | margin sales | swaps struck / unwound | bid-offer at decisions | trading cost, all months |
|---|---|---|---|---|---|---|---|
| 0 W1 rule, all | before | 0.01% | 5.07 / 6.53% | 0 | 1,071 / 0 | 3,350 | 3,358 |
| 0 W1 rule, all | after | 0.01% | 5.11 / 6.54% | 0 | 35,182 / 53,149 | 3,373 | 3,378 |
| 9 W1 rule, key rates by swaps | before | 4.31% | 10.19 / 9.86% | 167,503 | 1,831,217 / 0 | 5,502 | 5,510 |
| 9 W1 rule, key rates by swaps | after | 2.19% | 7.40 / 8.01% | 46,090 | 2,476,470 / 738,001 | 4,451 | 4,456 |
| 10 W1 rule, key rates by bond sales | before | 29.75% | 34.21 / 38.17% | 0 | 513,171 / 0 | 19,571 | 19,593 |
| 10 W1 rule, key rates by bond sales | after | 30.63% | 35.13 / 39.19% | 0 | 680,874 / 0 | 20,072 | 20,094 |

With rebalancing on (run 9) the swaps-mode rule now trades about half as much (turnover 2.19%
against 4.31%), raises 46,090 for margin against 167,503, and costs 4,456 against 5,510 in
600 months. Run 10 ('bonds', the earlier rule, F1's room fix only) is essentially unchanged.

Swap notional held after each decision. "Offsetting at a key" is gross less net by key
(Σ over currency and key of |net|): what netting at a key can remove. Opposite swaps at
**different** keys are a curve position, not an offset. W1, mean over the 49 decisions:

| run | gross before / after | net by key before / after | offsetting at a key before / after |
|---|---|---|---|
| 0 | 18,514 / 18,857 | 2,198 / 9,351 | 16,316 / 9,506 |
| 9 | 347,962 / 275,234 | 315,017 / 274,838 | 32,946 / 396 |

Fixture run 0, path 0, after month 11: gross 945,775 (before 492,985), net by key 941,650
(382,655). Gross rose because the room now lets the overlay close the gaps the double count
left open. The offsetting part fell from 110k to 4k. Per decision, see `tables.md`.

**F2 / F5: what the reinvestment target does.** Fixture, path 0 (paths 1 and 9003 in
`tables.md`); reinvested = bought by the monthly reinvestment between decisions, and share =
reinvested / receipts of those months:

| run | decisions | target | source | reinvested | share of receipts | cash, mean share | forced sales at decisions | sold at the next decision of what was reinvested |
|---|---|---|---|---|---|---|---|---|
| 29 rule | 12 | next_decision | saa | 8,101 | 0.07 | 21.06% | 4,354 | 0 |
| 47 rule | 12 | at_next_decision | saa | 8,101 | 0.07 | 21.06% | 4,354 | 0 |
| 46 rule | 12 | current | saa | 103,630 | 0.95 | 19.60% | 95,610 | 17,965 |
| 30 LP | 12 | next_decision | saa | 2,020 | 0.01 | 19.64% | 12,849 | 0 |
| 49 LP | 12 | at_next_decision | saa | 2,020 | 0.01 | 19.64% | 12,849 | 0 |
| 48 LP | 12 | current | saa | 96,125 | 0.70 | 18.00% | 104,239 | 70,923 |
| 62 LP | 6 | next_decision | saa | 203,069 | 1.28 | 10.36% | 103,884 | 53,043 |
| 64 LP | 6 | at_next_decision | saa | 205,924 | 1.30 | 10.35% | 103,966 | 55,747 |
| 63 LP | 6 | current | saa | 224,700 | 1.42 | 10.25% | 121,875 | 72,142 |
| 65 LP | 6 | next_decision | decision | 84,012 | 0.53 | 11.05% | 103,658 | 14,140 |
| 66 LP | 6 | next_decision | hybrid | 203,677 | 1.28 | 10.38% | 103,658 | 14,140 |

W1, LP annually + monthly reinvestment:

| run | target | source | reinvested | unplaced | cash, mean share | forced sales (share of base) | turnover | switches > 5% | trading cost, all months |
|---|---|---|---|---|---|---|---|---|---|
| 4 | next_decision | saa | 2,557,790 | 0 | 5.24% | 610,638 (3.84%) | 12.25% | 42 | 7,976 |
| 14 | at_next_decision | saa | 2,618,118 | 0 | 5.18% | 609,218 (3.84%) | 12.63% | 43 | 8,172 |
| 13 | current | saa | 2,938,042 | 0 | 3.98% | 766,748 (4.83%) | 12.31% | 42 | 8,516 |
| 11 | next_decision | decision | 2,405,246 | 5,487,747 | 9.24% | 537,737 (3.34%) | 3.51% | 6 | 8,068 |
| 12 | next_decision | hybrid | 2,987,951 | 7,516 | 5.37% | 571,650 (3.55%) | 5.68% | 25 | 8,194 |

**W1 run 11 ('decision' source) depends on LP ties** (*resolved by the sixth check below*) (the orchestrator's rerun of c08e6f4:
turnover 7.88%, cost 8,236, unplaced 2.0M, against this table's 3.51%, 8,068, 5.5M). The
fourth-review table came from that commit's rerun output on this machine
(`results/fourth_review/w1_trading.jsonl`, the same three numbers), and this machine
reproduces them exactly at `437f45c`, exported, under:
* any `PYTHONHASHSEED`;
* one BLAS thread or one core;
* every OpenBLAS kernel;
* numpy without AVX-512.

What moves them is the LP's choice among **equal-cost optima**. HiGHS runs single-threaded
with `random_seed` 0. `bench/w1_seed.py` sets another seed, and seed 7 gives run 11 3.77%,
7,835 and 4.82M unplaced (`w1_seed7_r11.jsonl`), while run 4 ('saa') gives 12.25% / 7,977
and run 12 ('hybrid') is unchanged. The two plans first differ at month 167 with the same
sales, purchases and bid-offer to the cent: other names of equal cost. The 'decision' source
then reinvests in exactly those names, up to their limits, so the tie propagates. The mandate's
tie-break perturbation (`tiebreak_eps` = 1e-6 per unit, by hash) is close to HiGHS's
optimality tolerance (1e-7), so it does not fix the vertex. **`reproducibility='exact'` does
not remove it**: run 11 under 'exact' gives the same as 'fast' at seed 0 and at seed 7
(`w1_seed{0,7}_r15_exact.jsonl`). A cold solve is deterministic per solver build, not across
builds or pivoting paths. On this machine no setting gave the orchestrator's 7.88%, so its
environment must pick yet another vertex (most likely another HiGHS build). The 'decision'
source's W1 numbers are therefore an example among equal-cost paths, not a measurement to
compare to two digits. 'saa' and 'hybrid' are robust to it. A fix would be a tie-break the
solver must honour: a larger `tiebreak_eps`, or a lexicographic pass on the hash at the
optimum. Not built: it changes every LP plan, and the full cycle is held.

What the target does, stated plainly:

* **With annual decisions on the fixture, 'next_decision' all but stops the reinvestment.**
  On path 0 the LP (run 30) reinvests 1% of the receipts and the rule (run 29) 7%; on path 1
  the LP reinvests nothing. The target reserves the cash the
  window will need when it rolls onto the liability payments before the next decision, and
  on this book that is about all the receipts. The forced sales at the next decision fall
  from 104,239 to 12,849 (LP) and from 95,610 to 4,354 (rule), and nothing reinvested is sold.
  The price is cash: 19.64% of value against 18.00% (LP). The reviewer's reading ("it works
  by stopping reinvestment") is correct on this fixture.
* **On W1 it does not stop it**: run 4 reinvests 2.56M against 2.94M under 'current', holds
  5.24% cash against 3.98%, and its forced sales fall from 4.83% to 3.84% of the base.
* **'at_next_decision' (F5) does what 'next_decision' does here.** On the fixture it is
  identical for the LP and differs only on path 1 for the rule (45,973 reinvested against
  37,812; 1,421 forced). On W1: 2.62M reinvested, 5.18% cash, the same 3.84% forced, at a
  slightly higher trading cost (8,172 against 7,976). The months between decisions add
  almost nothing to the reserve of the next decision's own term, and the two are within
  measurement of each other. **The default stays 'next_decision'**, for the owner.
* **The 6-monthly case (run 62)** is not the target's: at month 17 the LP sells 53,043 of the
  83,995 reinvested at months 12-16, with a forced need of 685. The sale is discretionary
  (the LP re-optimises over a new pool). By source: 'decision' and 'hybrid' sell 14,140 of
  it, and 'hybrid' still reinvests as much as 'saa' (203,677 against 203,069). The forced
  needs at 6-monthly decisions (72,995 at month 23; at month 29 a need of 32,840, of which 30,204 sold -- sixth check m5: the need, not the sales; path 0) are F6's.

**F6, a property of the owner's policy B** (no change). A decision holds floor + its own
12-month bracket of the book it leaves. Between decisions that buffer is ordinary cash
(`buffer_use='cash'`), and nothing is sold for a buffer shortfall, only for the floor. A
decision does not reserve for the **next** decision, whose window has rolled onto later
payments. The next decision rebuilds the buffer, and what it must raise is forced. The
reinvestment target can only stop the reinvestment from spending that cash. It cannot create
cash the decision did not keep. Forced sales at decisions therefore persist with any target:
12,849 / 13,304 / 27,416 on paths 0 / 1 / 9003 for run 30 at month 23, and 72,995 at month 23
for run 62. Removing them would need a decision that reserves for the next one, which is a
change to policy B and the owner's call.

**F3, relaxed decisions, run 25 at month 23** (path 0; path 9003 in `tables.md`):

| case | setting | rows relaxed (sum of violations) | purchases' stressed change | bid-offer | derivative notional traded |
|---|---|---|---|---|---|
| as is | count | limit.ccy 123,670, limit.issuer 86,257 | +10,694 / -10,927 | 188.6 | 1,010,038 |
| as is | clip | the same plan, bit for bit (not cash-relaxed) | | | |
| floor 90% | count | kr 6,200,014, limit.ccy 327,007, limit.issuer 80,822, mincash 44,912 | +12,198 / +16,206 | 1,016.4 | 2,352,918 |
| floor 90% | clip | limit.ccy 313,266, limit.issuer 94,563, mincash 57,790 | +19,906 / -20,117 | 587.6 | 1,386,292 |

* (b) The book-level cap keeps the hedge: the purchases gain under one stress and lose under
  the other. Unlike the per-unit clip of the fourth round, no key rate is breached (that clip
  breached 1.08M), for a cash shortfall of 57,790 against 44,912 under 'count'.
* (c) The multiplier changes the plan only between plans of equal value. At 1 and 5 the
  plans differ in a row or two (`plan` labels in `tables.md`), with the same bid-offer and
  the same violations. The reason: over the minimisers of the weighted relaxation, the
  bid-offer term ranges from 1,271.1443 to 1,271.1445 (90%, count), 625.0115 to 625.0116
  (90%, clip) and 196.9876 to 197.0336 (as is), a relative width of 1.4e-7, 1.7e-7 and
  2.3e-4. The lexicographic phase 2 works (`test_relaxation_is_lexicographic` shows it
  choosing where there is a choice), but here the least relaxation is unique up to its
  tolerance, so no weight on the bid-offer has anything to choose between. A better-defined
  clip would cap only the purchases' contribution at the pre-trade book's loss under each
  stress (a constant bound, linear). It differs from the book-level cap only where the held
  book gains under a stress; not built.

## Sixth check: the LP's tie-break (plans independent of solver noise)

Code at `0b880f8`; numbers in `results/sixth_check/` (`bench/tiebreak.py`, `bench/w1_parity.py`,
`bench/w1_trading.py`, `bench/w1_lex_time.py`; W1 exported and compiled at that code, `commit.txt`).

**Cause.** At many W1 decisions several plans differ in objective by less than the solver's
tolerance:
* other names of equal cost, or unwinding one derivative rather than another;
* at month 155 of run 11, two plans 1e-8 apart on an objective of 9.17.

The tie-break perturbation (1e-6 a unit) is the same size, so HiGHS's pivoting path picks one
plan. Its seed, the last bit of an input, or the exported / compiled model or another machine
then changes the plan, and in run 11 ('decision' source) the change propagates (the
orchestrator's 7.88% against 3.51% here). With HiGHS's default feasibility tolerance (1e-7),
the "optimal" plans of different pivoting paths differ by up to 5e-4 on an objective of 2,069
(run 4, month 35), and their duals vary with them.

**Fix: one mechanism, both reproducibility settings.**
* The LP is solved to feasibility tolerances 1e-9 (`lp.DEFAULT_OPTIONS`).
* Then a lexicographic pass (`solve.lex_pass`, measured as option (b)): on the optimal face,
  minimise a keyed sum.
  * The face is defined by fixing every column whose reduced cost, and holding every row
    whose dual, exceeds 1e-7 (HiGHS's own dual tolerance, 100× the first solve's noise).
  * Columns priced out by column generation whose reduced cost is within 1e-7 are added.
  * It runs in place on the restricted master's HiGHS instance, continuing from the optimal
    basis.
* Keys: stable identities of the units: a candidate's issuer, kind, currency, term, netting
  set and pool row (`decision._idkey`, no value in it, unlike the old hash); a sale's group id;
  an FX pair. Parameter `tiebreak_lex` (default True).

**Decisions alone** (`sweep_before.jsonl`, `sweep_after.jsonl`): every LP decision of W1 runs
2, 4, 11 and 12 (196). Each was solved under HiGHS seeds 0, 7 and 13 and with every input
column scaled by 1 + 1e-12 N(0, 1), two draws. A plan differs when a position beyond 1e-9 units
appears or goes, or a unit moves by more than 1e-6 + 1e-6 relative. "Objective given up" is
against the same solve without the pass, in bp of the decision's base:

| mechanism | plans differing | objective given up, mean / max (bp) | optimiser call, s (mean) |
|---|---|---|---|
| before: tolerance 1e-7, perturbation 1e-6 | 31 of 196 | -- | 0.0384 |
| (a) perturbation 1e-4 | 5 | 0.011 / 0.094 | 0.0413 |
| (a) perturbation 1e-3 | 0 | 0.72 / 3.62 | 0.0414 |
| (b) at tolerance 1e-7, face 1e-6 (first version) | 1 | 4.5e-6 / 5.5e-5 | 0.0401 |
| tolerance 1e-9 alone | 0 (1 on an earlier input set) | -- | 0.0394 |
| **tolerance 1e-9 + (b), face 1e-7 (adopted)** | **0** | **-2.5e-7 / 3.3e-6** | **0.0414** |

(a) needs a perturbation of 1e-3 to be stable, and gives up 0.72 bp on average. (b) costs 8%
of the optimiser call against the earlier default, and 3.6 ms a decision in the compiled W1
run 2, i.e. 1.6% of its decision time (0.175 s of 10.6 s for 49 decisions,
`w1_lex_time_r2_compiled.txt`). That is within the ~10% budget, so it is not confined to
`reproducibility='exact'`.

**Whole runs** (`runs_a.jsonl`, `runs_b.jsonl`): W1 runs 2, 4, 11 and 12 over 600 months at
HiGHS seeds 0, 7 and 13 give the same plan in every one of the 599 months. **Exported =
compiled** (`w1_parity_2_4_11_12.json`): cash, value, collateral and units of every month of
runs 2, 4, 11 and 12 are bit-equal. So is every trading number (`w1_trading_{compiled,exported}.jsonl`):

| W1 run | turnover | trading cost, all months | reinvested | unplaced | cash, mean share | forced |
|---|---|---|---|---|---|---|
| 2 LP | 1.68% | 7,430 | 0 | 0 | 23.68% | 3.78% |
| 4 LP + reinvestment, 'saa' | 12.32% | 7,988 | 2,564,920 | 0 | 5.24% | 3.82% |
| 11 'decision' source | 4.29% | 8,016 | 2,470,677 | 5,042,099 | 9.14% | 3.33% |
| 12 'hybrid' | 5.49% | 8,162 | 2,983,607 | 4,825 | 5.34% | 3.53% |

These supersede the W1 LP rows above (fourth review, fifth review), which were one pivoting
path each. Run 11's 'decision' source now has one answer.

Tests:
* `test_lexicographic_tiebreak_orders_the_optimal_face`: twenty columns whose costs differ only
  below the tolerance. Without keys four seeds give four plans; with keys every seed gives the
  keyed minimum.
* `test_lp_plan_independent_of_solver_noise[0, 9003]`: every LP decision of fixture runs 1, 2,
  30 and 62 under seeds 0 / 7 / 13 and a 1e-12 perturbation; the objective given up is below
  1e-6 of the base. (The T = 36 fixture showed no instability even before the fix; W1 is the
  evidence.)

## Sixth check of a50f502: minors, and the full cycle

Code at `ead1416`. The full compile cycle (kernels; W1, parity, cohorts and parallel builds;
`rerun.sh --full`) raw output is in `results/sixth_check/cycle_ead1416/` (`fullcycle.log`, every
`*.jsonl`). The fixture tables are `bench/fixture_review5.py` at that code, in
`results/sixth_check/fixture_ead1416/`.

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| m1 | the overlay unwound a swap and re-struck the reverse risk at the same key (93 decisions); it bought both directions at one key (43) | one direction per (currency, key) per decision. The rule keeps a ledger of its own swap trades; at a key whose gap now runs against them it first undoes them ('unsell' an unwind, 'unbuy' a purchase; purchases before unwinds), then unwinds held swaps, then strikes. The plan is computed on a simulated book over passes until no key moves (a swap moves the other keys' risk), netted per instrument. An unwind cut short by the room blocks a new swap at its key | `test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan`: every rule decision of the fixture on paths 0, 1, 9003, 9004; neither pattern anywhere |
| m2 | margin was sized on the first swaps alone (later receivers released part: 3,365 of 7,525 left above the requirement) and sometimes sold after purchases | before any purchase: the swaps where the assets are too sensitive, then bonds sold for key rates. If the decision's whole netted plan (with the receivers) still needs margin, the rest of the swaps are struck too, the margin is raised once on that book, one more netted round follows (the bonds sold for margin move the key rates), and what the book no longer needs is bought back (`give_back`). A decision that sold for margin buys nothing; the final overlay stays within the room and never sells. `plan_margin` now measures each trade's cash (an unwind's cost was counted twice) and the room counts every currency's cash (foreign cash above its ladder was left out: the sale overshot by it) | the same test: where margin was sold, cash left above the requirement ≤ 1e-6 of the base, purchases ≤ 1e-6 of the base, no margin sale after a purchase |
| m3 | 'at_next_decision' dropped this month's rolling buffer and the floor-only months between | max(this month's buffer, the requirement at the next decision date, the floor alone for the months between, 0) | `test_at_next_decision_target_holds_the_rolling_buffer[47, 49, 64]`: the target equals that formula every month, is never below this month's buffer, and run 64's sales at months 13-14 are gone |
| m4 | the F2 test's bounds were tuned; it imported the bench script; its value mixed currencies | the measure is in the model, `Run.reinvest_sold(t)` (reporting currency: what the reinvestment spent since the previous decision, what the decision sold of it, the forced part). Bounds by principle: the forced part of reinvested units sold ≤ the forced need; reinvestment happens (> 0) | `test_reinvestment_happens_and_is_not_force_sold` |
| m5 | "32,840 forced sales at month 29" was the forced need | corrected (need 32,840, sales 30,204) | -- |
| m6 | the book-level cap also clips a held book's own gain | disclosed (fifth review section); no change | -- |
| m7 | `room()` jumped to 0 when the reporting currency was below its ladder | continuous: all cash, less each currency's shortfall below its ladder | -- |
| gap_left | only in plan diagnostics | `Run.kr_gap_left(t)`, in the month's row | `test_kr_gap_left_in_the_month_row` |

**The cycle** (`fullcycle.log`):
* **Tests:** library 53, pure 25 (+1 skipped), model 122, live 5.
* **T = 36 parity:** live = exported bit for bit; exported against compiled worst 9.6e-13.
* **W1 compiled build:** trace + compile 791 s, peak 4,318 MB, no undeclared range.
* **W1 exported = compiled** over 600 months on runs 0-4, 11 and 12: bit-equal
  (`w1_parity.json`, `w1_parity_11_12.json`). One process for all seven runs was killed for
  memory, so `rerun.sh` now runs two.
* **The LP tie-break** (`tiebreak_*.jsonl`, compiled W1):
  * every LP decision of runs 2, 4, 11 and 12 (196), alone, under seeds 0 / 7 / 13 and a
    1e-12 perturbation: 31 plans differ before the fix, 0 after;
  * objective given up mean -2.5e-7 bp, max 3.3e-6 bp;
  * whole runs 2, 4, 11 and 12 at seeds 7 and 13: 0 of 599 months differ.

**W1, the three targets and the three sources** (LP annually + monthly reinvestment;
`w1_trading.jsonl`):

| run | target | source | reinvested | unplaced | cash, mean share | forced (share of base) | turnover | switches > 5% | trading cost, all months | drift mean |
|---|---|---|---|---|---|---|---|---|---|---|
| 4 | next_decision | saa | 2,564,920 | 0 | 5.24% | 3.82% | 12.32% | 43 | 7,988 | 0.048 |
| 14 | at_next_decision | saa | 2,564,920 | 0 | 5.24% | 3.82% | 12.32% | 43 | 7,988 | 0.048 |
| 13 | current | saa | 2,938,491 | 0 | 3.98% | 4.82% | 12.32% | 42 | 8,513 | 0.045 |
| 11 | next_decision | decision | 2,470,677 | 5,042,099 | 9.14% | 3.33% | 4.29% | 7 | 8,016 | 0.046 |
| 12 | next_decision | hybrid | 2,983,607 | 4,825 | 5.34% | 3.53% | 5.49% | 23 | 8,162 | 0.036 |

On W1, 'at_next_decision' with the owner's rolling buffer and the floor terms (m3) gives run 4
to the last digit. (Corrected at the seventh check, m8: the two targets do differ in most
months -- on the fixture in 338 of 512 months with a decision ahead, by up to 11 months'
requirement -- but a month reinvests differently only when its liquidity lies above
floor + 'at_next_decision' and below floor + 'next_decision'. On the fixture that happens in 6
months, all on the rule run 47, and never on the LP runs, whose liquidity after a decision
sits at its requirement; on W1 runs 4 and 14 it evidently never happens. The formulas agree
with the code exactly: 0 difference on the fixture's 512 months.) 'current' reinvests 15% more, holds 1.3 points less cash and is
forced to sell 1.0 point more of the base, at 525 more in trading cost.

**The fixture, path 0** (`fixture_reinvest.json`; paths 1 and 9003 there). Reinvested counts
every month after the first decision, including those after the last decision, where the
target is this month's buffer:

| run | decisions | target | source | reinvested | share of receipts | cash, mean share | forced sales at decisions | sold at the next decision of what was reinvested |
|---|---|---|---|---|---|---|---|---|
| 29 rule | 12 | next_decision | saa | 35,988 | 0.33 | 20.03% | 0 | 0 |
| 47 rule | 12 | at_next_decision | saa | 38,800 | 0.36 | 19.98% | 1,604 | 90 |
| 46 rule | 12 | current | saa | 130,405 | 1.20 | 18.54% | 90,594 | 18,906 |
| 30 LP | 12 | next_decision | saa | 2,023 | 0.01 | 19.64% | 12,848 | 0 |
| 49 LP | 12 | at_next_decision | saa | 2,023 | 0.01 | 19.64% | 12,848 | 0 |
| 48 LP | 12 | current | saa | 96,198 | 0.70 | 18.00% | 104,239 | 71,107 |
| 62 LP | 6 | next_decision | saa | 203,133 | 1.28 | 10.36% | 103,796 | 53,023 |
| 64 LP | 6 | at_next_decision | saa | 203,133 | 1.28 | 10.36% | 103,796 | 53,023 |
| 63 LP | 6 | current | saa | 224,772 | 1.42 | 10.25% | 121,785 | 72,112 |
| 65 LP | 6 | next_decision | decision | 204,333 | 1.28 | 10.39% | 103,503 | 6,208 |
| 66 LP | 6 | next_decision | hybrid | 204,333 | 1.28 | 10.39% | 103,503 | 6,208 |

Between the decisions of 11 and 23, the default target reinvests nothing in runs 29 and 30 on
any path (`Run.reinvest_sold`). On the 6-monthly runs the 'decision' and 'hybrid' sources cut
what the next decision sells of the reinvestment from 53,023 to 6,208.

**The rule on W1** (`w1_trading.jsonl`):
* Run 9 (key rates by swaps, rebalancing on): turnover 1.23%, trading cost 3,896, margin sales
  2,117, bond sales for key rates 184,071. That is against 2.19% and 4,456 at `437f45c`.
* Run 10 (the earlier rule's 'bonds' setting, not the default): 39.79% and 24,905, against
  30.63% and 20,094 at `437f45c`. Its key-rate bond sales rose to 6.73M. **Cause and fix
  (`888edc9`, `results/sixth_check/run10_888edc9/`):**
  * The plans first diverge at month 11, the first decision. Bond sales there are identical;
    the final overlay's swap mix differs (one receiver: 215,515 units at `437f45c`, 252,641
    at `ead1416`).
  * The cause is the order of the netted plan. The overlay of `ead1416` nets the plan per
    instrument and outputs it in candidate-index order. When the plan does not fit the room,
    each swap is capped in turn, so that order is the priority. The earlier overlay went key
    by key, longest key first.
  * Ruled out by measurement: one planning pass instead of six, and the earlier `room()`.
    Each alone changed nothing.
  * Fix: the netted plan is output in the order the keys first traded (longest first), with
    reversals before strikes. In the 'bonds' setting the overlay plans each key once, as it
    did before (one pass).
  * Exported W1 run 10 at `888edc9`: turnover 30.53%, cost 20,058, key-rate bond sales 5.32M
    (`437f45c`: 30.63%, 20,094, 5.33M). The small residual is unchanged with the earlier
    `room()` as well, so it comes from the margin measure on the plan's cash effect (m2).
  * The order applies to the default 'swaps' mode too, whenever its plan is capped. Exported
    run 9 at `888edc9`: 1.24% and 3,901 (`ead1416` compiled: 1.23%, 3,896). The LP is untouched.
* Run 0 (`rebalance=False`): 0.01% and 3,376.

**The fixture rule at month 23** (`fixture_rule.json`):
* Run 0, path 0: no margin sale, nothing bought, turnover 0.
* Run 15, path 9003: margin sales 35,787 with nothing bought, margin excess 0.
* The USD 2y gap the notional limit leaves (`kr_gap_left`) is 97,021 at run 0 on path 0.

## Seventh check of f23970d: the key-rate gaps M1, minors, and the full cycle

Code at `831f5b3`; the cycle at `4a80b64` (the same code with the book cache fixed, below). W1 run 10's ordering fix, `888edc9`, is included. The fixture measurements
are `bench/rule_gaps.py` on this tree and on a worktree of `a50f502`, in
`results/seventh_check/` (`gaps_*.jsonl`; tables by `bench/report_review7.py`, `tables.md`).
The full compile cycle's raw output is in `results/seventh_check/cycle_4a80b64/` (`fullcycle.log`, every `*.jsonl`).

**M1: the overlay after the purchases left key-rate gaps open that a50f502 closed.**
* The cause (the review's): before the purchases the whole netted plan fitted the room, so
  nothing was reserved for later swaps; the purchases spent the room; the bonds they bought
  overshot EUR 2y / 5y; the final overlay, which may not sell, had its payers capped to 0.
  a50f502 reserved `plan_margin(plan_swaps(False))` measured before the purchases.
* The fix (`rules.hold_back`): before the final overlay, while its plan needs more than the
  cash above the floor, this decision's own bond purchases are undone, the last first, for
  that cash. This is an 'unbuy' (the decision buys that much less), not a sale, so no
  bid-offer is paid and "no margin sale after a purchase" holds. The plan is re-made after
  each round, because undoing a purchase moves the key rates too. It converges geometrically
  (about 20x a round; up to 8 rounds). It applies in every setting, 'bonds' included.
* The gap left is now reported with its cause (`gap_cause`): 'ladder', 'notional', 'no swap',
  'margin room' (the last overlay's swaps cut for it), or 'other'. Also reported:
  `bond_purchases_kept`, `purchases_held_back`, and `ladder_short` (what the plan leaves the
  ladder short).
* `test_rule_closes_key_rate_gaps_before_buying` checks every rule decision on paths 0, 1,
  9003 and 9004:
  * no gap is left for the margin room while the decision keeps bond purchases;
  * every gap has a cause;
  * at month 11 of runs 15, 24 and 38 (same inputs as a50f502), the gap not held by the
    ladder or the notional limit is at most a50f502's.
* One structural change rather than a counter: a margin sale after a bond purchase now raises
  (`margin_sales_after_purchases` was always 0, so its test could not fail; m9).

**The fixture** (`tables.md`; every rule run, paths 0, 1, 9003, 9004 summed; path 1's f23970d values corrected at the eighth check, m-7):

| run | setting | gap left, a50f502 | now | of which ladder / notional / no swap / margin room / other | purchases held back | turnover (sum of shares) a50f502 / now |
|---|---|---|---|---|---|---|
| 0 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 2 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 3 | swaps | 637,490 | 432,242 | 347,511 / 84,730 / 0 / 0 / 0 | 1,755 | 0.1878 / 0.1658 |
| 4 | swaps | 637,490 | 432,242 | 347,511 / 84,730 / 0 / 0 / 0 | 1,755 | 0.1878 / 0.1658 |
| 9 | swaps | 4,618,682 | 4,618,682 | 0 / 0 / 4,618,682 / 0 / 0 | 0 | 1.6191 / 1.6191 |
| 12 | swaps | 531,038 | 151,676 | 55,303 / 96,373 / 0 / 0 / 0 | 0 | 0.1358 / 0.1283 |
| 13 | bonds | 1,729,239 | 25,636 | 23,306 / 0 / 0 / 0 / 2,330 | 11,294 | 1.6517 / 1.6570 |
| 14 | swaps | 713,999 | 236,378 | 0 / 236,378 / 0 / 0 / 0 | 0 | 0.0000 / 0.0000 |
| 15 | swaps | 487,488 | 270,959 | 270,959 / 0 / 0 / 0 / 0 | 19,533 | 0.4916 / 0.4454 |
| 19 | swaps | 48,756 | 55,303 | 55,303 / 0 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 20 | swaps | 1,076,857 | 686,425 | 328,331 / 358,094 / 0 / 0 / 0 | 0 | 1.2932 / 1.2581 |
| 22 | swaps | 400,596 | 226,920 | 226,920 / 0 / 0 / 0 / 0 | 8,336 | 0.4520 / 0.4423 |
| 24 | swaps | 5,200,514 | 4,603,475 | 55,399 / 2,566,837 / 0 / 1,981,239 / 0 | 247 | 0.1366 / 0.1292 |
| 27 | swaps | 0 | 0 | 0 / 0 / 0 / 0 / 0 | 0 | 0.3362 / 0.3261 |
| 28 | swaps | 0 | 0 | 0 / 0 / 0 / 0 / 0 | 0 | 0.7209 / 0.7175 |
| 29 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 31 | swaps | 1,005,373 | 536,357 | 55,303 / 481,054 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 32 | swaps | 1,005,373 | 536,357 | 55,303 / 481,054 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 35 | swaps | 715,176 | 283,680 | 55,303 / 228,378 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 38 | swaps | 25,967 | 0 | 0 / 0 / 0 / 0 / 0 | 37 | 1.1180 / 1.1142 |
| 39 | swaps | 1,472,857 | 1,044,843 | 56,075 / 988,767 / 0 / 0 / 0 | 0 | 0.1374 / 0.1283 |
| 41 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 43 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 46 | swaps | 963,681 | 499,182 | 55,303 / 443,880 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 47 | swaps | 737,410 | 296,932 | 55,303 / 241,629 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |
| 67 | swaps | 715,164 | 283,689 | 55,303 / 228,386 / 0 / 0 / 0 | 0 | 0.1354 / 0.1283 |

All 224 rule decisions (paths 0, 1, 9003, 9004): 26,298,970 -> 16,639,420.
Decisions with more gap than at a50f502: 75; of them beyond what the ladder or the notional limit holds: 0.  Decisions leaving a gap for the margin room while keeping bond purchases: 0.
Ladder left short (rule measure): 42 decisions, sum 25.4, worst 8.0.

Month 11 (same inputs as at a50f502), gap left -- a50f502 / f23970d (as the review gives it) / now (by cause), purchases held back:

| path | run | a50f502 | f23970d | now | causes | held back |
|---|---|---|---|---|---|---|
| 0 | 15 | 57,651 | 2,312,563 | 60,408 | 1:24 60,408 (ladder) | 52 |
| 0 | 24 | 667,167 | 3,396,672 | 655,095 | 0:24 641,789 (notional), 1:24 13,272 (ladder), 1:240 35 (notional) | 61 |
| 0 | 38 | 159 | 425,472 | 0 | -- | 10 |
| 1 | 15 | 63,123 | 2,457,048 | 68,525 | 1:24 68,525 (ladder) | 55 |
| 1 | 24 | 655,962 | 3,435,472 | 656,640 | 0:24 641,015 (notional), 1:24 15,584 (ladder), 1:240 42 (notional) | 62 |
| 1 | 38 | 158 | 326,335 | 0 | -- | 8 |
| 9003 | 15 | 57,651 | 2,312,563 | 60,408 | 1:24 60,408 (ladder) | 52 |
| 9003 | 24 | 667,167 | 3,396,672 | 655,095 | 0:24 641,789 (notional), 1:24 13,272 (ladder), 1:240 35 (notional) | 61 |
| 9003 | 38 | 159 | 425,472 | 0 | -- | 10 |
| 9004 | 15 | 57,651 | 2,312,563 | 60,408 | 1:24 60,408 (ladder) | 52 |
| 9004 | 24 | 667,167 | 3,396,672 | 655,095 | 0:24 641,789 (notional), 1:24 13,272 (ladder), 1:240 35 (notional) | 61 |
| 9004 | 38 | 159 | 425,472 | 0 | -- | 10 |

What is still open at a50f502's level or above is held by the ladder (closing it would leave
the cash ladder short: the earlier code did, m3) or by the derivative notional limit. Run 24's
'margin room' gaps are at 70% operating cash, which leaves no room at all. At month 23 run 24
bought nothing to hold back; it sold for margin, and a50f502 left more gap there (corrected at
the eighth check, m-7: "every purchase was held back" was wrong). The 'bonds' setting gains most: run 13 goes from 1.73M of gap to 26k at the same
turnover, because the hold-back now funds its receivers too.

**A stale W1 book (orchestrator's rebuild of f23970d).** The W1 base at month 11, before any
trade, was 1,137,189.7459 here and 1,137,189.1612 on the orchestrator's machine.
* The cause was here. `prepare_books` read the W1 opening book from a pickle by name alone, and
  the pickle under `~/alm_build/core1/books` dated from Dec 2 15:45. That is before `6af5ca9`
  moved the EUR swaps to netting set CPTY3, the EUR CSA.
* So 201 of the 5,000 contracts still carried CPTY2, with the netting and costs derived from
  it; every schedule-derived array was otherwise bit-identical to a fresh build.
* Every W1 number in this REPORT before this section was measured on that book. The fixture,
  which builds its books on every run, is not affected.
* The fix: the book and template pickles are named by a hash of the source that builds them
  (`model/universe.py`, `assetlib/books.py`, `assetlib/sched.py`). The schedule cache was
  already versioned this way, and it is the only other cache under the build root.
* After the fix, W1's base at month 11 is 1,137,189.1611777404, exported and compiled. That is
  the orchestrator's value to the last digit.
* `bench/fingerprint.py` hashes every input and the pre-decision state, so two machines can be
  compared item by item (`run w1 DIR fixture`, then `compare A B`). It covers: the cached book
  and templates; the attached opening book; liability payments and values; every array of the
  market context; FX and cash accumulation for months 0-12; and, per run, the cash, value,
  operating base and liquidity up to the first decision, plus that decision's base. This
  machine's output is `results/seventh_check/fingerprint_4a80b64.jsonl`.

**W1 on the fresh book** (`cycle_4a80b64/w1_trading.jsonl`; in brackets the sixth check's cycle
at `ead1416`, stale book). Turnover is the mean decision share; the cost covers all months; the
gap left is the rule's key-rate gap beyond the band, summed over its decisions:

| run | setting | turnover | trading cost | gap left (rule) |
|---|---|---|---|---|
| 0 | W1 rule, all | 0.00% (0.01%) | 3,488 (3,376) | 573,346 |
| 2 | W1 mandate | 1.68% (1.68%) | 7,434 (7,430) | 0 |
| 4 | W1 LP annually + monthly reinvestment | 12.25% (12.32%) | 7,976 (7,988) | 0 |
| 5 | W1 mandate, bid-offer x0 | 8.70% (8.30%) | 9,363 (9,128) | 0 |
| 6 | W1 mandate, bid-offer x5 | 0.33% (0.33%) | 2,387 (2,388) | 0 |
| 7 | W1 LP + reinvestment, bid-offer x0 | 23.26% (22.64%) | 13,969 (13,359) | 0 |
| 8 | W1 LP + reinvestment, bid-offer x5 | 0.24% (0.24%) | 2,643 (2,654) | 0 |
| 9 | W1 rule, key rates by swaps | 1.52% (1.23%) | 4,000 (3,896) | 5,382,016 |
| 10 | W1 rule, key rates by bond sales | 18.82% (39.79%) | 13,601 (24,905) | 27,455,530 |
| 11 | W1 LP + reinvestment in the decision's purchases | 7.85% (4.29%) | 8,231 (8,016) | 0 |
| 12 | W1 LP + reinvestment hybrid | 5.71% (5.49%) | 8,197 (8,162) | 0 |
| 13 | W1 LP + reinvestment, target 'current' | 12.32% (12.32%) | 8,514 (8,513) | 0 |
| 14 | W1 LP + reinvestment, target 'at_next_decision' | 12.25% (12.32%) | 7,976 (7,988) | 0 |

* The rule runs. On W1 the gap left is held by the derivative notional limit (runs 9 and 10:
  all of it, 5.38M and 27.4M) and, on run 0, also by the margin room (121k).
* `cycle_4a80b64/w1_margin_room_check.txt`: run 0's margin-room gaps occur only in decisions
  that kept no bond purchase; runs 9 and 10 have none.
* Run 0 struck 804k of swap notional (33k before). It now holds EUR swaps under the EUR CSA,
  and the hold-back funds the overlay's margin from purchases (158k held back over the run).
* Runs 5 and 7 (bid-offer x0) move 0.4 / 0.6 points against the stale book. The orchestrator's
  f23970d on a fresh book gave 8.62% / 23.13%, against 8.70% / 23.26% here; the small rest is
  this round's tie-break.
* **Run 11** moves from 4.29% (orchestrator's f23970d on the fresh book: 4.33%) to 7.85%. The
  cause is the tie-break face (m1), measured with `bench/w1_face_compare.py` and kept in
  `results/seventh_check/w1_r11_face_*.json`:
  * the sixth check's face gives a turnover sum of 1.95 over the run, this round's 4.15, the
    same at dual tolerance 1e-9 or 1e-10;
  * the plans first differ at month 11 on identical inputs: 2,240 of 420k units, turnover
    1.83% against 1.77%. The wide face had overridden a non-tie, which is m1;
  * the paths then drift apart. From month 251 the new path trades 22-39% of the base at every
    decision; the old path enters the same regime only at month 503.
  * So run 11's total (reinvestment in the decision's own purchases, 2.0M unplaced) is
    path-dependent: it is decided by near-optimal choices early in the run. A setting for the
    owner, not a fault of the face.

**Sensitivity (orchestrator's (2)).** `tiebreak.py sens` (`cycle_4a80b64/tiebreak_sens.jsonl`)
takes every LP decision of runs 2, 4, 11, 12 and of the bid-offer x0 runs 5 and 7, on its own
dumped inputs, with the book scaled by 1 + REL N(0, 1) in two draws:
* At REL 1e-12 and 1e-9, every change of turnover share, bid-offer and objective is
  proportional to REL (at 1e-9: turnover share at most 4.3e-10, objective 7.8e-10). The few
  decisions flagged as jumps there are dust: a position crossing the 1e-9-unit threshold.
* At REL 1e-7, runs 2, 4, 11 and 12 stay proportional (turnover share at most 4.3e-8).
* Also at 1e-7, a few decisions of runs 5 and 7 switch between plans the objective cannot tell
  apart at that level, i.e. near-ties. With bid-offer at 0 nothing prices the switch. The
  objective changes by at most 1.5e-7 relative, as an LP's continuous optimal value must.
  * The largest: run 7 month 503, turnover share +2.1e-4, bid-offer +0.22; month 167, +0.04.
  * No constraint switching its active set produced a discontinuity larger than the input
    change.
* The orchestrator's run 5 / 7 differences (4% / 2% relative) were therefore not a 5e-7 input
  sensitivity. The two machines ran different books: the EUR swaps under the USD or the EUR
  CSA.

**Minors.**

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| m1 | the tie-break face was absolute (1e-7 a unit): it changed 75 of 204 fixture plans that were not ties, giving up up to 2.35e-6 of the objective | the face is relative: a column is free if its reduced cost is within 2e-10 + 1e-6 |c_j| (a row: 2e-10). The keyed plan is rejected if it gives up more than 1e-9 of the first objective. HiGHS's dual tolerance is 1e-10, its least: at 1e-9 a bond's bid-offer of 1e-3 a unit could not be told from one 1e-6 dearer, and the first solve itself picked either by seed | `test_tiebreak_does_not_override_a_relative_difference[1e-3, 0.1, 10]` (the review's pair at every cost scale from a bond's bid-offer up, seeds 0 / 7 / 13 and two perturbations); W1 sweep below |
| m3 | `plan_swaps` re-applied the ladder cap of the real book in every pass (up to 5x the cap; all 7 unconverged plans) | the ladder is simulated with the plan (cash and receipts of each action); 'unbuy' and 'unsell' are capped by it too; a key whose own trade the ladder holds gets nothing struck against it (one direction a key) | ladder left short on the fixture: 42 decisions, sum 25.4, worst 8.0 (review: f23970d 100 decisions, 24,824; a50f502 75, 2,481) |
| m4 | the reinvestment test's bound held by definition; the margin test checked a counter that was always 0 | (ii) now separates the targets: under 'next_decision' / 'at_next_decision' (runs 29, 47, 62, 64) the next decision force-sells at most 5% of what the reinvestment bought (measured 0-3%); under 'current' (46, 48, 63) it force-sells more on every path (15-75%). The margin check is independent of the rule: the model's liquidity after the decision less the floor and the post-trade buffer is at most 2e-4 of their sum (the rule's 1.0001 safety factors, m9) | `test_reinvestment_happens_and_is_not_force_sold`; `test_rule_overlay_one_direction_per_key_and_margin_sized_on_the_plan` |
| m5 | relaxed decisions and the presolve retry had no tie-break (run 25 moved with the seed by 1e-4 units); run 16 warm differed from cold by 1e-3 units | (refuted at the eighth check, m-2: the keyed phase did not make relaxed plans reproducible; the phases are now taken over each other's optimal faces -- see the eighth-check section) a relaxed decision gets a third, keyed phase (its objective within 1e-9 of phase 2's); the presolve retry gets the pass. Run 16: both solves end on the keyed optimum with no pass iteration; at a near-degenerate vertex the primal tolerance leaves units a hair apart. Documented and bounded | `test_lp_plan_independent_of_solver_noise` (now with relaxed run 25: same positions, units within 1e-5); `test_lp_warm_plan_within_value_bound_of_cold` (warm vs cold within 1e-9 of the base in value on runs 1, 16, 62; 'exact' run 18 identical) |
| m6 | the pass's cost was quoted against different sweeps | re-measured in one sweep, same inputs, one process: below | `tiebreak_sweep.jsonl` |
| m7 | positional derivative sale-group keys; `margin_excess` measured by the rule itself; `lex_pass` dropped tier rows; the noise test listed a rule run; REPORT's reason why W1 runs 4 and 14 agree | group keys from the unit's origin cohort and row; the margin bound restated and tested independently (m4); a model with tiers is not passed (`diag['lex']['how']` 'skipped: tiers'); the noise test runs LP runs 1, 30, 62, 25, two draws; the REPORT text corrected (fifth review section) | `test_tiebreak_skips_a_tiered_model` |

**The cycle** (`cycle_4a80b64/fullcycle.log`):
* Tests: library 57 (pure 25 + 1 skipped), model 124, live 5.
* W1 exported = compiled over 600 months on runs 0-4, 11 and 12: worst relative difference 0.
* Compile: W1 760 s, 4,285 MB; parity model 614 s; no undeclared range.
* W1 run 0: 14.98 s (min of 7).
* Tie-break on W1 (196 LP decisions of runs 2, 4, 11, 12 alone, seeds 0 / 7 / 13 and two
  1e-12 perturbations), `tiebreak_sweep.jsonl`:
  * the earlier mechanism (tolerances 1e-7, no pass): 22 plans differ;
  * the same tolerances as now without the pass: 0;
  * with the pass: 0 differ, the pass changes no plan and rejects 1, objective given up 0;
  * the sixth check's face, for comparison: 0 differ, but the pass changes 73 plans, giving
    up up to 9.5e-6 bp.
  * Whole runs at seeds 7 / 13: 0 of 599 months differ on runs 2, 4, 11, 12.
* m6, the pass's cost, by one method in one process on the same inputs:
  * the optimiser call is 0.0423 s with the pass against 0.0381 s without, measured
    consecutively (+11%). But the same measure gives +8% between two identical calls without
    the pass (0.0420 / 0.0390): the order of the calls biases it. So the pass adds about 3%.
  * Inside a whole W1 run (`w1_lex_time.txt`, run 2, three pairs) the pass takes 0.051-0.055 s
    of 10.4-11.6 s of decision time (0.5%; 48 of 49 decisions are unique optima, which need
    no pass solve). Whole-run decision times with and without it (9.6-12.5 s) lie within the
    run-to-run spread.

## Eighth check of 62db253 (merged): the follow-up batch

Code at `21ec835`, on top of the merge (`b7fbf16`), with the owner's decisions of 2026-12-03 (the
'hybrid' reinvestment source; strategy questions closed as settings; a "write your own
strategy" contract). The cycle's raw output is in `results/eighth_check/cycle_21ec835/`. The fixture's rule decisions are in
`results/eighth_check/gaps.jsonl` (`bench/rule_gaps.py`, rule decisions only).

**What INTERFACES.md changes** (stated for the sessions building on the merged core).
* Additive:
  * `portfoliolib.plan_from_units` (also exported with `DecisionInputs`, `liquidity`,
    `post_buffer`);
  * `compile.strategy_env`;
  * §4a, "Write your own strategy";
  * new diagnostics in `kr_rebalance`: `hold_back_rounds`, `hold_back_capped`,
    `purchases_given_back`.
* Changed defaults or behaviour:
  * **`reinvest_source` defaults to 'hybrid'** (was 'saa'; owner);
  * the tie-break face and accept test;
  * the phases of a relaxed decision;
  * derivative sale-group codes (now `DERIV0 + ((cohort + 2^20) << 24) + row`).
* No cell, signature or `TradePlan` field changed.

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| m-1 | an opening-book derivative (negative origin cohort) got a sale-group key below DERIV0 and decoded as a bond group: naming its column raised IndexError (`Model.to_lp`, the explanation of an unbounded decision) | the key offsets the cohort: DERIV0 + ((cohort + 2^20) << 24) + row, decoded alike; out-of-range ids raise | `test_every_lp_name_resolves_with_opening_derivatives` (decision path 0, run 21, month 11: every column and row named, `to_lp` writes) |
| m-2 | the keyed third phase did not make relaxed decisions reproducible | the cause was phase 2, not the keys: it capped the relaxation at phase 1's solved value (+1e-9), a row whose right-hand side carries the solver's noise, and the plan sat on it. With or without keys, 12 of 16 relaxed fixture plans moved with the seed, by up to 4.3e-3 units. Each phase is now taken over the previous phase's optimal face, as the main pass does: columns with a reduced cost beyond 2e-10 fixed at their bound, rows with a dual beyond it held at theirs. A face that does not solve falls back to the capped row | relaxed plans under seeds 7 / 13 and two 1e-12 perturbations: at most 1.4e-6 units, no position appears or goes. `test_lp_plan_independent_of_solver_noise` now runs all four paths and runs 1, 30, 62, 25, 10 |
| m-3 | the face (2e-10 + 1e-6 \|c_j\|) scaled with carry, not bid-offer, so the keys could override bid-offer differences up to 3e-5; a rejected pass lost every tie; the accept test failed at z ~ 0 | the face is exact, 2e-10 (twice the dual tolerance); the relative part `LEX_RTOL` is 0. The accept bound is LEX_ACCEPT \|z\| + 2e-10 x units moved. A rejected pass is retried on a face ten times narrower | `test_tiebreak_face_independent_of_carry_and_background[1e-3, 0.1, 10]` (the review's pair with carry 40x bid-offer and a background objective 1e6x: a 1e-6 to 3e-5 difference is never overridden; exact ties ordered by the keys, also at z ~ 0) |
| m-4 | run 13 left 13 keys 'other', 5 of them with the margin binding while purchases were kept | the final overlay repeats while it still trades (hold back, give back, plan, execute; up to six rounds; in the 'bonds' setting the plan makes one pass). A key the last plan gave no reason for gets the cap that binds the par swap there on the final book | `test_rule_closes_key_rate_gaps_before_buying` now also asserts no 'other' and no capped hold-back; fixture: 0 'other' keys, no margin-room gap with purchases kept |
| m-5 | held-swap unwinds were not ladder-capped; the ladder 'cut' branch did not try them | unwinds are capped by the simulated ladder like every other action (a cut is labelled 'ladder'). The cut branch still strikes nothing at its key: unwinding a held swap with the risk of the decision's own purchase there is the unwind-and-restrike pattern the sixth check removed (`test_rule_overlay_one_direction_per_key...`) | ladder short on the fixture: 44 decisions, sum 11.2 (62db253: 42, 25.4) |
| m-6 | idle cash after the hold-back, up to 605 | what the re-made overlay no longer needs is bought again, the units undone last first, then held back again for what that moves (`purchases_given_back`) | idle above floor + post-trade buffer in the 30 hold-back decisions: sum 830, worst 91 (62db253: 2,113, worst 605); 1,772 given back |
| m-7 | REPORT errors | the month-11 table now has path 1's own f23970d values (2,457,048 / 3,435,472 / 326,335); 224 rule decisions (the 4 LP decisions of run 19 were counted); the run 24 sentence corrected; the m5 row marked refuted | `bench/report_review7.py`, `results/seventh_check/tables.md` |
| m-8 | the book cache's version missed the schema, kernels, CSA classes, the BondPortfolio model, numpy | the version hashes the asset, scenario, market and portfolio libraries' sources, the universe, `prepare_books`, the BondPortfolio model's files and numpy's version. The schedule cache's version adds the BondPortfolio model | -- |
| m-9 | a dead guard (margin sale after a purchase) | removed, with a comment on why the order holds | -- |
| m-10 | hold_back stopped silently after 8 rounds | runs until the plan fits, with a safety cap of 40; `hold_back_rounds`, `hold_back_capped` reported | the M1 test asserts it never caps (fixture: at most 6 rounds; corrected at the ninth check) |
| m-11 | fingerprint missed the templates, netting / CSA / package fields; `compare` crashed on error lines | every attribute of each LegBook (contracts, names, package fields; strings as text) and of the attached opening book; templates by month; `compare` reports error items | fixture: 0 of 211 common items differ from `results/seventh_check/fingerprint_4a80b64.jsonl` |
| owner | 'hybrid' the default reinvestment source; strategy questions closed as settings | `build.DEFAULTS['reinvest_source'] = 'hybrid'`; the fixture's and W1's runs measured with 'saa' keep it explicitly (`_explicit_saa`); REPORT's owner list closed | `test_owner_reinvestment_defaults` |
| owner | a prototype flexible enough for other strategies | INTERFACES §4a: what a strategy reads, returns, and what the core does around it; `plan_from_units`; `tests/example_strategy.py` (equal weight, 30 lines) as fixture run 68 and parity run 4. Writing it touched the core in two places: `plan_from_units` (a strategy had to fill twenty TradePlan fields consistently with the unit tables) and `compile.strategy_env` (the compiler could not import a strategy module outside the core tree) | `test_strategy_written_outside_the_core`, `test_identities[68]`, `test_replay_exact[0-68, 9001-68]`; compiled in the parity model (live = exported, compiled within 9.1e-13) |
| 8 | 'decision' as reinvestment source | documented in INTERFACES as not recommended, with the numbers (fixture 10-50x the amplification of 'saa'; W1 run 11 4.33% -> 7.85% from a 2.2k-unit difference at the first decision; turnover per decision bimodal) | -- |

**The fixture** (`results/eighth_check/gaps.jsonl`, 224 rule decisions, 4 paths):
* gap left 16,619,136 (62db253: 16,639,420; a50f502: 26,298,970);
* by cause: ladder 2,458,294, notional 7,560,922, no swap 4,618,682, margin room 1,981,239;
  'other' 0;
* run 13 ('bonds') 22,653 (25,636) at the same turnover.

**On the tie-break** (eighth check m-3, the orchestrator's note):
* Reproducibility now rests on the solver's tolerances (dual 1e-10, primal 1e-9).
* On the fixture and on W1 the plans are as stable with the pass disabled: on W1, 0 of 196
  differ either way.
* The pass is a backstop. It orders exact ties, which the solver's pivoting would otherwise
  settle by seed.

**The cycle** (`cycle_21ec835/fullcycle.log`):
* Tests: library 60 (pure 25 + 1 skipped), model 132, live 5.
* live == exported == compiled on the parity model, now with the example strategy as run 4:
  live = exported, compiled within 9.1e-13.
* W1 exported = compiled over 600 months on runs 0-4, 11 and 12: worst relative difference 0.
* Compile: W1 753 s, 4,283 MB; parity model 619 s; no undeclared range. The trace runs follow
  the new default source ('hybrid').
* W1 run 0: 14.56 s (min of 7).
* Tie-break on W1, 196 decisions alone:
  * the earlier mechanism (tolerances 1e-7): 24 plans differ;
  * the same tolerances as now without the pass: 0;
  * with the pass: 0 differ, the pass changes no plan and rejects none.
  * Whole runs at seeds 7 / 13: 0 of 599 months differ on runs 2, 4, 11, 12.
* Sensitivity at 1e-7, as before: runs 2, 4, 11 and 12 change in proportion to the
  perturbation; runs 5 and 7 (bid-offer x0) have near-tie switches, the largest a bid-offer
  change of 0.039.
* Fingerprint (`fingerprint_21ec835.jsonl`) against `fingerprint_4a80b64.jsonl`:
  * every input and pre-decision item is identical. Four items of the opening book differ only
    in the hashing format (same sums; the hash now includes the attribute name).
  * Runs 5 and 7 change at month 11, their first decision: the bid-offer x0 plans follow the
    exact face.

**W1** (`cycle_21ec835/w1_trading.jsonl` against `results/seventh_check/cycle_4a80b64/`; runs
labelled by setting):

| run | label | source / target | turnover, 4a80b64 | now | trading cost, 4a80b64 | now | gap left (rule), 4a80b64 | now |
|---|---|---|---|---|---|---|---|---|
| 0 | W1 rule, all | -- (no reinvestment) | 0.00% | 0.00% | 3,488 | 3,492 | 573,346 | 622,854 |
| 2 | W1 mandate | -- (no reinvestment) | 1.68% | 1.68% | 7,434 | 7,434 | 0 | 0 |
| 4 | W1 LP annually + monthly reinvestment | saa / next_decision | 12.25% | 12.25% | 7,976 | 7,976 | 0 | 0 |
| 9 | W1 rule, key rates by swaps | -- (no reinvestment) | 1.52% | 1.52% | 4,000 | 4,006 | 5,382,016 | 5,372,956 |
| 10 | W1 rule, key rates by bond sales | -- (no reinvestment) | 18.82% | 19.23% | 13,601 | 13,940 | 27,455,530 | 28,564,942 |
| 11 | W1 LP + reinvestment in the decision's purchases | decision / next_decision | 7.85% | 7.85% | 8,231 | 8,231 | 0 | 0 |
| 12 | W1 LP + reinvestment hybrid | hybrid / next_decision | 5.71% | 5.71% | 8,197 | 8,197 | 0 | 0 |
| 13 | W1 LP + reinvestment, target 'current' | saa / current | 12.32% | 12.32% | 8,514 | 8,514 | 0 | 0 |
| 14 | W1 LP + reinvestment, target 'at_next_decision' | saa / at_next_decision | 12.25% | 12.25% | 7,976 | 7,976 | 0 | 0 |

* The LP runs are unchanged to the digit. Their plans have no ties the exact face would order
  differently.
* The default source changed to 'hybrid', but the measured runs keep their settings explicitly:
  run 4 'saa', run 12 'hybrid', run 11 'decision'.
* The rule runs move by the follow-up's rule changes:
  * held-swap unwinds are ladder-capped (m-5);
  * the overlay repeats while it trades;
  * the held-back cash is given back (m-6).
  Specifically:
  * run 10 ('bonds'): 18.82% -> 19.23%; its whole gap is held by the derivative notional limit;
  * run 0: 3,488 -> 3,492; its gap by cause: notional 490k, margin room 133k (only in
    decisions with no bond purchase kept), other 57;
  * run 9: unchanged to 0.01%.

## Ninth check of 7a45005: a strategy's plan checked, its cost the core's

Code: the commit that adds this section, on top of `f886184` (the full cycle,
`results/ninth_check/cycle_f886184/`), which is on top of `7a45005`. The changes after the
cycle:
* the rule's overlay: its stop counts the swap notional traded gross; a gap is labelled 'margin
  room' where the plan closed the key through swaps the room then cut (W1's 'other' 57);
* the model's checks: a whole holding sold with a solver's rounding is no longer refused (the
  cycle's W1 trading stopped at run 7 on it); the sale checks vectorised.

No trade changes on the fixture (224 rule decisions, `gaps_f886184.jsonl` and `gaps_final.jsonl`
identical) or on W1 (all 13 runs, table below). The affected steps were re-run on the
final code (`results/ninth_check/after_cycle/`).

**What INTERFACES.md changes** (stated for the sessions building on the merged core).
* Additive:
  * `portfoliolib.PlanError`, `check_decision_plan`, `check_applied`, `take_plan` (the
    model's checks, `almcore/portfoliolib/plancheck.py`);
  * the rule's `overlay_rounds` parameter (default 6);
  * diagnostics in `kr_rebalance`: `overlay_rounds`, `overlay_capped`, `closed_by_cut_keys`;
  * `cost_supplied` in a plan's diagnostics, where a strategy's own cost differed from the core's;
  * §4a rewritten: the call and its lifecycle, inputs and conventions, the return value, what
    the model checks (errors vs reported), and what the core does and leaves to the strategy;
  * two more examples: `Barbell`, `BarbellSwap` (a strategy that buys swaps).
* Changed behaviour:
  * **a decision's `plan.cost` is computed by the core** from the unit tables (purchases: the
    cash part's bid-offer; sales: the whole bid-offer). A strategy's own number is not used;
  * **a plan that would corrupt the state raises `PlanError`** (it was taken silently);
  * `plan_from_units` charges a purchase's `cost_cash` as the fee, not `cost` (M1);
  * identities and replay fail on a number that is not finite;
  * the tie-break's retry on a narrower face is gone (no `retry_of` in `diagnostics['lex']`);
  * `compile.strategy_env` puts a strategy's package root on the path.
* No cell, signature or `TradePlan` field changed.

| # | Finding | Change | Evidence / test |
|---|---|---|---|
| M1 | `plan_from_units` charged a purchase's whole bid-offer (`cost` = `cost_cash` + `cost_deriv`) as the fee. The model also books the derivative at its day-one value, which already carries the bid-offer through the margin, so a strategy's swaps paid it twice (reviewer: 1,081.72 for 960.21) | the fee is the cash part's bid-offer (`cost_cash`); the derivative part's is posted through the margin, as in `xmandate.to_tradeplan` and the rule. The model no longer uses a supplied cost at all (M2) | `test_user_strategy_derivative_bid_offer_charged_once`: run 70 (`BarbellSwap`, buys par swaps) on paths 0 and 1, at every decision: the cost = sum(units x `cost_cash`), recomputed from the candidate table; the entry cost = sum(units x `cost_deriv`); the month's cost = their sum; the helper's cost equals the core's (no `cost_supplied`) |
| M2 | the model took any plan: oversells, encumbered sales, NaN / inf, misaligned vectors, negative or zero costs -- identities and replay passed or were blind to NaN | (a) `portfoliolib.plancheck`: every plan is checked where the model takes it, before it changes state -- a decision's (`take_plan` in `Decision.plan`) and every applied plan, including funding sales and reinvestments (`check_applied` in `Run.trades`). Errors (`PlanError`, naming strategy, run, setting, month, unit and amount) are what would corrupt the state: shapes and alignment; finite numbers; rows in the pool, each bought once; units >= 0; sales of held units only, `sell_dq` reducing the holding, at most the free (unencumbered) units; on the model's book, no sale beyond the holding or into its encumbrance and no flip; FX fields. Reported, not raised: liquidity below floor + buffer (`floor_gap`), limit breaches, turnover -- a strategy may be bad, not corrupting. (b) the cost is the core's, from the unit tables; a different supplied cost is kept in `diagnostics['cost_supplied']`. (c) identities and replay fail on a number that is not finite (NaN-aware comparisons) | one test per misbehaviour: `test_plan_check_{oversell, sale_of_unit_not_held, sell_dq_against_the_holding, nan_and_inf, negative_units, misaligned_vectors, rows_outside_the_pool_or_twice, fx, where_applied_encumbered_and_flip}`, each asserting its error; `test_plan_check_on_the_models_path` (a strategy that oversells raises through the model, path 9004 run 69); `test_plan_cost_is_the_cores`; `test_plan_check_accepts_a_valid_plan`. Mutation: each of the 16 checks removed in turn -- every one caught (`bench/mutate_plancheck.py`, `results/ninth_check/mutate_plancheck.txt`). Time on W1: see below. **The cycle found a false positive**: W1 run 7 (LP, bid-offer x0), month 287 sold a whole holding of 200.10114906531166 units as 200.10114906531172, and the check that a sale does not flip a holding had no tolerance. It now has the others' (1e-9 of the units, at least 1e-9); the case is in `test_plan_check_where_applied_encumbered_and_flip` |
| m1 | the tie-break retried a rejected pass on a face of 2e-11, below the solver's dual tolerance (1e-10): seed-dependent | the retry is removed: a rejected pass keeps the first solve's plan and is counted (`diagnostics['lex']['rejected']`) | `test_tiebreak_rejected_pass_keeps_the_first_plan` (the reviewer's construction, n = 20, c0 = 1e-3, cz = 1e-5, S = 1e6: rejected, the objective the optimum's under every seed, no retry) |
| m2 | the final overlay repeated no-op rounds (run 24, month 23: six rounds of 0.001 units) | a round that trades less than 1e-8 of the base in swap notional, gross, ends the overlay; at most `overlay_rounds` (6) rounds; `overlay_rounds` and `overlay_capped` reported | `test_rule_new_paths_exercised` (d): no fixture decision ends at the cap; run 24, month 23 stops after at most two rounds on all four paths |
| m3 | the eighth check's new rule paths survived their mutations; W1 run 0 reported 'other' 57 | tests for each path (`test_rule_new_paths_exercised` (a)-(e)). **'other' 57**: W1 run 0, month 35, key 1:24 (currency 1, the 2-year key). The last plan's par swaps at 10y and 20y also move the 2y key, so on its simulated book the key closed (gap -5.6 against a band of 50). The execution then cut those swaps for the margin room (cut keys 1:120, 1:240), so on the real book the 2y gap stayed at -107 (57 beyond the band). A par swap at 2y itself is capped by nothing, so `cause_now` found no cap. More rounds do not help: each re-plans the same cut swaps. Such a key is now 'margin room' (`closed_by_cut_keys`) | mutations (`bench/mutate_rules.py`, `results/ninth_check/mutate_rules.txt`): each of the five paths disabled in turn -- `cause_now`, the 'closed by cut' label, the give-back, the ladder cap on held-swap unwinds, the overlay's stop -- makes the test fail (5 of 5 caught). (e) is constructed (path 0, run 28, month 11, the floor raised by 90% of the room: keys 1:24 and 1:60); the fixture as it is has no such key. W1 run 0 now: margin room 132,731 (132,673 + 57), notional 490,123, 'other' 0. The "at most 7 rounds" in REPORT was wrong: the recorded maximum is 6 (corrected in the eighth-check row) |
| m4 | `compile.strategy_env` added a strategy module's own directory: a strategy in a package did not import | the path entry is the directory above the top package (from the module's dotted name and file) | `test_strategy_env_finds_a_strategy_in_a_package` (a package `mypkg_ninth.strat` imported in a subprocess with the environment the compiler uses) |
| m5 | §4a omitted conventions (table sizes, key-rate columns and signs, `cost_cash` / `cost_deriv`, kind codes, tenor and rating codes, limits, `trial` / `k`, status / method, lifecycle, what the model checks, package modules); INTERFACES said every trade is valued by the core (false for cost); `compile.py` docstring stale | §4a rewritten: the call and lifecycle (one object per path and run; state on it carries from one decision to the next on that path), inputs and conventions, the return value, what the model checks (errors / reported), what the core does and leaves to the strategy, registration, core touchpoints. The cost sentence is now true (M2). Docstring fixed (trace run 910 reinvests 'hybrid'). The reviewer's barbell and barbell + par-swap overlay as `tests/example_strategy.py` `Barbell`, `BarbellSwap`: fixture runs 69 and 70, parity run 5 (exported and compiled) | `test_identities[68, 69, 70]`, `test_replay_exact[0-69, 0-70, 9001-70]`, `test_strategy_written_outside_the_core`; parity model: live = exported, compiled within 9.1e-13 with the user strategies as runs 4 and 5 |

**The checks' time on W1** (`after_cycle/w1_check_time.jsonl`; 49 decisions and 600 months
per run):

| run | model | run, s | checks, s | of which `take_plan` / `check_applied` | share |
|---|---|---|---|---|---|
| 0 (rule) | compiled | 13.28 | 0.066 | 0.018 / 0.048 | 0.49% |
| 2 (LP) | compiled | 9.42 | 0.059 | 0.018 / 0.041 | 0.63% |
| 0 (rule) | exported | 47.97 | 0.060 | 0.017 / 0.043 | 0.13% |
| 2 (LP) | exported | 8.83 | 0.057 | 0.016 / 0.042 | 0.65% |

* At the cycle the checks took 0.19 s of run 0, mostly a Python loop over the 4,234 sales of a
  decision; they are now vectorised.
* W1 run 0 takes 14.67 s (min of 7; median 15.71) against 14.56 s at 21ec835: within the spread
  of repeated runs, so not measurable.

**W1** (`after_cycle/w1_trading.jsonl`, final code, against `cycle_21ec835/w1_trading.jsonl`):

| run | label | turnover, 21ec835 | now | trading cost, 21ec835 | now | gap left (rule), 21ec835 | now | gap by cause, now |
|---|---|---|---|---|---|---|---|---|
| 0 | W1 rule, all | 0.00% | 0.00% | 3,492 | 3,492 | 622,854 | 622,854 | margin room 132,731, notional 490,123 |
| 2 | W1 mandate | 1.68% | 1.68% | 7,434 | 7,434 | 0 | 0 | -- |
| 4 | W1 LP annually + monthly reinvestment | 12.25% | 12.25% | 7,976 | 7,976 | 0 | 0 | -- |
| 9 | W1 rule, key rates by swaps | 1.52% | 1.52% | 4,006 | 4,006 | 5,372,956 | 5,372,956 | notional 5,372,956 |
| 10 | W1 rule, key rates by bond sales | 19.23% | 19.23% | 13,940 | 13,940 | 28,564,942 | 28,564,942 | notional 28,564,942 |
| 11 | W1 LP + reinvestment in the decision's purchases | 7.85% | 7.85% | 8,231 | 8,231 | 0 | 0 | -- |
| 12 | W1 LP + reinvestment hybrid | 5.71% | 5.71% | 8,197 | 8,197 | 0 | 0 | -- |
| 13 | W1 LP + reinvestment, target 'current' | 12.32% | 12.32% | 8,514 | 8,514 | 0 | 0 | -- |

* Runs 2-14 are identical to 21ec835 in every recorded field (runs 5-8 and 14 too, not shown).
* Run 0 differs only at rounding, relative 1e-13 or less, from month 359 on; this was already
  so at f886184.
* Run 0's 'other' 57 is now 'margin room' (132,673 + 57 = 132,731).
* W1 parity, exported against compiled over 600 months: runs 0-4, 11 and 12 equal
  (`after_cycle/w1_parity*.json`).

**The W1 increases of the eighth check, explained** (`results/ninth_check/w1_attribution.txt`).
Method: runs 0, 9 and 10 re-run with each of the eighth check's rule changes switched off in
turn, through a patched copy of `rules.py` outside the tree.
* With all four off (ladder-capped held-swap unwinds, the repeated overlay, the give-back,
  hold-back cap 40 instead of 8), 4a80b64 is reproduced to the unit: run 0 gap 573,346, cost
  3,488; run 9 gap 5,382,016; run 10 18.82%, 27,455,530, 13,601.
* The give-back (m-6) accounts for nearly all of it.
  * It buys back bonds that the hold-back undid but the re-made overlay no longer needs. Net
    held back: run 0 157,647 -> 126,019; run 10 224,384 -> 182,804.
  * Those bonds add key-rate risk at keys where the overlay cannot offset it: where the
    derivative notional limit binds, or (run 0) the margin room.
  * Run 0: gap 573,126 -> 622,854 (+49,728). Of this, +41,557 is at notional-bound keys and
    +8,171 at margin-room keys; cost +4.
  * Run 10: turnover 18.77% -> 19.23% (the bought-back bonds are purchases against its bond
    sales); gap 27,291,292 -> 28,564,942; cost 13,570 -> 13,940.
* The other three are small or nil:

  | change switched off | run 0 gap | run 9 gap | run 10 turnover / gap |
  |---|---|---|---|
  | none (the code as it is) | 622,854 | 5,372,956 | 19.23% / 28,564,942 |
  | ladder cap on held-swap unwinds | +24 | -724 | 0 |
  | overlay repeated (one round only) | +185 | -7 | +0.05 pp / +138,518 |
  | give-back | -49,728 | +10,647 | -0.46 pp / -1,273,650 |
  | hold-back cap 40 (8 instead) | 0 | 0 | 0 |
  | all four | -49,508 | +9,060 | -0.41 pp / -1,109,412 |

  The effects add up to within 11 on run 0 and within 2.5% on run 10.

**The cycle** (at `f886184`, `cycle_f886184/fullcycle.log`):
* Tests: library 61 (pure 25 + 1 skipped), model 152, live 5.
* live == exported == compiled on the parity model, with the user strategies as runs 4
  (`EqualWeight`) and 5 (`BarbellSwap`): live = exported, compiled within 9.1e-13.
* Compile: W1 759 s, 4,310 MB; parity model 678 s; no undeclared range.
* W1 run 0: 14.89 s (min of 7; 21ec835: 14.56 s, measured without other work on the machine).
* Tie-break on W1, 196 LP decisions alone: 0 plans differ with or without the pass, the pass
  changes none and rejects none; whole runs 2, 4, 11, 12 at seeds 7 / 13: 0 of 599 months
  differ. Sensitivity at 1e-7 / 1e-9 / 1e-12 as at the eighth check.
* Fingerprint against `fingerprint_21ec835.jsonl`: 0 of 2,992 items differ.
* Memory, parallel workers and cohorts as before (`mem_paths`, `parallel`, `cohorts`).
* Two steps of the cycle did not finish:
  * W1 trading stopped at run 7, on the checks' false positive (M2 row);
  * W1 parity of runs 0-4 was killed for memory while I ran the W1 attribution beside it.
  Both were re-run on the final code, alone (`after_cycle/`).

**After the cycle, on the final code** (`after_cycle/postcycle.log`): the two rule changes above,
the sale checks vectorised (below), the new tests. Re-run: library, model and live tests;
the parity model; W1 timings; W1 trading, all runs; W1 parity; the checks' time; both mutation
suites. Not re-run, as nothing they depend on changed: compiles, tie-break, fingerprint, memory,
workers, cohorts.
* Tests: library 61 (pure 25 + 1 skipped), model 152, live 5.
* Parity model: live = exported, compiled within 9.1e-13.
* W1 parity runs 0-4, 11, 12: worst relative difference 0.
* Mutations: plan checks 16 of 16 caught; rule paths 5 of 5 caught.

## One compiled model, from a small model (owner, 2026-12-03)

**What changed.** The core compiled twice: the T = 36 parity model, and W1 (T = 600, 5,000
units) on its own export. Each size had its own compiled package. Now there is one compiled
model per model structure:
* it is the parity model (36 months, the toy book, the designed trace sample), compiled with
  every range declared for 600 months (`compile_model(..., ranges_T=600)`;
  `bench/parity.py build DIR`);
* a large model of the same structure is exported only. `model.export.load(DIR,
  'core_model_cy')` loads the one compiled model (`$ALM_COMPILED`, default
  `~/alm_build/core1/small`) and binds DIR's inputs to it at load (`model.compile.bind` /
  `load_bound`): every Reference holding data, on every static Space, before anything is
  calculated -- horizon, books, templates, run specs, closes, strategies, settings;
* every W1 bench script runs unchanged on the export-only W1 folder; `rerun.sh` compiles once.

The idea and `bind` are ABS-3's (`absmodel/compile.py`). The generic part is now the core's
(`model/compile.py`), for ABS-3 and FW-1 to call. One addition: the registered strategies'
modules are pickled into the package by reference, so the compile records their import roots
(`strategy_paths` in `compile_stats.json`) and `load_bound` puts them on the path. This build's
stats were completed by hand, as the field came after the compile.

**Proof** (`results/compile_once/`):
* W1 on the small-compiled model with W1's inputs bound, against W1 exported, every month of
  600 (cash, value, collateral, units; liability values and key rates at every close):
  * runs 0-4: worst relative difference 0, bit-equal (`w1_bound.json`);
  * runs 11 and 12: bit-equal (`w1_bound_11_12.json`).
* No range was inferred from the trace (`undeclared: []`).
* A month beyond the declared ranges (610) raises: `IndexError: Path.Run.cash: argument index
  out of range. Expected t in [-1, 601)`.
* The parity model on the same package: live = exported, compiled within 9.1e-13 (unchanged).
* Binding takes 0.02 s. Runs 0-4 take 54 s compiled (bound) against 89 s exported.
* Before the build, the same bind on the old T = 36 package (ranges to 36) gave W1 run 0
  bit-equal over months 0-35, and month 46 raised the range error. Nothing in modelx-cython
  froze a Reference or baked in an array size; no reproducer was needed.

**The builds, one core each:**

| build | trace, s | translate, s | Cython, s | gcc, s | total, s | peak RSS, MB | generated C lines |
|---|---|---|---|---|---|---|---|
| W1 on its own export (f886184) | 265 | | | | 759 | 4,310 | 961,385 |
| parity model, ranges to 36 (f886184) | 163 | | | | 678 | 1,730 | 963,430 |
| **the one model**: parity, ranges to 600 | 152 | ~72 | 22 | 358 | 604 | 1,732 | 960,936 |

* Translate (modelx-cython's type analysis and code writing) is the total less the others.
* Cython and gcc were timed on a copy of the build: Cython + gcc 380 s, gcc alone on the
  existing C 358 s (`cython_gcc_split.txt`).
* **What dominates is fixed:** the generated C is 0.96M lines whatever the sample (W1's 600
  months and 5,000 units, or the 36-month toy book, within 0.2%). gcc on it is 358 s of the
  604, about 60%. By module: Liabilities (the product model) 369k lines, the model root 254k,
  Path 201k, Run 78k, sys 33k. This part goes to the platform work.
* The sample-dependent part is the trace: 152 s here against 265 s on W1's export.
* ABS-3 builds the extension modules in parallel (`build_ext --parallel`). The core does not
  yet; the largest module would bound it at about 40% of gcc's time.

**Speed of the bound model, and the rerun.**
* W1 run 0 on the small-compiled package (inputs bound) against W1's own compiled package,
  interleaved three times on one core, same library code: 13.28 / 15.47 / 16.58 s against
  14.45 / 16.04 / 15.66 s. Compiling from the small sample costs no speed.
* The spread between repeats (13-17 s) is the machine's this session. `rerun.sh --full`'s
  min of 7, 16.37 s, is within it.
* `rerun.sh --full` at `ec70688` passes every step with no compile in it: 33 min 46 s
  (`results/compile_once/rerun_ec70688.log`). The one compile is ~10 min, made once.

## Trial cost: S1-S4 (orchestrator, 2026-12-03)

FW-1 measured one Bermuda trial at W1 size at 9.0 s compiled, 7.2 s of it inside almcore. In a
funding solve the same path is projected 6-10 times with only the opening scaled. The measure
here is `bench/perf_trial.py`:
* the W1 export with two runs, on the one compiled model with W1's inputs bound;
* (a) run 15: W1's rule with haircuts on receipts (0.2%) and sale proceeds (1%) for every
  non-government rating;
* (b) run 16: the same with the opening scaled to 1.10 instead of 1.05, on the same path, after
  run 15. Its time is a trial's cost: the path's market and liabilities are already computed.

| | run 15 (a): run phase, s | run 16 (b, the trial): run phase, s | total, s (15 / 16) |
|---|---|---|---|
| HEAD 721f2d7 | 13.22 | 13.91 | 18.64 / 17.72 |
| S1 | 12.36 | 10.02 | 18.54 / 13.92 |
| S1 + S2 | 10.18 | 8.35 | 15.03 / 12.32 |
| S1 + S2 + S3 | **9.36** | **5.98** | 14.53 / 9.46 |

By function, run 16, seconds (calls; `results/perf/perf_*.json`):

| function | calls | HEAD | S1 | S1+S2 | S1+S2+S3 |
|---|---|---|---|---|---|
| portfoliolib.receipts_ccy | 12,379 | 3.064 | 0.414 | 0.377 | 0.348 |
| decision.unit_table | 1,049 | 2.617 | 2.349 | 1.273 | 1.052 |
| decision.expected_ladder | 3,245 | 2.006 | 1.823 | 1.626 | 1.435 |
| assetlib.values | 18,555 | 1.428 | 1.236 | 1.125 | 0.990 |
| assetlib.reprice (the pool) | 147 | 0.963 | 0.876 | 0.759 | **0** |
| mandate.decide | 49 | 0.832 | 0.728 | 0.701 | 0.613 |
| assetlib.value_risk | 1,019 | 0.357 | 0.315 | 0.311 | 0.287 |
| portfoliolib.mtm_by_netting | 34,028 | 0.200 | 0.179 | 0.164 | 0.158 |
| portfoliolib.trade_cash | 590 | 0.104 | 0.040 | 0.037 | 0.034 |

The same table for run 15 is in `perf_*.json`: receipts_ccy 2.56 -> 0.38, unit_table 2.15 ->
1.27. Timings within ~10% are noise between processes. Peak memory 2.1 GB, unchanged.

**What changed** (each step exact; W1 records bit-identical):
* **S1** (`6538c3b`): `receipts_ccy` and `trade_cash` found the cash legs a package's haircut
  applies to by a Python loop over packages and legs at every call. The entry arrays are now
  built once per book and the per-leg haircut is an indexed assignment / `add.at` in the
  loop's order. `test_haircut_legs_vectorised_equal_the_loops` (its mutation fails).
  * The haircut rate itself (`Run.haircut_rates`, with FW-1's schedule by holding period in
    f66e82b) is an input to these functions. f66e82b was not needed and not cherry-picked.
  * The other per-month callers: `mtm_by_netting` (34,000 calls, 0.16 s) and `apply` are
    already array operations; `funding_sale` ran once here.
* **S2** (`2fadcd1`): what a unit table needs of a book is cached on the book, as
  `attr_codes` / `deriv_type` already were: the package-leg entries, each derivative entry's
  nominal (fx applied per call), the half-spread by rating, the flows' leg index. Per decision
  only quantities, values, risk, ladders, carry and costs are computed.
  * What remains of `expected_ladder` depends on the date: the live flows and the floating
    coupons' forward projection.
* **S3** (this commit): the struck candidate pool of a decision month is a Path Cell,
  `Path.pool_struck(dm, key)`. `key` is an interned integer naming the three strike costs, so
  every run (or derived trial) on the path with the same costs reads one pool; other costs get
  their own. The pool is computed lazily and released with the path. `Decision.pool_struck`
  reads it, so Run and Decision are unchanged.
  * `test_decision_pool_shared_per_path`: the same object for two runs, another for other costs.
  * The pool Cells cost 2.19 s of run 16 before. `pool_struck` (1.60 s) is now shared; its
    values, risk and stress changes (0.59 s) are per decision (they depend on the run's stress
    and buffer settings) and cheap.
  * Supplied candidates (`flow_pool`, a Cell-modelled asset's rows per decision: the 'ad hoc'
    mode) are unchanged and per decision.

**Verification of the three** (`results/perf/verify/`, on the recompiled model):
* W1 trading, all 13 runs: every record, down to each decision's, identical to 721f2d7.
* W1 bound against exported over 600 months, runs 0-4, 11, 12: bit-equal. The exported side
  predates S3, so it is the unshared reference.
* Fingerprint against the ninth check's: 0 of 2,992 items differ.
* Parity model: live = exported, compiled within 9.1e-13.
* Tests: library 62, pure 26 + 1, model 154, live 5.
* The recompile with the Path Cell: 593 s (trace 155 s), 1.7 GB, no undeclared range.

**Not done, and why** (S3's second part):
* **Purchased cohorts.** A purchased cohort is a subset of the struck pool's rows. Its per-unit
  values could be read from a path-level table by (decision month, row): exact, because a
  package's value sums its own legs in the same order in any subset. Merged cohorts keep their
  rows' stable `(origin cohort, row)` ids, so a merged book could be served the same way.
  * But it pays only when several runs buy from the same pool. Valuing the whole pool every
    month to serve a subset costs more than valuing the subset when one run buys. And two
    trials with different openings buy different units of mostly the same rows, so values per
    unit, not per cohort, are what would be shared.
  * It needs a per-path value table keyed by month and row, read by `Run.val` / `Run.rval`
    for new cohorts. That changes Run's valuation Cells, so I stop here and describe it, as
    asked, rather than restructure.
* **Where the trial's remaining 6.0 s goes:** `expected_ladder` 1.4 s (cohort receipts at
  decisions, the pool's window), `unit_table` 1.1 s, `values` 1.0 s, `decide` 0.6 s,
  `receipts_ccy` 0.35 s; the rest is the Cells' own code.
  * The opening cohort's expected receipts and values at each decision are the same for every
    run on the path. Sharing them (`Run.shared(0)` already shares the opening's monthly
    economics) is the next step towards FW-1's 4.5 s.

## Tenth check of 721f2d7, C1, and FW-1's core commits

Order as directed: the tenth check's fixes (`da2b2e1`), C1 (`03979fd`), FW-1's three core
commits cherry-picked (`2f5c3f7` = f66e82b, `1a67c8e` = 7764c24, `c74a504` = 4d9c8d8). These sit
on top of the compile-once and S1-S3 commits (`64d3f36`, `6538c3b`, `2fadcd1`, `ec70688`).

**What INTERFACES.md changes** (stated for the sessions building on the core):
* Changed behaviour, each a plan that was taken and is now refused (`PlanError`):
  * an FX conversion not at the market's rate `fx[from] / fx[to]` (1e-12 relative), or at a
    cost rate other than the model's `fx_cost`;
  * a funding or reinvestment plan (also from a `fund()` / `reinvest()` override) whose cost
    is not the core's (1e-9 relative), or a reinvestment row outside its pool;
  * `plan_from_units` given vectors of the wrong length, non-finite or negative units, or a
    sale beyond the free units -- named by strategy, run and month;
  * a strategy class defined in `__main__`, at export or compile.
* Changed behaviour, not refused:
  * the post-plan buffer the model holds is the core's (`buffer_after_supplied` keeps a
    strategy's);
  * a sale of a whole holding within `plancheck.TOL` leaves no units;
  * on `shifted` paths each currency's cash rate follows its shifted curve (C1).
* Additive:
  * `plancheck.check_fx`, `check_cost`, `check_buy_rows`; `check_applied(..., fx=, fx_cost=)`;
    `helpers.core_sale_cost` / `core_buy_cost` / `check_fund`; `compile.check_importable`;
  * from FW-1: the haircut schedule (`HaircutRule.rate` a tuple, `period_months`,
    `Haircuts.clock`); `decision.empty_held`; `Run.decision(t)['inputs']`.
* Section 4a documents everything above, and the reviewer's twelve gaps.
* No signature of the strategy interface or of the five framework calls changed.

| # | Finding | Change | Test (each fails on its mutation: `mutate_plancheck_tenth.txt`, 25 of 25) |
|---|---|---|---|
| MAJOR-1(a) | FX rate and cost of a plan used as given (10x the market rate: +181,641) | checked where every plan is applied: the market's rate, the model's `fx_cost` | `test_fx_conversion_at_the_market_rate_and_cost[rate x10, no cost]` |
| MAJOR-1(b) | a `fund()` override's cost used as given (-5x: +61,946) | the core's cost, units x cash-part value x the base class's half-spread, checked at both call sites | `test_funding_plan_cost_is_the_cores` |
| MAJOR-1(c), m-5 | a `reinvest()` override's cost used as given (+172,867); row -1 failed deep in numpy | the core's cost; rows of the pool; the half-spreads handed to `reinvest()` are the core's | `test_reinvestment_plan_cost_and_rows_are_checked[cost, row -1]` |
| m-1 | `plan_from_units` silently dropped NaN, accepted a short vector, failed in numpy otherwise | lengths, finiteness, signs, free units checked; `Decision.plan` names strategy, run, month | `test_plan_from_units_checks_its_inputs[short, long, nan, sell short]` |
| m-2 | a whole holding x (1 + 0.9e-9) sold left -3.9e-4 units; two tolerances | one `plancheck.TOL`; `apply` snaps such a sale's residual to 0 | `test_whole_holding_sold_leaves_none` |
| m-3 | 'increases a holding', new-cohort units, `overlay_capped` untested | tests | `test_applied_checks_increase_and_new_cohort`, `test_overlay_capped_is_reported` (run 24, month 11, one round) |
| m-4 | a strategy's `buffer_after` (-1e12, NaN) trusted | the core's `post_buffer` of the plan | `test_post_plan_buffer_is_the_cores[-1e12, nan]` |
| m-6, 4a | docs | codes (GOV a rating and a sector); `live`; `eligible` on held units; cash a sale raises; `post_buffer` takes levels and why strategies iterate (the examples' 1e-3 margin); decision months; `fund` / `reinvest` signatures; `__main__` strategies refused; where `lex.rejected` is read; NaN and the `id_*` Cells (they return NaN in unvalued months by design, so the tests and replay are the NaN check; a non-finite number cannot enter through a plan) | `test_strategy_in_main_is_refused` |
| optional | `cut_effect` per key | not done | -- |

**The reviewer's +20.6** (FX at the market rate, zero cost). Re-measured on this code, path 1,
run 0, month 11: +14.52.
* The injected fields *replaced* the rule's own two conversions: 29,207 USD -> EUR and 1,693
  EUR -> USD, whose cost was 9.32.
* With less foreign cash left, the month-end sweep cost 2.98 instead of 8.17.
* (9.32 + 8.17) - 2.98 = 14.52, the value difference at month 11, which accrues to 14.56 by the
  end. The 20.6 at 7a45005 should be the same decomposition with that commit's amounts; I did
  not re-measure it there.

**C1.**
* `shifted` paths: the cash rate of each currency whose own discount curve is shifted is the
  base's forward one-month rate plus the change of the one-month rate at the node curve's short
  end. A zero shift adds nothing, so the base path is bit-identical.
* FX forwards remain those of the unshifted curves (documented; `fx='flat'` holds spot).
* Which results change: FW-1's nine-path results; none of the core's W1 runs (no shifted set;
  fingerprint below).

**FW-1's commits**, reviewed as my own:
* `7764c24` is generic and right: an empty held table instead of None; the column count
  explicit in the index and expression layers.
* `f66e82b` is the haircut schedule FW-1 needs. S1's vectorisation reads the rates whatever
  produced them, so FW-1's schedule works on this head.
* `4d9c8d8` is right (the funding after a decision read a released item and priced the pool
  again). Its cost is memory: every decision's inputs now stay alive in the cached
  `Run.decision(t)` until the path is released (measured below).
* `ec02c19` is not taken: S3's `Path.pool_struck(dm, key)` does the same. FW-1 reads
  `Decision.pool_struck / pool_values / pool_risk` as before (unchanged names); the
  path-level Cell is `Path.pool_struck(dm, mh.pool_key(swap_cost_bp_yr, fx_cost,
  xccy_cost_bp_yr))`.

**One more change of mine** (`66e9385`): `Run.plan(t)` takes the decision's inputs out of the
record when it reads them, so they are released with the month. 4d9c8d8 had kept every
decision's unit tables for the run's life: W1 peak RSS +40..117 MB.

**Rerun and verification.** `rerun.sh --full` at `c74a504`, before the memory fix
(`results/tenth_check/rerun_c74a504/`): every step passes in 34 min 27 s.
* Tests: library 64, pure 28 + 1, model 170, live 7.
* Parity model: compiled within 9.1e-13.
* W1 bound against exported over 600 months, runs 0-4, 11, 12: bit-equal.
* Tie-break: 0 of 196 differ; 0 months at seeds 7 / 13.
* Fingerprint against f886184's cycle: 0 of 2,992 items differ, so W1's inputs and C1 change
  nothing there.

W1 trading against 721f2d7:
* Runs 0, 2, 4, 5, 6, 9, 11 and 14 are identical in every field.
* Runs 7, 8, 10, 12 and 13 differ, from one cause: m-2's residual snap. With it disabled,
  run 10 is identical to 721f2d7.
  * A whole-holding sale that left about 1e-14 units now leaves none, so the first difference
    is at about 1e-15 relative (run 7 at month 299, run 8 at month 71, run 13 at month 131).
  * Runs 10 and 12 end within 7e-12 relative.
  * The optimiser's near-ties amplify it in the LP runs with monthly reinvestment: run 13's
    trading cost 8,513.63 -> 8,512.08 (-0.02%), turnover 12.316% -> 12.319%; runs 7 and 8 end
    within 1e-14 in totals.
  * Identities and replay hold: the suites, and W1 bound = exported.

At `66e9385`, after the recompile (`results/tenth_check/verify_66e9385/`):
* W1 trading identical to c74a504 on all 13 runs: the memory fix changes no result.
* Peak RSS: run 0 1,798 MB (1,776 before 4d9c8d8, 1,845 with the inputs held); run 2
  1,816 MB (1,792 / 1,909).
* Model and live tests pass. The compile: 576 s, no undeclared range.

**The trial's agreed number** (`bench/perf_trial.py`, run 16, one core, min of 3; this session's
machine varies 15-30% between repeats):
* 9.84 s in total: run phase 6.14 s, plus 3.70 s reading back the 600 month rows (each
  values the book).
* Inside the run phase (exclusive times, `runlib` no longer counting a nested call twice):
  expected_ladder 1.47, values 0.97, decide 0.61, unit_table 0.61, receipts_ccy 0.35,
  value_risk 0.29, mtm_by_netting 0.15, apply 0.09, take 0.07, trade_cash 0.03. That is 4.67 s
  in the library; the Cells and the rest take 1.48 s.

## Milestone 1 head: ABS-3's supplied-rows changes, the user-strategy example (owner: deliver milestone 1 and stop)

On top of 92a64b5:
* `56d4e5c` takes ABS-3's five changes to the supplied-rows contract as written
  (`git diff b7fbf16 832a6df -- devnotes/alm/core`); reviewed:
  * `assetlib.dated_book`: a LegBook of dated fixed flows from arrays;
  * `FlowBook.last`: a stated maturity, else the last realised receipt as before;
  * `FlowBook.expected_last`: a supplied row's tenor as of the node, from E, read by
    `unit_table` and `saa.bucket_keys`;
  * `flowbook.restate` and `Run.opening`'s `resupplied`: a carried FlowBook whose rows have a
    `supply_key` is re-supplied by the path's `Supplier.resupply`, keeping ids and price
    paid. The core's own supplier rows have no `supply_key`, so the core never calls it.
  * A missing K at a decision node raises `LabelError`.
  * `tests/test_supplier_contract.py` (6) passes. All are additive for FW-1 and ABS-3. ABS-3
    need change nothing; FW-1 reads none of them.
* `b9890e1`:
  * `examples/user_strategy.py`: a user's `LadderStrategy` written against section 4a only,
    run against the core's rule on a small live model in ~30 s;
  * `bench/runlib`: the exclusive timing plus FW-1's `ba5c2e1` API (`OUTER`,
    `package_seconds()`, `reset()`; the same fix, not cherry-picked);
  * `STRUCTURAL-DESIGN.md`: the design note, kept for later. Milestone II is not authorised;
    there is no structural code.

**Record** (`results/tenth_check/trim_b9890e1/`, after a recompile: 559 s, no undeclared range):
* Tests: library 70 (incl. the supplier contract), pure 28 + 1, model 170, live 7.
* Parity model: live = exported, compiled within 9.1e-13.
* W1 bound against exported over 600 months, runs 0-4: bit-equal.
* Fingerprint against f886184's cycle: 0 of 2,992 items differ.
* W1 trading:
  * identical to 66e9385 on all 13 runs: ABS-3's changes and the example change nothing on W1;
  * against 721f2d7, runs 7, 8, 10, 12 and 13 differ, from one cause only: the tenth check's
    m-2 residual snap (bisected: run 10 without it is identical to 721f2d7; details in the
    section above).
  * Every other change of this milestone is bit-neutral on W1: MAJOR-1's checks, the core's
    buffer_after, plan_from_units' checks, C1 (W1 has no shifted set), FW-1's three commits
    and the memory fix, ABS-3's five.

**On top of f666b14** (the orchestrator's review of ABS-3's change 3 and two defects ABS-3 found):
* **M1, the tenor of a supplied row** was E's last nonzero month, truncated at the horizon:
  a 20-year tranche looked like a 4-year one in a 48-month run. Now:
  * the supplier states it: `FlowBook(..., L=L[row, node])`, the model month of the last
    expected receipt as of the node (NaN where not stated). It is carried by `take`, `with_*`
    and `concat` (padded with NaN);
  * the fallback from E ignores receipts below 1e-12 of the row's largest (`E_RTOL`; m2);
  * `test_flowbook_tenor_stated_by_the_supplier_is_independent_of_the_horizon`: the same row
    at T = 48 and T = 120 has tenor 234 with `L`; the fallback gives 47 / 119 without it.
* **Compiled `Decision.new_flow_cohort`** was typed from its int 0: no trace run bought a
  supplied row, so a compiled decision that bought one raised. Trace runs 913 (LP) and 914
  (rule) now buy the supplier's rows, with flow candidates on and offers at 11 and 23 for
  them only. The sample checks that a row was bought.
  * `tests/test_compiled_flow.py` exports two such runs and compares the bound compiled model
    with the exported one: cash, value and units bought.
  * On the old package it fails (`Supplier.candidates` typed int); on the recompiled one it
    passes.
  * Found on the way: an item space created before a base-space Reference changes keeps the old
    Reference. The sample re-creates `Path[0]` around the block, the same work-around as the
    FX test.
* **An LP decision with no eligible candidate** (ABS-3's `bench/repro_lp_no_eligible.py`)
  already returns a no-trade plan on this head (fixed by FW-1's `7764c24`).
  `tests/test_live.py::test_lp_decision_with_no_eligible_candidate` keeps it so.
* **Build naming** (ABS-3's 41c3a53 issue): the compiled almcore copy is links made at build
  time, so a module added to the source since (plancheck.py) was missing from it.
  `almcore_path.setup()` now refuses a copy that misses a source module or whose kernel source
  changed since the build, and names them.

**Record** of `ac6363e` (`results/tenth_check/trim_ac6363e/`, after a recompile: 655 s, no
undeclared range): tests library 71, pure 28 + 1, model 170, live 8, compiled flow 1; parity
model live = exported, compiled within 9.1e-13; W1 bound = exported over 600 months; W1
trading identical to b9890e1 and 66e9385 on all 13 runs (the five m-2 differences against
721f2d7 as before); fingerprint 0 of 2,992 items differ.

**Open minors** (not blocking):
* an extinguished tranche keeps its units until the legal final (m1 of the 11th check; its
  value and receipts are zero, so only the unit count shows it);
* `cut_effect` per key (optional, tenth check);
* FW-1's hooks: extra declared collect outputs without redeclaring `Path.set_collect`, a
  compile hook for a framework's Spaces / spec / trace sample, a public way to set collect
  workers;
* keeping the path-shared opening cohort out of merging (S3; part of the structural design);
* a proper accessor for `plan(t).sell_units` (FW-1's reach-in);
* FW-1's funding-heavy trace twin for the core's compile sample (its 20 unvisited Cells).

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

**W1 compiled** (total s, min / median; 30e0f88, 28867b9, faaac4e, dbcb245, now = 6265d8b):

| Run | 30e0f88 | 28867b9 | faaac4e | dbcb245 | Now | Run / report phase now | Live median / created now | Cohorts max |
|---|---|---|---|---|---|---|---|---|
| 0 rule, all (7 repeats) | 11.26 / 12.78 | 10.50 / 10.58 | 7.97 / 8.69 | 11.63 / 12.47 | 11.85 / 12.71 | 8.18 / 1.81 | 5,183 / 9,804 | 31 |
| 1 rule, selective (base held) | 9.10 / 10.02 | 8.91 | 7.77 | 8.33 | 10.10 | 8.05 / 0.42 | 5,183 / 9,804 | 31 |
| 2 LP | 10.68 | 52.28 | 8.13 | 10.62 | 15.93 | 13.51 (unit tables 3.09, ladders 2.35, LP 2.17) / 0.81 | 771 / 10,251 | 31 |
| 3 rule, merged at decisions | 15.47 | 14.86 | 11.90 | 16.78 | 18.21 | 13.74 / 2.86 | 5,183 / 9,804 | 1 |
| 4 LP + monthly reinvestment, merged > 12 | — | 40.64 | 10.64 | 14.31 | 16.92 | 14.71 (ladders 4.63) / 0.66 | 975 / 9,891 | 12 |

Now (fourth review): the LP run is 5 s slower -- the unit tables price each derivative's
bid-offer on its remaining flows (m2; 3.09 s against 1.11 s, after vectorising: the first
loop took 5.71 s) and the funding passes re-measure the requirement (m1); the reinvesting run
projects 24 months of receipts instead of 12 for the reserve to the next decision (M2;
ladders 4.63 s against 2.40 s). Identities hold to 1.2e-10 (cash) and 3.2e-9 (value) on
1.26e6 in every W1 run. Raw output: `results/fourth_review/` (`results/third_review/` the
previous cycle).

**Compilation** (owner: a small representative trace sample; ranges declared):

| Model | Trace sample | Trace | Trace + compile | Peak RSS | Generated C | Undeclared ranges |
|---|---|---|---|---|---|---|
| T = 36, before | every month of 4 runs | — | 1,018-1,037 s | 3.0 GB | 1.24 M lines | not checked |
| T = 36, after | designed (13 trace runs, 6 policies) | 192 s | 689 s | 1.7 GB | 0.94 M | none |
| T = 36, now | designed | 130 s | 504 s | 1.7 GB | — | none |
| T = 36, dbcb245 | designed | 132 s | 517 s | 1.7 GB | — | none |
| T = 36, 6265d8b | designed | 155 s | 606 s | 1.7 GB | — | none |
| W1, before | 72 months of runs 0, 1, 3 (600 killed at ~6 GB) | — | 1,051 s | ~6 GB | 1.17 M | `d` missed (run 3 failed) |
| W1, after | designed | 318 s | 813 s | 4.2 GB | 0.94 M | none |
| W1, now | designed | 224 s | 611 s | 4.2 GB | — | none |
| W1, dbcb245 (runs 0-8) | designed | 232 s | 623 s | 4.2 GB | — | none |
| W1, 6265d8b (runs 0-12) | designed | 242 s | 685 s | 4.3 GB | — | none |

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
774 MB, 16 paths 777 MB (flat; 30e0f88 kept every path's markets and liabilities).

**Scenarios in parallel** (3.14t, GIL off, exported W1-size model, annuity liabilities, 4
paths, identical checksums): 1 worker 26.1 s, 4 workers 11.4 s (2.29×; 2.90× on 28867b9 with
1 worker at 34.2 s — the serial part shrank, the parallel one did not; dbcb245: 31.9 s / 12.3 s,
2.59×; 6265d8b: 43.2 s / 14.6 s, 2.96×).
**Cohorts** (240 monthly decisions, identical end values; 6265d8b): no merging 23.7 s (240
cohorts), at every decision 16.3 s, above 12 **9.5 s**, above 48 11.2 s (dbcb245: 17.9 / 13.3 /
6.6 / 8.6 -- monthly decisions price derivatives' bid-offer on their flows every month): merging above 12 is the default.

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

None open. The strategy questions are closed as settings (owner, 2026-12-03: "Don't spend time
on fine tuning investment strategies. The objective is to have a prototype which is flexible
enough to implement different strategies."):
* relaxed decisions, `relaxed_purchase_gains` 'count' (default) or 'clip';
* the reinvestment source: 'hybrid', now the default; 'saa'; 'decision', not recommended;
* the reinvestment target: 'next_decision' (default), 'at_next_decision', 'current';
* forced sales at decisions: policy B as built.

Earlier answers by recommendation stand: LP pro-rata sales and the tenor-spread limit (off), the
SAA over offered buckets (on), liability closes declared at build, pruning the product model at
the platform milestone. A new strategy is written against INTERFACES.md §4a.
