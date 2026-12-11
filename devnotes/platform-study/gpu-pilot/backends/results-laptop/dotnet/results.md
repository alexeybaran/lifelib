# dotnet

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.008 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.026 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.015 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.005 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.022 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.011 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.040 | 3 | 0.01 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.049 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.035 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | ERROR | 3 | 0.04 | error |
| dv01 | gpu | shipped | 14 | 1 | f64 | ERROR | 3 | 0.01 | error |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.007 | 3 | 0.00 | rel 1.6e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 1.115 | 3 | 0.59 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 1.570 | 3 | 1.72 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 1.558 | 3 | 0.83 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 1.048 | 3 | 0.86 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.955 | 3 | 0.51 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 1.749 | 3 | 1.83 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 1.761 | 3 | 0.93 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 1.127 | 3 | 0.91 | pass |
| va | loop | timing | 6647 | 1 | f64 | 1.612 | 3 | 1.66 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 4.143 | 1 | 4.18 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 4.166 | 1 | 4.24 | rel 9.5e-05 |
| va | loop | 100000 | 100000 | 16 | f64 | 3.162 | 3 | 2.09 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 4.635 | 3 | 2.70 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.697 | 3 | 0.80 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.664 | 3 | 0.37 | rel 1.8e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.449 | 3 | 0.40 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.327 | 3 | 1.65 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 3.193 | 1 | 3.27 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.077 | 3 | 0.09 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 0.759 | 3 | 0.77 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.233 | 3 | 1.39 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 2.329 | 3 | 2.33 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.047 | 3 | 0.10 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 0.449 | 3 | 0.47 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.688 | 3 | 1.90 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 7.566 | 1 | 6.88 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.527 | 3 | 0.66 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 5.354 | 1 | 5.27 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.139 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 1.522 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.017 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.392 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.008 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.005 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.041 | 3 | 0.01 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.406 | PASS |
| dv01 | gpu | shipped | f32 | own f64 |  | FAIL |
| dv01 | gpu | shipped | f32 | reference f64 | 0.342 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.357 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.357 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.291 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

## Errors and timeouts

- loop-run dv01 shipped f64: DirectoryNotFoundException: Could not find a part of the path '~/claude/lifelib/devnotes/platform-study/gpu-pilot/models/dv01/inputs/data.json'.
- gpu-run dv01 shipped f64: DirectoryNotFoundException: Could not find a part of the path '~/claude/lifelib/devnotes/platform-study/gpu-pilot/models/dv01/inputs/data.json'.
- data-prep dv01  : Unhandled exception. System.IO.DirectoryNotFoundException: Could not find a part of the path '~/claude/lifelib/devnotes/platform-study/gpu-pilot/models/dv01/inputs/data.json'.    at Interop.ThrowExceptionForIoErrno(ErrorInfo errorInfo, String path, Boolean isDirError)    at Microsoft.Win32.SafeHandles.SafeFileHandle.Open(String path, OpenFlags flags, Int32 mode, Boolean failForSymlink, Boolean& wa
- data-prep dv01  : Unhandled exception. System.IO.DirectoryNotFoundException: Could not find a part of the path '~/claude/lifelib/devnotes/platform-study/gpu-pilot/models/dv01/inputs/data.json'.    at Interop.ThrowExceptionForIoErrno(ErrorInfo errorInfo, String path, Boolean isDirError)    at Microsoft.Win32.SafeHandles.SafeFileHandle.Open(String path, OpenFlags flags, Int32 mode, Boolean failForSymlink, Boolean& wa
- data-prep dv01  : Unhandled exception. System.IO.DirectoryNotFoundException: Could not find a part of the path '~/claude/lifelib/devnotes/platform-study/gpu-pilot/models/dv01/inputs/data.json'.    at Interop.ThrowExceptionForIoErrno(ErrorInfo errorInfo, String path, Boolean isDirError)    at Microsoft.Win32.SafeHandles.SafeFileHandle.Open(String path, OpenFlags flags, Int32 mode, Boolean failForSymlink, Boolean& wa

Tool chain (as its build reports it): .NET SDK 10.0.405, C# (Roslyn), RyuJIT, generator gen/Gen (C#), ILGPU 1.5.3 for the gpu form
