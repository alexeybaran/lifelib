## Decision phases (median ms; fresh process per row, 1 warm-up, taskset -c 0)

| held N | pool M | C | B | pricing | sells | pool | state | assemble | solve | extract+apply | total | x50 s | rows | cols | nnz | buys | sells | binding | traced MB | load |
|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 1000 | 2 | 12 | 0 | unit | 6.3 | 3.5 | 4.7 | 6.5 | 0.7 | 21.7 | 1.08 | 244 | 2093 | 37392 | 19 | 107 | 27 | 5 | 0.29 |
| 5000 | 1000 | 2 | 12 | 0 | unit | 9.1 | 18.9 | 14.4 | 25.4 | 1.1 | 71.5 | 3.57 | 244 | 6093 | 114490 | 19 | 541 | 28 | 16 | 0.35 |
| 5000 | 10000 | 2 | 12 | 0 | unit | 40.1 | 14.0 | 22.9 | 80.0 | 3.2 | 160.2 | 8.01 | 244 | 15093 | 264936 | 16 | 543 | 28 | 34 | 0.35 |
| 10000 | 10000 | 2 | 12 | 0 | unit | 36.4 | 33.6 | 31.9 | 103.9 | 3.4 | 207.4 | 10.37 | 244 | 20093 | 361403 | 18 | 944 | 32 | 44 | 0.40 |
| 5000 | 10000 | 2 | 12 | 300 | bucket | 42.1 | 14.4 | 25.6 | 17.9 | 2.7 | 102.9 | 5.14 | 244 | 10253 | 174720 | 19 | 567 | 27 | 34 | 0.40 |
| 10000 | 10000 | 2 | 12 | 300 | bucket | 39.8 | 35.3 | 35.8 | 17.4 | 2.8 | 129.7 | 6.48 | 244 | 10253 | 175526 | 18 | 1088 | 29 | 43 | 0.40 |

## Solvers (N = 5,000)

| pool M | variant | solve ms | iterations | objective | buys (>1e-9) | buys (>1e-6) | cols |
|---:|---|---:|---:|---:|---:|---:|---:|
| 10000 | simplex | 78.8 | 138 | -0.090534 | 16 | 16 | 15093 |
| 10000 | simplex+presolve | 176.9 | 139 | -0.090534 | 16 | 16 | 15093 |
| 10000 | ipm | 843.1 | 63 | -0.090534 | 16 | 16 | 15093 |
| 10000 | ipm-nocross | 855.5 | 63 | -0.090534 | 16 | 16 | 15093 |
| 10000 | simplex+pricing300 | 60.4 | 316 | -0.090534 | 16 | 16 | 15093 |
| 10000 | bucket+pricing300 | 16.8 | 335 | 0.009053 | 19 | 19 | 10253 |

## Warm start vs stateless (10 re-solves, key-rate targets moved ~0.2%)

* M=10000: warm 6.7 ms (iterations 0), stateless 75.1 ms (iterations 134); same solution 10/10

## Decomposition

* M=10000, single-fund: 1 component(s), largest 15093 columns
* M=10000, no-fx-conversion: 1 component(s), largest 15091 columns
* M=10000, 2-funds (25158 cols): whole 130.4 ms, components 143.1 ms, separate LPs 125.3 ms; objective diff 1.43e-14
* M=10000, 4-funds (45348 cols): whole 251.8 ms, components 269.0 ms, separate LPs 226.3 ms; objective diff 1.98e-13
* M=10000, 8-funds (85660 cols): whole 482.2 ms, components 494.6 ms, separate LPs 389.9 ms; objective diff 2.34e-12

## Subset selection (lots, minimum tickets, at most K new names)

| pool M | method | K | status | wall s | buys | objective loss (bp of assets) | MIP gap | violations |
|---:|---|---:|---|---:|---:|---:|---:|---|
| 1000 | LP (no integrality) | - | optimal | 0.038 | 19 | 0 | - | rows 244, binding 28 |
| 1000 | round | 20 | optimal | 0.09 | 18 | 0.002 |  | none |
| 1000 | milp-prefilter300 | 20 | failed:no_solution | 44.54 | 0 | -0.438 | inf | {'fxexp': 1, 'devp': 2, 'devn': 4} |
| 1000 | milp+incumbent | 20 | Time limit reached | 30.21 | 19 | 0.000 | 0.000 | none |
| 1000 | milp | 20 | failed:no_solution | 47.56 | 0 | -0.438 | inf | {'fxexp': 1, 'devp': 2, 'devn': 4} |

## Rules vs LP (same mandate, objective with the LP cost vector)

| pool M | method | ms | objective | costs | buys | sells | KR gap (1e4 x per bp) | rows violated |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 10000 | lp | 104.4 | -0.091 | 3.501 | 16 | 543 | 0.0 | none |
| 10000 | rule | 4.0 | 4.786 | 3.757 | 6 | 0 | 12383.9 | {'fxexp': 1, 'devp': 1, 'devn': 4} |

## QP (OSQP) vs LP


## Determinism and stability (Jaccard overlap of purchases by terms; L1 change / size)

| pool M | method | deterministic | buys | liab KR x(1+1e-4) | pool re-ordered | values +-1e-7 | liab KR x(1+1e-2) |
|---:|---|---|---:|---|---|---|---|
| 1000 | lp-none | True | 21 | 1.00 / 2.4e-03 | 0.75 / 4.9e-01 | 1.00 / 4.5e-07 | 0.91 / 2.2e-01 |
| 1000 | lp-perturb | True | 19 | 1.00 / 3.0e-03 | 1.00 / 2.5e-15 | 1.00 / 5.6e-07 | 0.80 / 2.3e-01 |
| 1000 | lp-lex | True | 19 | 1.00 / 3.0e-03 | 1.00 / 1.5e-11 | 1.00 / 5.6e-07 | 0.85 / 2.4e-01 |
| 1000 | lp-pricing | True | 19 | 1.00 / 3.0e-03 | 1.00 / 1.8e-15 | 1.00 / 5.6e-07 | 0.80 / 2.3e-01 |
| 1000 | round-K20 | True | 18 | 1.00 / 2.5e-03 | 1.00 / 0.0e+00 | 1.00 / 5.5e-08 | 0.84 / 2.1e-01 |
| 1000 | rule | True | 6 | 1.00 / 1.8e-04 | 0.62 / 1.4e-01 | 0.71 / 2.7e-02 | 1.00 / 1.8e-02 |
| 1000 | qp | True | 40 | 1.00 / 4.6e-04 | 1.00 / 2.1e-15 | 1.00 / 3.3e-07 | 1.00 / 4.5e-02 |

## Portfolio runs (live modelx, 600 months, 50 decisions)

| N | pool M | method | sells | wall s | decisions s | pool | state | assemble | solve | other recursion s | held at d=1/25/50 | buys/decision | id cash | id value | replay cash rel | stray books | peak RSS MB |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 5000 | 1000 | lp | unit | 2.70 | 1.31 | 0.29 | 0.42 | 0.23 | 0.34 | 1.39 | 4933/1043/149 | 19.0 | 4.5e-13 | 4.3e-12 | 2.0e-15 | 0 | 204 |
| 5000 | 10000 | lp+pricing | bucket | 5.22 | 3.82 | 1.73 | 0.41 | 0.73 | 0.83 | 1.40 | 4933/1056/167 | 25.8 | 9.1e-13 | 8.3e-12 | 3.9e-15 | 0 | 222 |
| 5000 | 1000 | rule | unit | 1.73 | 0.82 | 0.28 | 0.43 | 0.00 | 0.10 | 0.91 | 4933/1913/198 | 9.9 | 1.4e-12 | 8.2e-12 | 4.3e-14 | 0 | 187 |
