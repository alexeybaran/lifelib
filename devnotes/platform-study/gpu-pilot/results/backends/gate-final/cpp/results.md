# cpp

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.118 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.125 | 3 | 0.07 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.000 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.086 | 3 | 0.08 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.000 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.092 | 3 | 0.05 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.002 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.125 | 3 | 0.16 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.002 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.121 | 3 | 0.17 | rel 1.0e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.031 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.716 | 3 | 0.52 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.039 | 3 | 0.03 | rel 1.1e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.757 | 3 | 0.33 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.295 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.268 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.268 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.316 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.316 | PASS |

## gpu-check-cpu

- myga f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "247519 bytes of PTX in 1.187 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 183712 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_8
- myga f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "186990 bytes of PTX in 1.069 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 134112 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loa
- ulsg f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "142857 bytes of PTX in 0.392 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 120352 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_8
- ulsg f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "108363 bytes of PTX in 0.359 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 90912 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill load
- va f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "731340 bytes of PTX in 5.446 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 489632 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_8
- va f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "684687 bytes of PTX in 5.429 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 434720 bytes; ptxas info    : Compiling entry function 'pilot_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loa
- dv01 f64: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "494780 bytes of PTX in 1.560 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 276768 bytes; ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | ptxas info    : Compiling entry function 'dv01_reduce' for 'sm_86
- dv01 f32: ok [{"what": "NVRTC 13.0: kernel source -> PTX, compute_86 (FMA contraction at NVRTC's default, --fmad=true)", "ok": true, "detail": "332877 bytes of PTX in 1.043 s"}, {"what": "nvJitLink: PTX -> sm_86 cubin", "ok": true, "detail": "cubin 186976 bytes; ptxas info    : Compiling entry function 'dv01_reduce' for 'sm_86' | ptxas         .     0 bytes stack frame, 0 bytes spill stores, 0 bytes spill load

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 4.1e-12 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 7.5e-04 (PASS)
- dv01 f32 twins1050: 6.4e-05 (PASS)

Tool chain (as its build reports it): {'cxx': 'g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0', 'cxxflags': '-std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math -fno-math-errno -fopenmp'}
