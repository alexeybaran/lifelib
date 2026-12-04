# Where the run time goes: W1, the Bermuda trial and W1 with ABS

*Bottom-up attribution of the asset/ALM prototype's run time: unit cost x number of
executions, measured apart, added up, and checked against the full-size runs.*

Every number below comes from a file under `devnotes/alm/perf/results/`: the tables are
copied from `results/tables.md`, the rest is read from `results/attribution.json` and the raw
JSON it reads (file named where it matters); `report.py` builds this page from them. Seconds
are single-core seconds on this machine (4 cores, 15 GB; every measurement in a fresh
process pinned to core 0). "Measured" is the median of the plain (uninstrumented) runs.

## In short

* **The prediction closes.** Summing calls x (fixed cost + cost per item x items) over the
  components, against the measured medians: W1 run 0 (rule) compiled 12.98 s against 13.93 s (6.8 % short);
  W1 run 2 (LP) compiled 11.77 s against 12.82 s (8.2 % short); exported 47.06 s against 48.89 s (3.7 % short) and
  45.92 s against 48.75 s (5.8 % short); the Bermuda trial proxy's run 16 9.67 s against 10.10 s (4.3 % short); W1 with
  ABS run 0 58.70 s against 59.47 s (1.3 % short). Two runs miss the 10 % target: the trial proxy's run 15
  13.09 s against 15.05 s (13.0 % short), and W1 with ABS run 2 57.49 s against 67.94 s (15.4 % short), whose median
  includes the host's slow spells (its two repeats on a quiet machine, 57.41 s and 58.63 s, sit
  on the prediction).
* **A Bermuda trial is decision-time analytics plus per-cohort monthly work.** Of the
  6.35 s run phase of a trial, the work done at the 49 decisions (expected ladders, unit
  tables, the rule and its shared steps, valuation with risk of the held cohorts, the cached
  candidate pools) takes 3.50 s; the work per held cohort per month (valuation, receipts,
  derivative margin, collateral) 1.54 s; the model's own Cell code 0.79 s.
* **Compiling pays only in the liabilities**: 35.52 s exported against 0.90 s
  compiled per W1 run 0 (65.2 million liability Cell evaluations). The portfolio run is
  library-bound and takes the same time exported and compiled (8.61 s and 8.56 s
  in run 0). A Bermuda trial does not repeat the liabilities (computed once per path), so
  compiling does not shorten a trial.
* **In W1 with ABS the loan kernel is more than half of the run**: 32.65 s of
  59.47 s in run 0 (5,898 calls, 1,189 million loan-view-months projected,
  about 27 ns each); the waterfall and other supplier Cells 7.23 s; the tranche
  leg books 2.93 s.

## 1. The runs, component by component

*How to read the tables.* One row per component, a piece of work the model repeats. *Unit
of work*: what one call is and what its items are. *Fixed cost per call* and *cost per
item*: `a` and `b` of time per call = `a + b x N`, measured apart from the run (direct calls
or a separate small model, section 5), averaged over the run's calls (they depend on the
month, the cohort's age and the instrument mix; for a decision component, per decision).
*Calls observed / expected*: counted in the run / derived from the model's structure ("-":
no simple exact formula). *Predicted* = sum over the run's calls of `a + b x N`. *Measured*:
the plain runs' phase medians split in the proportions of the instrumented runs. Seconds are
each component's own (exclusive) time. "(!)" marks a difference above 20 % and at least
0.05 s; section 6 says why.

#### W1 run 0 (rule), compiled

Measured (plain runs, load included): min 13.84 s, median 13.93 s, max 14.23 s (3 repeats, spread 3 %). Predicted 12.98 s. Residual 0.95 s (6.8 % of the median); sum of absolute component differences 1.71 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,214 | 3.39 | 3.39 | -0.00 (-0 %) |
| Expected ladders | per cohort x decision; item = package | 14.36 µs | 1.50 µs | 3,042 / - | 343 | 1.60 | 1.53 | -0.07 (-5 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 89.98 µs | 1.72 µs | 49 / 49 | 1,006 | 1.53 | 1.56 | 0.03 (2 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.16 µs | 289 ns | 11,958 / 11,958 | 305 | 1.18 | 1.48 | 0.31 (21 %) |
| Unit tables | per cohort x decision; item = package | 275.23 µs | 469 ns | 1,014 / 1,014 | 343 | 1.07 | 0.93 | -0.14 (-15 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.63 | -0.02 (-3 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.29 µs | - | 62,728 / - | - | 0.65 | 0.63 | -0.01 (-2 %) |
| Decide: rule | per decision | 12.51 ms per decision | - | 49 / 49 | 0 | 0.61 | 0.54 | -0.08 (-15 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.49 | 0.08 (17 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 370 ns | 70 ns | 4,007 / 4,007 | 335 | 0.29 | 0.43 | 0.14 (33 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 11.03 µs | 1.23 µs | 965 / 965 | 309 | 0.38 | 0.39 | 0.01 (3 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.36 | 0.06 (17 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.30 ms per decision | - | 49 / 49 | 7,094 | 0.11 | 0.31 | 0.19 (63 %) |
| Trade application (!) | per month with trades; item = package held | 26.52 µs | 6 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.16 µs | 8 ns | 11,958 / 11,958 | 305 | 0.13 | 0.22 | 0.09 (41 %) |
| Read-back: library (!) | per call; item = package | 1.20 µs | 34 ns | 4,048 / - | 302 | 0.12 | 0.20 | 0.08 (38 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.88 µs | 5 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.08 (47 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.81 µs | 0 | 909 / - | 1 | 0.06 | 0.18 | 0.12 (68 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (3 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (5 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | -0.00 (-0 %) |
| Opening receipts table | per run; item = package of the opening book | 198.84 µs | 306 ns | 1 / - | 5,000 | 0.01 | 0.04 | 0.03 (87 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.02 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (41 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-22 %) |
| **Total** | | | | | | **12.98** | **13.93** | **0.95 (6.8 %)** |

#### W1 run 2 (LP), compiled

Measured (plain runs, load included): min 12.33 s, median 12.82 s, max 13.24 s (3 repeats, spread 7 %). Predicted 11.77 s. Residual 1.05 s (8.2 % of the median); sum of absolute component differences 2.28 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Expected ladders | per cohort x decision; item = package | 14.39 µs | 1.41 µs | 3,003 / - | 375 | 1.63 | 1.69 | 0.06 (4 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 89.98 µs | 1.72 µs | 49 / 49 | 1,006 | 1.53 | 1.58 | 0.05 (3 %) |
| Monthly valuation of the book | per cohort x month; item = package | 10.16 µs | 299 ns | 11,802 / 11,802 | 338 | 1.31 | 1.18 | -0.13 (-11 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 19.66 ms per decision | - | 174 / - | 1,152 | 0.96 | 1.28 | 0.31 (25 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 1,125 | 1.16 | 1.00 | -0.16 (-16 %) |
| Unit tables | per cohort x decision; item = package | 274.70 µs | 490 ns | 1,001 / 1,001 | 375 | 1.08 | 0.94 | -0.14 (-15 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 62,148 / - | - | 0.68 | 0.66 | -0.02 (-3 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.60 | -0.04 (-7 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 373 ns | 68 ns | 3,955 / 3,955 | 367 | 0.30 | 0.54 | 0.23 (44 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.62 ms per decision | - | 49 / 49 | 7,652 | 0.18 | 0.50 | 0.33 (65 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 11.03 µs | 1.26 µs | 952 / 952 | 342 | 0.42 | 0.28 | -0.14 (-48 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.39 | 0.09 (24 %) |
| Decide: LP build and extraction | per decision | 6.70 ms per decision | - | 49 / - | 0 | 0.33 | 0.36 | 0.03 (9 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.13 µs | 8 ns | 11,802 / 11,802 | 338 | 0.13 | 0.25 | 0.12 (47 %) |
| Trade application | per month with trades; item = package held | 24.82 µs | 5 ns | 649 / - | 6,656 | 0.14 | 0.18 | 0.04 (24 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.88 µs | 5 ns | 28,441 / - | 339 | 0.10 | 0.18 | 0.08 (43 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.81 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.12 (67 %) |
| Read-back: library | per call; item = package | 1.30 µs | 35 ns | 3,996 / - | 336 | 0.13 | 0.17 | 0.03 (20 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.16 | 0.01 (9 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.08 | 0.01 (12 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.01 (10 %) |
| Opening receipts table | per run; item = package of the opening book | 198.84 µs | 306 ns | 1 / - | 5,000 | 0.01 | 0.04 | 0.03 (85 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.02 | 0.01 (49 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (20 %) |
| **Total** | | | | | | **11.77** | **12.82** | **1.05 (8.2 %)** |

#### W1 run 0 (rule), exported (pure Python)

Measured (plain runs, load included): min 47.81 s, median 48.89 s, max 49.28 s (3 repeats, spread 3 %). Predicted 47.06 s. Residual 1.83 s (3.7 % of the median); sum of absolute component differences 2.77 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 29.15 | 0.60 (2 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 5.92 | 0.04 (1 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 4,214 | 3.76 | 3.46 | -0.30 (-9 %) |
| Expected ladders | per cohort x decision; item = package | 14.36 µs | 1.50 µs | 3,042 / - | 343 | 1.60 | 1.58 | -0.03 (-2 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 89.98 µs | 1.72 µs | 49 / 49 | 1,006 | 1.53 | 1.53 | 0.00 (0 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.16 µs | 289 ns | 12,007 / 11,958 | 304 | 1.18 | 1.53 | 0.35 (23 %) |
| Unit tables | per cohort x decision; item = package | 275.23 µs | 469 ns | 1,014 / 1,014 | 343 | 1.07 | 0.93 | -0.14 (-15 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.77 µs | - | 62,728 / - | - | 0.49 | 0.75 | 0.26 (35 %) |
| Decide: rule | per decision | 12.51 ms per decision | - | 49 / 49 | 0 | 0.61 | 0.53 | -0.08 (-16 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.44 | 0.07 (15 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 370 ns | 70 ns | 4,007 / 4,007 | 335 | 0.29 | 0.43 | 0.15 (34 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 11.03 µs | 1.23 µs | 965 / 965 | 309 | 0.38 | 0.39 | 0.01 (3 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.32 | 0.11 (34 %) |
| Trade application (!) | per month with trades; item = package held | 26.72 µs | 5 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.16 µs | 8 ns | 11,958 / 11,958 | 305 | 0.13 | 0.23 | 0.10 (43 %) |
| Read-back: library (!) | per call; item = package | 1.20 µs | 34 ns | 4,048 / - | 302 | 0.12 | 0.20 | 0.08 (40 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.88 µs | 5 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.81 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.11 (66 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.30 ms per decision | - | 49 / 49 | 7,094 | 0.11 | 0.17 | 0.06 (33 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (3 %) |
| Opening receipts table | per run; item = package of the opening book | 198.84 µs | 306 ns | 1 / - | 5,000 | 0.01 | 0.04 | 0.04 (88 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.03 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (40 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-43 %) |
| **Total** | | | | | | **47.06** | **48.89** | **1.83 (3.7 %)** |

#### W1 run 2 (LP), exported (pure Python)

Measured (plain runs, load included): min 46.92 s, median 48.75 s, max 50.32 s (3 repeats, spread 7 %). Predicted 45.92 s. Residual 2.83 s (5.8 % of the median); sum of absolute component differences 4.50 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 30.08 | 1.53 (5 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 6.05 | 0.17 (3 %) |
| Read-back: Cells (limit check and the rest) (!) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 1,125 | 1.64 | 1.05 | -0.59 (-56 %) |
| Expected ladders | per cohort x decision; item = package | 14.39 µs | 1.41 µs | 3,003 / - | 375 | 1.63 | 1.62 | -0.02 (-1 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 89.98 µs | 1.72 µs | 49 / - | 1,006 | 1.53 | 1.55 | 0.02 (1 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.16 µs | 299 ns | 11,851 / - | 338 | 1.32 | 1.03 | -0.29 (-28 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 19.66 ms per decision | - | 174 / - | 1,152 | 0.96 | 1.24 | 0.27 (22 %) |
| Unit tables | per cohort x decision; item = package | 274.70 µs | 490 ns | 1,001 / - | 375 | 1.08 | 0.91 | -0.17 (-18 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.81 µs | - | 62,148 / - | - | 0.49 | 0.64 | 0.16 (24 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 373 ns | 68 ns | 3,955 / - | 367 | 0.30 | 0.51 | 0.21 (41 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.62 ms per decision | - | 49 / - | 7,652 | 0.18 | 0.51 | 0.34 (65 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.43 | 0.06 (14 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 11.03 µs | 1.26 µs | 952 / - | 342 | 0.42 | 0.26 | -0.16 (-64 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Decide: LP build and extraction | per decision | 6.70 ms per decision | - | 49 / - | 0 | 0.33 | 0.34 | 0.01 (2 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.31 | 0.10 (32 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.13 µs | 8 ns | 11,802 / - | 338 | 0.13 | 0.22 | 0.09 (40 %) |
| Read-back: library | per call; item = package | 1.30 µs | 35 ns | 3,996 / - | 336 | 0.13 | 0.17 | 0.04 (22 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.88 µs | 5 ns | 28,441 / - | 339 | 0.10 | 0.17 | 0.07 (42 %) |
| Trade application | per month with trades; item = package held | 24.98 µs | 4 ns | 649 / - | 6,656 | 0.13 | 0.17 | 0.03 (21 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.81 µs | 0 | 909 / - | 1 | 0.06 | 0.16 | 0.10 (65 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.00 (1 %) |
| Opening receipts table | per run; item = package of the opening book | 198.84 µs | 306 ns | 1 / - | 5,000 | 0.01 | 0.04 | 0.03 (86 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.01 | 0.01 (42 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-30 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (34 %) |
| **Total** | | | | | | **45.92** | **48.75** | **2.83 (5.8 %)** |

The Bermuda trial proxy runs run 15 and then run 16 in one process, as a trial does once its
path is set up: run 16 reuses every path-level Cell (market, liabilities, the opening book's
valuations, the struck candidate pools), so its market, liabilities and opening receipts are
zero and its candidate pool has no strike (0 expected); the pool row's calls are valuations
of the cached pools. A Bermuda trial reads cash, shortfall, plan and value
(`results/context/bermuda_m1.json`), not `month_row`: **the read-back rows are not part of a
trial**, and a trial's seconds are the run phase only (6.35 s; section 3). The trial
proxy has a haircut rule (W1 has none): its "haircut clock" row.

#### Bermuda trial proxy, run 16 after run 15 (the trial), compiled

Measured (plain runs, load included): min 9.68 s, median 10.10 s, max 11.20 s (3 repeats, spread 16 %). Predicted 9.67 s. Residual 0.43 s (4.3 % of the median); sum of absolute component differences 2.02 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,470 | 3.58 | 3.85 | 0.27 (7 %) |
| Expected ladders | per cohort x decision; item = package | 14.36 µs | 1.46 µs | 3,147 / - | 345 | 1.63 | 1.48 | -0.15 (-10 %) |
| Unit tables (!) | per cohort x decision; item = package | 271.87 µs | 473 ns | 1,049 / 1,049 | 345 | 1.08 | 0.79 | -0.30 (-38 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 60,329 / - | - | 0.66 | 0.79 | 0.13 (16 %) |
| Monthly valuation of the book | per cohort x month; item = package | 10.18 µs | 285 ns | 12,018 / 12,018 | 168 | 0.70 | 0.78 | 0.08 (11 %) |
| Decide: rule (!) | per decision | 12.51 ms per decision | - | 49 / 49 | 0 | 0.61 | 0.48 | -0.13 (-28 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.30 ms per decision | - | 49 / 49 | 7,393 | 0.11 | 0.41 | 0.30 (73 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.49 µs | 8 ns | 12,379 / 12,379 | 309 | 0.16 | 0.37 | 0.21 (56 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 363 ns | 69 ns | 4,147 / 4,147 | 338 | 0.29 | 0.23 | -0.07 (-31 %) |
| Trade application (!) | per month with trades; item = package held | 26.51 µs | 6 ns | 649 / - | 6,376 | 0.13 | 0.21 | 0.08 (37 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 11.07 µs | 1.04 µs | 970 / 970 | 168 | 0.18 | 0.21 | 0.02 (12 %) |
| Read-back: library (!) | per call; item = package | 1.19 µs | 34 ns | 4,192 / - | 306 | 0.13 | 0.20 | 0.07 (35 %) |
| Haircut clock (months held) (!) | per cohort x month with a haircut rule; item = package | 7.63 µs | 5 ns | 13,383 / - | 0 | 0.12 | 0.19 | 0.08 (39 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 29,836 / - | 309 | 0.10 | 0.17 | 0.07 (40 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 221.60 µs | 311 ns | 245 / 0 | 805 | 0.12 | 0.14 | 0.03 (19 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.01 (9 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,384 | 0.01 | 0.03 | 0.03 (81 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 24 ns | 49 / - | 164 | 0.01 | 0.01 | 0.01 (41 %) |
| Scenario path, fixings, market Cells | per month of the path | - | - | - / - | - | - | 0.00 | - (- %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | - | - | - / - | - | - | 0.00 | - (- %) |
| Opening receipts table | per run; item = package of the opening book | - | - | - / - | - | - | 0.00 | - (- %) |
| **Total** | | | | | | **9.67** | **10.10** | **0.43 (4.3 %)** |

#### Bermuda trial proxy, run 15, compiled

Measured (plain runs, load included): min 14.26 s, median 15.05 s, max 15.19 s (3 repeats, spread 6 %). Predicted 13.09 s. Residual 1.96 s (13.0 % of the median); sum of absolute component differences 2.52 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,157 | 3.35 | 3.53 | 0.18 (5 %) |
| Expected ladders | per cohort x decision; item = package | 14.36 µs | 1.51 µs | 3,042 / - | 339 | 1.60 | 1.65 | 0.05 (3 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.16 µs | 289 ns | 11,958 / 11,958 | 302 | 1.16 | 1.54 | 0.38 (25 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 89.98 µs | 1.72 µs | 49 / 49 | 1,006 | 1.53 | 1.41 | -0.12 (-9 %) |
| Unit tables | per cohort x decision; item = package | 275.23 µs | 468 ns | 1,014 / 1,014 | 339 | 1.07 | 0.95 | -0.12 (-12 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 10.94 µs | - | 62,827 / - | - | 0.69 | 0.95 | 0.27 (28 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.61 | -0.03 (-6 %) |
| Decide: rule (!) | per decision | 12.51 ms per decision | - | 49 / 49 | 0 | 0.61 | 0.49 | -0.12 (-25 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 370 ns | 71 ns | 4,007 / 4,007 | 331 | 0.29 | 0.41 | 0.13 (31 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 11.03 µs | 1.23 µs | 965 / 965 | 306 | 0.37 | 0.38 | 0.01 (3 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.52 µs | 8 ns | 11,958 / 11,958 | 302 | 0.15 | 0.38 | 0.23 (60 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.35 | 0.06 (16 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.30 ms per decision | - | 49 / 49 | 7,025 | 0.11 | 0.32 | 0.20 (64 %) |
| Trade application (!) | per month with trades; item = package held | 26.52 µs | 6 ns | 649 / - | 6,013 | 0.13 | 0.24 | 0.11 (44 %) |
| Read-back: library (!) | per call; item = package | 1.20 µs | 35 ns | 4,048 / - | 299 | 0.12 | 0.21 | 0.09 (42 %) |
| Haircut clock (months held) (!) | per cohort x month with a haircut rule; item = package | 7.63 µs | 5 ns | 12,927 / - | 0 | 0.11 | 0.20 | 0.09 (44 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.88 µs | 5 ns | 28,818 / - | 302 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.81 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.11 (67 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (2 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (3 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (2 %) |
| Opening receipts table | per run; item = package of the opening book | 198.84 µs | 306 ns | 1 / - | 5,000 | 0.01 | 0.04 | 0.03 (85 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.02 | 0.02 (72 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 151 | 0.01 | 0.01 | 0.01 (47 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| **Total** | | | | | | **13.09** | **15.05** | **1.96 (13.0 %)** |

W1 with ABS (ABS-3 at W1 size: 32 deals, 20,000 loans, 5,866 node runs of the loan kernel, 497 risk nodes, 6 rate views), compiled. The core's phases are predicted as
W1's run of the same strategy (one row per phase); the ABS supplier's rows are its own
components: per loan per month (the loan kernel: one call per deal on the realised path and
one per node, items = loan x view x month projected), per deal per node (leg books, tranche
valuation, risk at risk nodes), the waterfall per view x month x tranche (the supplier
Cells).

#### W1 with ABS, run 0 (rule), compiled

Measured (plain runs, load included): min 58.24 s, median 59.47 s, max 63.38 s (5 repeats, spread 9 %). Predicted 58.70 s. Residual 0.78 s (1.3 % of the median); sum of absolute component differences 12.24 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| ABS: loan kernel | per call (a deal on the realised path, or a node: its live loans x views); item = loan x view x month projected | 769.47 µs | 29 ns | 5,898 / 5,898 | 201,567 | 38.65 | 32.65 | -5.99 (-18 %) |
| Portfolio run (as W1, plus the supplied rows) | phase (see the W1 table) | - | - | - / - | - | 7.85 | 9.29 | 1.44 (16 %) |
| ABS: supplier Cells (deal, node, view waterfall) (!) | per Cell evaluation (waterfall: per view x month x tranche) | 54 ns | - | 79,885,540 / - | - | 4.35 | 7.23 | 2.88 (40 %) |
| Read-back (month_row) | phase (see the W1 table) | - | - | - / - | - | 3.51 | 3.56 | 0.05 (1 %) |
| ABS: tranche leg books (!) | per view read at a node (4 tranches) | 189.92 µs | - | 9,810 / 8,824 | 0 | 1.86 | 2.93 | 1.06 (36 %) |
| ABS: spread risk at risk nodes (!) | per risk node | 1.93 ms | - | 497 / 497 | 4 | 0.96 | 1.40 | 0.44 (32 %) |
| Liabilities (Actual, valuations, sensitivities) | phase (see the W1 table) | - | - | - / - | - | 0.86 | 0.95 | 0.10 (10 %) |
| Market (path, fixings, contexts) (!) | phase (see the W1 table) | - | - | - / - | - | 0.46 | 0.60 | 0.14 (23 %) |
| Load and bind (W1-ABS inputs bound) | per run | - | - | - / - | - | - | 0.40 | - (- %) |
| ABS: tranche valuation (leg kernel) (!) | per view read at a node | 18.88 µs | - | 9,810 / 8,824 | 0 | 0.19 | 0.10 | -0.09 (-91 %) |
| ABS: market contexts of the views | per context | 62.81 µs | - | 90 / - | 1 | 0.01 | 0.04 | 0.04 (87 %) |
| ABS: spread calibration | per deal | 272.96 µs | - | 24 / - | 0 | 0.01 | 0.01 | 0.00 (19 %) |
| **Total** | | | | | | **58.70** | **59.47** | **0.78 (1.3 %)** |

#### W1 with ABS, run 2 (LP), compiled

Measured (plain runs, load included): min 57.41 s, median 67.94 s, max 74.08 s (5 repeats, spread 29 %). Predicted 57.49 s. Residual 10.45 s (15.4 % of the median); sum of absolute component differences 12.89 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| ABS: loan kernel | per call (a deal on the realised path, or a node: its live loans x views); item = loan x view x month projected | 769.47 µs | 29 ns | 5,898 / 5,898 | 201,567 | 38.65 | 37.08 | -1.57 (-4 %) |
| Portfolio run (as W1, plus the supplied rows) (!) | phase (see the W1 table) | - | - | - / - | - | 8.86 | 13.74 | 4.89 (36 %) |
| ABS: supplier Cells (deal, node, view waterfall) (!) | per Cell evaluation (waterfall: per view x month x tranche) | 54 ns | - | 79,885,540 / - | - | 4.35 | 7.95 | 3.60 (45 %) |
| ABS: tranche leg books (!) | per view read at a node (4 tranches) | 189.92 µs | - | 9,810 / 8,824 | 0 | 1.86 | 3.25 | 1.39 (43 %) |
| ABS: spread risk at risk nodes (!) | per risk node | 1.93 ms | - | 497 / 497 | 4 | 0.96 | 1.56 | 0.60 (38 %) |
| Read-back (month_row) | phase (see the W1 table) | - | - | - / - | - | 1.29 | 1.47 | 0.18 (12 %) |
| Liabilities (Actual, valuations, sensitivities) (!) | phase (see the W1 table) | - | - | - / - | - | 0.86 | 1.08 | 0.22 (20 %) |
| Market (path, fixings, contexts) (!) | phase (see the W1 table) | - | - | - / - | - | 0.46 | 0.79 | 0.33 (42 %) |
| Load and bind (W1-ABS inputs bound) | per run | - | - | - / - | - | - | 0.45 | - (- %) |
| ABS: tranche valuation (leg kernel) (!) | per view read at a node | 18.88 µs | - | 9,810 / 8,824 | 0 | 0.19 | 0.11 | -0.08 (-70 %) |
| ABS: market contexts of the views | per context | 62.81 µs | - | 90 / - | 1 | 0.01 | 0.04 | 0.04 (87 %) |
| ABS: spread calibration | per deal | 272.96 µs | - | 24 / - | 0 | 0.01 | 0.01 | 0.00 (23 %) |
| **Total** | | | | | | **57.49** | **67.94** | **10.45 (15.4 %)** |

The loan kernel's prediction by kind of call: 32 deal runs 0.60 s, 5,345 node runs with one view 27.65 s, 521 node runs with seven views 10.40 s (in all 770.6 million loan-months, 1,188.8 million loan-view-months; `attribution.json: tables.w1abs_r0_compiled.loan_kernel`).

## 2. Overall residuals

| Run | Measured median s (min - max, repeats) | Predicted s | Residual | Predicted with the fastest bench run (sensitivity) |
|---|---|---|---|---|
| W1 run 0 (rule), compiled | 13.93 (13.84 - 14.23, 3) | 12.98 | 0.95 s (6.8 %) | 12.57 (9.8 %) |
| W1 run 2 (LP), compiled | 12.82 (12.33 - 13.24, 3) | 11.77 | 1.05 s (8.2 %) | 11.31 (11.7 %) |
| W1 run 0, exported | 48.89 (47.81 - 49.28, 3) | 47.06 | 1.83 s (3.7 %) | 46.65 (4.6 %) |
| W1 run 2, exported | 48.75 (46.92 - 50.32, 3) | 45.92 | 2.83 s (5.8 %) | 45.47 (6.7 %) |
| Trial proxy run 15 | 15.05 (14.26 - 15.19, 3) | 13.09 | 1.96 s (13.0 %) | 12.68 (15.7 %) |
| Trial proxy run 16 (the trial) | 10.10 (9.68 - 11.20, 3) | 9.67 | 0.43 s (4.3 %) | 9.48 (6.1 %) |
| W1 with ABS run 0 | 59.47 (58.24 - 63.38, 5) | 58.70 | 0.78 s (1.3 %) | 58.29 (2.0 %) |
| W1 with ABS run 2 | 67.94 (57.41 - 74.08, 5) | 57.49 | 10.45 s (15.4 %) | 57.04 (16.0 %) |

The last column redoes the prediction with, for every direct-call point, the fastest of the
three bench runs instead of the middle one (`results/min_units/`). The bench has slow spells
too: between its three runs the same point differs by 7 % at the median and 62 % at the 90th percentile (521 points)
(`attribution.json: direct_call_runs`).

## 3. Ranked conclusions: seconds at stake

*Per trial*: the measured seconds of each component in run 16's run phase (the trial proxy,
6.35 s median). *Per nine-path best estimate*: x 69 trials (the rule's count in
the M-1 record, `results/context/bermuda_m1.json`) in CPU seconds, and / 4 workers
in wall seconds. The proxy's trial is a little slower than a Bermuda trial (6.35 s
against 5.46 s per trial in the M-1 record), so scale these down by about
14 %; 6.35 s x 69 / 4 = 109.5 s against the record's
110.5 s wall.

| Rank | Component | Seconds per trial | CPU s per best estimate | Wall s per best estimate (4 workers) |
|---|---|---|---|---|
| 1 | Expected ladders | 1.477 | 101.9 | 25.5 |
| 2 | Model code in the run (Cells) | 0.787 | 54.3 | 13.6 |
| 3 | Unit tables | 0.785 | 54.2 | 13.5 |
| 4 | Monthly valuation of the book | 0.782 | 53.9 | 13.5 |
| 5 | Decide: rule | 0.480 | 33.1 | 8.3 |
| 6 | Decide: shared steps (posting, buffer, mandate objects) | 0.412 | 28.5 | 7.1 |
| 7 | Receipts per cohort per month | 0.369 | 25.5 | 6.4 |
| 8 | Derivative valuation (margin, stresses) | 0.225 | 15.5 | 3.9 |
| 9 | Trade application | 0.212 | 14.7 | 3.7 |
| 10 | Held cohorts: valuation with risk | 0.206 | 14.2 | 3.5 |
| 11 | Haircut clock (months held) | 0.192 | 13.3 | 3.3 |
| 12 | Collateral and netting | 0.168 | 11.6 | 2.9 |
| 13 | Candidate pool: strike and valuation | 0.143 | 9.9 | 2.5 |
| 14 | Plan checks | 0.062 | 4.3 | 1.1 |
| 15 | Funding sale | 0.032 | 2.2 | 0.5 |
| 16 | Cohort creation and merging | 0.014 | 0.9 | 0.2 |
| | **All** | **6.347** | **437.9** | **109.5** |

In order of seconds at stake:

1. **Expected ladders at decisions** (1.48 s per trial, 25.5 s of a best estimate's wall time). One call per held cohort per
   decision (3,147 per trial): each cohort's expected cash flows bucketed
   for the decision, 14.4 µs per call plus 1.5 µs per item. It grows with cohorts held x decisions x
   packages per cohort.
2. **The rest of the decision**: unit tables, the rule, its shared steps (posting, buffer,
   mandate objects), valuation with risk of the held cohorts, the cached candidate pools.
   With the ladders, 3.50 s of the 6.35 s, 60.4 s of a best estimate's wall
   time. The unit tables are mostly fixed cost per cohort per decision (271.9 µs per call plus 473 ns per item).
3. **The model's own Cell code** (0.79 s per trial, 13.6 s of a best estimate's wall time; 60,329
   Cell evaluations). It costs about the same exported and compiled (0.75 s and
   0.63 s in W1 run 0): the compiled Cells spend their time in the Python/Cython
   library they call.
4. **Monthly work per held cohort** (valuation of the book, receipts, derivative margin and
   stresses, collateral and netting: 1.54 s per trial, 26.6 s of wall time).
   12,018 cohort-months per trial; the fixed cost per call
   (valuation: 10.2 µs per call plus 285 ns per item; receipts: 3.5 µs per call plus 8 ns per item)
   is a large share because the purchased cohorts are small, and these small calls run
   1.5-3 x slower in the run than in a hot loop (section 6).
5. **Trades and the haircut clock**: trade application (0.21 s per trial, 3.7 s of a best estimate's wall time); the haircut
   rules' months held per cohort per month (0.19 s per trial, 3.3 s of a best estimate's wall time; 13,383
   calls of 7.6 µs per call plus 5 ns per item; the trial proxy only).

Outside a trial, for a single W1 run: the **read-back** (`month_row` after the run) is
3.59 s of W1 run 0 (26 %) and 1.16 s of run 2; the **liabilities** 0.90 s
compiled and 35.52 s exported; scenario path and market about 0.5 s; load and bind
0.3-0.4 s. In W1 with ABS the **supplier** (44.37 s median) is path-level and computed
once per path; it is not repeated by a trial.

## 4. The scaling formula and its validation

The run time of W1-like runs as a function of their size, from W1's predicted components
grouped by what drives them (`attribution.json: scaling`): each component's seconds over its
driver's quantity in W1; components with a per-call and a per-item part are split between
held cohort-months and held package-months.

| Driver | Quantity in W1 (run 0 / run 2) | Run 0 (rule): seconds per unit | Run 2 (LP): seconds per unit |
|---|---|---|---|
| per run (load and bind) | 1 | 298.08 ms | 298.08 ms |
| per month (market, read-back per month, Cells, plan checks) | 600 | 2.77 ms | 2.84 ms |
| per liability model point x month (Actual) | 8,400 | 8.0 µs | 8.0 µs |
| per liability model point x month projected at the closes | 121,112 | 6.5 µs | 6.5 µs |
| per close | 50 | 30.0 µs | 30.0 µs |
| per opening package (opening receipts) | 5,000 | 1.0 µs | 1.0 µs |
| per held cohort x month (fixed cost of the monthly calls) | 11,987 / 11,831 | 18.9 µs | 18.9 µs |
| per held package x month (cost per package of the monthly calls, read-back) | 2,528,121 / 675,155 | 1.8 µs | 3.8 µs |
| per decision (ladders, unit tables, pool, decide, risk) | 49 | 108.41 ms | 125.16 ms |

Run time = sum over drivers of quantity x seconds per unit. The cost per package-month
differs between the strategies (they hold different instruments and different cohort sizes),
so the formula is per strategy.

Validated on W1 at three other sizes that were run (opening packages N, months T; three plain
runs each; `attribution.json: validation`):

| Size | Run | Measured median s (spread) | Component model s (residual) | Formula s (residual) |
|---|---|---|---|---|
| N = 2,500, T = 600 | 0 | 11.94 (3 %) | 11.40 (4.5 %) | 12.32 (-3.2 %) |
| N = 5,000, T = 240 | 0 | 6.09 (9 %) | 6.74 (-10.6 %) | 5.57 (8.6 %) |
| N = 1,000, T = 120 | 0 | 1.99 (17 %) | 2.33 (-16.9 %) | 2.28 (-14.5 %) |
| N = 2,500, T = 600 | 2 | 11.55 (2 %) | 10.51 (8.9 %) | 11.35 (1.8 %) |
| N = 5,000, T = 240 | 2 | 6.09 (7 %) | 6.34 (-4.1 %) | 5.51 (9.6 %) |
| N = 1,000, T = 120 | 2 | 2.05 (4 %) | 2.42 (-17.9 %) | 2.51 (-22.4 %) |

At N = 2,500, T = 600 and N = 5,000, T = 240 both stay within about 11 %. At N = 1,000,
T = 120 (a 2-second run) both over-predict by 15-22 %: there the fixed costs per call and per
run are a larger share, and the run itself is noisy.

## 5. Method

**Components and units of work.** Every component is a piece of work the model repeats: one
call of a library function (value one cohort at one month, build one unit table, decide
once), one Cell evaluation, one liability valuation, one loan-kernel projection. Its time per
call is fitted as `a + b x N`: `a` the fixed cost of a call, `b` the cost per item (a package,
a candidate, a model point x month, a loan x view x month), `N` the items of that call.

**Unit costs, measured apart from the full-size runs.**

* *Direct calls* (`units_lib.py`): W1 compiled runs to month 300 (rule, then LP) while real
  calls are captured: the opening cohort at several months, the run's own purchased cohorts
  at several ages, the struck candidate pool at decisions 11, 119 and 299, three decisions of
  each strategy, market contexts. Each captured call is repeated on its first N = 1, 10, 100,
  1,000 and 5,000 packages (every per-package and per-leg argument cut alike), by instrument
  family as well, in loops of at least 20 ms, 5 repeats, the minimum kept; the decisions are
  re-decided on their captured inputs with the candidates cut to 10, 100, 1,000 and all. The
  bench runs three times in fresh processes; the middle run per point is used (the fastest as
  a sensitivity). Fit quality, R² median by function (`attribution.json: direct_call_fit_quality`):
  dval 0.95, expected_ladder 0.98, expected_ladder_p 0.67, expected_ladder_pool 0.83, months_held 1.00, mtm_by_netting 0.98, receipts_ccy 0.92, receipts_table 0.32, struck_pool 0.93, unit_table 0.99, unit_table_p 0.98, unit_table_pool 1.00, value_risk 0.99, value_risk_p 1.00, values 1.00, values_p 1.00; the worst relative residuals are at the one-package points.
* *Separate small models*: a tiny model of the modelx machinery (`units_cells.py`: a Cell
  evaluation, a cache hit, an item space, exported and compiled); W1 at 1,000 packages and
  120 months (`sizes.py`: the library functions without a direct-call bench, and the Cells'
  cost per evaluation = the compiled run's time outside every library call over the exported
  twin's evaluations); the small W1-ABS model (T = 48, 12-loan deals: the supplier Cells' cost
  per evaluation and its library calls).
* *Direct calls on the full model, one item at a time*: the liabilities at 7 closes
  (`units_liab.py`, fitted against model point x months projected), the read-back's Cells at
  25 sample months (`units_readback.py`), the loan kernel (`units_abs.py`: deal runs and node
  runs with one and seven views at node months 0-240, loans cut to 1-1,000, fitted
  `a + c1 x loan-months + c2 x loan-view-months`; deal runs R² 0.95, node runs R² 0.98).

**Counts.** `instr.py` wraps every library function the Cells call (calls, exclusive seconds,
items, the month, the cohort's origin and age, the caller, the instrument family) and, on the
exported model only, every Cell formula (evaluations = cache misses). The compiled model
cannot be counted from inside (its Cells are compiled code with no Python frame per
evaluation), so its Cell evaluations are those of the exported model on the same inputs: the
compiled package is generated from the same formulas and caches, and compiled and exported
agree to the last digit over 600 months, so the same Cells are evaluated the same number of
times. Library calls of the compiled runs are counted directly.

**Expected counts** come from the model's structure read after the run: the cohorts held
before and after each month, the decisions, the stresses (2), the shared opening cohort (its
valuations are path-level Cells), the deals and their nodes (the nodes counted on the
exported twin). Where a formula exists, observed and expected agree exactly (for example
monthly valuation of the book 11,958 / 11,958; derivative valuation (margin, stresses) 4,007 / 4,007; unit tables 1,014 / 1,014; abs: loan kernel 5,898 / 5,898).

**Measured seconds per component.** Every phase (market, liabilities, opening receipts, run,
read-back, ABS supplier) is timed in plain runs (no instrumentation; 3 repeats, 5 for W1 with
ABS; median). Within a phase the seconds are split in the proportions of the instrumented runs
after removing the instrumentation's own cost (calibrated: 88 ns inside the wrapped frame and 135 ns charged to the caller per wrapped call; the bookkeeping, 166 ns per call, is timed and kept out of every frame; `attribution.json: wrapper_cost`).
Code outside every wrapper (the Cells' own work in a compiled run) is the phase less the
wrapped calls. The liabilities' split is timed in the plain runs themselves.

**Predicted seconds** = sum over the run's calls of `a + b x N`, with `a` and `b` read at the
call's month or cohort age and family mix; for functions without a direct-call bench, the
small model's `a + b x N`; for the Cells, evaluations x cost per evaluation on the small
model.

**Machine speed.** Before every job since the W1-ABS reruns, a fixed probe (a pure-Python
loop and a numpy sum) is timed and logged (`results/probe.jsonl`), to tell a slow machine from
a slow model.

## 6. Limits, flagged residuals, and what could not be attributed

* **The host has slow spells.** The probe's Python loop takes 0.065 s at best (`results/probe.jsonl`); before W1-ABS run 2's slow repeats its median over five tries was 0.091-0.106 s, and those runs' totals are 10-16 s above the quiet repeats. An earlier set of W1-ABS run 2's runs, made before
  the probe existed, is kept in `results/abs/noisy_first_set/`. The trial proxy's run 16 has a
  16 % spread over its three repeats. Read differences of 10-15 % in a single run
  as within noise.
* **Small calls cost more inside the run than in a hot loop.** Most flagged rows (receipts,
  collateral and netting, market contexts, derivative margin, trade application, the
  decision's shared steps) are small per-call functions measured 25-70 % above prediction.
  The same calls in the run against a hot loop (`attribution.json: in_run_vs_hot_r0`):
  assetlib.values on opening cohorts 1.2 x; assetlib.values on pool cohorts 1.4 x; assetlib.values on purchased cohorts 1.5 x; portfoliolib.receipts_ccy on opening cohorts 3.0 x; portfoliolib.receipts_ccy on purchased cohorts 1.8 x; portfoliolib.mtm_by_netting on opening cohorts 2.6 x; portfoliolib.mtm_by_netting on purchased cohorts 1.9 x; marketlib.make_context on other cohorts 4.9 x; assetlib.value_risk on pool cohorts 1.3 x; assetlib.value_risk on purchased cohorts 1.3 x; decision.expected_ladder on opening cohorts 0.6 x; decision.expected_ladder on pool cohorts 1.8 x; decision.expected_ladder on purchased cohorts 2.6 x; decision.unit_table on pool cohorts 2.7 x; decision.unit_table on purchased cohorts 1.4 x. Between two calls on one cohort the run touches every other cohort and its model
  state, so a call starts with cold caches; timing the same calls after reading 4-256 MB
  between calls (`results/units/cold_w1.json`) brackets this from above. It is not modelled.
  The garbage collector is not the cause (0.14 s in W1 run 0's run phase;
  `attribution.json: side.gc`).
* **Rows predicted too high**: unit tables and the rule's decision in the trial; their benches
  rebuild or re-decide on a captured state, which is not the run's.
* **Compiled Cell evaluations are inferred** from the exported twin (exact by construction,
  not counted in the compiled run), and their cost per evaluation from the small model.
* **ABS.** The supplier Cells are predicted at 54 ns per evaluation from the small
  model (T = 48, 12-loan deals) and measured at about 91 ns in the run
  (79.9 million evaluations), probably the longer arrays at T = 600. The leg books:
  9,810 calls against 8,824 Node.book evaluations; the difference is not explained by
  the structure, and their per-call cost captured early in the supplier is below the in-run
  cost. The loan kernel: the cost per loan depends on how many loans in a call share a
  prepayment key and how long they run; the fit's worst residual on calls of 100 loans or more
  is 36 % (deal runs), 45 % (node runs). The fit is unweighted (the run's calls are large); its intercept is not the
  time of a one-loan call.
* **W1 with ABS run 2's portfolio run** measures 13.74 s (median) against W1 run 2's
  predicted 8.86 s; its two quiet repeats are 10.89 and 11.79 s. The supplied ABS
  rows add some calls of the decision functions; the rest is not attributed.
* **Load and bind of W1 with ABS** is not predicted (it loads the exported W1-ABS to bind its
  inputs).
* **The trial proxy is one path in one process**; a Bermuda best estimate runs nine paths on
  four workers. The per-best-estimate seconds are inferred (x 69, / 4), not
  measured.
* **Not run**: W1 with ABS at another size (its scaling with deals and loans is not
  validated); the exact (LP) Bermuda trial.
* **Commit trailers**: the commits carry the trailers the task specified (Claude Fable 5.2);
  the session's harness asked for a different model name in that line.

## 7. Reproduce

`bash devnotes/alm/perf/rerun.sh` (builds under `$ALM_BUILD`, then `measure.sh core`,
`measure_abs.sh`, `attribute.py`, `report.py`; resumable: a job whose result file exists is
skipped; about 1.5 hours). `PROGRESS.md` has the environment and the resume steps. Scripts:
`full_run.py` (plain, instrumented, Cell-count and gc runs), `abs_run.py`, `instr.py`,
`units_*.py`, `sizes.py`, `probe.py`, `attribute.py`, `report.py`.
