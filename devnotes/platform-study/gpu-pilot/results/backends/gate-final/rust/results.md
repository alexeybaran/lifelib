# rust

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.125 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.126 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.117 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.101 | 3 | 0.06 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.005 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.184 | 3 | 0.13 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.159 | 3 | 0.12 | rel 1.0e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.034 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.803 | 3 | 0.53 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.048 | 3 | 0.03 | rel 1.1e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.790 | 3 | 0.42 | rel 1.7e-01 |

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
| dv01 | loop | twins1050 | f32 | own f64 | 0.402 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.402 | PASS |

## gpu-check-cpu

- myga f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 284874 bytes of PTX in 23.5 s; .target sm_86; 920 f64 instructions; 251 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checke
- myga f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 264167 bytes of PTX in 2.6 s; .target sm_86; 12 f64 instructions; 241 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"
- ulsg f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 135430 bytes of PTX in 1.9 s; .target sm_86; 619 f64 instructions; 162 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked
- ulsg f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 106136 bytes of PTX in 1.8 s; .target sm_86; 12 f64 instructions; 77 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"}
- va f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 912880 bytes of PTX in 4.7 s; .target sm_86; 1084 f64 instructions; 213 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checke
- va f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 887348 bytes of PTX in 3.6 s; .target sm_86; 12 f64 instructions; 159 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"
- dv01 f64: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 600601 bytes of PTX in 3.6 s; .target sm_86; 2202 f64 instructions; 425 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checke
- dv01 f32: ok [{"what": "ptx-sm_86", "ok": true, "detail": "rustc nightly-2026-11-20 nvptx64 -> 626733 bytes of PTX in 2.8 s; .target sm_86; 43 f64 instructions; 746 fma (contraction on, rule R2: a multiply feeding an add or subtract is LLVM fmuladd, fused by the NVPTX back end)"}, {"what": "ptxas-sm_86", "ok": null, "detail": "ptxas not found (setup.sh --ptxas installs the nvidia-cuda-nvcc wheel): not checked"

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 2.4e-13 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 2.2e-04 (PASS)
- dv01 f32 twins1050: 8.1e-05 (PASS)

Tool chain (as its build reports it): rustc 1.97.0 (2d8144b78 2026-07-07) (host, x86-64); nightly-2026-11-20 nvptx64-nvidia-cuda (kernel); cudarc 0.19.10 (driver API); libm 0.2.15
