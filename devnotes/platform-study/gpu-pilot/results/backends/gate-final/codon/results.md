# codon

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.148 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.002 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.197 | 3 | 0.08 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.151 | 3 | 0.07 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.143 | 3 | 0.05 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.158 | 3 | 0.09 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.003 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.161 | 3 | 0.10 | rel 1.0e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.034 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.754 | 3 | 0.53 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.033 | 3 | 0.03 | rel 1.1e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.745 | 3 | 0.40 | rel 1.7e-01 |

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

- myga f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 240833, "ptx_compile_s": 1.6589813460000187, "cubin_bytes": 133056, "cubin_compile_s": 2.9837997390000055, "options": "-default-device --std=
- myga f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 180908, "ptx_compile_s": 0.9901673540002776, "cubin_bytes": 108096, "cubin_compile_s": 1.5425018390001242, "options": "-default-device --std=
- ulsg f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 153044, "ptx_compile_s": 0.49153939799998625, "cubin_bytes": 88000, "cubin_compile_s": 1.2937260419998893, "options": "-default-device --std=
- ulsg f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 95732, "ptx_compile_s": 0.36852342199972554, "cubin_bytes": 64704, "cubin_compile_s": 0.6261703179998221, "options": "-default-device --std=c
- va f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 590712, "ptx_compile_s": 7.0888809279999805, "cubin_bytes": 349760, "cubin_compile_s": 9.124057359999824, "options": "-default-device --std=c
- va f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 544363, "ptx_compile_s": 5.779819626000062, "cubin_bytes": 318528, "cubin_compile_s": 7.9523870380003245, "options": "-default-device --std=c
- dv01 f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 527343, "ptx_compile_s": 1.3721098269998038, "cubin_bytes": 285504, "cubin_compile_s": 2.803658433000237, "options": "-default-device --std=c
- dv01 f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (NVRTC defaults: FMA contraction on, no fast-math), ptxas -v; the PTX is kept as kernel.ptx in this check's folder", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 354844, "ptx_compile_s": 1.0542065869999533, "cubin_bytes": 190656, "cubin_compile_s": 1.8181212519998553, "options": "-default-device --std=

Tool chain (as its build reports it): {'codon': '0.20.8 (LLVM 20.1.7, X86 target only; relocatable build from the toolkit repository)', 'generator': 'gen.codon (Codon-compiled)', 'nvrtc': '13.0.88 (nvidia-cuda-nvrtc wheel, unpacked by setup.sh)', 'flags': {'codon_loop': 'build -release --fp-contract=fast (host-native target; FMA contraction on; no fast-math flags; owner R1)', 'codon_hosts_and_tools': 'build -release', 'nvrtc': '--gpu-
