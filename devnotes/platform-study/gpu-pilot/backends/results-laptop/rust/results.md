# rust

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.018 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.007 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.018 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.007 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.046 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.037 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.037 | 3 | 0.04 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.023 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.005 | 3 | 0.00 | rel 1.6e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 0.622 | 3 | 0.60 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 0.975 | 3 | 0.96 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 0.910 | 3 | 0.68 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 0.677 | 3 | 0.48 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.447 | 3 | 0.42 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 0.806 | 3 | 0.86 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 0.835 | 3 | 0.67 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 0.546 | 3 | 0.43 | pass |
| va | loop | timing | 6647 | 1 | f64 | 0.793 | 3 | 0.77 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 2.040 | 3 | 2.06 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 2.044 | 3 | 1.86 | rel 1.0e-04 |
| va | loop | 100000 | 100000 | 16 | f64 | 1.543 | 3 | 1.03 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 3.155 | 1 | 3.05 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.501 | 3 | 0.54 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.462 | 3 | 0.42 | rel 1.7e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.328 | 3 | 0.27 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.256 | 3 | 1.65 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 2.516 | 3 | 2.56 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.113 | 3 | 0.09 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 1.115 | 3 | 1.13 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.238 | 3 | 1.39 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 2.250 | 3 | 2.38 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.113 | 3 | 0.10 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 1.109 | 3 | 1.13 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.643 | 3 | 1.90 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 6.613 | 1 | 6.43 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.341 | 3 | 0.66 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 3.917 | 1 | 3.41 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.127 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 1.456 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.025 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.817 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.004 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.402 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.402 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.342 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.342 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.357 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.357 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

Tool chain (as its build reports it): rustc 1.97.0 (2d8144b78 2026-07-07) (host, x86-64); nightly-2026-11-20 nvptx64-nvidia-cuda (kernel); cudarc 0.19.10 (driver API); libm 0.2.15
