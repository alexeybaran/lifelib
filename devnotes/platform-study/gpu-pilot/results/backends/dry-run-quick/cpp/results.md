# cpp

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 0.001 | 8.93 |
| ulsg | ok | 0.001 | 0.01 |
| va | ok | 0.003 | 0.01 |
| dv01_25bp | ok | 0.002 | 0.01 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.002 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 | 0.556 | 0.141 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 | 0.427 | 0.116 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed | 0.625 | 0.146 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.000 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.000 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 | 0.489 | 0.127 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 | 0.300 | 0.093 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed | 0.361 | 0.091 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.004 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.004 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 | 0.918 | 0.235 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 | 0.971 | 0.250 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.035 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.023 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 | 3.027 | 0.906 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 | 1.906 | 0.519 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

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

- myga f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "219179 bytes of PTX in 1.034 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 173472 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 40 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry functi
- myga f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "200358 bytes of PTX in 0.940 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 153440 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 40 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry function 'pilot_kernel' for 'sm_86' | ptxas         .     936 bytes stack frame, 0 bytes sp
- myga mixed: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "204365 bytes of PTX in 1.045 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 155936 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 40 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry functi
- ulsg f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "126936 bytes of PTX in 0.421 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 115616 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 36 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry functi
- ulsg f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "119212 bytes of PTX in 0.515 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 111904 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 36 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry function 'pilot_kernel' for 'sm_86' | ptxas         .     1056 bytes stack frame, 0 bytes s
- ulsg mixed: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "119389 bytes of PTX in 0.362 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 111904 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 36 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry function 'pilot_kernel' for 'sm_86' | ptxas         .     1064 bytes stack frame, 0 bytes s
- va f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "685604 bytes of PTX in 5.334 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 458016 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 36 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry functi
- va f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "665596 bytes of PTX in 5.938 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 436512 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 36 registers, used 0 barriers, 376 bytes cmem[0] | ptxas info    : Compiling entry function 'pilot_kernel' for 'sm_86' | ptxas         .     2888 bytes stack frame, 0 bytes s
- dv01_25bp f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "459092 bytes of PTX in 1.149 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 264736 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'dv01_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 37 registers, used 0 barriers, 400 bytes cmem[0] | ptxas info    : Compiling entry functio
- dv01_25bp f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "332500 bytes of PTX in 0.727 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 191200 bytes; ptxas info    : Compiling entry function 'dv01_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Used 37 registers, used 0 barriers, 400 bytes cmem[0] | ptxas info    : Compiling entry function 'dv01_item' for 'sm_86' | ptxas         .     584 bytes stack frame, 0 bytes spill 
