# Laptop benchmark, stage quick

Machine: {"os": "Ubuntu 24.04.5 LTS", "kernel": "6.18.44-fc-v1478", "wsl": false, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "logical_cpus": 4, "threads_per_core": "1", "memory_gb": 15.7, "gpu": null, "cuda_driver": null, "python3": "3.13.18", "gcc": "gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", "taskset": true}

20.2 min elapsed against 18.9 predicted.

Predicted minutes, stage quick (what is left in this folder):

| platform | recursive | loop | check-cpu | precision | total |
|---|---|---|---|---|---|
| julia | 0.0 | 0.0 | 0.0 | 0.2 | 0.2 |
| rust | 0.0 | 0.0 | 0.0 | 0.2 | 0.2 |
| dotnet | 0.0 | 0.0 | 17.5 | 0.2 | 17.7 |
| codon | 0.0 | 0.0 | 0.0 | 0.2 | 0.2 |
| mojo | 0.0 | 0.0 | 0.0 | 0.2 | 0.2 |
| cpp | n/a | 0.0 | 0.0 | 0.2 | 0.2 |
| jax | n/a | 0.0 | 0.0 | 0.2 | 0.2 |
| incumbent | 0.0 | n/a | n/a | n/a | 0.0 |
| **all** | **0.0** | **0.0** | **17.5** | **1.4** | **18.9** |

## Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 4/4 | 16/16 | 8/8 | 9/9 | 10/10 | 0 |
| rust | 4/4 | 16/16 | 8/8 | 9/9 | 10/10 | 0 |
| dotnet | 4/4 | 16/16 | 2/8 | 9/9 | 10/10 | 0 |
| codon | 4/4 | 16/16 | 7/8 | 9/9 | 10/10 | 0 |
| mojo | 4/4 | 16/16 | 8/8 | 9/9 | 10/10 | 0 |
| incumbent | 0/0 | 0/0 | - | 9/9 | 0/0 | 0 |
| cpp | 4/4 | 16/16 | 8/8 | 0/0 | 10/10 | 0 |
| jax | 4/4 | 16/16 | 8/8 | 0/0 | 10/10 | 0 |

Stage `quick`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

## myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.698 s @ 11,200 (16,043/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 1.024 s @ 11,200 (10,941/s, x0.7; pass) | - | 0.302 s @ 11,200 (37,126/s, x2.3; pass) | 0.461 s @ 11,200 (24,280/s, x1.5; rel 1.5e-05) | - | - |  |
| rust | - | 1.093 s @ 11,200 (10,250/s, x0.6; pass) | - | 0.277 s @ 11,200 (40,366/s, x2.5; pass) | 0.346 s @ 11,200 (32,373/s, x2.0; rel 1.5e-05) | - | - |  |
| dotnet | - | 0.832 s @ 11,200 (13,456/s, x0.8; pass) | - | 0.207 s @ 11,200 (54,018/s, x3.4; pass) | 0.177 s @ 11,200 (63,220/s, x3.9; rel 1.5e-05) | - | - |  |
| codon | - | 0.912 s @ 11,200 (12,275/s, x0.8; pass) | - | 0.174 s @ 11,200 (64,492/s, x4.0; pass) | 0.195 s @ 11,200 (57,425/s, x3.6; rel 1.5e-05) | - | - |  |
| mojo | - | 1.507 s @ 11,200 (7,434/s, x0.5; pass) | - | 0.266 s @ 11,200 (42,118/s, x2.6; pass) | 0.311 s @ 11,200 (36,044/s, x2.2; rel 1.5e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.210 s @ 11,200 (53,409/s, x3.3; pass) | 0.245 s @ 11,200 (45,643/s, x2.8; rel 1.5e-05) | - | - |  |
| jax | n/a | n/a | - | 0.323 s @ 11,200 (34,641/s, x2.2; pass) | 0.199 s @ 11,200 (56,377/s, x3.5; rel 1.5e-05) | - | - |  |

## ulsg

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.843 s @ 9,000 (10,681/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 1.088 s @ 9,000 (8,272/s, x0.8; pass) | - | 0.324 s @ 9,000 (27,807/s, x2.6; pass) | 0.215 s @ 9,000 (41,905/s, x3.9; rel 2.3e-05) | - | - |  |
| rust | - | 0.800 s @ 9,000 (11,248/s, x1.1; pass) | - | 0.173 s @ 9,000 (51,935/s, x4.9; pass) | 0.203 s @ 9,000 (44,321/s, x4.1; rel 2.3e-05) | - | - |  |
| dotnet | - | 1.087 s @ 9,000 (8,283/s, x0.8; pass) | - | 0.185 s @ 9,000 (48,659/s, x4.6; pass) | 0.222 s @ 9,000 (40,515/s, x3.8; rel 2.3e-05) | - | - |  |
| codon | - | 0.883 s @ 9,000 (10,191/s, x1.0; pass) | - | 0.162 s @ 9,000 (55,598/s, x5.2; pass) | 0.140 s @ 9,000 (64,193/s, x6.0; rel 2.3e-05) | - | - |  |
| mojo | - | 1.962 s @ 9,000 (4,587/s, x0.4; pass) | - | 0.146 s @ 9,000 (61,659/s, x5.8; pass) | 0.141 s @ 9,000 (63,836/s, x6.0; rel 2.3e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.200 s @ 9,000 (45,021/s, x4.2; pass) | 0.251 s @ 9,000 (35,848/s, x3.4; rel 2.3e-05) | - | - |  |
| jax | n/a | n/a | - | 0.259 s @ 9,000 (34,796/s, x3.3; pass) | 0.202 s @ 9,000 (44,587/s, x4.2; rel 2.2e-05) | - | - |  |

## va

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 1.300 s @ 6,647 (5,114/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 1.364 s @ 6,647 (4,872/s, x1.0; pass) | - | 0.194 s @ 6,647 (34,192/s, x6.7; pass) | 0.258 s @ 6,647 (25,786/s, x5.0; rel 9.5e-05) | - | - |  |
| rust | - | 1.109 s @ 6,647 (5,994/s, x1.2; pass) | - | 0.291 s @ 6,647 (22,850/s, x4.5; pass) | 0.316 s @ 6,647 (21,045/s, x4.1; rel 9.5e-05) | - | - |  |
| dotnet | - | 1.041 s @ 6,647 (6,383/s, x1.2; pass) | - | 0.505 s @ 6,647 (13,168/s, x2.6; pass) | 0.475 s @ 6,647 (13,991/s, x2.7; rel 9.5e-05) | - | - |  |
| codon | - | 1.069 s @ 6,647 (6,216/s, x1.2; pass) | - | 0.313 s @ 6,647 (21,241/s, x4.2; pass) | 0.387 s @ 6,647 (17,184/s, x3.4; rel 9.5e-05) | - | - |  |
| mojo | - | 2.072 s @ 6,647 (3,208/s, x0.6; pass) | - | 0.409 s @ 6,647 (16,263/s, x3.2; pass) | 0.395 s @ 6,647 (16,823/s, x3.3; rel 9.5e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.556 s @ 6,647 (11,955/s, x2.3; pass) | 0.484 s @ 6,647 (13,747/s, x2.7; rel 1.0e-04) | - | - |  |
| jax | n/a | n/a | - | 0.894 s @ 6,647 (7,433/s, x1.5; pass) | 0.655 s @ 6,647 (10,141/s, x2.0; rel 1.0e-04) | - | - |  |

## dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 1.803 s @ 1,050 (582/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 3.897 s @ 1,050 (269/s, x0.5; pass) | - | 1.170 s @ 1,050 (897/s, x1.5; pass) | 1.338 s @ 1,050 (785/s, x1.3; rel 1.8e-01) | - | - |  |
| rust | - | 2.832 s @ 1,050 (371/s, x0.6; pass) | - | 1.630 s @ 1,050 (644/s, x1.1; pass) | 1.475 s @ 1,050 (712/s, x1.2; rel 1.8e-01) | - | - |  |
| dotnet | - | 3.256 s @ 1,050 (322/s, x0.6; pass) | - | 0.816 s @ 1,050 (1,287/s, x2.2; pass) | 0.671 s @ 1,050 (1,565/s, x2.7; rel 1.7e-01) | - | - |  |
| codon | - | 2.632 s @ 1,050 (399/s, x0.7; pass) | - | 1.689 s @ 1,050 (622/s, x1.1; pass) | 1.600 s @ 1,050 (656/s, x1.1; rel 1.8e-01) | - | - |  |
| mojo | - | 6.582 s @ 1,050 (160/s, x0.3; pass) | - | 1.194 s @ 1,050 (879/s, x1.5; pass) | 1.151 s @ 1,050 (912/s, x1.6; rel 1.8e-01) | - | - |  |
| cpp | n/a | n/a | - | 0.807 s @ 1,050 (1,301/s, x2.2; pass) | 0.678 s @ 1,050 (1,548/s, x2.7; rel 1.7e-01) | - | - |  |
| jax | n/a | n/a | - | 3.931 s @ 1,050 (267/s, x0.5; pass) | 3.091 s @ 1,050 (340/s, x0.6; rel 1.7e-01) | - | - |  |

## Profile guidance of the recursive builds

- julia: recursive: the kit's main entry
- rust: recursive: the kit's main entry
- dotnet: .NET recursive: the kit's main entry, PILOT_VARIANT=tuned-pgo (run.sh default): the JIT dynamic PGO on; no build-time PGO
- codon: recursive: the kit's main entry
- mojo: recursive: the kit's main entry
- incumbent: incumbent PGO: none (verified from compile log: 2 compile command lines (asset_first.log, asset_tuned.log), none with -fprofile-generate or -fprofile-use; the model builds print no compile commands, so also: no -fprofile in the build code (src/pgo.py not run) or in CFLAGS, 0 .gcda profile files, 0 built modules with gcov instrumentation)

## Recursive builds (the kit; information only: on the laptop the six platforms build at once)

| platform | model | clean build s | native prep s | peak build MB |
|---|---|---|---|---|
| julia | myga | 26.1 |  | 597 |
| julia | ulsg | 24.3 |  | 593 |
| julia | va | 34.1 |  | 694 |
| rust | myga | 13.7 | 0.1 | 371 |
| rust | ulsg | 15.8 | 0.1 | 372 |
| rust | va | 20.3 | 0.1 | 368 |
| dotnet | myga | 25.0 |  | 343 |
| dotnet | ulsg | 26.9 |  | 341 |
| dotnet | va | 30.6 |  | 344 |
| codon | myga | 37.0 | 0.2 | 700 |
| codon | ulsg | 40.7 | 0.1 | 698 |
| codon | va | 36.8 | 0.3 | 778 |
| mojo | myga | 46.3 | 0.1 | 498 |
| mojo | ulsg | 45.6 | 0.1 | 470 |
| mojo | va | 45.9 | 0.1 | 750 |
| incumbent | myga | 124.4 |  | 557 |
| incumbent | ulsg | 96.5 |  | 532 |
| incumbent | va | 196.0 |  | 822 |

## Recursive runs (first and warm pass, peak memory, check)

| platform | model | book | workers | first s | warm s | process s | peak MB | check |
|---|---|---|---|---|---|---|---|---|
| julia | myga | shipped | 1 | 0.005 | 0.004 | 0.278 | 256 | pass |
| julia | myga | timing11200 | 8 | 1.189 | 1.024 | 4.764 | 285 | pass |
| julia | ulsg | shipped | 1 | 0.005 | 0.005 | 0.362 | 263 | pass |
| julia | ulsg | timing9000 | 8 | 1.406 | 1.088 | 5.259 | 301 | pass |
| julia | va | shipped | 1 | 0.052 | 0.049 | 0.510 | 285 | pass |
| julia | va | timing6647 | 8 | 1.442 | 1.364 | 6.225 | 309 | pass |
| julia | dv01 | shipped | 1 | 0.216 | 0.207 | 1.187 | 306 | pass |
| julia | dv01 | twins1050 | 8 | 3.724 | 3.897 | 17.123 | 523 | pass |
| julia | asset |  | 1 | 0.058 | 0.049 | 0.671 | 292 | pass |
| rust | myga | shipped | 1 | 0.006 | 0.005 | 0.028 | 7 | pass |
| rust | myga | timing11200 | 8 | 0.877 | 1.093 | 4.612 | 13 | pass |
| rust | ulsg | shipped | 1 | 0.006 | 0.004 | 0.025 | 7 | pass |
| rust | ulsg | timing9000 | 8 | 0.787 | 0.800 | 3.230 | 15 | pass |
| rust | va | shipped | 1 | 0.018 | 0.014 | 0.081 | 18 | pass |
| rust | va | timing6647 | 8 | 1.069 | 1.109 | 4.997 | 30 | pass |
| rust | dv01 | shipped | 1 | 0.175 | 0.088 | 0.455 | 24 | pass |
| rust | dv01 | twins1050 | 8 | 3.421 | 2.832 | 13.337 | 163 | pass |
| rust | asset |  | 1 | 0.052 | 0.053 | 0.231 | 19 | pass |
| dotnet | myga | shipped | 1 | 0.067 | 0.019 | 0.206 | 45 | pass |
| dotnet | myga | timing11200 | 8 | 1.778 | 0.832 | 4.475 | 63 | pass |
| dotnet | ulsg | shipped | 1 | 0.071 | 0.020 | 0.198 | 47 | pass |
| dotnet | ulsg | timing9000 | 8 | 2.247 | 1.087 | 5.896 | 89 | pass |
| dotnet | va | shipped | 1 | 0.140 | 0.074 | 0.454 | 63 | pass |
| dotnet | va | timing6647 | 8 | 2.111 | 1.041 | 5.478 | 91 | pass |
| dotnet | dv01 | shipped | 1 | 0.564 | 0.487 | 2.246 | 131 | pass |
| dotnet | dv01 | twins1050 | 8 | 4.943 | 3.256 | 15.255 | 418 | pass |
| dotnet | asset |  | 1 | 0.106 | 0.091 | 0.490 | 63 | pass |
| codon | myga | shipped | 1 | 0.010 | 0.008 | 0.049 | 18 | pass |
| codon | myga | timing11200 | 8 | 1.049 | 0.912 | 3.891 | 49 | pass |
| codon | ulsg | shipped | 1 | 0.005 | 0.004 | 0.026 | 22 | pass |
| codon | ulsg | timing9000 | 8 | 0.917 | 0.883 | 3.678 | 55 | pass |
| codon | va | shipped | 1 | 0.024 | 0.014 | 0.085 | 44 | pass |
| codon | va | timing6647 | 8 | 1.587 | 1.069 | 5.033 | 145 | pass |
| codon | dv01 | shipped | 1 | 0.113 | 0.101 | 0.440 | 73 | pass |
| codon | dv01 | twins1050 | 8 | 3.271 | 2.632 | 11.872 | 396 | pass |
| codon | asset |  | 1 | 0.078 | 0.073 | 0.335 | 26 | pass |
| mojo | myga | shipped | 1 | 0.012 | 0.007 | 0.052 | 14 | pass |
| mojo | myga | timing11200 | 8 | 1.753 | 1.507 | 6.693 | 353 | pass |
| mojo | ulsg | shipped | 1 | 0.008 | 0.005 | 0.038 | 14 | pass |
| mojo | ulsg | timing9000 | 8 | 1.900 | 1.962 | 8.161 | 453 | pass |
| mojo | va | shipped | 1 | 0.028 | 0.026 | 0.147 | 29 | pass |
| mojo | va | timing6647 | 8 | 2.766 | 2.072 | 10.252 | 649 | pass |
| mojo | dv01 | shipped | 1 | 0.434 | 0.309 | 1.577 | 73 | pass |
| mojo | dv01 | twins1050 | 8 | 6.238 | 6.582 | 27.011 | 624 | pass |
| mojo | asset |  | 1 | 0.119 | 0.101 | 0.519 | 27 | pass |
| incumbent | myga | shipped | 1 | 0.005 | 0.004 | 0.638 | 98 | pass |
| incumbent | myga | timing11200 | 8 | 0.754 | 0.698 | 4.090 | 784 | pass |
| incumbent | ulsg | shipped | 1 | 0.003 | 0.003 | 0.477 | 96 | pass |
| incumbent | ulsg | timing9000 | 8 | 1.021 | 0.843 | 5.247 | 741 | pass |
| incumbent | va | shipped | 1 | 0.012 | 0.014 | 0.724 | 116 | pass |
| incumbent | va | timing6647 | 8 | 1.731 | 1.300 | 11.837 | 861 | pass |
| incumbent | dv01 | shipped | 1 | 0.192 | 0.225 | 1.911 | 413 | pass |
| incumbent | dv01 | twins1050 | 8 | 2.313 | 1.803 | 9.694 | 3842 | pass |
| incumbent | asset |  | 1 | 0.049 | 0.070 | 0.304 | 28 | pass |

