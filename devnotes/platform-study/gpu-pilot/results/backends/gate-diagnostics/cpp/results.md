# cpp

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.195 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.164 | 3 | 0.07 | rel 1.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.036 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.805 | 3 | 0.52 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.032 | 3 | 0.03 | rel 1.1e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.830 | 3 | 0.33 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.266 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.266 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.274 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.274 | PASS |

Tool chain (as its build reports it): {'cxx': 'g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0', 'cxxflags': '-std=gnu++17 -O3 -march=native -fno-fast-math -fopenmp'}
