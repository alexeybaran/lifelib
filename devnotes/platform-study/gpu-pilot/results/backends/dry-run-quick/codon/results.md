# codon

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 0.016 | 14.65 |
| ulsg | ok | 0.009 | 13.05 |
| va | ok | 0.015 | 12.01 |
| dv01_25bp | ok | 0.010 | 0.05 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.003 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 | 0.578 | 0.152 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 | 0.438 | 0.115 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed | 0.446 | 0.132 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 | 0.402 | 0.128 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 | 0.311 | 0.081 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed | 0.335 | 0.087 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.006 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.005 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 | 0.535 | 0.164 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 | 0.591 | 0.149 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.037 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.026 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 | 3.068 | 0.880 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 | 2.343 | 0.665 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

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

## Checks without a GPU

- myga f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 213493, "ptx_compile_s": 1.0836233859999993, "cubin_bytes": 123712, "cubin_compile_s": 1.6697142259999964, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 40, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 228, "stack_bytes": 1400, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 408}}}}, {"what":
- myga f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 195605, "ptx_compile_s": 0.9873860640000203, "cubin_bytes": 111040, "cubin_compile_s": 2.1265486960001, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 40, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 168, "stack_bytes": 896, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 408}}}}, {"what": "ke
- myga mixed: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 199868, "ptx_compile_s": 1.0884092249998503, "cubin_bytes": 111936, "cubin_compile_s": 1.8773041739996188, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 40, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 168, "stack_bytes": 896, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 408}}}}, {"what": 
- ulsg f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 143656, "ptx_compile_s": 0.5150705310006742, "cubin_bytes": 85056, "cubin_compile_s": 0.9125839019998239, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 179, "stack_bytes": 1800, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 408}}}}, {"what": 
- ulsg f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 144306, "ptx_compile_s": 0.4198623600004794, "cubin_bytes": 85184, "cubin_compile_s": 0.913537458999599, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 128, "stack_bytes": 1056, "spill_stores_bytes": 20, "spill_loads_bytes": 20, "cmem0_bytes": 408}}}}, {"what":
- ulsg mixed: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 150613, "ptx_compile_s": 0.41024634200039145, "cubin_bytes": 86720, "cubin_compile_s": 0.7548356549996242, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 141, "stack_bytes": 1040, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 408}}}}, {"what":
- va f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 560007, "ptx_compile_s": 5.691961886000172, "cubin_bytes": 326720, "cubin_compile_s": 8.262051558999701, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 168, "stack_bytes": 4976, "spill_stores_bytes": 250, "spill_loads_bytes": 244, "cmem0_bytes": 408}}}}, {"what
- va f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 541554, "ptx_compile_s": 5.018940107999697, "cubin_bytes": 304960, "cubin_compile_s": 9.133349515999726, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"pilot_reduce": {"registers": 36, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "pilot_kernel": {"registers": 128, "stack_bytes": 2840, "spill_stores_bytes": 112, "spill_loads_bytes": 112, "cmem0_bytes": 408}}}}, {"what
- dv01_25bp f64: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 489432, "ptx_compile_s": 1.4255627709999317, "cubin_bytes": 271936, "cubin_compile_s": 2.960728906999975, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"dv01_price": {"registers": 38, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "dv01_reduce": {"registers": 37, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 392}, "dv01_items": {"reg
- dv01_25bp f32: ok [{"what": "NVRTC compile for the device without a device: PTX compute_86 and CUBIN sm_86 (--fmad=false), ptxas -v", "ok": true, "detail": {"nvrtc": "13.0", "ptx_bytes": 356942, "ptx_compile_s": 1.0918217609996645, "cubin_bytes": 191808, "cubin_compile_s": 2.0728884629997992, "options": "--fmad=false -default-device --std=c++17", "ptxas": {"dv01_price": {"registers": 24, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 376}, "dv01_reduce": {"registers": 37, "stack_bytes": 0, "spill_stores_bytes": 0, "spill_loads_bytes": 0, "cmem0_bytes": 392}, "dv01_items": {"re
