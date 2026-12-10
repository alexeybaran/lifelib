# mojo

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.266 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.311 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.146 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.141 | 3 | 0.06 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.009 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.409 | 3 | 0.12 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.395 | 3 | 0.12 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.042 | 3 | 0.05 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 1.194 | 3 | 0.60 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.036 | 3 | 0.03 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 1.151 | 3 | 0.42 | rel 1.8e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.291 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.291 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.374 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.374 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.406 | PASS |

## gpu-check-cpu

- myga f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "7360 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not
- myga f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "8247 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not
- ulsg f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3554 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not
- ulsg f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3717 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not
- va f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18432 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas no
- va f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18715 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas no
- dv01 f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "11286 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas 
- dv01 f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "11530 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas 

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 4.8e-13 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 2.8e-04 (PASS)
- dv01 f32 twins1050: 2.6e-05 (PASS)

Tool chain (as its build reports it): Mojo 1.2.0 (2016d0cd); MAX 26.7.0 (max.gpu); flags -O3 --fp-mode contract=off --disable-warnings
