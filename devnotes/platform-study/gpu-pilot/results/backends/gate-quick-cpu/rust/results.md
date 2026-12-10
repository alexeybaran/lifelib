# rust

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.277 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.346 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.173 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.203 | 3 | 0.06 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.291 | 3 | 0.13 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.004 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.316 | 3 | 0.12 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.049 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 1.630 | 3 | 0.53 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.035 | 3 | 0.03 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 1.475 | 3 | 0.42 | rel 1.8e-01 |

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

- myga f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 343300 bytes of PTX in 16.0 s; .target sm_86; 1341 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-executio
- myga f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 326953 bytes of PTX in 2.0 s; .target sm_86; 12 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-s
- ulsg f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 137635 bytes of PTX in 1.5 s; .target sm_86; 575 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-
- ulsg f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 125146 bytes of PTX in 1.6 s; .target sm_86; 12 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-s
- va f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 924530 bytes of PTX in 3.7 s; .target sm_86; 1185 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution
- va f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 910145 bytes of PTX in 3.3 s; .target sm_86; 12 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-s
- dv01 f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 896606 bytes of PTX in 2.5 s; .target sm_86; 4162 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution
- dv01 f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 857732 bytes of PTX in 2.4 s; .target sm_86; 43 f64 instructions; 0 fma (contraction off: -nvptx-fma-level=0; arithmetic is .rn, which ptxas does not fuse)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}, {"what": "cpu-execution-s

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 7.3e-13 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 2.6e-04 (PASS)
- dv01 f32 twins1050: 3.2e-05 (PASS)

Tool chain (as its build reports it): rustc 1.97.0 (2d8144b78 2026-07-07) (host, x86-64); nightly-2026-11-20 nvptx64-nvidia-cuda (kernel); cudarc 0.19.10 (driver API); libm 0.2.15
