# mojo

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on all 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference from the reference (the precision test is the next table).

| model | policies | precision | loop 1 worker | loop all workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| MYGA | 14 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| MYGA | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| MYGA | 11200 | f64 | 0.591 | 0.156 |  |  |  /  |  |  |  |  | pass / - |
| MYGA | 11200 | f32 | 0.451 | 0.117 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| MYGA | 11200 | mixed | 0.452 | 0.115 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| ULSG | 9 | f64 | 0.000 |  |  |  |  /  |  |  |  |  | pass / - |
| ULSG | 9 | f32 | 0.000 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ULSG | 9 | mixed | 0.000 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ULSG | 9000 | f64 | 0.405 | 0.101 |  |  |  /  |  |  |  |  | pass / - |
| ULSG | 9000 | f32 | 0.341 | 0.086 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ULSG | 9000 | mixed | 0.345 | 0.087 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| VA | 23 | f64 | 0.003 |  |  |  |  /  |  |  |  |  | pass / - |
| VA | 23 | f32 | 0.002 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| VA | 23 | mixed | 0.002 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| VA | 6647 | f64 | 0.683 | 0.178 |  |  |  /  |  |  |  |  | pass / - |
| VA | 6647 | f32 | 0.673 | 0.177 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| VA | 6647 | mixed | 0.655 | 0.171 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| DV01 | 14 | f64 | 0.041 |  |  |  |  /  |  |  |  |  | pass / - |
| DV01 | 14 | f32 | 0.029 |  |  |  |  /  |  |  |  |  | rel 3.1e-01 / - |
| DV01 | 14 | mixed | 0.029 |  |  |  |  /  |  |  |  |  | rel 3.1e-01 / - |
| DV01 | 1050 | f64 | 3.343 | 0.900 |  |  |  /  |  |  |  |  | pass / - |
| DV01 | 1050 | f32 | 2.390 | 0.633 |  |  |  /  |  |  |  |  | rel 8.8e-01 / - |
| DV01 | 1050 | mixed | 2.423 | 0.635 |  |  |  /  |  |  |  |  | rel 8.8e-01 / - |

## Precision test (f32 and mixed against this platform's f64; backends/precision/precision_check.py)

| model | form | variant | against | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |
|---|---|---|---|---|---|---|---|---|
| MYGA | loop | f32 | own f64 | 1.40e-04, 1.40e-04 | 9.43e-06, 9.43e-06 | 2.14e-05 | 0 | PASS |
| MYGA | loop | f32 | reference f64 | 1.40e-04, 1.40e-04 | 9.43e-06, 9.43e-06 | 2.14e-05 | 0 | PASS |
| MYGA | loop | mixed | own f64 | 1.40e-04, 1.40e-04 | 9.43e-06, 9.43e-06 | 2.14e-05 | 0 | PASS |
| MYGA | loop | mixed | reference f64 | 1.40e-04, 1.40e-04 | 9.43e-06, 9.43e-06 | 2.14e-05 | 0 | PASS |
| ULSG | loop | f32 | own f64 | 4.95e-04, 4.95e-04 | 3.50e-06, 3.50e-06 | 4.82e-03 | 0 | FAIL |
| ULSG | loop | f32 | reference f64 | 4.95e-04, 4.95e-04 | 3.50e-06, 3.50e-06 | 4.82e-03 | 0 | FAIL |
| ULSG | loop | mixed | own f64 | 1.21e-04, 1.21e-04 | 3.50e-06, 3.50e-06 | 1.29e-04 | 0 | PASS |
| ULSG | loop | mixed | reference f64 | 1.21e-04, 1.21e-04 | 3.50e-06, 3.50e-06 | 1.29e-04 | 0 | PASS |
| VA | loop | f32 | own f64 | 1.35e-04, 1.35e-04 | 3.95e-06, 3.95e-06 | 1.79e-05 | 0 | PASS |
| VA | loop | f32 | reference f64 | 1.35e-04, 1.35e-04 | 3.95e-06, 3.95e-06 | 1.79e-05 | 0 | PASS |
| VA | loop | mixed | own f64 | 1.35e-04, 1.35e-04 | 3.95e-06, 3.95e-06 | 1.79e-05 | 0 | PASS |
| VA | loop | mixed | reference f64 | 1.35e-04, 1.35e-04 | 3.95e-06, 3.95e-06 | 1.79e-05 | 0 | PASS |
| DV01 | loop | f32 | own f64 |  |  |  |  | FAIL |
| DV01 | loop | mixed | own f64 |  |  |  |  | FAIL |

## Checks without a GPU

- myga f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "7360 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "1408 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 80 registers, used 1 barriers, 1408 bytes cumulative stack size, 544 bytes smem, 440 bytes cmem[0], 384 bytes cmem[2]"}, 
- myga f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "8247 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "904 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 72 registers, used 1 barriers, 904 bytes cumulative stack size, 544 bytes smem, 440 bytes cmem[0], 296 bytes cmem[2]"}, {"
- myga mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "8247 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "904 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 72 registers, used 1 barriers, 904 bytes cumulative stack size, 544 bytes smem, 440 bytes cmem[0], 296 bytes cmem[2]"}, {"
- ulsg f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3554 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "1808 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 90 registers, used 1 barriers, 1808 bytes cumulative stack size, 512 bytes smem, 440 bytes cmem[0], 392 bytes cmem[2]"}, 
- ulsg f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3717 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "1040 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 76 registers, used 1 barriers, 1040 bytes cumulative stack size, 512 bytes smem, 440 bytes cmem[0], 296 bytes cmem[2]"}, 
- ulsg mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "3720 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "1048 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 76 registers, used 1 barriers, 1048 bytes cumulative stack size, 512 bytes smem, 440 bytes cmem[0], 296 bytes cmem[2]"}, 
- va f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18432 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "4736 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 94 registers, used 1 barriers, 4736 bytes cumulative stack size, 672 bytes smem, 440 bytes cmem[0], 480 bytes cmem[2]"},
- va f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18715 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "2736 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 93 registers, used 1 barriers, 2736 bytes cumulative stack size, 672 bytes smem, 440 bytes cmem[0], 304 bytes cmem[2]"},
- va mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "18715 PTX lines, .target sm_86, entries 2, unresolved externs none, fma.rn instructions 0 (contraction off)"}, {"what": "ptxas sm_86 (registers, spills) main kernel", "ok": true, "detail": "2736 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 93 registers, used 1 barriers, 2736 bytes cumulative stack size, 672 bytes smem, 440 bytes cmem[0], 304 bytes cmem[2]"},
- dv01 f64: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "10303 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": true, "detail": "632 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 56 registers, used 0 barriers, 632 bytes cumulative stack size, 416 bytes cmem[0], 320 bytes cmem[2]"}, {"what": "ptxas sm_86 (registers, spills) item k
- dv01 f32: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "12787 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": true, "detail": "440 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 58 registers, used 0 barriers, 440 bytes cumulative stack size, 416 bytes cmem[0], 280 bytes cmem[2]"}, {"what": "ptxas sm_86 (registers, spills) item k
- dv01 mixed: ok [{"what": "build for nvidia:sm_86", "ok": true, "detail": "mojo build --target-accelerator nvidia:sm_86 (kernel compiled into the binary)"}, {"what": "PTX for sm_86 (no device)", "ok": true, "detail": "12787 PTX lines, entries 3, unresolved externs none, fma.rn instructions 0"}, {"what": "ptxas sm_86 (registers, spills) policy kernel", "ok": true, "detail": "440 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 58 registers, used 0 barriers, 440 bytes cumulative stack size, 416 bytes cmem[0], 280 bytes cmem[2]"}, {"what": "ptxas sm_86 (registers, spills) item k
