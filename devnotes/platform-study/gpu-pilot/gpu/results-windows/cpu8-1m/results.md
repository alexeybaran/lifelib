# GPU pilot: results

Machine: CPU AMD Ryzen 7 5800H with Radeon Graphics (16 logical CPUs); GPU `NVIDIA GeForce RTX 3070 Laptop GPU, 621.47, 8192 MiB, P8, [N/A], 2100 MHz, 7001 MHz`; None; on mains: True; power plan: Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced); Windows-11-10.0.26300-SP0; run 2026-12-09T23:57:32+00:00.

Times are of the calculation over the whole book (route a and b: the kernels of every chunk, without the host-to-device and device-to-host transfers, given apart); best of the timed runs after a warm-up. Speed-up = all-cores CPU loop time / GPU time, same model and book. Correctness: the model's tolerance against the expected totals; for float32 the largest relative difference over values that are not near zero.

| model | policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | GPU a policies/s | GPU b policies/s | speed-up a / b over all-cores CPU | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 1,000,000 | float64 |  | 16.003 |  |  |  |  |  |  /  | pass / - / - |
| ULSG | 1,000,000 | float64 |  | 17.003 |  |  |  |  |  |  /  | pass / - / - |
| VA | 1,000,000 | float64 |  | 47.558 |  |  |  |  |  |  /  | pass / - / - |

## Compile, transfers and device memory

Route a: compile = NVRTC; route b: compile = ILGPU kernel load (IL to PTX and module load).

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
