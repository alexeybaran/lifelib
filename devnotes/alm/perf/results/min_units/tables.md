### W1 run 0 (rule), compiled

Measured (plain runs, load included): min 13.84 s, median 13.93 s, max 14.23 s (3 repeats, spread 3 %). Predicted 12.57 s. Residual 1.36 s (9.8 % of the median); sum of absolute component differences 1.85 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,214 | 3.39 | 3.39 | -0.00 (-0 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 77.64 µs | 1.51 µs | 49 / 49 | 1,006 | 1.34 | 1.56 | 0.22 (14 %) |
| Expected ladders | per cohort x decision; item = package | 14.12 µs | 1.42 µs | 3,042 / - | 343 | 1.52 | 1.53 | 0.01 (0 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.01 µs | 280 ns | 11,958 / 11,958 | 305 | 1.14 | 1.48 | 0.34 (23 %) |
| Unit tables | per cohort x decision; item = package | 275.21 µs | 431 ns | 1,014 / 1,014 | 343 | 1.06 | 0.93 | -0.13 (-14 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.63 | -0.02 (-3 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.29 µs | - | 62,728 / - | - | 0.65 | 0.63 | -0.01 (-2 %) |
| Decide: rule | per decision | 11.63 ms per decision | - | 49 / 49 | 0 | 0.57 | 0.54 | -0.03 (-6 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.49 | 0.08 (17 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 361 ns | 70 ns | 4,007 / 4,007 | 335 | 0.28 | 0.43 | 0.14 (34 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 10.77 µs | 1.20 µs | 965 / 965 | 309 | 0.37 | 0.39 | 0.02 (6 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.36 | 0.06 (17 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 1.83 ms per decision | - | 49 / 49 | 7,094 | 0.09 | 0.31 | 0.22 (71 %) |
| Trade application (!) | per month with trades; item = package held | 26.51 µs | 6 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.08 µs | 8 ns | 11,958 / 11,958 | 305 | 0.13 | 0.22 | 0.10 (43 %) |
| Read-back: library (!) | per call; item = package | 1.19 µs | 34 ns | 4,048 / - | 302 | 0.12 | 0.20 | 0.08 (39 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.09 (47 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.04 µs | 0 | 909 / - | 1 | 0.06 | 0.18 | 0.12 (68 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (3 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (5 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | -0.00 (-0 %) |
| Opening receipts table | per run; item = package of the opening book | 198.81 µs | 287 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (87 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.02 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (41 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-22 %) |
| **Total** | | | | | | **12.57** | **13.93** | **1.36 (9.8 %)** |

### W1 run 0 (rule), exported (pure Python)

Measured (plain runs, load included): min 47.81 s, median 48.89 s, max 49.28 s (3 repeats, spread 3 %). Predicted 46.65 s. Residual 2.24 s (4.6 % of the median); sum of absolute component differences 3.02 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 29.15 | 0.60 (2 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 5.92 | 0.04 (1 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 4,214 | 3.76 | 3.46 | -0.30 (-9 %) |
| Expected ladders | per cohort x decision; item = package | 14.12 µs | 1.42 µs | 3,042 / - | 343 | 1.52 | 1.58 | 0.06 (4 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 77.64 µs | 1.51 µs | 49 / 49 | 1,006 | 1.34 | 1.53 | 0.20 (13 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.01 µs | 280 ns | 12,007 / 11,958 | 304 | 1.14 | 1.53 | 0.38 (25 %) |
| Unit tables | per cohort x decision; item = package | 275.21 µs | 431 ns | 1,014 / 1,014 | 343 | 1.06 | 0.93 | -0.13 (-14 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.77 µs | - | 62,728 / - | - | 0.49 | 0.75 | 0.26 (35 %) |
| Decide: rule | per decision | 11.63 ms per decision | - | 49 / 49 | 0 | 0.57 | 0.53 | -0.04 (-8 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.44 | 0.07 (15 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 361 ns | 70 ns | 4,007 / 4,007 | 335 | 0.28 | 0.43 | 0.15 (34 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 10.77 µs | 1.20 µs | 965 / 965 | 309 | 0.37 | 0.39 | 0.02 (5 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.32 | 0.11 (34 %) |
| Trade application (!) | per month with trades; item = package held | 26.72 µs | 5 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.08 µs | 8 ns | 11,958 / 11,958 | 305 | 0.13 | 0.23 | 0.10 (45 %) |
| Read-back: library (!) | per call; item = package | 1.19 µs | 34 ns | 4,048 / - | 302 | 0.12 | 0.20 | 0.08 (41 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.04 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.11 (67 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 1.83 ms per decision | - | 49 / 49 | 7,094 | 0.09 | 0.17 | 0.08 (47 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (3 %) |
| Opening receipts table | per run; item = package of the opening book | 198.81 µs | 287 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.04 (89 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.03 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (40 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-43 %) |
| **Total** | | | | | | **46.65** | **48.89** | **2.24 (4.6 %)** |

### W1 run 2 (LP), compiled

Measured (plain runs, load included): min 12.33 s, median 12.82 s, max 13.24 s (3 repeats, spread 7 %). Predicted 11.31 s. Residual 1.50 s (11.7 % of the median); sum of absolute component differences 2.61 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Expected ladders | per cohort x decision; item = package | 14.15 µs | 1.34 µs | 3,003 / - | 375 | 1.55 | 1.69 | 0.14 (8 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 77.64 µs | 1.51 µs | 49 / 49 | 1,006 | 1.34 | 1.58 | 0.24 (15 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 17.68 ms per decision | - | 174 / - | 1,152 | 0.87 | 1.28 | 0.41 (32 %) |
| Monthly valuation of the book | per cohort x month; item = package | 10.01 µs | 289 ns | 11,802 / 11,802 | 338 | 1.27 | 1.18 | -0.09 (-8 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 1,125 | 1.16 | 1.00 | -0.16 (-16 %) |
| Unit tables | per cohort x decision; item = package | 274.68 µs | 449 ns | 1,001 / 1,001 | 375 | 1.06 | 0.94 | -0.13 (-13 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 62,148 / - | - | 0.68 | 0.66 | -0.02 (-3 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.60 | -0.04 (-7 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 365 ns | 68 ns | 3,955 / 3,955 | 367 | 0.30 | 0.54 | 0.24 (44 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.55 ms per decision | - | 49 / 49 | 7,652 | 0.17 | 0.50 | 0.33 (66 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 10.77 µs | 1.23 µs | 952 / 952 | 342 | 0.41 | 0.28 | -0.13 (-45 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.39 | 0.09 (24 %) |
| Decide: LP build and extraction | per decision | 6.53 ms per decision | - | 49 / - | 0 | 0.32 | 0.36 | 0.04 (11 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.06 µs | 8 ns | 11,802 / 11,802 | 338 | 0.13 | 0.25 | 0.12 (49 %) |
| Trade application | per month with trades; item = package held | 24.82 µs | 5 ns | 649 / - | 6,656 | 0.14 | 0.18 | 0.04 (24 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 28,441 / - | 339 | 0.10 | 0.18 | 0.08 (44 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.04 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.12 (67 %) |
| Read-back: library | per call; item = package | 1.29 µs | 34 ns | 3,996 / - | 336 | 0.13 | 0.17 | 0.04 (21 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.16 | 0.01 (9 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.08 | 0.01 (12 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.01 (10 %) |
| Opening receipts table | per run; item = package of the opening book | 198.81 µs | 287 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (86 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.02 | 0.01 (49 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (20 %) |
| **Total** | | | | | | **11.31** | **12.82** | **1.50 (11.7 %)** |

### W1 run 2 (LP), exported (pure Python)

Measured (plain runs, load included): min 46.92 s, median 48.75 s, max 50.32 s (3 repeats, spread 7 %). Predicted 45.47 s. Residual 3.28 s (6.7 % of the median); sum of absolute component differences 4.80 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 30.08 | 1.53 (5 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 6.05 | 0.17 (3 %) |
| Read-back: Cells (limit check and the rest) (!) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 1,125 | 1.64 | 1.05 | -0.59 (-56 %) |
| Expected ladders | per cohort x decision; item = package | 14.15 µs | 1.34 µs | 3,003 / - | 375 | 1.55 | 1.62 | 0.07 (4 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 77.64 µs | 1.51 µs | 49 / - | 1,006 | 1.34 | 1.55 | 0.21 (14 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.01 µs | 289 ns | 11,851 / - | 338 | 1.28 | 1.03 | -0.25 (-24 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 17.68 ms per decision | - | 174 / - | 1,152 | 0.87 | 1.24 | 0.37 (30 %) |
| Unit tables | per cohort x decision; item = package | 274.68 µs | 449 ns | 1,001 / - | 375 | 1.06 | 0.91 | -0.15 (-17 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.81 µs | - | 62,148 / - | - | 0.49 | 0.64 | 0.16 (24 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 365 ns | 68 ns | 3,955 / - | 367 | 0.30 | 0.51 | 0.22 (42 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.55 ms per decision | - | 49 / - | 7,652 | 0.17 | 0.51 | 0.34 (66 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.43 | 0.06 (14 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 10.77 µs | 1.23 µs | 952 / - | 342 | 0.41 | 0.26 | -0.15 (-60 %) |
| Decide: LP build and extraction | per decision | 6.53 ms per decision | - | 49 / - | 0 | 0.32 | 0.34 | 0.02 (4 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.31 | 0.10 (32 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.06 µs | 8 ns | 11,802 / - | 338 | 0.13 | 0.22 | 0.09 (42 %) |
| Read-back: library | per call; item = package | 1.29 µs | 34 ns | 3,996 / - | 336 | 0.13 | 0.17 | 0.04 (23 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 28,441 / - | 339 | 0.10 | 0.17 | 0.07 (42 %) |
| Trade application | per month with trades; item = package held | 24.98 µs | 4 ns | 649 / - | 6,656 | 0.13 | 0.17 | 0.03 (21 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.04 µs | 0 | 909 / - | 1 | 0.06 | 0.16 | 0.11 (65 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.00 (1 %) |
| Opening receipts table | per run; item = package of the opening book | 198.81 µs | 287 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (87 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.01 | 0.01 (42 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-30 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (34 %) |
| **Total** | | | | | | **45.47** | **48.75** | **3.28 (6.7 %)** |

### Bermuda trial proxy, run 15, compiled

Measured (plain runs, load included): min 14.26 s, median 15.05 s, max 15.19 s (3 repeats, spread 6 %). Predicted 12.68 s. Residual 2.37 s (15.7 % of the median); sum of absolute component differences 2.58 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,157 | 3.35 | 3.53 | 0.18 (5 %) |
| Expected ladders | per cohort x decision; item = package | 14.12 µs | 1.43 µs | 3,042 / - | 339 | 1.52 | 1.65 | 0.13 (8 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.01 µs | 280 ns | 11,958 / 11,958 | 302 | 1.13 | 1.54 | 0.42 (27 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 77.64 µs | 1.51 µs | 49 / 49 | 1,006 | 1.34 | 1.41 | 0.07 (5 %) |
| Unit tables | per cohort x decision; item = package | 275.21 µs | 431 ns | 1,014 / 1,014 | 339 | 1.05 | 0.95 | -0.11 (-11 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 10.94 µs | - | 62,827 / - | - | 0.69 | 0.95 | 0.27 (28 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.61 | -0.03 (-6 %) |
| Decide: rule | per decision | 11.63 ms per decision | - | 49 / 49 | 0 | 0.57 | 0.49 | -0.08 (-16 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 361 ns | 70 ns | 4,007 / 4,007 | 331 | 0.28 | 0.41 | 0.13 (31 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 10.77 µs | 1.20 µs | 965 / 965 | 306 | 0.36 | 0.38 | 0.02 (5 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.47 µs | 8 ns | 11,958 / 11,958 | 302 | 0.15 | 0.38 | 0.23 (61 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.35 | 0.06 (16 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 1.83 ms per decision | - | 49 / 49 | 7,025 | 0.09 | 0.32 | 0.23 (72 %) |
| Trade application (!) | per month with trades; item = package held | 26.52 µs | 6 ns | 649 / - | 6,013 | 0.13 | 0.24 | 0.11 (45 %) |
| Read-back: library (!) | per call; item = package | 1.19 µs | 34 ns | 4,048 / - | 299 | 0.12 | 0.21 | 0.09 (43 %) |
| Haircut clock (months held) (!) | per cohort x month with a haircut rule; item = package | 7.61 µs | 5 ns | 12,927 / - | 0 | 0.11 | 0.20 | 0.09 (44 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.87 µs | 5 ns | 28,818 / - | 302 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.04 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.12 (67 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (2 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (3 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (2 %) |
| Opening receipts table | per run; item = package of the opening book | 198.81 µs | 287 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (86 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.02 | 0.02 (72 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 151 | 0.01 | 0.01 | 0.01 (47 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| **Total** | | | | | | **12.68** | **15.05** | **2.37 (15.7 %)** |

### Bermuda trial proxy, run 16 after run 15 (the trial), compiled

Measured (plain runs, load included): min 9.68 s, median 10.10 s, max 11.20 s (3 repeats, spread 16 %). Predicted 9.48 s. Residual 0.62 s (6.1 % of the median); sum of absolute component differences 1.93 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,470 | 3.58 | 3.85 | 0.27 (7 %) |
| Expected ladders | per cohort x decision; item = package | 14.12 µs | 1.38 µs | 3,147 / - | 345 | 1.55 | 1.48 | -0.07 (-5 %) |
| Unit tables (!) | per cohort x decision; item = package | 271.86 µs | 435 ns | 1,049 / 1,049 | 345 | 1.07 | 0.79 | -0.28 (-36 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 60,329 / - | - | 0.66 | 0.79 | 0.13 (16 %) |
| Monthly valuation of the book | per cohort x month; item = package | 10.02 µs | 279 ns | 12,018 / 12,018 | 168 | 0.68 | 0.78 | 0.10 (13 %) |
| Decide: rule | per decision | 11.63 ms per decision | - | 49 / 49 | 0 | 0.57 | 0.48 | -0.09 (-19 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 1.83 ms per decision | - | 49 / 49 | 7,393 | 0.09 | 0.41 | 0.32 (78 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.44 µs | 8 ns | 12,379 / 12,379 | 309 | 0.16 | 0.37 | 0.21 (58 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 355 ns | 68 ns | 4,147 / 4,147 | 338 | 0.29 | 0.23 | -0.07 (-29 %) |
| Trade application (!) | per month with trades; item = package held | 26.51 µs | 6 ns | 649 / - | 6,376 | 0.13 | 0.21 | 0.08 (37 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 10.79 µs | 1.03 µs | 970 / 970 | 168 | 0.18 | 0.21 | 0.03 (13 %) |
| Read-back: library (!) | per call; item = package | 1.17 µs | 34 ns | 4,192 / - | 306 | 0.13 | 0.20 | 0.07 (36 %) |
| Haircut clock (months held) (!) | per cohort x month with a haircut rule; item = package | 7.61 µs | 5 ns | 13,383 / - | 0 | 0.12 | 0.19 | 0.08 (39 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.86 µs | 5 ns | 29,836 / - | 309 | 0.10 | 0.17 | 0.07 (40 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 221.55 µs | 308 ns | 245 / 0 | 805 | 0.11 | 0.14 | 0.03 (20 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.01 (9 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,384 | 0.01 | 0.03 | 0.03 (81 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 25 ns | 49 / - | 164 | 0.01 | 0.01 | 0.01 (41 %) |
| Scenario path, fixings, market Cells | per month of the path | - | - | - / - | - | - | 0.00 | - (- %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | - | - | - / - | - | - | 0.00 | - (- %) |
| Opening receipts table | per run; item = package of the opening book | - | - | - / - | - | - | 0.00 | - (- %) |
| **Total** | | | | | | **9.48** | **10.10** | **0.62 (6.1 %)** |

### W1 with ABS, run 0 (rule), compiled

Measured (plain runs, load included): min 58.24 s, median 59.47 s, max 63.38 s (5 repeats, spread 9 %). Predicted 58.29 s. Residual 1.18 s (2.0 % of the median); sum of absolute component differences 12.65 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| ABS: loan kernel | per call (a deal on the realised path, or a node: its live loans x views); item = loan x view x month projected | 769.47 µs | 29 ns | 5,898 / 5,898 | 201,567 | 38.65 | 32.65 | -5.99 (-18 %) |
| Portfolio run (as W1, plus the supplied rows) | phase (see the W1 table) | - | - | - / - | - | 7.44 | 9.29 | 1.85 (20 %) |
| ABS: supplier Cells (deal, node, view waterfall) (!) | per Cell evaluation (waterfall: per view x month x tranche) | 54 ns | - | 79,885,540 / - | - | 4.35 | 7.23 | 2.88 (40 %) |
| Read-back (month_row) | phase (see the W1 table) | - | - | - / - | - | 3.51 | 3.56 | 0.05 (2 %) |
| ABS: tranche leg books (!) | per view read at a node (4 tranches) | 189.92 µs | - | 9,810 / 8,824 | 0 | 1.86 | 2.93 | 1.06 (36 %) |
| ABS: spread risk at risk nodes (!) | per risk node | 1.93 ms | - | 497 / 497 | 4 | 0.96 | 1.40 | 0.44 (32 %) |
| Liabilities (Actual, valuations, sensitivities) | phase (see the W1 table) | - | - | - / - | - | 0.86 | 0.95 | 0.10 (10 %) |
| Market (path, fixings, contexts) (!) | phase (see the W1 table) | - | - | - / - | - | 0.46 | 0.60 | 0.14 (23 %) |
| Load and bind (W1-ABS inputs bound) | per run | - | - | - / - | - | - | 0.40 | - (- %) |
| ABS: tranche valuation (leg kernel) (!) | per view read at a node | 18.88 µs | - | 9,810 / 8,824 | 0 | 0.19 | 0.10 | -0.09 (-91 %) |
| ABS: market contexts of the views | per context | 62.04 µs | - | 90 / - | 1 | 0.01 | 0.04 | 0.04 (87 %) |
| ABS: spread calibration | per deal | 272.96 µs | - | 24 / - | 0 | 0.01 | 0.01 | 0.00 (19 %) |
| **Total** | | | | | | **58.29** | **59.47** | **1.18 (2.0 %)** |

### W1 with ABS, run 2 (LP), compiled

Measured (plain runs, load included): min 57.41 s, median 67.94 s, max 74.08 s (5 repeats, spread 29 %). Predicted 57.04 s. Residual 10.90 s (16.0 % of the median); sum of absolute component differences 13.34 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| ABS: loan kernel | per call (a deal on the realised path, or a node: its live loans x views); item = loan x view x month projected | 769.47 µs | 29 ns | 5,898 / 5,898 | 201,567 | 38.65 | 37.08 | -1.57 (-4 %) |
| Portfolio run (as W1, plus the supplied rows) (!) | phase (see the W1 table) | - | - | - / - | - | 8.41 | 13.74 | 5.34 (39 %) |
| ABS: supplier Cells (deal, node, view waterfall) (!) | per Cell evaluation (waterfall: per view x month x tranche) | 54 ns | - | 79,885,540 / - | - | 4.35 | 7.95 | 3.60 (45 %) |
| ABS: tranche leg books (!) | per view read at a node (4 tranches) | 189.92 µs | - | 9,810 / 8,824 | 0 | 1.86 | 3.25 | 1.39 (43 %) |
| ABS: spread risk at risk nodes (!) | per risk node | 1.93 ms | - | 497 / 497 | 4 | 0.96 | 1.56 | 0.60 (38 %) |
| Read-back (month_row) | phase (see the W1 table) | - | - | - / - | - | 1.29 | 1.47 | 0.18 (12 %) |
| Liabilities (Actual, valuations, sensitivities) (!) | phase (see the W1 table) | - | - | - / - | - | 0.86 | 1.08 | 0.22 (20 %) |
| Market (path, fixings, contexts) (!) | phase (see the W1 table) | - | - | - / - | - | 0.46 | 0.79 | 0.33 (42 %) |
| Load and bind (W1-ABS inputs bound) | per run | - | - | - / - | - | - | 0.45 | - (- %) |
| ABS: tranche valuation (leg kernel) (!) | per view read at a node | 18.88 µs | - | 9,810 / 8,824 | 0 | 0.19 | 0.11 | -0.08 (-70 %) |
| ABS: market contexts of the views | per context | 62.04 µs | - | 90 / - | 1 | 0.01 | 0.04 | 0.04 (87 %) |
| ABS: spread calibration | per deal | 272.96 µs | - | 24 / - | 0 | 0.01 | 0.01 | 0.00 (23 %) |
| **Total** | | | | | | **57.04** | **67.94** | **10.90 (16.0 %)** |
