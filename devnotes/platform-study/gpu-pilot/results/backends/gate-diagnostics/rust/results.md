# rust

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.171 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.191 | 3 | 0.08 | rel 1.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.036 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.776 | 3 | 0.53 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.046 | 3 | 0.03 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.904 | 3 | 0.42 | rel 1.8e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.374 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.374 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.406 | PASS |

Tool chain (as its build reports it): rustc 1.97.0 (2d8144b78 2026-07-07) (host, x86-64); nightly-2026-11-20 nvptx64-nvidia-cuda (kernel); cudarc 0.19.10 (driver API); libm 0.2.15
