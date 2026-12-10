# dotnet

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.199 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.009 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.196 | 3 | 0.09 | rel 1.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.091 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.981 | 3 | 0.47 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.059 | 3 | 0.03 | rel 1.4e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.810 | 3 | 0.37 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.297 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.297 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.297 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.297 | PASS |

Tool chain (as its build reports it): .NET SDK 10.0.405, C# (Roslyn), RyuJIT, generator gen/Gen (C#), ILGPU 1.5.3 for the gpu form
