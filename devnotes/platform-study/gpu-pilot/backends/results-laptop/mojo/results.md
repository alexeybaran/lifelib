# mojo

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.018 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.008 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.017 | 3 | 0.00 | FAIL |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.005 | 3 | 0.00 | rel 5.4e-03 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.054 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.037 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.041 | 3 | 0.05 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.024 | 3 | 0.01 | FAIL |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.006 | 3 | 0.00 | rel 2.1e+04 |
| myga | loop | timing | 11200 | 1 | f64 | 0.704 | 3 | 0.60 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 1.057 | 3 | 1.08 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 0.989 | 3 | 0.75 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 0.741 | 3 | 0.54 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.469 | 3 | 0.41 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 0.892 | 3 | 0.90 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 0.871 | 3 | 0.64 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 0.597 | 3 | 0.45 | pass |
| va | loop | timing | 6647 | 1 | f64 | 0.808 | 3 | 0.69 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 2.336 | 3 | 2.10 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 2.235 | 3 | 1.80 | rel 1.0e-04 |
| va | loop | 100000 | 100000 | 16 | f64 | 1.699 | 3 | 1.05 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 3.338 | 1 | 3.47 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.582 | 3 | 0.58 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.511 | 3 | 0.42 | rel 1.7e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.419 | 3 | 0.29 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.320 | 3 | 1.65 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 3.830 | 1 | 3.20 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.113 | 3 | 0.09 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 1.149 | 3 | 1.13 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.340 | 3 | 1.39 | FAIL |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 3.428 | 1 | 3.40 | FAIL |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.107 | 3 | 0.10 | rel 4.1e-03 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 1.075 | 3 | 1.07 | rel 4.1e-03 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.733 | 3 | 1.90 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 9.600 | 1 | 7.33 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.363 | 3 | 0.66 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 3.845 | 1 | 3.63 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.266 | 3 | 0.68 | FAIL |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 2.731 | 1 | 6.76 | FAIL |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.027 | 3 | 0.04 | rel 1.4e+00 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.908 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.446 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.446 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.012 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 39870.714 | FAIL |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.395 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 2.740 | FAIL |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 4.110 | FAIL |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

## Errors and timeouts

- data-prep myga  : data preparation not built: run.sh loop-build myga f64 builds it
- data-prep ulsg  : data preparation not built: run.sh loop-build ulsg f64 builds it
- data-prep va  : data preparation not built: run.sh loop-build va f64 builds it
- data-prep dv01  : field sources missing: run.sh loop-build dv01 f64
- taskset -c 3 ./run.sh myga SRC/pilot-package/myga-inputs ~/claude/toolkit-recursive/laptop/mojo/myga_shipped_1/out shipped 1 myga shipped : exit 1: run.sh myga: run ./run.sh build myga first

- taskset -c 3 ./run.sh unseen SRC/pilot-package/unseen-inputs ~/claude/toolkit-recursive/laptop/mojo/unseen_shipped_1/out shipped 1 ulsg shipped : exit 1: run.sh unseen: run ./run.sh build ulsg first

- taskset -c 3 ./run.sh va SRC/pilot-package/va-inputs ~/claude/toolkit-recursive/laptop/mojo/va_shipped_1/out shipped 1 va shipped : exit 1: run.sh va: run ./run.sh build va first

- taskset -c 3 ./run.sh myga SRC/pilot-package/myga-inputs ~/claude/toolkit-recursive/laptop/mojo/myga_timing11200_1/out timing11200 1 myga timing11200 : exit 1: run.sh myga: run ./run.sh build myga first

- ./run.sh myga SRC/pilot-package/myga-inputs ~/claude/toolkit-recursive/laptop/mojo/myga_timing11200_8/out timing11200 8 myga timing11200 : exit 1: run.sh myga: run ./run.sh build myga first

- taskset -c 3 ./run.sh unseen SRC/pilot-package/unseen-inputs ~/claude/toolkit-recursive/laptop/mojo/unseen_timing9000_1/out timing9000 1 ulsg timing9000 : exit 1: run.sh unseen: run ./run.sh build ulsg first

- ./run.sh unseen SRC/pilot-package/unseen-inputs ~/claude/toolkit-recursive/laptop/mojo/unseen_timing9000_8/out timing9000 8 ulsg timing9000 : exit 1: run.sh unseen: run ./run.sh build ulsg first

- taskset -c 3 ./run.sh va SRC/pilot-package/va-inputs ~/claude/toolkit-recursive/laptop/mojo/va_timing6647_1/out timing6647 1 va timing6647 : exit 1: run.sh va: run ./run.sh build va first

- ./run.sh va SRC/pilot-package/va-inputs ~/claude/toolkit-recursive/laptop/mojo/va_timing6647_8/out timing6647 8 va timing6647 : exit 1: run.sh va: run ./run.sh build va first


Tool chain (as its build reports it): Mojo 1.2.0 (2016d0cd); MAX 26.7.0 (max.gpu); flags -O3 --disable-warnings
