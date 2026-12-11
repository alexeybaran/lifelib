# jax

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.041 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.068 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.033 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.063 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.067 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.041 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.198 | 3 | 0.03 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.172 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.132 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 1.934 | 3 | 0.21 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.491 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.325 | 3 | 0.00 | rel 2.0e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 2.166 | 3 | 2.56 | pass |
| myga | loop | 25000 | 25000 | 8 | f64 | 0.882 | 3 | 0.83 | pass |
| myga | loop | 25000 | 25000 | 8 | f32 | 1.084 | 3 | 0.80 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 2.782 | 3 | 1.67 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 1.742 | 3 | 2.91 | pass |
| ulsg | loop | 25000 | 25000 | 8 | f64 | 0.984 | 3 | 0.83 | pass |
| ulsg | loop | 25000 | 25000 | 8 | f32 | 0.949 | 3 | 0.83 | rel 2.2e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 3.080 | 3 | 1.67 | pass |
| va | loop | timing | 6647 | 1 | f64 | 5.050 | 1 | 9.13 | pass |
| va | loop | timing | 6647 | 8 | f64 | 1.159 | 3 | 0.87 | pass |
| va | loop | timing | 6647 | 8 | f32 | 1.120 | 3 | 1.07 | rel 1.0e-04 |
| va | loop | 25000 | 25000 | 16 | f64 | 3.738 | 3 | 1.64 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 17.757 | 1 | 16.09 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 4.999 | 1 | 3.06 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 3.761 | 3 | 2.27 | rel 1.7e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 3.354 | 3 | 1.53 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 6.500 | 3 | 1.65 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.235 | 3 | 0.09 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 2.056 | 3 | 2.35 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 4.670 | 3 | 1.39 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.377 | 3 | 0.10 | rel 2.2e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 3.932 | 1 | 3.77 | rel 2.2e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 7.458 | 3 | 1.90 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 1.721 | 3 | 0.66 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 17.722 | 1 | 17.21 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 1.089 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 9.152 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.416 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 6.405 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.050 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.070 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.215 | 3 | 0.02 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.237 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.237 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.284 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.284 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.239 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.239 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.295 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.305 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.305 | PASS |

Tool chain (as its build reports it): JAX 0.12.1, jaxlib 0.12.1, XLA cpu backend, numpy 2.3.5
