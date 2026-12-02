## One decision (ms; median of reps, min in brackets for total)


### 5,000 held / 1,000 candidates

| candidate | build | hand-off | solver | extract | total (min) | rel. obj diff | repeats bit-equal | non-zero duals | model memory MB |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| almopt_m | 4.6 | 2.4 | 5.8 | 0.1 | **13.0** (12.8) | 0e+00 | yes | 26 | 0 |
| almopt_m:pricing | 6.4 | 3.8 | 7.8 | 0.2 | **18.4** (18.2) | 4e-16 | yes | 26 | 0 |
| highs_lowlevel_m | 20.0 | 0.7 | 7.0 | 0.1 | **27.8** (23.4) | 0e+00 | yes | 26 | 0 |
| mini_m | 20.2 | 3.4 | 6.9 | 0.1 | **30.5** (30.5) | 0e+00 | yes | 26 | 0 |
| poi_m | 26.9 | 0.0 | 8.0 | 0.2 | **35.3** (33.0) | 1e-15 | yes | 26 | 2 |
| cvxpy_m | 18.2 | 39.0 | 6.2 | 0.1 | **63.4** (62.5) | 0e+00 | yes | 26 | 9 |
| pulp_m | 495.6 | 14.0 | 7.6 | 0.3 | **525.5** (504.4) | 1e-15 | yes | 26 | 6 |
| linopy_m:tuned | 499.6 | 94.6 | 7.2 | 0.4 | **610.8** (590.3) | 4e-16 | yes | 26 | 33 |

### 10,000 held / 10,000 candidates

| candidate | build | hand-off | solver | extract | total (min) | rel. obj diff | repeats bit-equal | non-zero duals | model memory MB |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| almopt_m:pricing | 13.0 | 12.0 | 22.0 | 0.2 | **46.6** (44.6) | 4e-16 | yes | 29 | 2 |
| almopt_m | 10.5 | 13.1 | 59.3 | 0.2 | **87.5** (79.1) | 0e+00 | yes | 29 | 6 |
| mini_m | 29.4 | 10.0 | 51.4 | 0.1 | **90.9** (89.4) | 2e-16 | yes | 29 | 2 |
| highs_lowlevel_m | 42.7 | 2.6 | 57.9 | 0.7 | **113.4** (103.9) | 0e+00 | yes | 29 | 4 |
| poi_m | 94.0 | 0.0 | 55.5 | 1.2 | **150.4** (149.1) | 1e-15 | yes | 29 | 30 |
| cvxpy_m | 36.2 | 135.1 | 53.8 | 0.1 | **235.4** (225.2) | 4e-16 | yes | 29 | 38 |
| linopy_m:tuned | 606.5 | 151.8 | 60.7 | 0.6 | **845.2** (698.3) | 3e-15 | yes | 29 | 56 |
| pulp_m | 1,570.6 | 171.8 | 60.7 | 1.8 | **1,832.8** (1,695.5) | 1e-15 | yes | 29 | 40 |

## Sequences of decisions with changing data (ms per decision)

| candidate | held / cands | first | later: median (min) | of which build/update | solve+extract | max rel. obj diff |
|---|---|---:|---:|---:|---:|---:|
| cvxpy_m:dpp | 5,000 / 1,000 | 1,339.9 | **28.9** (26.8) | 8.0 | 21.8 | 4e-16 |
| almopt_m:warm | 10,000 / 10,000 | 44.4 | **28.3** (20.3) | 13.8 | 14.3 | 3e-15 |
| highs_lowlevel_m:warm | 10,000 / 10,000 | 93.6 | **71.7** (59.4) | 43.6 | 28.7 | 3e-15 |
| mini_m | 10,000 / 10,000 | 104.8 | **113.3** (86.6) | 33.5 | 72.9 | 2e-15 |
| poi_m:update | 10,000 / 10,000 | 196.6 | **402.7** (349.7) | 379.1 | 26.6 | 4e-15 |

## Concurrent decisions on worker threads

| candidate | Python | GIL | held / cands | decisions | serial ms | threaded ms | speed-up | plans bit-equal |
|---|---|---|---|---:|---:|---:|---:|---|
| highs_lowlevel_m | 3.14.6 | off | 10,000 / 10,000 | 8 on 4 | 778.6 | 531.4 | 1.47 | yes |
| mini_m | 3.14.6 | off | 10,000 / 10,000 | 8 on 4 | 837.2 | 517.7 | 1.62 | yes |
