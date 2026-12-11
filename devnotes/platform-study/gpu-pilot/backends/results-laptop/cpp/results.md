# cpp

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.017 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.007 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.017 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.005 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.047 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.038 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.036 | 3 | 0.04 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.020 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.005 | 3 | 0.00 | rel 1.6e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 0.555 | 3 | 0.56 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 0.862 | 3 | 0.85 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 0.925 | 3 | 0.66 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 0.573 | 3 | 0.43 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.381 | 3 | 0.49 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 0.730 | 3 | 0.73 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 0.733 | 3 | 0.57 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 0.495 | 3 | 0.36 | pass |
| va | loop | timing | 6647 | 1 | f64 | 0.651 | 3 | 0.92 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 1.794 | 3 | 1.69 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 1.736 | 3 | 2.52 | rel 1.0e-04 |
| va | loop | 100000 | 100000 | 16 | f64 | 1.246 | 3 | 0.84 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 2.888 | 1 | 3.03 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.454 | 3 | 0.50 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.421 | 3 | 0.33 | rel 1.7e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.348 | 3 | 0.25 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.268 | 3 | 0.35 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 2.715 | 1 | 3.55 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.069 | 3 | 0.10 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 0.660 | 3 | 1.02 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.210 | 3 | 0.35 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 2.112 | 1 | 3.46 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.075 | 3 | 0.08 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 0.761 | 3 | 0.75 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.639 | 3 | 0.99 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 8.080 | 1 | 9.94 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.317 | 3 | 0.31 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 2.967 | 1 | 3.14 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.143 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 1.826 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.022 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.647 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.000 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.316 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.316 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.342 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.342 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.356 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.356 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

Tool chain (as its build reports it): {'cxx': 'g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0', 'cxxflags': '-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math -fno-math-errno -fopenmp'}
