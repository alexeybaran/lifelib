# F6 Decision-time analytics, the whole-run budget, rows held and book size

| | |
|---|---|
| Plan reference | Coordinator items F6 (decision-time analytics; whole-run budget in plan v9's nine parts; rows held (a)/(b)/(c); book size), plan v9 sections 2 and 7 |
| Worker, dates | A3, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I core read, not edited |
| State | **Part 1, decision-time analytics: done.** With the per-path decision table, rule repeat decisions 5.11 → 1.60 s (wall 6.47 → 3.04 s); optimiser 7.15 → 3.20 s (wall 7.76 → 3.81 s). Bit-equal. Parts 2-4 (nine-part budget, rows held, book size) **not done yet**: the owner put F10 (the native simple-policy run) ahead of them. Scripts `budget.py` and `booksample.py` are written but not run |

## Question (part 1)
Where does decision time go in the rule run (0) and the optimiser run (2)? Can the instrument
properties move into a per-path table, bit-equal? The properties are ladders, unit tables, values
with risk and stresses. What is the effect, line by line, on a first run and on a repeated run on
the path? The rule and the optimiser are not changed; their own time is reported apart.

## Pass condition (fixed before running)
- The plans, the month results (cash, value) and the decision records are identical with and
  without the table, on a first and a repeated run.
- Every gathered held unit table is identical, column by column and byte by byte, to the one
  computed in place (`M2_DECTAB_VERIFY=1`).
- Timing follows section 7: 5 processes per configuration, configurations in turn, under
  `quiet-run` on core 3.

## Setup
- **`m2/dectab.py`** (new) is the per-path table of the decision's instrument properties. It is
  switched on with `dectab.enable(True)`.
  - **What a held unit table is made of.** Most of a held cohort's unit table at decision t is a
    property of the instrument at t:
    - values with risk (17 columns);
    - expected ladders (the table's and the buffer window's);
    - stressed derivative values and the FX factors;
    - codes, tenor, carry and costs.

    Only q, free, haircut and the ids belong to the run.
  - **How rows are keyed.** Rows are keyed by universe row (X17 v): origin (0, r) is opening-book
    row r; origin (dm + 1, r) is pool row `buy_rows[r]` of that decision, recorded as the run buys.
  - **Missing rows** are computed on the cohort's book, or on a sub-book of the missing rows,
    with the same library calls. Those calls are row-independent, so a gathered row is
    byte-identical to one computed in place.
  - **Also kept in the table:** the buffer's expected receipts (`expected_receipts`) and the
    shocked derivative values of the buffer (`dval_shocked`). The table's `dvd` is formed with
    the run's own base values, which are 0 on rows not held.
  - **New cohorts** come from the path's new-issue table (`fixedprop2.new_issue`, F8): the same
    book and price.
  - **Gathered columns** are cached per (book, t) on the attached book.
- **`analytics.py`** times each item exclusively: a nested item is not counted again in its
  caller. One process does a first run and a repeated run on the same path, with pools, pool risk
  and candidate tables shared between runs (X17 v, as before). Both runs are decided, with
  pro-rata funding, the native entry and rows held.
  - `check RUN` compares the table runs with the runs without it.
  - `time RUN [--tab]` is the timing.
  - The scripts are `time_analytics.sh` (before and after, first version) and
    `time_analytics_tab.sh` (the table's final version; the first version's lines are in
    `results/analytics_tab_v1.jsonl`).

## Results (part 1)

### Bit-equality (`results/analytics_check_0.json`, `_2.json`)
| | Rule run 0 | Optimiser run 2 |
|---|---|---|
| Plans differing; max difference of cash and value over 600 months | 0; 0.0 | 0; 0.0 |
| Decision records | equal | equal |
| Held tables (2 runs × 49) checked byte for byte | 98, 0 differing | 98, 0 differing |
| Table size | 166 MB | 181 MB |

These hold on the first and the repeated run.

### By item, s, median of 5 processes (`results/analytics.jsonl`, `results/summary_analytics.json`)
| Item | rule first | rule repeat | rule first, table | **rule repeat, table** | opt first | opt repeat | opt first, table | **opt repeat, table** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Expected ladders | 2.665 | 2.381 | 1.882 | **0.000** | 2.877 | 2.764 | 1.994 | **0.000** |
| Unit tables (incl. stacking) | 0.972 | 0.690 | 1.002 | 0.107 | 0.985 | 0.809 | 1.045 | 0.121 |
| Held valuation with risk | 0.433 | 0.420 | 0.609 | 0.000 | 0.281 | 0.285 | 0.458 | 0.000 |
| Stresses (shocked derivative values) | 0.473 | 0.252 | 0.397 | 0.010 | 0.498 | 0.290 | 0.419 | 0.010 |
| Strike (capture's pool, replayed) | 0.337 | 0.000 | 0.345 | 0.000 | 0.288 | 0.000 | 0.336 | 0.000 |
| New cohort (book, price) | 0.154 | 0.156 | 0.164 | 0.001 | 0.186 | 0.188 | 0.197 | 0.002 |
| Pool valuation with risk (shared per path) | 0.070 | 0.000 | 0.074 | 0.000 | 0.073 | 0.000 | 0.078 | 0.000 |
| Table gather (dectab) | – | – | 0.298 | 0.260 | – | – | 0.322 | 0.270 |
| Decision inputs (rest), buffer, after-decision trades, shocked contexts, state | 0.41 | 0.41 | 0.35 | 0.34 | 0.41 | 0.43 | 0.33 | 0.32 |
| Plan checks (`take_plan`) | 0.088 | 0.095 | 0.088 | 0.097 | 0.100 | 0.110 | 0.108 | 0.156 |
| **Rule / optimiser (`strategy.decide`), own residual** | 0.751 | 0.709 | 0.784 | 0.772 | 2.208 | 2.284 | 2.347 | 2.315 |
| **Decision total** | 6.399 | 5.109 | 5.997 | **1.599** | 7.917 | 7.150 | 7.665 | **3.195** |
| Run wall (spread) | 7.99 (0.96) | 6.47 (0.81) | 7.70 (0.92) | **3.04** (0.22) | 8.74 (1.31) | 7.76 (0.94) | 8.56 (0.67) | **3.81** (0.37) |

Compared with Milestone I's perf/REPORT W1 run 0:

| Item | Milestone I | Here, rule first (before) |
|---|---:|---:|
| Candidate pool, strike and valuation | 1.56 | 0.34 load (replayed) + 0.07 |
| Expected ladders | 1.53 | 2.67 |
| Unit tables | 0.93 | 0.97 |
| Held valuation with risk | 0.39 | 0.43 |
| Rule | 0.54 | 0.75 |
| Shared steps | 0.31 | 0.41 |

The step's ladders are higher than Milestone I's: the expected receipts are computed again for
each set of books (held; held after the decision), keyed by the books dict. The table removes the
repeats, which gives -0.8 s on a first run.

## What this means (part 1)
- **Repeated runs on a path** (Bermuda trials, sequences) no longer recompute instrument
  analytics. Rule decisions fall 3.2x and the run wall 2.1x. The optimiser's decisions fall 2.2x;
  its own LP (2.3 s) is now 72 % of its decision time.
- **What is left in a rule repeat** (1.60 s):
  - the rule itself, 0.77;
  - the table gather, 0.26;
  - plan checks, 0.10;
  - stacking, 0.11;
  - the decision's own Python (inputs, buffer, after-decision trades), 0.34.
- **A first run gains about 6 %** (ladders computed once per decision instead of once per books
  dict). Everything else is computed once either way.
- **Building only buyable candidates was not done.** It would change the inputs the rule and the
  optimiser receive (candidate rows, row numbering, n offered). The candidate side is already
  shared per path, with 0.07 s of valuation on a first run.

## Not done (parts 2-4, deferred by the owner's F10)
- The whole-run budget in nine parts for simple, rule and optimiser, with Milestone I funding
  beside. `budget.py` is written (named exclusive timers; load measured from the launch clock)
  but not run.
- Rows held (a)/(b)/(c).
- Book size 100 / 1,000 / 5,000. `booksample.py` is written (stratified sample, family ×
  currency × term bucket, weights scaled by N_k / n_k, Scaled opening), but not run.

## Reproduce
```
python analytics.py check 0; python analytics.py check 2     (M2_DECTAB_VERIFY=1 for the table check)
/home/user/alm_build/quiet-run sh time_analytics.sh            (before and after, about 6 min)
/home/user/alm_build/quiet-run sh time_analytics_tab.sh        (the table's final version, about 3 min)
python summarize.py analytics
```
