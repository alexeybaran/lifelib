# dotnet

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok |  | 0.11 |
| ulsg | ok |  | 0.11 |
| va | ok |  | 0.29 |
| dv01_25bp | ok |  | 0.10 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.004 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.004 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.004 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 | 0.585 | 0.159 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 | 0.539 | 0.143 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed | 0.556 | 0.143 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.003 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.005 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.005 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 | 0.509 | 0.159 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 | 0.484 | 0.172 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed | 0.482 | 0.165 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.036 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.024 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 | 1.663 | 0.472 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 | 1.636 | 0.662 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.111 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.130 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 | 2.703 | 0.712 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 | 2.153 | 0.583 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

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

- myga f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "12148 PTX lines in 2.11 s; 17 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "73 PTX lines in 0.00 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-f64/check/ptx/ReduceKernel.ptx"}, {"what": "ker
- myga f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "11650 PTX lines in 2.12 s; 17 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "73 PTX lines in 0.00 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-f32/check/ptx/ReduceKernel.ptx"}, {"what": "ker
- myga mixed: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "12099 PTX lines in 1.93 s; 23 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-mixed/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "73 PTX lines in 0.00 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/myga/gpu-mixed/check/ptx/ReduceKernel.ptx"}, {"what": 
- ulsg f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5303 PTX lines in 1.26 s; 10 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "72 PTX lines in 0.00 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-f64/check/ptx/ReduceKernel.ptx"}, {"what": "kern
- ulsg f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5070 PTX lines in 1.27 s; 10 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "72 PTX lines in 0.01 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-f32/check/ptx/ReduceKernel.ptx"}, {"what": "kern
- ulsg mixed: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5076 PTX lines in 0.99 s; 10 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-mixed/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "72 PTX lines in 0.00 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/ulsg/gpu-mixed/check/ptx/ReduceKernel.ptx"}, {"what": "
- va f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "38493 PTX lines in 11.52 s; 9 __nv_pow references: <gpu-pilot>/backends/dotnet/build/va/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "72 PTX lines in 0.01 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/va/gpu-f64/check/ptx/ReduceKernel.ptx"}, {"what": "kernels
- va f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "37999 PTX lines in 9.71 s; 9 __nv_pow references: <gpu-pilot>/backends/dotnet/build/va/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "72 PTX lines in 0.01 s; 0 __nv_pow references: <gpu-pilot>/backends/dotnet/build/va/gpu-f32/check/ptx/ReduceKernel.ptx"}, {"what": "kernels 
- dv01_25bp f64: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "4745 PTX lines in 0.89 s; 15 __nv_pow references: <gpu-pilot>/backends/dotnet/build/dv01_25bp/gpu-f64/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "18885 PTX lines in 1.97 s; 50 __nv_pow references: <gpu-pilot>/backends/dotnet/build/dv01_25bp/gpu-f64/check/ptx/ItemKernel.ptx"}, 
- dv01_25bp f32: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "4234 PTX lines in 0.87 s; 15 __nv_pow references: <gpu-pilot>/backends/dotnet/build/dv01_25bp/gpu-f32/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "18377 PTX lines in 1.69 s; 50 __nv_pow references: <gpu-pilot>/backends/dotnet/build/dv01_25bp/gpu-f32/check/ptx/ItemKernel.ptx"}, 
