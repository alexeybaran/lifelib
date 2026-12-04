### W1 run 0 (rule), compiled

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

### W1 run 0 (rule), exported (pure Python)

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

### W1 run 2 (LP), compiled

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

### W1 run 2 (LP), exported (pure Python)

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

### Bermuda trial proxy, run 15, compiled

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

### Bermuda trial proxy, run 16 after run 15 (the trial), compiled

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

### W1 with ABS, run 0 (rule), compiled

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

### W1 with ABS, run 2 (LP), compiled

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
