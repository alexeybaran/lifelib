# mojo

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 0.011 | 0.03 |
| ulsg | ok | 0.010 | 0.03 |
| va | ok | 0.017 | 0.04 |
| dv01_25bp | ok | 0.054 | 0.08 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 |  | 0.169 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 |  | 0.133 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed |  | 0.140 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.000 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.000 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 |  | 0.138 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 |  | 0.088 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed |  | 0.089 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.003 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.003 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 |  | 0.191 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 |  | 0.164 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.041 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.039 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 |  | 0.954 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 |  | 0.625 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

## Precision test (f32 and mixed; backends/precision/precision_check.py)

| model | form | book | variant | against | worst ratio to limit | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.943 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.943 | PASS |
| myga | loop | shipped | mixed | own f64 | 0.302 | PASS |
| myga | loop | shipped | mixed | reference f64 | 0.302 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 4.820 | FAIL |
| ulsg | loop | shipped | f32 | reference f64 | 4.820 | FAIL |
| ulsg | loop | shipped | mixed | own f64 | 0.350 | PASS |
| ulsg | loop | shipped | mixed | reference f64 | 0.350 | PASS |
| va | loop | shipped | f32 | own f64 | 0.395 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.395 | PASS |
| dv01_25bp | loop | shipped | f32 | own f64 | 0.132 | PASS |
| dv01_25bp | loop | shipped | f32 | reference f64 | 0.132 | PASS |
| dv01_25bp | loop | twins1050 | f32 | own f64 | 0.018 | PASS |
| dv01_25bp | loop | twins1050 | f32 | reference f64 | 0.018 | PASS |

## DV01 device-order totals from the checks without a GPU

| model | precision | book | total DV01 at time 0, relative to index order | limit | result |
|---|---|---|---|---|---|
| dv01_25bp | f64 | shipped | 8.8e-14 | 0.005 | PASS |
| dv01_25bp | f64 | twins1050 | 1.1e-12 | 0.005 | PASS |
| dv01_25bp | f32 | shipped | 0.0e+00 | 0.005 | PASS |
| dv01_25bp | f32 | twins1050 | 0.0e+00 | 0.005 | PASS |

## Checks without a GPU

- myga f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "7360 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- myga f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "8247 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- myga mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "8097 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- ulsg f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3554 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- ulsg f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3717 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- ulsg mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3720 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, s
- va f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18432 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, 
- va f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18715 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "cpu-execution shipped", "ok": true, "detail": "kernel code on the CPU, 
- dv01_25bp f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "10303 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) item kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "
- dv01_25bp f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "12787 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) item kernel", "ok": null, "detail": "ptxas not available"}, {"what": "ptxas sm_86 (registers, spills) reduce kernel", "ok": null, "detail": "ptxas not available"}, {"what": "
