# codon

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.002 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.174 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.002 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.195 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.162 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.140 | 3 | 0.05 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.313 | 3 | 0.09 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.387 | 3 | 0.10 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.053 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 1.689 | 3 | 0.53 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.038 | 3 | 0.03 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 1.600 | 3 | 0.40 | rel 1.8e-01 |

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

- myga f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 213493, "ptx_compile_s": 1.0836233859999993, "cubin_bytes": 123712, "cubin_compile_s": 1.6697142259999964, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 40, "stack_bytes": 0, "spill_
- myga f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 195605, "ptx_compile_s": 0.9873860640000203, "cubin_bytes": 111040, "cubin_compile_s": 2.1265486960001, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 40, "stack_bytes": 0, "spill_sto
- ulsg f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 143656, "ptx_compile_s": 0.5150705310006742, "cubin_bytes": 85056, "cubin_compile_s": 0.9125839019998239, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_s
- ulsg f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 144306, "ptx_compile_s": 0.4198623600004794, "cubin_bytes": 85184, "cubin_compile_s": 0.913537458999599, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_st
- va f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 560007, "ptx_compile_s": 5.691961886000172, "cubin_bytes": 326720, "cubin_compile_s": 8.262051558999701, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_st
- va f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 541554, "ptx_compile_s": 5.018940107999697, "cubin_bytes": 304960, "cubin_compile_s": 9.133349515999726, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_st
- dv01 f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 528806, "ptx_compile_s": 1.8819501650000348, "cubin_bytes": 285760, "cubin_compile_s": 3.0125042170002416, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"dv01_price": {"registers": 38, "stack_bytes": 0, "spill_st
- dv01 f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 357720, "ptx_compile_s": 0.9755776990000413, "cubin_bytes": 191040, "cubin_compile_s": 1.8531136750002588, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"dv01_price": {"registers": 21, "stack_bytes": 0, "spill_st

Tool chain (as its build reports it): {'codon': '0.20.8 (LLVM 20.1.7, X86 target only; relocatable build from the toolkit repository)', 'generator': 'gen.codon (Codon-compiled)', 'nvrtc': '13.0.88 (nvidia-cuda-nvrtc wheel, unpacked by setup.sh)', 'flags': {'codon': 'build -release (LLVM default: no FP contraction, no fast-math)', 'nvrtc': '--gpu-architecture=compute_86 --fmad=false -default-device --std=c++17', 'gxx_shim': '-O2 -std=c
