# mojo

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.191 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.231 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.127 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.000 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.110 | 3 | 0.06 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.208 | 3 | 0.12 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.172 | 3 | 0.12 | rel 1.0e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.037 | 3 | 0.05 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.821 | 3 | 0.60 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.040 | 3 | 0.03 | rel 1.1e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.732 | 3 | 0.42 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.295 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.372 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.372 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.446 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.446 | PASS |

## gpu-check-cpu

- myga f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "7842 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 738 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxa
- myga f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "7306 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 640 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxa
- ulsg f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3489 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 159 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxa
- ulsg f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3048 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 136 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxa
- va f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "19138 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 241 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptx
- va f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18587 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 218 (contraction on, R2)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptx
- dv01 f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "12433 PTX lines, entries 3, unresolved externs none, fma.rn instructions 2169"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptx
- dv01 f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "12345 PTX lines, entries 3, unresolved externs none, fma.rn instructions 1890"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptx

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 2.4e-13 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 1.1e-04 (PASS)
- dv01 f32 twins1050: 8.5e-05 (PASS)

## Errors and timeouts

- data-prep myga  : data preparation not built: run.sh loop-build myga f64 builds it
- data-prep ulsg  : data preparation not built: run.sh loop-build ulsg f64 builds it
- data-prep va  : data preparation not built: run.sh loop-build va f64 builds it
- data-prep dv01  : field sources missing: run.sh loop-build dv01 f64

Tool chain (as its build reports it): Mojo 1.2.0 (2016d0cd); MAX 26.7.0 (max.gpu); flags -O3 --disable-warnings
