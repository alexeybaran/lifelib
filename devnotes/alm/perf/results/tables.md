### W1 run 0 (rule), compiled

Measured (plain runs, load included): min 13.84 s, median 13.93 s, max 14.23 s (3 repeats, spread 3 %). Predicted 12.10 s. Residual 1.83 s (13.1 % of the median); sum of absolute component differences 2.58 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,214 | 3.39 | 3.39 | -0.00 (-0 %) |
| Candidate pool: strike and valuation (!) | per decision; item = candidate | 75.29 µs | 1.24 µs | 49 / 49 | 1,006 | 1.11 | 1.56 | 0.45 (29 %) |
| Expected ladders | per cohort x decision; item = package | 13.94 µs | 1.42 µs | 3,042 / - | 343 | 1.52 | 1.53 | 0.01 (0 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.06 µs | 181 ns | 11,958 / 11,958 | 305 | 0.78 | 1.48 | 0.70 (47 %) |
| Unit tables | per cohort x decision; item = package | 273.52 µs | 413 ns | 1,014 / 1,014 | 343 | 1.04 | 0.93 | -0.12 (-13 %) |
| Decide: rule (!) | per decision | 14.58 ms per decision | - | 49 / 49 | 0 | 0.71 | 0.54 | -0.18 (-33 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.63 | -0.02 (-3 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.29 µs | - | 62,728 / - | - | 0.65 | 0.63 | -0.01 (-2 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.49 | 0.08 (17 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 680 ns | 77 ns | 4,007 / 4,007 | 335 | 0.32 | 0.43 | 0.11 (26 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 9.42 µs | 927 ns | 965 / 965 | 309 | 0.29 | 0.39 | 0.10 (27 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.36 | 0.06 (17 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.56 ms per decision | - | 49 / 49 | 7,094 | 0.13 | 0.31 | 0.18 (59 %) |
| Trade application (!) | per month with trades; item = package held | 26.51 µs | 5 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.32 µs | 5 ns | 11,958 / 11,958 | 305 | 0.12 | 0.22 | 0.10 (44 %) |
| Read-back: library (!) | per call; item = package | 1.26 µs | 35 ns | 4,048 / - | 302 | 0.13 | 0.20 | 0.07 (37 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.94 µs | 4 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.08 (46 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.77 µs | 0 | 909 / - | 1 | 0.06 | 0.18 | 0.12 (68 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (3 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (5 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | -0.00 (-0 %) |
| Opening receipts table | per run; item = package of the opening book | 198.77 µs | 283 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (88 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.02 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (41 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-22 %) |
| **Total** | | | | | | **12.10** | **13.93** | **1.83 (13.1 %)** |

### W1 run 0 (rule), exported (pure Python)

Measured (plain runs, load included): min 47.81 s, median 48.89 s, max 49.28 s (3 repeats, spread 3 %). Predicted 46.19 s. Residual 2.70 s (5.5 % of the median); sum of absolute component differences 3.75 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 29.15 | 0.60 (2 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 5.92 | 0.04 (1 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 4,214 | 3.76 | 3.46 | -0.30 (-9 %) |
| Expected ladders | per cohort x decision; item = package | 13.94 µs | 1.42 µs | 3,042 / - | 343 | 1.52 | 1.58 | 0.05 (3 %) |
| Candidate pool: strike and valuation (!) | per decision; item = candidate | 75.29 µs | 1.24 µs | 49 / 49 | 1,006 | 1.11 | 1.53 | 0.43 (28 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.06 µs | 181 ns | 12,007 / 11,958 | 304 | 0.78 | 1.53 | 0.74 (49 %) |
| Unit tables | per cohort x decision; item = package | 273.52 µs | 413 ns | 1,014 / 1,014 | 343 | 1.04 | 0.93 | -0.11 (-12 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.77 µs | - | 62,728 / - | - | 0.49 | 0.75 | 0.26 (35 %) |
| Decide: rule (!) | per decision | 14.58 ms per decision | - | 49 / 49 | 0 | 0.71 | 0.53 | -0.18 (-35 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.44 | 0.07 (15 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 680 ns | 77 ns | 4,007 / 4,007 | 335 | 0.32 | 0.43 | 0.12 (27 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 9.42 µs | 927 ns | 965 / 965 | 309 | 0.29 | 0.39 | 0.10 (26 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.32 | 0.11 (34 %) |
| Trade application (!) | per month with trades; item = package held | 26.72 µs | 5 ns | 649 / - | 6,081 | 0.13 | 0.24 | 0.11 (46 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.32 µs | 5 ns | 11,958 / 11,958 | 305 | 0.12 | 0.23 | 0.11 (46 %) |
| Read-back: library (!) | per call; item = package | 1.26 µs | 35 ns | 4,048 / - | 302 | 0.13 | 0.20 | 0.08 (39 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.94 µs | 4 ns | 28,818 / - | 305 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.77 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.11 (66 %) |
| Decide: shared steps (posting, buffer, mandate objects) | per decision | 2.56 ms per decision | - | 49 / 49 | 7,094 | 0.13 | 0.17 | 0.04 (26 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (3 %) |
| Opening receipts table | per run; item = package of the opening book | 198.77 µs | 283 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.04 (89 %) |
| Funding sale | per funding month | 108.09 µs | 0 | 1 / - | 5,208 | 0.01 | 0.03 | 0.02 (76 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 153 | 0.01 | 0.01 | 0.01 (40 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-43 %) |
| **Total** | | | | | | **46.19** | **48.89** | **2.70 (5.5 %)** |

### W1 run 2 (LP), compiled

Measured (plain runs, load included): min 12.33 s, median 12.82 s, max 13.24 s (3 repeats, spread 7 %). Predicted 10.53 s. Residual 2.29 s (17.8 % of the median); sum of absolute component differences 2.97 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Expected ladders | per cohort x decision; item = package | 13.97 µs | 1.40 µs | 3,003 / - | 375 | 1.62 | 1.69 | 0.08 (5 %) |
| Candidate pool: strike and valuation (!) | per decision; item = candidate | 75.29 µs | 1.24 µs | 49 / 49 | 1,006 | 1.11 | 1.58 | 0.47 (30 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 17.24 ms per decision | - | 174 / - | 1,152 | 0.84 | 1.28 | 0.43 (34 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.06 µs | 178 ns | 11,802 / 11,802 | 338 | 0.83 | 1.18 | 0.35 (30 %) |
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 1,125 | 1.16 | 1.00 | -0.16 (-16 %) |
| Unit tables | per cohort x decision; item = package | 272.99 µs | 427 ns | 1,001 / 1,001 | 375 | 1.05 | 0.94 | -0.11 (-12 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 62,148 / - | - | 0.68 | 0.66 | -0.02 (-3 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.60 | -0.04 (-7 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 687 ns | 74 ns | 3,955 / 3,955 | 367 | 0.33 | 0.54 | 0.20 (38 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.06 ms per decision | - | 49 / 49 | 7,652 | 0.15 | 0.50 | 0.35 (70 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.39 | 0.09 (24 %) |
| Decide: LP build and extraction (!) | per decision | 5.59 ms per decision | - | 49 / - | 0 | 0.27 | 0.36 | 0.08 (24 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 9.41 µs | 913 ns | 952 / 952 | 342 | 0.31 | 0.28 | -0.02 (-8 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.30 µs | 5 ns | 11,802 / 11,802 | 338 | 0.13 | 0.25 | 0.13 (50 %) |
| Trade application | per month with trades; item = package held | 24.81 µs | 5 ns | 649 / - | 6,656 | 0.13 | 0.18 | 0.04 (25 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.94 µs | 4 ns | 28,441 / - | 339 | 0.10 | 0.18 | 0.08 (43 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.77 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.12 (67 %) |
| Read-back: library | per call; item = package | 1.36 µs | 36 ns | 3,996 / - | 336 | 0.14 | 0.17 | 0.03 (17 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.16 | 0.01 (9 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.08 | 0.01 (12 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.01 (10 %) |
| Opening receipts table | per run; item = package of the opening book | 198.77 µs | 283 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (86 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.02 | 0.01 (49 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (20 %) |
| **Total** | | | | | | **10.53** | **12.82** | **2.29 (17.8 %)** |

### W1 run 2 (LP), exported (pure Python)

Measured (plain runs, load included): min 46.92 s, median 48.75 s, max 50.32 s (3 repeats, spread 7 %). Predicted 44.69 s. Residual 4.07 s (8.3 % of the median); sum of absolute component differences 4.85 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 7.77 ms | 232.66 µs | 50 / - | 2,422 | 28.55 | 30.08 | 1.53 (5 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | 8.45 ms | 45.03 µs | 50 / - | 2,422 | 5.88 | 6.05 | 0.17 (3 %) |
| Read-back: Cells (limit check and the rest) (!) | per month; item = package held | 1.22 ms | 1.14 µs | 600 / - | 1,125 | 1.64 | 1.05 | -0.59 (-56 %) |
| Expected ladders | per cohort x decision; item = package | 13.97 µs | 1.40 µs | 3,003 / - | 375 | 1.62 | 1.62 | -0.00 (-0 %) |
| Candidate pool: strike and valuation (!) | per decision; item = candidate | 75.29 µs | 1.24 µs | 49 / - | 1,006 | 1.11 | 1.55 | 0.44 (29 %) |
| Decide: LP solve (HiGHS) (!) | per HiGHS solve; item = LP row | 17.24 ms per decision | - | 174 / - | 1,152 | 0.84 | 1.24 | 0.39 (32 %) |
| Unit tables | per cohort x decision; item = package | 272.99 µs | 427 ns | 1,001 / - | 375 | 1.05 | 0.91 | -0.14 (-15 %) |
| Monthly valuation of the book | per cohort x month; item = package | 10.06 µs | 178 ns | 11,851 / - | 338 | 0.83 | 1.03 | 0.20 (19 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 7.81 µs | - | 62,148 / - | - | 0.49 | 0.64 | 0.16 (24 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 687 ns | 74 ns | 3,955 / - | 367 | 0.33 | 0.51 | 0.18 (35 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 3.06 ms per decision | - | 49 / - | 7,652 | 0.15 | 0.51 | 0.36 (71 %) |
| Scenario path, fixings, market Cells | per month of the path | 156.70 ms | 334.46 µs | 600 / - | - | 0.37 | 0.43 | 0.06 (14 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 52.85 ms | 43.14 µs | 1 / - | 8,400 | 0.42 | 0.39 | -0.03 (-8 %) |
| Decide: LP build and extraction | per decision | 5.59 ms per decision | - | 49 / - | 0 | 0.27 | 0.34 | 0.06 (18 %) |
| Load and bind (!) | per run: load the package, bind the inputs | 138.96 ms | 14.73 µs | 1 / - | 5,000 | 0.21 | 0.31 | 0.10 (32 %) |
| Held cohorts: valuation with risk | per held cohort x decision; item = package (17 risk columns) | 9.41 µs | 913 ns | 952 / - | 342 | 0.31 | 0.26 | -0.05 (-20 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 4.30 µs | 5 ns | 11,802 / - | 338 | 0.13 | 0.22 | 0.10 (43 %) |
| Read-back: library | per call; item = package | 1.36 µs | 36 ns | 3,996 / - | 336 | 0.14 | 0.17 | 0.03 (20 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.94 µs | 4 ns | 28,441 / - | 339 | 0.10 | 0.17 | 0.07 (41 %) |
| Trade application | per month with trades; item = package held | 24.98 µs | 4 ns | 649 / - | 6,656 | 0.13 | 0.17 | 0.03 (21 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.77 µs | 0 | 909 / - | 1 | 0.06 | 0.16 | 0.10 (65 %) |
| Plan checks | per month / decision | 21.90 µs | - | 649 / - | 0 | 0.06 | 0.06 | 0.00 (1 %) |
| Opening receipts table | per run; item = package of the opening book | 198.77 µs | 283 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (87 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 29 ns | 49 / - | 209 | 0.01 | 0.01 | 0.01 (43 %) |
| Liabilities: expected flows | per close | 57.16 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-30 %) |
| Funding sale | per funding month | 2.49 µs | - | 49 / - | - | 0.00 | 0.00 | 0.00 (34 %) |
| **Total** | | | | | | **44.69** | **48.75** | **4.07 (8.3 %)** |

### Bermuda trial proxy, run 15, compiled

Measured (plain runs, load included): min 14.26 s, median 15.05 s, max 15.19 s (3 repeats, spread 6 %). Predicted 12.12 s. Residual 2.94 s (19.5 % of the median); sum of absolute component differences 3.41 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,157 | 3.35 | 3.53 | 0.18 (5 %) |
| Expected ladders | per cohort x decision; item = package | 13.94 µs | 1.43 µs | 3,042 / - | 339 | 1.52 | 1.65 | 0.13 (8 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.06 µs | 183 ns | 11,958 / 11,958 | 302 | 0.78 | 1.54 | 0.77 (50 %) |
| Candidate pool: strike and valuation (!) | per decision; item = candidate | 75.29 µs | 1.24 µs | 49 / 49 | 1,006 | 1.11 | 1.41 | 0.30 (21 %) |
| Unit tables | per cohort x decision; item = package | 273.52 µs | 412 ns | 1,014 / 1,014 | 339 | 1.04 | 0.95 | -0.09 (-10 %) |
| Model code in the run (Cells) (!) | per Cell evaluation | 10.94 µs | - | 62,827 / - | - | 0.69 | 0.95 | 0.27 (28 %) |
| Decide: rule (!) | per decision | 14.58 ms per decision | - | 49 / 49 | 0 | 0.71 | 0.49 | -0.22 (-46 %) |
| Liabilities: key-rate sensitivities | per close (5 key rates); item = model point x month projected | 2.80 ms | 4.28 µs | 50 / - | 2,422 | 0.65 | 0.61 | -0.03 (-6 %) |
| Scenario path, fixings, market Cells | per month of the path | 160.88 ms | 381.75 µs | 600 / - | - | 0.40 | 0.48 | 0.08 (16 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 680 ns | 78 ns | 4,007 / 4,007 | 331 | 0.32 | 0.41 | 0.10 (23 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 9.42 µs | 933 ns | 965 / 965 | 306 | 0.28 | 0.38 | 0.10 (26 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.64 µs | 5 ns | 11,958 / 11,958 | 302 | 0.15 | 0.38 | 0.24 (62 %) |
| Load and bind | per run: load the package, bind the inputs | 206.19 ms | 18.38 µs | 1 / - | 5,000 | 0.30 | 0.35 | 0.06 (16 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.56 ms per decision | - | 49 / 49 | 7,025 | 0.13 | 0.32 | 0.19 (61 %) |
| Trade application (!) | per month with trades; item = package held | 26.51 µs | 6 ns | 649 / - | 6,013 | 0.13 | 0.24 | 0.11 (45 %) |
| Funding sale (!) | per funding month | 458 ns | 0 | 1 / - | 5,208 | 0.01 | 0.22 | 0.22 (97 %) |
| Read-back: library (!) | per call; item = package | 1.26 µs | 35 ns | 4,048 / - | 299 | 0.13 | 0.21 | 0.09 (41 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.94 µs | 4 ns | 28,818 / - | 302 | 0.10 | 0.18 | 0.08 (45 %) |
| Market contexts (!) | per context (base per node; shocked per decision x stress, per close x key rate) | 62.77 µs | 0 | 909 / - | 1 | 0.06 | 0.17 | 0.12 (67 %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | -97.09 µs | 1.23 µs | 50 / - | 2,422 | 0.14 | 0.15 | 0.00 (2 %) |
| Liabilities: projection (Actual) | per run; item = model point x month | 44.75 ms | 2.66 µs | 1 / - | 8,400 | 0.07 | 0.07 | 0.00 (3 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.00 (2 %) |
| Opening receipts table | per run; item = package of the opening book | 198.77 µs | 283 ns | 1 / - | 5,000 | 0.00 | 0.04 | 0.03 (86 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 23 ns | 49 / - | 151 | 0.01 | 0.01 | 0.01 (47 %) |
| Liabilities: expected flows | per close | 30.02 µs | 0 | 50 / - | - | 0.00 | 0.00 | -0.00 (-21 %) |
| **Total** | | | | | | **12.12** | **15.05** | **2.94 (19.5 %)** |

### Bermuda trial proxy, run 16 after run 15 (the trial), compiled

Measured (plain runs, load included): min 9.68 s, median 10.10 s, max 11.20 s (3 repeats, spread 16 %). Predicted 9.10 s. Residual 1.01 s (10.0 % of the median); sum of absolute component differences 2.64 s.

| Component | Unit of work | Fixed cost per call | Cost per item | Calls observed / expected | Items per call | Predicted s | Measured s | Difference s (%) |
|---|---|---|---|---|---|---|---|---|
| Read-back: Cells (limit check and the rest) | per month; item = package held | 395.37 µs | 1.20 µs | 600 / - | 4,470 | 3.58 | 3.85 | 0.27 (7 %) |
| Expected ladders | per cohort x decision; item = package | 13.94 µs | 1.38 µs | 3,147 / - | 345 | 1.54 | 1.48 | -0.07 (-5 %) |
| Unit tables (!) | per cohort x decision; item = package | 270.13 µs | 415 ns | 1,049 / 1,049 | 345 | 1.06 | 0.79 | -0.27 (-34 %) |
| Model code in the run (Cells) | per Cell evaluation | 10.94 µs | - | 60,329 / - | - | 0.66 | 0.79 | 0.13 (16 %) |
| Monthly valuation of the book (!) | per cohort x month; item = package | 10.06 µs | 87 ns | 12,018 / 12,018 | 168 | 0.30 | 0.78 | 0.48 (62 %) |
| Decide: rule (!) | per decision | 14.58 ms per decision | - | 49 / 49 | 0 | 0.71 | 0.48 | -0.23 (-49 %) |
| Decide: shared steps (posting, buffer, mandate objects) (!) | per decision | 2.56 ms per decision | - | 49 / 49 | 7,393 | 0.13 | 0.41 | 0.29 (70 %) |
| Receipts per cohort per month (!) | per cohort x month; item = package | 3.61 µs | 5 ns | 12,379 / 12,379 | 309 | 0.15 | 0.37 | 0.22 (59 %) |
| Derivative valuation (margin, stresses) (!) | per cohort x month, and per cohort x stress at decisions; item = package | 666 ns | 75 ns | 4,147 / 4,147 | 338 | 0.33 | 0.23 | -0.10 (-44 %) |
| Funding sale (!) | per funding month | 442 ns | 0 | 1 / - | 5,384 | 0.01 | 0.22 | 0.22 (97 %) |
| Trade application (!) | per month with trades; item = package held | 26.50 µs | 6 ns | 649 / - | 6,376 | 0.13 | 0.21 | 0.08 (38 %) |
| Held cohorts: valuation with risk (!) | per held cohort x decision; item = package (17 risk columns) | 9.39 µs | 514 ns | 970 / 970 | 168 | 0.09 | 0.21 | 0.11 (55 %) |
| Read-back: library (!) | per call; item = package | 1.24 µs | 35 ns | 4,192 / - | 306 | 0.13 | 0.20 | 0.07 (34 %) |
| Collateral and netting (!) | per cohort x netting call; item = package | 1.93 µs | 4 ns | 29,836 / - | 309 | 0.10 | 0.17 | 0.07 (40 %) |
| Candidate pool: strike and valuation | per decision; item = candidate | 221.62 µs | 308 ns | 245 / 0 | 805 | 0.11 | 0.14 | 0.03 (20 %) |
| Plan checks | per month / decision | 21.90 µs | - | 650 / - | 0 | 0.06 | 0.06 | 0.01 (9 %) |
| Cohort creation and merging | per new cohort; item = package | 31.50 µs | 24 ns | 49 / - | 164 | 0.01 | 0.01 | 0.01 (41 %) |
| Scenario path, fixings, market Cells | per month of the path | - | - | - / - | - | - | 0.00 | - (- %) |
| Liabilities: valuation at a close | per close; item = model point x month projected | - | - | - / - | - | - | 0.00 | - (- %) |
| Opening receipts table | per run; item = package of the opening book | - | - | - / - | - | - | 0.00 | - (- %) |
| **Total** | | | | | | **9.10** | **10.10** | **1.01 (10.0 %)** |
