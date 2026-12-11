# julia

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.019 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.008 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.021 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.008 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.005 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.058 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.037 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.038 | 3 | 0.05 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.037 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.021 | 3 | 0.00 | rel 1.6e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 0.744 | 3 | 0.74 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 1.120 | 3 | 1.15 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 0.949 | 3 | 1.01 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 0.777 | 3 | 0.57 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.578 | 3 | 0.64 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 1.044 | 3 | 1.11 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 0.960 | 3 | 1.47 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 0.705 | 3 | 0.55 | pass |
| va | loop | timing | 6647 | 1 | f64 | 1.014 | 3 | 0.80 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 2.628 | 3 | 2.63 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 2.389 | 3 | 1.94 | rel 9.5e-05 |
| va | loop | 100000 | 100000 | 16 | f64 | 1.979 | 3 | 1.32 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 3.203 | 1 | 3.64 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.487 | 3 | 0.55 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.411 | 3 | 0.64 | rel 1.8e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.330 | 3 | 0.28 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.256 | 3 | 1.65 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 2.713 | 3 | 2.56 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.060 | 3 | 0.09 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 0.645 | 3 | 0.60 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.230 | 3 | 1.39 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 2.208 | 3 | 2.30 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.051 | 3 | 0.10 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 0.453 | 3 | 0.51 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 1.142 | 3 | 1.90 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 10.411 | 1 | 11.42 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.398 | 3 | 0.66 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 3.859 | 1 | 3.98 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.162 | 3 | 0.68 | FAIL |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 1.816 | 1 | 6.76 | n/a |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.015 | 3 | 0.04 | rel 6.1e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.392 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.005 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.406 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.345 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.345 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 35.707 | FAIL |
| dv01 | gpu | twins1050 | f32 | reference f64 | 121.874 | FAIL |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.291 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

Tool chain (as its build reports it): Julia 1.13.4 (LLVM 20.1.8), JIT; FMA contraction as Julia's default: none (Julia emits no fused multiply-add without muladd/@fastmath), no fast-math
