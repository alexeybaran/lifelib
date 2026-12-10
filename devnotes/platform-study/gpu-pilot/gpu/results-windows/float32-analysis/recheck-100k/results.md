# GPU pilot: results

Machine: CPU AMD Ryzen 7 5800H with Radeon Graphics (16 logical CPUs); GPU `NVIDIA GeForce RTX 3070 Laptop GPU, 621.47, 8192 MiB, P0, [N/A], 2100 MHz, 7001 MHz`; None; on mains: True; power plan: Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced); Windows-11-10.0.26300-SP0; run 2026-12-10T00:32:35+00:00.

Times are of the calculation over the whole book (route a and b: the kernels of every chunk, without the host-to-device and device-to-host transfers, given apart); best of the timed runs after a warm-up. Speed-up = all-cores CPU loop time / GPU time, same model and book. Correctness: the model's tolerance against the expected totals; for float32 the largest relative difference over values that are not near zero.

| model | policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | GPU a policies/s | GPU b policies/s | speed-up a / b over all-cores CPU | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 100,000 | float64 |  |  |  | 0.436 |  | 229,246 |  |  /  | - / pass / - |
| MYGA | 100,000 | float32 |  |  |  | 0.079 |  | 1,273,635 |  |  /  | - / max rel 2.5e-05 / - |
| VA | 100,000 | float64 |  |  |  | 1.323 |  | 75,595 |  |  /  | - / pass / - |
| VA | 100,000 | float32 |  |  |  | 0.997 |  | 100,288 |  |  /  | - / max rel 1.0e-04 / - |

## Compile, transfers and device memory

Route a: compile = NVRTC; route b: compile = ILGPU kernel load (IL to PTX and module load).

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 100,000 | float64 | a | 2.80 | 0.013 | 0.436 | 0.0002 | 37248 | 30.5 | 48 |
| MYGA | 100,000 | float32 | a | 2.10 | 0.009 | 0.079 | 0.0003 | 52992 | 23.7 | 49 |
| VA | 100,000 | float64 | a | 12.54 | 0.013 | 1.323 | 0.0001 | 16512 | 43.1 | 58 |
| VA | 100,000 | float32 | a | 13.51 | 0.023 | 0.997 | 0.0002 | 6272 | 31.1 | 37 |
