# F4 Fixed proportions that sells and buys, at array level, with a bounded book

| | |
|---|---|
| Plan reference | X06 follow-up (H7; owner's direction of 2026-12-08: sells as well as buys, cash at the floor, negligible cost, scaling, no book growth); X17 (vi) lots |
| Worker, dates | A3, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I core read, not edited |
| State | done: identities hold (0 / 1e-15); decision 1.05 ms (row part 50-60 ns per row); loop 1.22 s vs rule 8.28 s; rows bounded (max 5,044, 46 at the end) |

> Later change (F8, `p1/f8/RECORD.md`): pro-rata funding became the default of every policy
> (`fixedprop2.prorata_funding`) and sells every package with cash legs, including packages
> with a derivative leg (settled through margin), so `results/check_0.json` now shows 60 funding
> months (58 above). Decisions and their identities are unchanged.

## Question
The owner's definition: after each decision the book is at target proportions (market value
per class) with cash at the floor; within a class, trades are pro rata to current holdings;
sells as well as buys; no Python loop or dictionary over held rows; top up what is held and add
a new issue only where a class has nothing at the wanted tenor. What it costs per decision
(split, scaling with held rows and candidates), how the book grows, and the loop time against
the rule run.

## Pass condition (fixed before running)
- Identities on every month of run 0's path (600 months): cash roll-forward, units
  roll-forward, book value at price paid (average-cost lots), trade cash = -(value traded) -
  cost; class shares after each decision = target (difference < 1e-9); liquidity after each
  decision and funding month >= floor (the gap is reported); sales pass
  `portfoliolib.check_applied`; the step's existing identity checks still pass (runs 0, 2).
- Cost: linear in held rows; ns per row reported. Rows: bounded (no growth with decisions
  beyond one new issue per class per decision).

## Setup
- **Code (m2/).** `m2/fixedprop2.py`:
  - `rebalance` is the user's arithmetic: arrays in, arrays out, 24 code lines.
    - Class values are H_k = bincount.
    - X = L - F - costs is iterated 4 times. x_k = w_k (H + X) - H_k, capped by the free value.
    - One factor applies per class, f_k = 1 + x_k / H_k.
    - The new issue for a class is the candidate whose life is nearest its tenor (one lexsort).
  - `FixedProportions2.plan` is the strategy slot glue (70 lines; loops over cohorts, never rows).
  - `FixedProportions2.funding` is the between-decision sale (27 lines): every tradeable row is
    scaled by one factor, so proportions are kept.
  - `ArrayPlan`, `apply_array_plan` and `check_array_plan` are the array-level trade application
    and checks (54 lines): `portfoliolib.trade_cash` per cohort, then vectorised checks of
    no sale beyond free units, buys only into held long cash rows, and finite values.
  - `step._apply_plan` dispatches `ArrayPlan` to it (3 lines).
  - `post_units` and `plan_from_units` (X06) are bypassed, not used.
- **Choices**
  - Classes are the ratings of cash packages (packages with a derivative leg are not traded).
  - Weights are value shares at the first decision.
  - Wanted tenor is the value-weighted remaining life per class at the first decision (176-182
    months on run 0's path), with tolerance 12 months.
  - Costs are the half-spread by rating on the value traded (the run's `bond_half_spread`).
  - The cash target is `mh.liquidity` after trades = `M.cash_floor`. The run's cashflow
    buffer is ignored (fixed proportions holds no buffer).
  - Lots: a top-up enters the existing row at average cost (X17 (vi)); a new issue is a new
    cohort.
- **Funding between decisions.** Cash at the floor means most months between decisions need
  funding.
  - With the run's Milestone I funding rule this happens 60 times at about 43 ms each (2.56 s a
    run; `fixed-m1fund` rows below).
  - The policy therefore funds by its own pro-rata sale (`funding`, 58 months). This is the
    owner's "sell pro rata ... when cash is needed".
- **Path and harness.** W1 run 0's path, strategy mode, A2's step (`run_loop`). Hosts:
  - `m1`: Milestone I kernel entry, every row of a cohort valued, i.e. rows as today, (a).
  - `py`: F2's native entry, zero-unit rows skipped, (b).
- **Scaling (`fp_run.py scale`).**
  - Held books are N = 1k/5k/20k/50k rows drawn from run 0's opening cash rows, in cohorts of
    5,000.
  - Candidates are K = 100/1k/10k rows drawn from the month-11 pool.
  - Each timing is the second decision of a fresh strategy, with two classes' tenors moved so
    that they buy new issues. The code is the strategy's own `plan` plus `apply_array_plan`.
  - Medians of 15 runs.
- Timings run under `quiet-run`, `taskset -c 3`, 3 repeats, medians.

## Results
### 1. Identities (`results/check_0.json`; 49 decisions, 58 funding months)
| identity | worst |
|---|---|
| cash roll-forward (rel. value) | 0.0 |
| units roll-forward (abs.) | 0.0 |
| book value at price paid, average-cost lots (rel.) | 2.0e-16 |
| trade cash = -(value traded) - cost (rel. traded) | 1.7e-15 |
| class shares after decision vs target | 6.7e-16 |
| liquidity after decision vs floor (rel. floor) | +0.0065 (first decision; median +0.0012); never below |
| liquidity after funding month vs floor (rel. floor) | +6e-6 ... +0.0024; never below |
| sales through `portfoliolib.check_applied` | pass (all months) |
| step identity checks (`f2/native_run.py check`: 0 strategy m1, 2 strategy m1, 0 replay py) | 0 differences, 0 plan / cohort mismatches |

The floor gap is positive: liquidity ends slightly above the floor. It comes from the FX
sweep cost, which is allowed for only approximately (`fx_cost` x |X|). At the first decision
the gap is 147 on a 491k purchase (3e-4 of the trade).

### 2. Cost per decision (`results/timing_summary.json`, `fixed/m1`; run 0's path, about 5,000 → 50 rows held)
| part | ms per decision |
|---|---|
| strategy arithmetic: gather arrays per cohort | 0.22 |
| strategy arithmetic: `rebalance` + unit changes per cohort | 0.31 |
| new issue pricing (`take` + `values` of 2-4 candidates) | 0.21 |
| checks (`check_array_plan`) | 0.07 |
| trade application: `apply_array_plan` (decisions only, from `fixed-m1fund`) | 0.12 |
| new cohort building (`new_cohort_from_pool`) and the rest | 0.24 |
| **decision as called (strategy `plan` timer)** | **1.05** |
| funding month (pro-rata sale, incl. checks; 58 months) | 0.37 |

X06 (A2, same path) for comparison: 1.59 ms median decision, and 7.9 ms at decisions with sales
through `plan_from_units`. The rule's decision on the same path costs 122 ms (5.97 s / 49).

### 3. Scaling (`results/scale.jsonl`; µs per decision, medians of 15)
| held rows N (cohorts) | K = 100 | K = 1,000 | K = 10,000 |
|---|---|---|---|
| 1,000 (1) | 589 | 751 | 1,157 |
| 5,000 (1) | 852 | 920 | 1,146 |
| 20,000 (4) | 1,509 | 1,489 | 1,897 |
| 50,000 (10) | 3,398 | 3,056 | 2,871 |

- The cost is linear in held rows. Slope 48 ns per row from 1k to 20k and 57 ns per row from
  1k to 50k, at K = 100.
- The constant is about 0.53 ms per decision. It is the new issue's pricing and its cohort
  building, so a decision with no new issue costs less.
- Candidates add about 0.05 µs each (one lexsort per decision), roughly 0.5 ms at 10k.
- Split at N = 50k, K = 1k: gather 0.60, arithmetic 1.04, new issue 0.26, checks 0.28,
  application 0.57 ms.
- Against valuation: one month's valuation costs about 550 ns per row (m1 kernel, 1.00 s for
  1.82M rows). The decision's row-proportional cost is therefore about 1/10 of one month's
  valuation of the same rows, once in 12 months.
- At 5,000 rows the whole decision (0.85-1.05 ms) is about 0.3-0.4 of that month's
  valuation (about 2.8 ms).

### 4. Book size over time (`results/rows_0.json`; rows in cohort arrays / rows with units / cohorts)
| month | 0 | 59 | 119 | 239 | 359 | 479 | 599 |
|---|---|---|---|---|---|---|---|
| fixed: rows | 5,000 | 5,000 | 5,000 | 5,014 | 5,044 | 48 | 46 |
| fixed: rows with units | 5,000 | 4,289 | 3,418 | 1,761 | 48 | 48 | 46 |
| fixed: cohorts | 1 | 1 | 1 | 6 | 16 | 16 | 15 |
| rule: rows | 5,000 | 5,428 | 5,637 | 7,602 | 9,344 | 5,278 | 5,106 |
| rule: rows with units | 5,000 | 4,614 | 3,957 | 4,272 | 4,033 | 4,419 | 3,923 |

- New issues start at month 191, when the opening book has aged out of the tenor window.
  Two classes buy a new issue at every decision and two at every second decision
  (candidate lives fall more than 12 months from the tenor within one or two years), so a
  decision adds 2 or 4 rows.
- Once its cohort empties (month 360), the opening cohort is dropped.
- Rows valued over the run: fixed 1.82M (m1) / 0.94M (py); rule 3.66M / 2.54M.
  X06's fixed proportions grew to 24-30k rows by buying every candidate.

### 5. Loop time against the rule run (`results/timing_summary.json`; run 0's path, 600 months, strategy mode)
| policy / rows (host) | loop s | kernel s | decisions s | rest s | rows valued |
|---|---|---|---|---|---|
| fixed, (a) cohorts as today (m1) | **1.22** | 1.00 | 0.05 | 0.17 | 1,819,654 |
| fixed, (b) zero-unit rows dropped (py) | **0.89** | 0.68 | 0.05 | 0.15 | 944,968 |
| fixed with Milestone I funding (m1) | 3.95 | 1.00 | 0.06 | 2.90 | 1,819,654 |
| rule, (a) (m1) | 8.28 | 1.91 | 5.97 | 0.41 | 3,656,045 |
| rule, (b) (py) | 7.73 | 1.27 | 6.12 | 0.34 | 2,536,707 |

The fixed policy is itself rows-held case (c): top-ups go into rows already held, and new issues
are bought only where a class has nothing at its tenor. The rule's (c) belongs to F6.

## Result against the pass condition
- Identities: **pass**. All hold to 0 or 1e-15. Liquidity never falls below the floor, with a
  gap of at most +0.65 % of the floor. The step's identity checks pass.
- Cost: **linear**, 48-57 ns per held row. The constant is about 0.5 ms (new issue). The whole
  decision is 1.05 ms on run 0's path, 0.05 s a run.
- Rows: **bounded**. The book never exceeds the opening 5,044 rows and ends at 46. The rule
  peaks at 9,345 and X06's fixed proportions at 24-30k.

## What this means
- At array level, a fixed-proportion decision is about 1 ms, and a funding sale is 0.4 ms. The
  library's TradePlan path costs 1.6-8 ms per decision (X06) and the Milestone I funding rule
  43 ms per month. The arithmetic is not the cost driver. What costs is the conversion into row
  lists and the Milestone I funding rule: with cash at the floor, that rule runs in 60 months
  and costs 2.6 s of a 4.0 s loop.
- The loop of a simple-rebalancing run is the kernel: 1.00 of 1.22 s, or 0.68 of 0.89 s with
  zero-unit rows dropped.
- **Contradiction with X06**: X06 found fixed proportions 3.5 s slower than the rule (10.25 vs
  6.78 s loop), because it bought every candidate. With top-ups at the tenor it is 6.8x faster
  than the rule (1.22 vs 8.28 s).
- Rows held: under top-ups the book concentrates as the opening book runs off. After month 360
  there are 46-48 rows (one or two issues per class per two years). Whether this is acceptable,
  or whether a minimum number of issues per class is wanted, is an open question for the owner.

## Not done, limits
- One path (run 0). The optimiser run has no fixed-proportion counterpart.
- The class definition is rating only, not rating x currency or tenor bucket.
- Packages with derivative legs are left alone.
- The cashflow buffer of the run is ignored.
- `apply` timers include the funding months' application in the `fixed` rows. The per-decision
  application (0.12 ms) is from `fixed-m1fund`.
- The scaling books are synthetic: run 0's opening cash rows resampled, in cohorts of 5,000
  rows; units random, values the run's at month 11.
- No compiled host was timed for F4 (F2: equal to the Python host).

## Failed or abandoned attempts
- Two bugs in the first run, both fixed before any result:
  - `apply_array_plan` returned the held changes without the new cohorts' units, so new issues
    never entered the book and it ran off to empty by month 360.
  - The observer double-counted new units.
- Funding by the Milestone I rule (kept as `fixed-m1fund` for comparison) cost 2.9 s outside the
  kernel. It was replaced by the policy's own pro-rata sale.

## Reproduce
```
cd devnotes/alm/experiments/m2/p1/f4
python fp_run.py check 0                 # identities -> results/check_0.json
python rows_over_time.py                 # -> results/rows_0.json
/home/user/alm_build/quiet-run ./time_all.sh   # timings + scale -> results/timing.jsonl, scale.jsonl
python summarize.py                      # -> results/timing_summary.json
```
