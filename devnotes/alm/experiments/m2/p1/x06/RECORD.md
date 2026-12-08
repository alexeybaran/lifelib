# X6 (task) = PLAN-M2 X10: fixed-proportion rebalancing on the step

| | |
|---|---|
| Plan reference | hypothesis H7, PLAN-M2 experiment X10 (this task's X6; PLAN-M2's X6 is checkpoint/restart, here X15), component "rebalancing"; X1 budget line "fixed-proportions decisions 0.05 s" |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2`; Milestone I build `/root/alm_build/core1` |
| State | done: partial pass (own arithmetic under 1 ms; with the library's plan conversion 1.6 ms median; plan checks pass; floor gap only where buying nothing cannot close it) |

## Question
H7: fixed proportions is closed form and negligible in cost: under 1 ms per decision at W1
size, passing the existing plan checks. What does a user write for it on the step?

## Pass condition (fixed before running)
- The strategy's decision under 1 ms per decision at W1 size (run 0's path: about 5,000
  held rows, 1,006 candidates), all 49 decisions; the whole decision month reported beside.
- Every plan passes portfoliolib's checks (`take_plan` in the decision; `check_applied` in
  the step); the floor contract's gap reported.
- What the user writes: lines of the decision (no plan fields written by hand).

## Setup
- `m2/fixedprop.py: FixedProportions` (a `RuleStrategy` with its own `decide`): shares by
  rating group of the investable value (cash instruments held + liquidity above floor and
  buffer), fixed at the first decision (or given); overweight groups sell pro rata over
  their held rows (free units); underweight groups buy pro rata in value over the group's
  eligible cash candidates; derivatives held are left alone; units turned into a plan by
  `portfoliolib.decision.plan_from_units`. Funding between decisions is the run's own.
- `fixed_run.py RUN fixed|rule [--time]`: W1 run 0's path in strategy mode
  (`decide.Deciding`: decision inputs, the strategy's decide, plan checks, funding after the
  decision); timed under quiet-run, `taskset -c 3`, contexts and pools built before the clock.
- Timed: 3 processes each for `fixed` and `rule` (the run's own Milestone I rule, for scale),
  alternating; min (median). Functional run (also under the lock) splits the strategy's
  `decide` into its own arithmetic and the library calls it makes (`plan_from_units`, which
  includes the floor check `liquidity_after`; `post_buffer` of the held book; `liquidity`).

## Results
### 1. What the user writes
`FixedProportions.decide`: 28 lines (`m2/fixedprop.py`), no TradePlan field written by hand:
group values by rating code (bincount), the target shares, pro-rata sale fractions for
overweight groups, pro-rata purchase units over each underweight group's eligible cash
candidates, then `plan_from_units`; a 5-pass loop scales purchases down until the plan meets
the floor contract (their own buffer and bid-offer count). Shares at the first decision (month
11) by group: 0.443 / 0 / 0.081 / 0.353 / 0.124 (codes 0-4); held at month 587: 0.445 / 0 /
0.080 / 0.351 / 0.123 (`results/0_fixed.json`, `held` per decision).

### 2. Cost per decision (`results/timing.jsonl`; W1 run 0's path, 49 decisions, 1,006 candidates)

| | fixed | rule (for scale) |
|---|---|---|
| `decide` per decision, ms: median of the run | **1.59 (1.62)** | 11.7 (13.2) |
| `decide` per decision, ms: min / max of the run | 0.76 / 10.4 | 9.1 / 19.6 |
| `decide`, whole run, s | 0.107 (0.109) | 0.600 (0.659) |
| Decision months as a whole (inputs + decide + checks + new cohort), s | 7.36 (7.62) | 4.90 (5.40) |
| Kernel time, s | 2.45 (2.55) | 1.56 (1.74) |
| Monthly loop, s | 10.25 (10.63) | 6.78 (7.52) |
| Rows held at a decision: median / max (functional) | 23,684 / 29,520 | 5,430 / 9,343 |

Split of `decide` (functional run under the lock, `parts_ms` per decision):

| | first decision (5,000 rows held) | median of 49 | decisions with sales (6) |
|---|---|---|---|
| total | 1.02 ms | 2.02 ms | `plan_from_units` alone 7.9 ms median |
| the user's arithmetic | **0.20 ms** | **0.54 ms** | |
| `plan_from_units` (incl. floor check) | 0.60 ms | 1.08 ms | |
| `post_buffer` of the held book | 0.23 ms | 0.33 ms | |

- **H7 holds for the strategy's own work** (0.2 ms at W1 size, 0.5 ms median as the book
  grows) and **fails narrowly for the decision as called** (1.0 ms at W1 size, 1.6 ms median
  timed): the library's plan conversion and floor check cost 2-4x the arithmetic, and 8 ms when
  there are sales (`post_units` builds a Python dictionary over every held row to place the
  sales; `decision.py` 653-665). Against the X1 budget line (0.05 s a run) the run's `decide`
  is 0.11 s; against the rule's `decide` it is 5.6x cheaper.
- **The decision is not what costs**: the fixed-proportions run is 3.5 s slower than the rule
  run, because by C1's definition (reinvest pro rata over each group's current candidates) it
  buys every eligible candidate (984 of 1,006) at every decision, and the book grows to 24-30k
  rows (rule: 5-9k). Kernel time and decision-month time (inputs built over the held book, new
  cohort of 984 rows) follow the rows. Not split further.

### 3. Plan checks and the floor contract (`results/0_fixed.json`, `results/0_fixed_v1.json`)
- Every plan passed `take_plan` (in `decide.Deciding`) and `check_applied` (in the step): the
  run completed 600 months with 49 decisions and no PlanError.
- Floor gap after the plan: 0 in 43 decisions; 1 decision with a residual above 1e-12 but below
  1 (month 47, after 5 passes); **5 decisions (months 23, 59, 71, 83, 119) with a gap of 2.2k-
  636k** where the plan buys nothing and sells only the rebalancing excess: the held book's own
  buffer already exceeds liquidity before the plan. A fixed-proportions decision as defined
  does not sell to meet the floor; the run's funding after the decision does (as for any
  strategy). Whether fixed proportions should sell to the floor itself is a definition question
  (below).
- First version (`0_fixed_v1.json`): spare cash taken as liquidity - floor - the fixed `buffer`
  (0 here) and no purchase scaling: gap in 48 of 49 decisions (up to 639k), the funding sale
  then undid part of each purchase. Fixed by counting the held book's buffer and scaling
  purchases (above); this is the floor contract, not tuning.

## Result against the pass condition
- Under 1 ms per decision at W1 size: **pass for the strategy's arithmetic (0.20 ms), fail by
  0.02 ms for the call with plan conversion (1.02 ms) at 5,000 rows**, 1.6 ms median over the
  run as the book grows, up to 10 ms at decisions with sales.
- Existing plan checks: pass (49 of 49).
- Floor gap reported: 5 decisions where only selling could close it.

## What this means
- Fixed proportions is cheap to write (28 lines, no plan fields) and cheap to decide; the
  remaining cost per decision is in `portfoliolib.decision.plan_from_units`/`post_units`
  (Python dictionary over held rows) and is the same for any strategy that uses them.
- Its effect on run time is the book it builds: pro-rata purchases over all candidates mean
  one row per candidate per decision. Lot merging (PLAN component "portfolio actions") is what
  would bound it; the step merges as Milestone I does, and rows still grew here (whether its
  merge rule applies to these purchases was not checked).

## Proposals for the plan (not edited)
- H7: state whether "per decision" includes the plan conversion and floor check; if so,
  vectorise `post_units`' placement of sales (a searchsorted on (cohort, row) instead of a
  dictionary) in portfoliolib.
- C1 / X10 definition: say whether fixed proportions sells to meet the floor + buffer when its
  rebalancing leaves a gap, or leaves it to the run's funding (here: the latter), and whether
  purchases go to all of a group's candidates or a chosen subset (rows grow ~1,000 per decision).

## Not done, limits
- Run 0's path only; no weights given (`fp_weights`): shares of the first decision's book.
- The decision-month and kernel time differences were not split by cause beyond rows held.
- No purchases at maturity between decisions and no limits (worker B's X10).
- `final_value` in the JSON is month-599 reporting cash, not portfolio value (fixed 38.3k,
  rule 86.8k): not a comparison of strategies.

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x06
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python fixed_run.py 0 fixed   # functional + split
    /root/.venv-alm/bin/python fixed_run.py 0 rule
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python fixed_run.py 0 {fixed|rule} --time
