# FW-1 follow-up: valuation shared across trials, decision levels, compile from a small model

> **Superseded in part (orchestrator / owner, 2026-12-03, after this was written):**
> * The two core commits of §2 (`4d9c8d8`, `ec02c19`) are **reverted** (`ac22238`): the core's
>   speed-ups (pool sharing, receipts, unit-table caching) are CORE-1's work. The numbers of §2,
>   §4 and §5 measured with them stand as a record of what the sharing gave, not as this
>   branch's state.
> * The 'no decisions' level (level 3) and the replayed level (level 2) are **dropped** by the
>   owner and removed from the code (`no_decisions`, `levels`, key 3).
> * The optimiser ('exact') is the default inner strategy; tables lead with it.
> * Profiled shares in §1 / §4 sum package calls per function; the corrected outermost-only
>   split is in REPORT (review m7: 72–76% of a later trial in the package).

The orchestrator's three requests of 2026-12-03 (owner: instrument valuation not repeated per
trial; candidate modes × decision levels; compile on a small model with declared ranges).
Raw outputs: `results/w1/profile_trial*.json`, `results/w1_after/`, `results/w1/bind_check.json`.

## 1. Where a W1 trial's time goes (before)

cProfile of a later trial on a warm path (exported W1, path 2004; profiled times are ~1.7x the
real ones), the time of each library call attributed to the Cell that makes it
(`bench/profile_trial.py`):

| per trial (s, profiled) | rule | LP (exact) |
|---|---|---|
| pool pricing (`struck_pool`: template repriced to par, derivatives struck) | 4.31 | 2.70 |
| pool values / risk | 0.12 | 0.10 |
| candidate unit table | 0.88 | 0.54 |
| held unit tables | 1.71 | 1.47 |
| strategy call (`decide`; the LP's HiGHS time is in "rest") | 0.86 | — |
| funding rule (`strategy.fund`) | 3.77 | 1.69 |
| receipts (`receipts_ccy`, by month and cohort, with haircuts) | 3.50 | 5.07 |
| purchased-cohort valuation (`Run.val / rval / dval`) | 0.02 | 0.25 |
| haircuts, trades applied, merging | 0.47 | 1.31 |
| rest (Cells, modelx dispatch, the LP) | 0.51 | 3.45 |
| **trial** | **16.2** | **16.6** |

* **Purchased-cohort valuation is not where the time goes**: with selective valuation (the
  trials' setting) cash instruments are valued only in sale months and at decisions — 0.02–0.25
  s a trial. A per-path cache of purchased rows' values (template × strike month, lazily by
  row, cohorts as views) would save at most that; it is designed below, not built.
* **The pool is**: priced at every decision of every trial, and — a core defect — priced
  **twice** where the decision left a funding need: `Run.plan` read `Decision[t].inputs()`
  after `Run.decision` had released the item (90 pricings for 49 decisions).
* **Liabilities are read, never recomputed**: 0 liability formula calls in a later trial;
  trials read only `Path.liab_payment / liab_value / liab_kr / liab_ladder`.
* Trials per path: rule 6–10 (75 for nine paths), LP 6–9 (69).

## 2. Core changes (generic; separate commits; failing-before tests; bit-identical)

| Commit | Change | Cells touched | Test (fails before) |
|---|---|---|---|
| `4d9c8d8` | `Run.decision` returns the inputs it computed in any case; `Run.plan` reads them | `Run.decision`, `Run.plan` | `test_decision_inputs_not_recomputed`: 5 pricings for 4 decisions → 4 |
| `ec02c19` | the pool priced once per (path, month, costs): `Path.pool_struck_at / pool_values_at / pool_risk_at`; the Decision's pool Cells read them | `Decision.pool_struck`, `pool_values`, `pool_risk`, new `Decision.pool_costs`; Path +3 | `test_pool_priced_once_per_path`: 6 pricings → 4; each run equal to itself priced alone |

**What the pool depends on** (hence the cache key): the month's template, the path's market
at the month, and the run's bid-offer settings `swap_cost_bp_yr`, `fx_cost`,
`xccy_cost_bp_yr` — nothing of a run's state. Cohort merging, selective valuation and the
trials' release are untouched: a purchase is still `take(pool, rows)` into the run's own
cohort; the shared pool lives in the path item and is released with it (max worker RSS
2,292–2,391 MB before, 2,342–2,550 MB after: the 49 shared pools of the paths a worker holds).

**Equality**: core suite 190 passed; FW-1 small fixture (27 solves, live) every trial and
residual equal before / after each commit; W1: every trial history of the nine-path rule solve
identical to the four solves before the changes (`bench/order.py repeats`), BEL bit-equal for
every inner strategy; the W1 trial digest of path 2000 at b0 unchanged (`6f920ef05e800359`).
Trial-order independence holds as before (histories identical across worker positions).

## 3. Compile from a small model, W1 bound at load (owner's direction)

ABS-3's approach, used locally until the core's `model/compile.py` has it
(`frameworks/bermuda/compile.py`: `compile_model(..., ranges_T=600)`, `bind(target, source)`):
the model traced is T = 48, the core's 18-unit book, 2-issuer templates, the four trial
configurations; ranges declared for T = 600. **Trace 150 s, trace + compile 700 s, peak RSS
1.6 GB, no range inferred** (the W1-size compile: 185 s / 747 s / 3.0 GB). W1's inputs bound
at load: 234 References, 0.35 s. **The bound large case equals the exported one**: five W1
trials (rule, exact, fast, no decisions; feasible and infeasible) bit-equal field by field
including every month's cash (`bench/bind_check.py`, `results/w1/bind_check.json`).
Trial Cells the small trace did not visit: 23, among them the funding rule's `books`, `vals`,
`sale_haircuts` (the small book's trials never sold between decisions); they run, untyped,
and the results are bit-equal — a funding-heavy trace trial should be added.

## 4. The nine paths after (bound compiled model, 4 workers; `results/w1_after/`)

| inner (decision level) | wall 4 workers (s) | before (s) | 1 worker (s) | trials | BEL | vs full rule | max worker RSS (MB) |
|---|---|---|---|---|---|---|---|
| rule (level 1) | **180.7** (median 187.9) | 226.5 | 566.2 (730.9) | 75 | 631,476.9921 | — | 2,511 |
| LP exact (level 1) | **171.9** | 209.0 | — | 69 | 562,704.5637 | −10.9% | 2,533 |
| LP fast (level 1) | **176.6** | 215.1 | — | 69 | 562,704.5637 | −10.9% | 2,342 |
| no decisions (level 3) | **86.4** | — | — | 48 | 594,182.0182 | −5.9% | 1,960 |

The two-minute hypothesis still fails for the full strategies (−20%, −18%, −18%); it holds for
level 3. Per trial now (profiled, rule): decisions 2.5 s (candidate table 0.31, held tables
1.21, the rule 0.98) of 12.1 — 21%; the monthly recursion 79% (receipts 4.1, funding rule 4.5).

## 5. Candidate modes and decision levels (the owner's matrix)

| | level 1: full strategy | level 2: replay a reference run | level 3: no decisions |
|---|---|---|---|
| **ad hoc pool** (struck at each decision on the path's market) | rule 631,476.99 / 180.7 s; LP 562,704.56 / 171.9 s | not built | 594,182.02 / 86.4 s |
| **predefined pool** (template × strike month, per path) | **identical to ad hoc, bit for bit**: in this core the ad hoc pool already depends only on the path, the month and the bid-offer settings, so `ec02c19` *is* the predefined mode; no separate setting | — | (no pool) |

* **When the two modes differ**: only if a candidate were struck on run-dependent state (e.g.
  a strike at the run's own portfolio yield, or a supplier whose offer depends on holdings).
  Nothing in the core does; the test shows runs sharing the pool equal runs pricing their own.
* **Level 2 (not built; design)**: a framework strategy kind 'replay' (registered through
  `build_model(strategies=)`): one reference run per path at b0 with the full strategy
  records, per decision month, the purchase mix as weights over the pool's stable row ids and
  its sales as shares of each held group; a trial at b invests its own cash above the floor in
  those weights (rows absent from the pool skipped, weights renormalised, the mandate's limits
  as clips) and sells by the funding rule — feasible whatever the trial's assets, since it
  never sells what it does not hold. Iteration: re-run the reference at the solved b* and
  re-solve until b* moves less than xtol. Expected cost: between level 3 (86 s) and level 1
  (~175 s); the decision share of a trial is ~21% (rule), and the LP's HiGHS time is avoided.

## 6. What is left, and the restructuring it would need

* **Purchased rows' values per path** (template × strike month, lazily by row; cohorts as
  (template, rows, units) views; merged cohorts looked up through `pk_origin`): saves ≤ 0.25 s a
  trial under selective valuation — not worth the restructuring of `Run.val / dval / rval /
  cohort_R / merged` it needs; it would matter under `valuation='all'`.
* **The rest is trial-specific** (receipts × quantities by month, the funding rule, the held
  tables): faster only by making those functions cheaper (`receipts_ccy` is called per cohort
  per month; vectorising it over cohorts is a core efficiency item) or by fewer trials.
