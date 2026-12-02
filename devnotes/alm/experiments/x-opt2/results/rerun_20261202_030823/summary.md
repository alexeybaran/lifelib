## Modelling layers on the X-OPT mandate (grouped sells; median of repeats, ms)

| N held | M pool | library | build | solve call | total | total min | objective - layer | duals by name | user lines | model RSS MB | peak RSS MB |
|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 5000 | 10000 | layer | 17.1 | 54.9 | 72.1 | 70.5 | - | 27 (cash[EUR], cash[USD]) | 91 | 16 | 105 |
| 5000 | 10000 | highspy | 935.4 | 90.0 | 1018.3 | 1002.6 | 1.3e-13 | 27 (cash_0, cash_1) | 61 | 21 | 111 |
| 5000 | 10000 | linopy | 523.6 | 362.6 | 886.3 | 873.3 | 3.9e-14 | 27 (cash[0], cash[1]) | 68 | 130 | 281 |
| 5000 | 10000 | pulp | 895.5 | 211.3 | 1106.8 | 1057.8 | 2.8e-14 | 27 (cash_0, cash_1) | 59 | 43 | 141 |
| 5000 | 10000 | pulp2 | 1509.3 | 264.4 | 1773.6 | 1683.7 | 6.0e-14 | 0 () | 59 | 36 | 126 |

## One decision, phase by phase (median ms; fresh process, warm-up + repeats, core 0)

| N | M | pricing k0 | sells | HiGHS | pool_eval | state | data | model | compile | solve | extract | apply | total | total min | layer | rows | cols | buys | sells | rounds | identical | traced MB |
|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 5000 | 1000 | 300 | group | default | 0.4 | 4.7 | 1.3 | 5.1 | 1.4 | 7.4 | 0.5 | 0.5 | 21.6 | 20.1 | 8.4 | 244 | 1253 | 17 | 561 | 2 | True | 8 |
| 10000 | 10000 | 300 | group | default | 3.2 | 9.9 | 2.8 | 11.0 | 2.7 | 19.8 | 0.8 | 0.6 | 51.1 | 51.0 | 17.4 | 250 | 10253 | 15 | 1297 | 4 | True | 22 |
| 10000 | 10000 | 0 | unit | default | 3.3 | 7.1 | 3.6 | 11.6 | 28.1 | 107.6 | 1.0 | 0.7 | 166.4 | 155.9 | 46.4 | 250 | 20093 | 18 | 1035 | - | True | 47 |
| 10000 | 100000 | 300 | group | default | 34.2 | 7.4 | 19.5 | 56.0 | 17.4 | 91.5 | 2.2 | 0.8 | 234.6 | 224.1 | 95.6 | 2098 | 100253 | 15 | 1208 | 5 | True | 133 |

## Basis reuse (N=10000, M=10000): the same decision under a changed target

| change | full LP cold ms | full LP warm ms | iters cold / warm | decision, pricing cold ms | decision, pricing warm ms | solve cold / warm ms | same plan (max diff) |
|---|---:|---:|---|---:|---:|---|---|
| kr x1.001 | 51.2 | 12.1 | 110 / 0 | 40.3 | 19.7 | 20.4 / 3.2 | True (1.9e-12) |
| kr x1.01 | 55.4 | 14.8 | 135 / 3 | 38.8 | 20.7 | 18.9 / 3.8 | True (6.1e-12) |
| kr x1.01, ladder x1.01 | 53.8 | 24.6 | 125 / 10 | 43.6 | 26.8 | 24.2 / 7.2 | True (1.1e-12) |
| kr x1.05 | 58.9 | 20.5 | 137 / 31 | 45.2 | 27.5 | 27.8 / 11.5 | True (4.7e-12) |

## Parallel decisions across scenarios (N=10000, M=10000, 8 decisions, BLAS threads 1; median s)

| serial | 2 threads | 4 threads | 2 processes | 4 processes | same plans |
|---:|---:|---:|---:|---:|---|
| 0.417 | 0.320 | 0.389 | 0.222 | 0.144 | True |

## Pool pre-screening on terms (N=10000, M=100000; exact decision with pricing 260.3 ms)

| best K per currency x tenor x rating x kind | kept | screen ms (ahead, per path) | decision ms | loss, bp of liabilities |
|---:|---:|---:|---:|---:|
| 5 | 1165 | 24.5 | 34.0 | 0.2165 |
| 20 | 3314 | 23.6 | 58.8 | 0.0007 |
| 100 | 12274 | 25.9 | 75.2 | 0.0000 |

## Inner rule that sells versus the LP (same mandate; checker = the LP's named rows, per-unit sells)

| N | M | cash | method | ms | objective | costs | KR gap (scaled) | % of liab. KR | rows violated | trades % of assets | buys | sells |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 5000 | 10000 | 6.0% | lp (group sells, pricing) | 40.8 | -17.354 | 3.675 | 0 | 0.0 | none | 25.0 | 17 | 548 |
| 5000 | 10000 | 6.0% | lp (unit sells) | 128.3 | -17.438 | 3.722 | 0 | 0.0 | none | 25.0 | 16 | 526 |
| 5000 | 10000 | 6.0% | rule priority + rebalance | 6.5 | -10.984 | 5.361 | 2278 | 1.6 | kr 2 | 11.1 | 8 | 2215 |
| 5000 | 10000 | 6.0% | rule pro-rata + rebalance | 6.5 | -10.984 | 5.361 | 2278 | 1.6 | kr 2 | 11.1 | 8 | 2215 |
| 5000 | 10000 | 6.0% | rule priority, no rebalance | 5.3 | -13.379 | 3.747 | 11677 | 8.0 | kr 5, fxexp 1, limit.sector 1 | 0.5 | 7 | 0 |
| 5000 | 10000 | 6.0% | rule pro-rata, no rebalance | 5.1 | -13.379 | 3.747 | 11677 | 8.0 | kr 5, fxexp 1, limit.sector 1 | 0.5 | 7 | 0 |

## Portfolio runs (live modelx, 600 months, 50 decisions)

| N | M | method | sells | terms cached | wall s | decisions s | prepare / pool / state / layer / solve s | other recursion s | held d=1/25/50 | buys / sells per decision | funding months | id cash | id value | min holding | replay cash rel | replay units | stray books | peak RSS MB |
|---:|---:|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 5000 | 10000 | lp | group | True | 4.33 | 2.08 | 0.17 / 0.16 / 0.16 / 0.55 / 1.01 | 2.25 | 4933/919/156 | 26.0 / 142 | 174 | 9.1e-13 | 4.2e-12 | 0.0e+00 | 3.0e-16 | 0 | 0 | 298 |
| 5000 | 10000 | rule (priority) | group | True | 1.74 | 0.94 | 0.17 / 0.17 / 0.15 / 0.00 / 0.42 | 0.80 | 4933/147/346 | 20.9 / 418 | 0 | 2.0e-12 | 6.5e-12 | -3.6e-15 | 1.2e-13 | 0 | 0 | 261 |
| 10000 | 100000 | lp | group | False | 14.42 | 11.32 | 1.34 / 1.59 / 0.25 / 3.51 / 4.57 | 3.10 | 9799/1999/158 | 26.0 / 283 | 164 | 9.1e-13 | 1.0e-11 | 0.0e+00 | 1.7e-15 | 0 | 0 | 856 |

## Runtimes (600 months, same model; parity in results/parity.txt)

| N | M | runtime | wall s | decisions s |
|---:|---:|---|---:|---:|
| 1000 | 1000 | live | 2.10 | 0.80 |
| 1000 | 1000 | export | 1.77 | 0.77 |
| 1000 | 1000 | compiled | 1.70 | 0.74 |

