# dotnet

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.207 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.005 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.177 | 3 | 0.09 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.003 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.185 | 3 | 0.09 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.003 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.222 | 3 | 0.08 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.026 | 3 | 0.01 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.505 | 3 | 0.29 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.024 | 3 | 0.01 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.475 | 3 | 0.28 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.040 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.816 | 3 | 0.47 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.047 | 3 | 0.03 | rel 1.4e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.671 | 3 | 0.37 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.291 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.291 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.297 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.297 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.297 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.297 | PASS |

## gpu-check-cpu

- myga f64: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "12148 PTX lines in 2.21 s; 17 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/myga/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "
- myga f32: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "11650 PTX lines in 1.86 s; 17 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/myga/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "
- ulsg f64: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5303 PTX lines in 1.14 s; 10 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/ulsg/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "o
- ulsg f32: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5070 PTX lines in 1.06 s; 10 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/ulsg/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "o
- va f64: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "38493 PTX lines in 10.60 s; 9 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/va/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- va f32: NOT OK [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "37999 PTX lines in 10.53 s; 9 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/va/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- dv01 f64: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "6071 PTX lines in 0.97 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/dv01/gpu-f64/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", 
- dv01 f32: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5287 PTX lines in 1.00 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/dv01/gpu-f32/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", 

Tool chain (as its build reports it): .NET SDK 10.0.405, C# (Roslyn), RyuJIT, generator gen/Gen (C#), ILGPU 1.5.3 for the gpu form
