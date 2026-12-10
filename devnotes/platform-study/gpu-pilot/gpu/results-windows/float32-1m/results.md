# GPU pilot: results

Machine: CPU AMD Ryzen 7 5800H with Radeon Graphics (16 logical CPUs); GPU `NVIDIA GeForce RTX 3070 Laptop GPU, 621.47, 8192 MiB, P8, [N/A], 2100 MHz, 7001 MHz`; None; on mains: True; power plan: Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced); Windows-11-10.0.26300-SP0; run 2026-12-09T23:55:38+00:00.

Times are of the calculation over the whole book (route a and b: the kernels of every chunk, without the host-to-device and device-to-host transfers, given apart); best of the timed runs after a warm-up. Speed-up = all-cores CPU loop time / GPU time, same model and book. Correctness: the model's tolerance against the expected totals; for float32 the largest relative difference over values that are not near zero.

| model | policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | GPU a policies/s | GPU b policies/s | speed-up a / b over all-cores CPU | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 1,000,000 | float64 |  |  |  |  |  |  |  |  /  | - / - / - |
| MYGA | 1,000,000 | float32 |  |  |  | 0.683 | 1.225 | 1,464,193 | 816,439 |  /  | - / max rel 2.5e-05 / max rel 2.1e-05 |
| ULSG | 1,000,000 | float64 |  |  |  |  |  |  |  |  /  | - / - / - |
| ULSG | 1,000,000 | float32 |  |  |  | 0.804 | 1.209 | 1,243,506 | 826,827 |  /  | - / max rel 4.9e-04 / max rel 4.9e-04 |
| VA | 1,000,000 | float64 |  |  |  |  |  |  |  |  /  | - / - / - |
| VA | 1,000,000 | float32 |  |  |  | 3.715 | 6.640 | 269,198 | 150,602 |  /  | - / max rel 1.0e-04 / max rel 1.0e-04 |

## Compile, transfers and device memory

Route a: compile = NVRTC; route b: compile = ILGPU kernel load (IL to PTX and module load).

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 1,000,000 | float32 | a | 2.62 | 0.054 | 0.683 | 0.0003 | 188544 | 236.5 | 326 |
| MYGA | 1,000,000 | float32 | b | 2.51 | 0.201 | 1.225 | 0.0024 | 65536 | 236.5 | 268 |
| ULSG | 1,000,000 | float32 | a | 0.00 | 0.033 | 0.804 | 0.0003 | 208000 | 164.0 | 305 |
| ULSG | 1,000,000 | float32 | b | 0.92 | 0.139 | 1.209 | 0.0022 | 65536 | 164.0 | 208 |
| VA | 1,000,000 | float32 | a | 11.00 | 0.201 | 3.715 | 0.0008 | 28416 | 302.3 | 327 |
| VA | 1,000,000 | float32 | b | 13.82 | 0.262 | 6.640 | 0.0023 | 65536 | 302.3 | 360 |
