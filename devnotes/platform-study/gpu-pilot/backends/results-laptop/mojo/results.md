# mojo

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.021 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.008 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.019 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.006 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.046 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.028 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.041 | 3 | 0.05 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.026 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.007 | 3 | 0.00 | rel 1.6e-01 |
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
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.417 | 3 | 0.38 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 4.407 | 1 | 3.77 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.112 | 3 | 0.11 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 1.167 | 3 | 1.13 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.352 | 3 | 0.28 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 4.322 | 3 | 2.83 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.106 | 3 | 0.10 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 1.064 | 3 | 1.05 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.783 | 3 | 0.81 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 10.030 | 1 | 8.12 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.341 | 3 | 0.33 | rel 9.5e-05 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 3.885 | 1 | 3.29 | rel 9.5e-05 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.271 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 3.342 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.028 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.909 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.446 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.446 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.374 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.374 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.406 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.291 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.291 | PASS |

## Errors and timeouts

- data-prep myga  : data preparation not built: run.sh loop-build myga f64 builds it
- data-prep ulsg  : data preparation not built: run.sh loop-build ulsg f64 builds it
- data-prep va  : data preparation not built: run.sh loop-build va f64 builds it
- data-prep dv01  : field sources missing: run.sh loop-build dv01 f64

Tool chain (as its build reports it): Mojo 1.2.0 (2016d0cd); MAX 26.7.0 (max.gpu); flags -O3 --disable-warnings
