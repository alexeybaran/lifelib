# dotnet

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.005 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.210 | 3 | 0.10 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.005 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.217 | 3 | 0.09 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.006 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.185 | 3 | 0.09 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.003 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.164 | 3 | 0.08 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.027 | 3 | 0.01 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.345 | 3 | 0.29 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.025 | 3 | 0.01 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.287 | 3 | 0.28 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.059 | 3 | 0.04 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.987 | 3 | 0.47 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.089 | 3 | 0.03 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.970 | 3 | 0.37 | rel 1.8e-01 |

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

- myga f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "13040 PTX lines in 1.97 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/myga/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "
- myga f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "12246 PTX lines in 1.97 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/myga/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "
- ulsg f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5950 PTX lines in 1.17 s; 7 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/ulsg/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- ulsg f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5435 PTX lines in 1.16 s; 7 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/ulsg/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- va f64: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "41456 PTX lines in 11.18 s; 7 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/va/gpu-f64/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- va f32: ok [{"what": "MainKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "40662 PTX lines in 10.87 s; 7 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/va/gpu-f32/check/ptx/MainKernel.ptx"}, {"what": "ReduceKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok
- dv01 f64: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "5575 PTX lines in 0.97 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/dv01/gpu-f64/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", 
- dv01 f32: ok [{"what": "PolicyKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", "ok": true, "detail": "4791 PTX lines in 1.26 s; 12 __nv_pow references: /home/user/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet/build/dv01/gpu-f32/check/ptx/PolicyKernel.ptx"}, {"what": "ItemKernel translated to PTX for sm_86 by ILGPU, route ilgpu-libdevice (no GPU, no driver)", 

Tool chain (as its build reports it): .NET SDK 10.0.405, C# (Roslyn), RyuJIT, generator gen/Gen (C#), ILGPU 1.5.3 for the gpu form
