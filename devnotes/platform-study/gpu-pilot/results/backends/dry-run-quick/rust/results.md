# rust

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 0.004 | 0.02 |
| ulsg | ok | 0.004 | 0.02 |
| va | ok | 0.008 | 0.02 |
| dv01_25bp | ok | 0.004 | 0.02 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.002 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 |  | 0.153 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 |  | 0.119 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed |  | 0.125 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 |  | 0.118 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 |  | 0.112 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed |  | 0.110 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.007 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.004 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 |  | 0.272 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 |  | 0.211 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.039 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.027 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 |  | 0.816 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 |  | 0.594 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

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

- myga f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 338164 bytes of PTX in 1.8 s; .target sm_86; 1305 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 110880/110880 within tolerance, 102188 bit-equal, max re
- myga f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 319037 bytes of PTX in 1.8 s; .target sm_86; 35 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 81095/110880 within tolerance, 54971 bit-equal, max rel di
- myga mixed: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 325637 bytes of PTX in 1.8 s; .target sm_86; 280 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 81617/110880 within tolerance, 54971 bit-equal, max rel d
- ulsg f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 139025 bytes of PTX in 1.4 s; .target sm_86; 562 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 102195/102195 within tolerance, 102049 bit-equal, max rel
- ulsg f32: NOT OK [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 127850 bytes of PTX in 1.5 s; .target sm_86; 80 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 85316/102195 within tolerance, 81834 bit-equal, max rel di
- ulsg mixed: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 128019 bytes of PTX in 1.3 s; .target sm_86; 87 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 85316/102195 within tolerance, 81834 bit-equal, max rel di
- va f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 872056 bytes of PTX in 2.8 s; .target sm_86; 1131 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 338100/338100 within tolerance, 309718 bit-equal, max re
- va f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 858084 bytes of PTX in 3.1 s; .target sm_86; 39 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "kernel driver and body on the CPU (blocks of 128, warp tree, GPU pow), shipped book per policy vs references: 258234/338100 within tolerance, 225952 bit-equal, max rel 
- dv01_25bp f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 873812 bytes of PTX in 2.3 s; .target sm_86; 4069 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "policy kernel + item kernel (one thread per item and policy, item-major, blocks of 128) + reduce, on the CPU, GPU pow; 14 policies, chunk 14; checker: liability_pv.bi
- dv01_25bp f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 832105 bytes of PTX in 2.6 s; .target sm_86; 81 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-shipped", "ok": true, "detail": "policy kernel + item kernel (one thread per item and policy, item-major, blocks of 128) + reduce, on the CPU, GPU pow; 14 policies, chunk 14; checker: liability_pv.bin:
