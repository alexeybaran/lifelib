# GPU pilot: results

Machine: CPU AMD Ryzen 7 5800H with Radeon Graphics (16 logical CPUs); GPU `NVIDIA GeForce RTX 3070 Laptop GPU, 621.47, 8192 MiB, P8, [N/A], 2100 MHz, 7001 MHz`; None; on mains: True; power plan: Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced); Windows-11-10.0.26300-SP0; run 2026-12-09T23:33:46+00:00.

Times are of the calculation over the whole book (route a and b: the kernels of every chunk, without the host-to-device and device-to-host transfers, given apart); best of the timed runs after a warm-up. Speed-up = all-cores CPU loop time / GPU time, same model and book. Correctness: the model's tolerance against the expected totals; for float32 the largest relative difference over values that are not near zero.

| model | policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | GPU a policies/s | GPU b policies/s | speed-up a / b over all-cores CPU | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 11,200 | float64 | 0.991 | 0.171 | 0.547 | 0.070 | 0.976 | 159,527 | 11,471 | 2.4 / 0.2 | pass / pass / pass |
| MYGA | 11,200 | float32 | 0.991 | 0.171 | 0.547 | 0.011 | 0.036 | 1,045,078 | 313,280 | 15.9 / 4.8 | - / max rel 2.5e-05 / max rel 2.1e-05 |
| MYGA | 100,000 | float64 | 8.891 | 1.568 | 4.997 | 0.631 | 4.325 | 158,548 | 23,121 | 2.5 / 0.4 | pass / pass / pass |
| MYGA | 100,000 | float32 | 8.891 | 1.568 | 4.997 | 0.068 | 0.125 | 1,479,542 | 801,135 | 23.2 / 12.6 | - / max rel 2.5e-05 / max rel 2.1e-05 |
| ULSG | 9,000 | float64 | 0.831 | 0.134 | 0.588 | 0.040 | 0.455 | 223,136 | 19,791 | 3.3 / 0.3 | pass / pass / pass |
| ULSG | 9,000 | float32 | 0.831 | 0.134 | 0.588 | 0.010 | 0.025 | 924,243 | 365,057 | 13.8 / 5.4 | - / max rel 4.9e-04 / max rel 4.9e-04 |
| ULSG | 100,000 | float64 | 9.211 | 1.693 | 7.368 | 0.574 | 3.363 | 174,319 | 29,737 | 3.0 / 0.5 | pass / pass / pass |
| ULSG | 100,000 | float32 | 9.211 | 1.693 | 7.368 | 0.081 | 0.123 | 1,239,578 | 814,928 | 21.0 / 13.8 | - / max rel 4.9e-04 / max rel 4.9e-04 |
| VA | 6,647 | float64 | 1.777 | 0.305 | 0.626 | 0.075 | 0.549 | 88,248 | 12,099 | 4.0 / 0.6 | pass / pass / pass |
| VA | 6,647 | float32 | 1.777 | 0.305 | 0.626 | 0.056 | 0.085 | 117,788 | 78,591 | 5.4 / 3.6 | - / max rel 1.0e-04 / max rel 1.0e-04 |
| VA | 100,000 | float64 | 26.274 | 4.575 | 9.030 | 0.914 | 3.959 | 109,387 | 25,262 | 5.0 / 1.2 | pass / pass / pass |
| VA | 100,000 | float32 | 26.274 | 4.575 | 9.030 | 0.660 | 0.669 | 151,518 | 149,533 | 6.9 / 6.8 | - / max rel 1.0e-04 / max rel 1.0e-04 |

## Compile, transfers and device memory

Route a: compile = NVRTC; route b: compile = ILGPU kernel load (IL to PTX and module load).

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 11,200 | float64 | a | 2.20 | 0.002 | 0.070 | 0.0001 | 44672 | 3.4 | 9 |
| MYGA | 11,200 | float64 | b | 3.04 | 0.036 | 0.976 | 0.0017 | 11136 | 3.4 | 9 |
| MYGA | 11,200 | float32 | a | 1.43 | 0.002 | 0.011 | 0.0001 | 237952 | 2.7 | 8 |
| MYGA | 11,200 | float32 | b | 2.78 | 0.040 | 0.036 | 0.0022 | 11136 | 2.7 | 8 |
| MYGA | 100,000 | float64 | a | 2.20 | 0.031 | 0.631 | 0.0005 | 11136 | 30.5 | 36 |
| MYGA | 100,000 | float64 | b | 1.78 | 0.056 | 4.325 | 0.0019 | 65536 | 30.5 | 62 |
| MYGA | 100,000 | float32 | a | 1.43 | 0.009 | 0.068 | 0.0002 | 234496 | 23.7 | 71 |
| MYGA | 100,000 | float32 | b | 1.78 | 0.054 | 0.125 | 0.0020 | 65536 | 23.7 | 55 |
| ULSG | 9,000 | float64 | a | 1.10 | 0.002 | 0.040 | 0.0001 | 29952 | 1.9 | 8 |
| ULSG | 9,000 | float64 | b | 0.94 | 0.030 | 0.455 | 0.0032 | 8960 | 1.9 | 8 |
| ULSG | 9,000 | float32 | a | 0.00 | 0.001 | 0.010 | 0.0001 | 210176 | 1.5 | 8 |
| ULSG | 9,000 | float32 | b | 0.91 | 0.030 | 0.025 | 0.0036 | 8960 | 1.5 | 8 |
| ULSG | 100,000 | float64 | a | 1.10 | 0.018 | 0.574 | 0.0002 | 10368 | 21.4 | 28 |
| ULSG | 100,000 | float64 | b | 1.01 | 0.049 | 3.363 | 0.0019 | 65536 | 21.4 | 66 |
| ULSG | 100,000 | float32 | a | 0.00 | 0.005 | 0.081 | 0.0003 | 208640 | 16.4 | 84 |
| ULSG | 100,000 | float32 | b | 0.93 | 0.042 | 0.123 | 0.0024 | 65536 | 16.4 | 61 |
| VA | 6,647 | float64 | a | 10.70 | 0.003 | 0.075 | 0.0002 | 16640 | 4.7 | 11 |
| VA | 6,647 | float64 | b | 15.71 | 0.044 | 0.549 | 0.0032 | 6528 | 4.7 | 11 |
| VA | 6,647 | float32 | a | 10.07 | 0.002 | 0.056 | 0.0006 | 25984 | 3.0 | 9 |
| VA | 6,647 | float32 | b | 12.93 | 0.043 | 0.085 | 0.0032 | 6528 | 3.0 | 9 |
| VA | 100,000 | float64 | a | 10.70 | 0.032 | 0.914 | 0.0002 | 8704 | 43.1 | 51 |
| VA | 100,000 | float64 | b | 7.17 | 0.075 | 3.959 | 0.0022 | 65536 | 43.1 | 101 |
| VA | 100,000 | float32 | a | 10.07 | 0.029 | 0.660 | 0.0002 | 10240 | 31.1 | 40 |
| VA | 100,000 | float32 | b | 6.89 | 0.072 | 0.669 | 0.0023 | 65536 | 31.1 | 89 |
