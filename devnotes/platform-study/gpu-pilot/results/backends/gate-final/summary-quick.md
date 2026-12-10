# Laptop benchmark, stage quick

Machine: {"os": "Ubuntu 24.04.5 LTS", "kernel": "6.18.44-fc-v1478", "wsl": false, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "logical_cpus": 4, "threads_per_core": "1", "memory_gb": 15.7, "gpu": null, "cuda_driver": null, "python3": "3.13.18", "gcc": "gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", "taskset": true} (full record: environment.json)

77.2 min elapsed against 72.0 predicted. Anomalies: DIAGNOSTICS.md; output agreement: agreement.md; every command: runs.jsonl; machine state at 1 Hz: samples.csv.

Predicted minutes, stage quick:

| platform | recursive | asset | loop | check-cpu | precision | extra | calibration | total |
|---|---|---|---|---|---|---|---|---|
| julia | 1.0 | 0.2 | 5.2 | 6.5 | 0.2 | n/a | n/a | 13.1 |
| rust | 0.6 | 0.2 | 0.6 | 1.3 | 0.2 | n/a | n/a | 2.9 |
| dotnet | 0.6 | 0.2 | 0.7 | 18.3 | 0.2 | 0.5 | n/a | 20.4 |
| codon | 1.1 | 0.2 | 2.1 | 2.5 | 0.2 | n/a | n/a | 6.0 |
| mojo | 1.2 | 0.2 | 1.9 | 2.3 | 0.2 | n/a | n/a | 5.9 |
| cpp | n/a | 0.5 | 0.9 | 0.7 | 0.2 | n/a | n/a | 2.3 |
| jax | n/a | 0.0 | 5.1 | 9.6 | 0.2 | 2.0 | n/a | 16.9 |
| incumbent | 3.6 | 0.2 | n/a | n/a | n/a | n/a | n/a | 3.8 |
| (calibration) | n/a | n/a | n/a | n/a | n/a | n/a | 0.7 | 0.7 |
| **all** | **8.1** | **1.5** | **16.6** | **41.1** | **1.4** | **2.5** | **0.7** | **72.0** |

## Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 4/4 | 16/16 | 8/8 | 8/8 | 10/10 | 0 |
| rust | 4/4 | 16/16 | 8/8 | 8/8 | 10/10 | 0 |
| dotnet | 4/4 | 16/16 | 8/8 | 8/8 | 10/10 | 0 |
| codon | 4/4 | 16/16 | 8/8 | 8/8 | 10/10 | 0 |
| mojo | 4/4 | 16/16 | 8/8 | 8/8 | 10/10 | 0 |
| incumbent | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| cpp | 4/4 | 16/16 | 8/8 | 0/0 | 10/10 | 0 |
| jax | 4/4 | 16/16 | 8/8 | 0/0 | 10/10 | 0 |

Stage `quick`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

## myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.530 s @ 11,200 (21,142/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 1.118 s @ 11,200 (10,016/s, x0.5; pass) | - | 0.186 s @ 11,200 (60,131/s, x2.8; pass) | 0.141 s @ 11,200 (79,278/s, x3.7; rel 1.5e-05) | - | - |  |
| rust | - | 0.564 s @ 11,200 (19,872/s, x0.9; pass) | - | 0.125 s @ 11,200 (89,283/s, x4.2; pass) | 0.126 s @ 11,200 (88,818/s, x4.2; rel 1.5e-05) | - | - |  |
| dotnet | - | 0.800 s @ 11,200 (14,008/s, x0.7; pass) | - | 0.210 s @ 11,200 (53,242/s, x2.5; pass) | 0.217 s @ 11,200 (51,542/s, x2.4; rel 1.5e-05) | - | - |  |
| codon | - | 0.771 s @ 11,200 (14,531/s, x0.7; pass) | - | 0.148 s @ 11,200 (75,813/s, x3.6; pass) | 0.197 s @ 11,200 (56,899/s, x2.7; rel 1.5e-05) | - | - |  |
| mojo | - | 1.260 s @ 11,200 (8,892/s, x0.4; pass) | - | 0.191 s @ 11,200 (58,572/s, x2.8; pass) | 0.231 s @ 11,200 (48,466/s, x2.3; rel 1.5e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.118 s @ 11,200 (95,224/s, x4.5; pass) | 0.125 s @ 11,200 (89,872/s, x4.3; rel 1.5e-05) | - | - |  |
| jax | n/a | n/a | - | 0.272 s @ 11,200 (41,172/s, x1.9; pass) | 0.323 s @ 11,200 (34,685/s, x1.6; rel 1.5e-05) | - | - |  |

## ulsg

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.654 s @ 9,000 (13,770/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 1.049 s @ 9,000 (8,577/s, x0.6; pass) | - | 0.119 s @ 9,000 (75,380/s, x5.5; pass) | 0.117 s @ 9,000 (76,961/s, x5.6; rel 2.3e-05) | - | - |  |
| rust | - | 0.662 s @ 9,000 (13,600/s, x1.0; pass) | - | 0.117 s @ 9,000 (76,709/s, x5.6; pass) | 0.101 s @ 9,000 (89,173/s, x6.5; rel 2.3e-05) | - | - |  |
| dotnet | - | 0.998 s @ 9,000 (9,016/s, x0.7; pass) | - | 0.185 s @ 9,000 (48,659/s, x3.5; pass) | 0.164 s @ 9,000 (54,960/s, x4.0; rel 2.3e-05) | - | - |  |
| codon | - | 0.781 s @ 9,000 (11,530/s, x0.8; pass) | - | 0.151 s @ 9,000 (59,623/s, x4.3; pass) | 0.143 s @ 9,000 (63,135/s, x4.6; rel 2.3e-05) | - | - |  |
| mojo | - | 1.870 s @ 9,000 (4,813/s, x0.3; pass) | - | 0.127 s @ 9,000 (70,900/s, x5.1; pass) | 0.110 s @ 9,000 (81,897/s, x5.9; rel 2.3e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.086 s @ 9,000 (104,117/s, x7.6; pass) | 0.092 s @ 9,000 (98,302/s, x7.1; rel 2.3e-05) | - | - |  |
| jax | n/a | n/a | - | 0.227 s @ 9,000 (39,565/s, x2.9; pass) | 0.258 s @ 9,000 (34,944/s, x2.5; rel 2.2e-05) | - | - |  |

## va

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.814 s @ 6,647 (8,170/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 0.962 s @ 6,647 (6,906/s, x0.8; pass) | - | 0.178 s @ 6,647 (37,446/s, x4.6; pass) | 0.172 s @ 6,647 (38,599/s, x4.7; rel 9.5e-05) | - | - |  |
| rust | - | 0.610 s @ 6,647 (10,895/s, x1.3; pass) | - | 0.184 s @ 6,647 (36,213/s, x4.4; pass) | 0.159 s @ 6,647 (41,694/s, x5.1; rel 1.0e-04) | - | - |  |
| dotnet | - | 1.112 s @ 6,647 (5,978/s, x0.7; pass) | - | 0.345 s @ 6,647 (19,258/s, x2.4; pass) | 0.287 s @ 6,647 (23,193/s, x2.8; rel 9.5e-05) | - | - |  |
| codon | - | 1.046 s @ 6,647 (6,357/s, x0.8; pass) | - | 0.158 s @ 6,647 (41,944/s, x5.1; pass) | 0.161 s @ 6,647 (41,171/s, x5.0; rel 1.0e-04) | - | - |  |
| mojo | - | 1.511 s @ 6,647 (4,398/s, x0.5; pass) | - | 0.208 s @ 6,647 (31,993/s, x3.9; pass) | 0.172 s @ 6,647 (38,541/s, x4.7; rel 1.0e-04) | - | - |  |
| cpp | n/a | n/a | - | 0.125 s @ 6,647 (53,010/s, x6.5; pass) | 0.121 s @ 6,647 (54,720/s, x6.7; rel 1.0e-04) | - | - |  |
| jax | n/a | n/a | - | 0.722 s @ 6,647 (9,208/s, x1.1; pass) | 0.897 s @ 6,647 (7,408/s, x0.9; rel 1.0e-04) | - | - |  |

## dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 1.406 s @ 1,050 (747/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 3.199 s @ 1,050 (328/s, x0.4; pass) | - | 0.747 s @ 1,050 (1,406/s, x1.9; pass) | 0.662 s @ 1,050 (1,586/s, x2.1; rel 1.8e-01) | - | - |  |
| rust | - | 1.596 s @ 1,050 (658/s, x0.9; pass) | - | 0.803 s @ 1,050 (1,307/s, x1.8; pass) | 0.790 s @ 1,050 (1,328/s, x1.8; rel 1.7e-01) | - | - |  |
| dotnet | - | 3.474 s @ 1,050 (302/s, x0.4; pass) | - | 0.987 s @ 1,050 (1,064/s, x1.4; pass) | 0.970 s @ 1,050 (1,083/s, x1.5; rel 1.8e-01) | - | - |  |
| codon | - | 1.846 s @ 1,050 (569/s, x0.8; pass) | - | 0.754 s @ 1,050 (1,393/s, x1.9; pass) | 0.745 s @ 1,050 (1,409/s, x1.9; rel 1.7e-01) | - | - |  |
| mojo | - | 4.416 s @ 1,050 (238/s, x0.3; pass) | - | 0.821 s @ 1,050 (1,279/s, x1.7; pass) | 0.732 s @ 1,050 (1,434/s, x1.9; rel 1.7e-01) | - | - |  |
| cpp | n/a | n/a | - | 0.716 s @ 1,050 (1,466/s, x2.0; pass) | 0.757 s @ 1,050 (1,387/s, x1.9; rel 1.7e-01) | - | - |  |
| jax | n/a | n/a | - | 4.668 s @ 1,050 (225/s, x0.3; pass) | 3.430 s @ 1,050 (306/s, x0.4; rel 1.7e-01) | - | - |  |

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
| julia | myga | 26.6 |  | 610 |
| julia | ulsg | 26.5 |  | 619 |
| julia | va | 33.3 |  | 710 |
| rust | myga | 36.3 | 0.1 | 288 |
| rust | ulsg | 34.9 | 0.1 | 283 |
| rust | va | 30.7 | 0.1 | 292 |
| dotnet | myga | 30.8 |  | 329 |
| dotnet | ulsg | 26.7 |  | 327 |
| dotnet | va | 24.6 |  | 330 |
| codon | myga | 40.2 | 0.3 | 700 |
| codon | ulsg | 40.2 | 0.2 | 700 |
| codon | va | 33.0 | 0.2 | 781 |
| mojo | myga | 51.5 | 0.1 | 482 |
| mojo | ulsg | 44.7 | 0.1 | 487 |
| mojo | va | 38.6 | 0.1 | 742 |
| incumbent | myga | 124.0 |  | 557 |
| incumbent | ulsg | 79.3 |  | 532 |
| incumbent | va | 149.3 |  | 819 |

## Recursive runs (first and warm pass, peak memory, check)

| platform | model | book | workers | first s | warm s | process s | peak MB | check |
|---|---|---|---|---|---|---|---|---|
| julia | myga | shipped | 1 | 0.006 | 0.005 | 12.664 | 242 | pass |
| julia | myga | timing11200 | 8 | 1.123 | 1.118 | 5.064 | 276 | pass |
| julia | ulsg | shipped | 1 | 0.006 | 0.005 | 0.897 | 252 | pass |
| julia | ulsg | timing9000 | 8 | 1.106 | 1.049 | 4.712 | 293 | pass |
| julia | va | shipped | 1 | 0.050 | 0.048 | 0.679 | 277 | pass |
| julia | va | timing6647 | 8 | 1.221 | 0.962 | 4.488 | 299 | pass |
| julia | dv01 | shipped | 1 | 0.169 | 0.164 | 1.212 | 297 | pass |
| julia | dv01 | twins1050 | 8 | 3.449 | 3.199 | 13.752 | 535 | pass |
| rust | myga | shipped | 1 | 0.005 | 0.003 | 0.281 | 7 | pass |
| rust | myga | timing11200 | 8 | 0.571 | 0.564 | 2.327 | 13 | pass |
| rust | ulsg | shipped | 1 | 0.003 | 0.002 | 0.016 | 7 | pass |
| rust | ulsg | timing9000 | 8 | 0.623 | 0.662 | 2.704 | 15 | pass |
| rust | va | shipped | 1 | 0.012 | 0.008 | 0.050 | 18 | pass |
| rust | va | timing6647 | 8 | 0.617 | 0.610 | 2.665 | 29 | pass |
| rust | dv01 | shipped | 1 | 0.087 | 0.082 | 0.370 | 24 | pass |
| rust | dv01 | twins1050 | 8 | 2.119 | 1.596 | 7.156 | 162 | pass |
| dotnet | myga | shipped | 1 | 0.189 | 0.013 | 3.889 | 43 | pass |
| dotnet | myga | timing11200 | 8 | 1.684 | 0.800 | 4.245 | 57 | pass |
| dotnet | ulsg | shipped | 1 | 0.046 | 0.011 | 0.141 | 46 | pass |
| dotnet | ulsg | timing9000 | 8 | 1.957 | 0.998 | 5.351 | 87 | pass |
| dotnet | va | shipped | 1 | 0.092 | 0.046 | 0.307 | 62 | pass |
| dotnet | va | timing6647 | 8 | 1.983 | 1.112 | 5.721 | 89 | pass |
| dotnet | dv01 | shipped | 1 | 0.669 | 0.620 | 2.616 | 130 | pass |
| dotnet | dv01 | twins1050 | 8 | 5.659 | 3.474 | 16.621 | 441 | pass |
| codon | myga | shipped | 1 | 0.006 | 0.004 | 1.029 | 18 | pass |
| codon | myga | timing11200 | 8 | 0.789 | 0.771 | 3.138 | 49 | pass |
| codon | ulsg | shipped | 1 | 0.005 | 0.004 | 0.030 | 22 | pass |
| codon | ulsg | timing9000 | 8 | 0.818 | 0.781 | 3.195 | 55 | pass |
| codon | va | shipped | 1 | 0.029 | 0.014 | 0.265 | 44 | pass |
| codon | va | timing6647 | 8 | 1.387 | 1.046 | 4.592 | 140 | pass |
| codon | dv01 | shipped | 1 | 0.199 | 0.181 | 0.886 | 57 | pass |
| codon | dv01 | twins1050 | 8 | 2.055 | 1.846 | 7.848 | 381 | pass |
| mojo | myga | shipped | 1 | 0.009 | 0.006 | 0.142 | 13 | pass |
| mojo | myga | timing11200 | 8 | 1.247 | 1.260 | 5.236 | 352 | pass |
| mojo | ulsg | shipped | 1 | 0.007 | 0.005 | 0.044 | 14 | pass |
| mojo | ulsg | timing9000 | 8 | 1.527 | 1.870 | 8.026 | 454 | pass |
| mojo | va | shipped | 1 | 0.027 | 0.024 | 0.401 | 29 | pass |
| mojo | va | timing6647 | 8 | 1.622 | 1.511 | 6.490 | 650 | pass |
| mojo | dv01 | shipped | 1 | 0.219 | 0.193 | 0.979 | 73 | pass |
| mojo | dv01 | twins1050 | 8 | 4.505 | 4.416 | 18.409 | 626 | pass |
| incumbent | myga | shipped | 1 | 0.003 | 0.003 | 1.330 | 91 | pass |
| incumbent | myga | timing11200 | 8 | 0.677 | 0.530 | 3.587 | 738 | pass |
| incumbent | ulsg | shipped | 1 | 0.003 | 0.003 | 0.440 | 88 | pass |
| incumbent | ulsg | timing9000 | 8 | 0.646 | 0.654 | 3.476 | 702 | pass |
| incumbent | va | shipped | 1 | 0.012 | 0.012 | 0.615 | 110 | pass |
| incumbent | va | timing6647 | 8 | 0.796 | 0.814 | 6.345 | 827 | pass |
| incumbent | dv01 | shipped | 1 | 0.139 | 0.142 | 1.619 | 406 | pass |
| incumbent | dv01 | twins1050 | 8 | 1.407 | 1.406 | 7.102 | 3781 | pass |


## Asset step

1 worker, 3 separate processes per platform, each a first run and the entry's warm runs (25 at cac62ffa); placement left to the operating system (not pinned). first: median over the processes; warm minimum, median and 10th-90th percentile over every warm run; the processes' medians side by side. The asset step has no loop-converted or GPU form (not applicable).

| platform | first s | warm min s | warm median s | p10-p90 s | process medians s | warm runs | checks | check (first process) | run peak MB | start-up s | build s | build peak MB | flags used | loop / GPU form | anomalies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | 0.0375 | 0.0297 | 0.0337 | 0.0301-0.0544 | 0.0328, 0.0340, 0.0340 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 289 | 0.384 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 0: first five warm runs 0.0397 s against last five 0.0329 s; process 1: first five warm runs 0.0454 s against last five 0.0301 s; process 2: first five warm runs 0.0407 s against last five 0.0351 s |
| rust | 0.0412 | 0.0367 | 0.0397 | 0.0394-0.0409 | 0.0396, 0.0399, 0.0397 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 71 | 0.015 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| dotnet | 0.0811 | 0.0522 | 0.0658 | 0.0553-0.0929 | 0.0826, 0.0570, 0.0634 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 75 | 0.114 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0826, 0.0570, 0.0634 differ by more than 5%; process 0: first five warm runs 0.0829 s against last five 0.0903 s; process 2: first five warm runs 0.0562 s against last five 0.0896 s |
| codon | 0.0633 | 0.0435 | 0.0539 | 0.0443-0.0769 | 0.0564, 0.0730, 0.0446 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 72 | 0.031 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0564, 0.0730, 0.0446 differ by more than 5%; process 0: first five warm runs 0.0560 s against last five 0.0448 s; process 1: first five warm runs 0.0675 s against last five 0.0747 s |
| mojo | 0.0353 | 0.0329 | 0.0340 | 0.0334-0.0486 | 0.0335, 0.0462, 0.0340 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 72 | 0.028 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0335, 0.0462, 0.0340 differ by more than 5%; process 1: first five warm runs 0.0459 s against last five 0.0377 s; process 2: first five warm runs 0.0335 s against last five 0.0383 s |
| incumbent | 0.0352 | 0.0310 | 0.0343 | 0.0332-0.0362 | 0.0344, 0.0336, 0.0342 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 95 | 0.051 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 1: first five warm runs 0.0352 s against last five 0.0334 s; process 2: first five warm runs 0.0353 s against last five 0.0394 s |
| cpp | 0.0343 | 0.0332 | 0.0346 | 0.0335-0.0388 | 0.0336, 0.0362, 0.0344 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 56598 bit-equal; asset_units 1125/1125 in tol., 904 bit-equal; solve bit-equal | 73 | not measured: needs every warm run (the entry reports the best only) | 3.7 | 119 | -std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math | not applicable | process medians 0.0336, 0.0362, 0.0344 differ by more than 5%; process 1: first five warm runs 0.0367 s against last five 0.0407 s; process 2: first five warm runs 0.0373 s against last five 0.0336 s |
| jax | not implemented | | | | | | | | | | | | | | | not applicable | |

## Labelled extras (not in the main tables)

The same cell with a back end's switch on, built with it and rebuilt without it afterwards.

| platform | switch | model | form | book | workers | prec | best s | policies/s | check |
|---|---|---|---|---|---|---|---|---|---|
| dotnet | PILOT_HOIST=1 | myga | loop | timing | 1 | f64 | 0.580 | 19,309 | pass |
| dotnet | PILOT_HOIST=1 | dv01 | loop | twins1050 | 1 | f64 | 2.639 | 398 | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | loop | timing | 1 | f64 | 0.950 | 11,790 | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | loop | twins1050 | 1 | f64 | 12.848 | 82 | pass |

## Drift (calibration commands)

| calibration | when | best s | change against the first |
|---|---|---|---|
| cpu cpp myga timing x1 f64 | after cpp | 0.4452 | +0.0% |
| cpu cpp myga timing x1 f64 | after jax | 0.4473 | +0.5% |
| cpu cpp myga timing x1 f64 | after incumbent | 0.4444 | -0.2% |
| cpu cpp myga timing x1 f64 | phase 1 end | 0.5870 | +31.9% |

## Precision tests, every test

| platform | model | form | book | variant | against | test | value | limit | ratio | result |
|---|---|---|---|---|---|---|---|---|---|---|
| julia | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| julia | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| julia | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| julia | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 3.48e-05 | 0.001 | 0.035 | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| julia | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 3.48e-05 | 0.001 | 0.035 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| julia | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.47e-05 | 0.001 | 0.095 | PASS |
| julia | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| julia | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| julia | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| julia | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.47e-05 | 0.001 | 0.095 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| julia | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| julia | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| julia | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| julia | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| julia | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6306849059319084e-05 | 0.005 | 0.005 | PASS |
| julia | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| julia | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6306849062943155e-05 | 0.005 | 0.005 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| rust | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| rust | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.001857751909427788 | 0.005 | 0.372 | PASS |
| rust | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353299456764328e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018577519103927802 | 0.005 | 0.372 | PASS |
| rust | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.353299456745138e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020113535672349266 | 0.005 | 0.402 | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273102271067013e-05 | 0.005 | 0.005 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.002011353567380905 | 0.005 | 0.402 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.627310227444948e-05 | 0.005 | 0.005 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 3.48e-05 | 0.001 | 0.035 | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| dotnet | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 3.48e-05 | 0.001 | 0.035 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.47e-05 | 0.001 | 0.095 | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| dotnet | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.47e-05 | 0.001 | 0.095 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| dotnet | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| dotnet | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| dotnet | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.630684905956069e-05 | 0.005 | 0.005 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6306849062943155e-05 | 0.005 | 0.005 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| codon | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| codon | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| codon | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.001857751909427788 | 0.005 | 0.372 | PASS |
| codon | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353299456764328e-05 | 0.005 | 0.011 | PASS |
| codon | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018577519103927802 | 0.005 | 0.372 | PASS |
| codon | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.353299456745138e-05 | 0.005 | 0.011 | PASS |
| codon | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020113535672349266 | 0.005 | 0.402 | PASS |
| codon | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273102271067013e-05 | 0.005 | 0.005 | PASS |
| codon | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.002011353567380905 | 0.005 | 0.402 | PASS |
| codon | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.627310227444948e-05 | 0.005 | 0.005 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| mojo | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| mojo | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| mojo | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.001857751909427788 | 0.005 | 0.372 | PASS |
| mojo | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353299456764328e-05 | 0.005 | 0.011 | PASS |
| mojo | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018577519103927802 | 0.005 | 0.372 | PASS |
| mojo | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.353299456745138e-05 | 0.005 | 0.011 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.002231355069868325 | 0.005 | 0.446 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273192800644726e-05 | 0.005 | 0.005 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0022313550700142717 | 0.005 | 0.446 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6273192804027193e-05 | 0.005 | 0.005 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| cpp | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| cpp | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| cpp | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0013378243833847099 | 0.005 | 0.268 | PASS |
| cpp | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353289622486439e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001337824380729599 | 0.005 | 0.268 | PASS |
| cpp | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.35328962246725e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0015785401535939661 | 0.005 | 0.316 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6275274467267194e-05 | 0.005 | 0.005 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0015785401537034974 | 0.005 | 0.316 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6275274470528857e-05 | 0.005 | 0.005 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| jax | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.33e-05 | 0.001 | 0.043 | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 4.33e-05 | 0.001 | 0.043 | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.78e-07 | 1e-05 | 0.018 | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 1.78e-07 | 1e-05 | 0.018 | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| jax | ulsg | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.33e-05 | 0.001 | 0.043 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 4.33e-05 | 0.001 | 0.043 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.78e-07 | 1e-05 | 0.018 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 1.78e-07 | 1e-05 | 0.018 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | va | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| jax | va | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| jax | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| jax | va | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| jax | va | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| jax | va | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 9.95e-05 | 0.001 | 0.100 | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| jax | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0012050230031820722 | 0.005 | 0.241 | PASS |
| jax | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353788258201526e-05 | 0.005 | 0.011 | PASS |
| jax | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001205023003423478 | 0.005 | 0.241 | PASS |
| jax | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.3537882581823366e-05 | 0.005 | 0.011 | PASS |
| jax | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0011859884520131943 | 0.005 | 0.237 | PASS |
| jax | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6266660510713526e-05 | 0.005 | 0.005 | PASS |
| jax | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0011859884529263139 | 0.005 | 0.237 | PASS |
| jax | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.62666605145792e-05 | 0.005 | 0.005 | PASS |


## Every timed command

best: the best timed pass; spread: (slowest - fastest) / fastest over the timed passes; start-up: wall minus the warm-up (first) pass and every timed pass; CPU eff.: user CPU / wall / workers; peak RSS: the largest resident set of any process of the tree (wait4; recursive: the kit's measure); GPU MB: the back end's peak_device_mb, else the sampler's maximum minus the baseline (marked s); power: mean GPU power over the command (sampler). Flags: disturbed (1-minute load above 1.0 before it, or another GPU process).

| platform | form | model | book | policies | workers | prec | status | best s | passes | spread | warm-up s | start-up s | user s | sys s | CPU eff. | peak RSS MB | GPU MB | GPU W | transfer s | report s | chunk | launches | warp lane use | book order | predicted s | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| codon | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0331 | 3 | 2.9% | 0.033 | 0.03 | 0.16 | 0.01 | 0.98 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.031 | disturbed |
| codon | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0344 | 3 | 6.4% | 0.035 | 0.04 | 0.18 | 0.00 | 1.03 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.041 | disturbed |
| codon | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.7450 | 3 | 0.5% | 0.770 | 0.03 | 11.43 | 0.62 | 0.47 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.404 | disturbed |
| codon | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.7540 | 3 | 0.9% | 0.856 | 0.04 | 11.83 | 0.67 | 0.47 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.529 | disturbed |
| codon | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0018 | 3 | 40.8% | 0.003 | 0.05 | 0.05 | 0.01 | 0.91 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| codon | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0010 | 3 | 53.4% | 0.002 | 0.04 | 0.04 | 0.01 | 0.89 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| codon | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1968 | 3 | 4.0% | 0.284 | 0.04 | 3.46 | 0.10 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.076 | disturbed |
| codon | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1477 | 3 | 10.0% | 0.184 | 0.04 | 2.47 | 0.10 | 0.45 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.100 | disturbed |
| codon | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0009 | 3 | 79.4% | 0.001 | 0.04 | 0.04 | 0.01 | 0.92 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| codon | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0009 | 3 | 113.4% | 0.002 | 0.04 | 0.04 | 0.02 | 0.85 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| codon | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.1426 | 3 | 15.1% | 0.196 | 0.05 | 2.57 | 0.10 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.054 | disturbed |
| codon | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.1509 | 3 | 9.4% | 0.192 | 0.04 | 2.63 | 0.09 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.069 | disturbed |
| codon | loop | va | shipped | 23 | 1 | f32 | ok | 0.0028 | 3 | 80.2% | 0.005 | 0.04 | 0.04 | 0.02 | 0.74 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| codon | loop | va | shipped | 23 | 1 | f64 | ok | 0.0032 | 3 | 76.1% | 0.006 | 0.04 | 0.05 | 0.02 | 0.80 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| codon | loop | va | timing | 6647 | 8 | f32 | ok | 0.1615 | 3 | 6.9% | 0.231 | 0.04 | 2.85 | 0.08 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.102 | disturbed |
| codon | loop | va | timing | 6647 | 8 | f64 | ok | 0.1585 | 3 | 7.6% | 0.232 | 0.04 | 2.83 | 0.09 | 0.47 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.092 | disturbed |
| codon | recursive | dv01 | shipped |  | 1 |  | ok | 0.1815 | 1 | not measured: one pass | 0.199 | 0.87 | 1.03 | 0.06 | 0.83 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.8456 | 1 | not measured: one pass | 2.055 | 14.19 | 40.56 | 0.44 | 0.28 | 381 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.463 | disturbed |
| codon | recursive | myga | shipped |  | 1 |  | ok | 0.0041 | 1 | not measured: one pass | 0.006 | 1.11 | 0.06 | 0.03 | 0.05 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.7708 | 1 | not measured: one pass | 0.789 | 5.08 | 15.67 | 0.05 | 0.29 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.523 | disturbed |
| codon | recursive | ulsg | shipped |  | 1 |  | ok | 0.0043 | 1 | not measured: one pass | 0.005 | 0.10 | 0.06 | 0.02 | 0.50 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.7805 | 1 | not measured: one pass | 0.818 | 5.26 | 16.29 | 0.06 | 0.30 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.547 | disturbed |
| codon | recursive | va | shipped |  | 1 |  | ok | 0.0136 | 1 | not measured: one pass | 0.029 | 0.34 | 0.12 | 0.05 | 0.32 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | va | timing6647 | 6647 | 8 |  | ok | 1.0456 | 1 | not measured: one pass | 1.387 | 9.31 | 24.97 | 0.19 | 0.27 | 140 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.684 | disturbed |
| cpp | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0388 | 3 | 3.5% | 0.038 | 0.01 | 0.17 | 0.00 | 0.99 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.025 | disturbed |
| cpp | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0314 | 3 | 2.2% | 0.033 | 0.01 | 0.13 | 0.00 | 0.96 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.040 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.7572 | 3 | 9.1% | 0.721 | 0.01 | 11.65 | 0.01 | 0.46 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.329 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.7163 | 3 | 28.5% | 0.692 | 0.01 | 11.82 | 0.01 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.522 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0008 | 3 | 9.9% | 0.001 | 0.01 | 0.01 | 0.00 | 0.94 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0007 | 3 | 6.4% | 0.001 | 0.01 | 0.01 | 0.00 | 0.79 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1246 | 3 | 1.6% | 0.129 | 0.01 | 1.97 | 0.01 | 0.48 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.074 | disturbed |
| cpp | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1176 | 3 | 2.0% | 0.122 | 0.01 | 1.83 | 0.00 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.096 | disturbed |
| cpp | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0004 | 3 | 19.6% | 0.001 | 0.01 | 0.01 | 0.00 | 0.82 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| cpp | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0004 | 3 | 111.9% | 0.001 | 0.01 | 0.01 | 0.00 | 0.68 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| cpp | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.0916 | 3 | 2.5% | 0.093 | 0.01 | 1.42 | 0.01 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.052 | disturbed |
| cpp | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.0864 | 3 | 6.7% | 0.089 | 0.01 | 1.38 | 0.00 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.084 | disturbed |
| cpp | loop | va | shipped | 23 | 1 | f32 | ok | 0.0019 | 3 | 2.0% | 0.002 | 0.02 | 0.01 | 0.01 | 0.38 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| cpp | loop | va | shipped | 23 | 1 | f64 | ok | 0.0022 | 3 | 8.0% | 0.002 | 0.02 | 0.01 | 0.01 | 0.43 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| cpp | loop | va | timing | 6647 | 8 | f32 | ok | 0.1215 | 3 | 14.3% | 0.136 | 0.02 | 2.04 | 0.01 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.167 | disturbed |
| cpp | loop | va | timing | 6647 | 8 | f64 | ok | 0.1254 | 3 | 8.6% | 0.153 | 0.01 | 2.07 | 0.03 | 0.46 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.158 | disturbed |
| dotnet | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0888 | 3 | 2.7% | 0.215 | 0.15 | 0.65 | 0.03 | 1.01 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.029 | disturbed |
| dotnet | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0585 | 3 | 145.8% | 0.149 | 0.11 | 0.52 | 0.02 | 1.01 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.036 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.9695 | 3 | 16.5% | 1.394 | 0.13 | 17.95 | 0.04 | 0.48 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.371 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.9872 | 3 | 1.1% | 1.194 | 0.12 | 16.44 | 0.07 | 0.48 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.466 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0049 | 3 | 6.7% | 0.020 | 0.11 | 0.14 | 0.01 | 0.92 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0046 | 3 | 4.1% | 0.012 | 0.10 | 0.11 | 0.02 | 0.89 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | timing | 11200 | 8 | f32 | ok | 0.2173 | 3 | 0.8% | 0.447 | 0.12 | 4.39 | 0.03 | 0.45 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.093 | disturbed |
| dotnet | loop | myga | timing | 11200 | 8 | f64 | ok | 0.2104 | 3 | 4.9% | 0.447 | 0.12 | 4.40 | 0.01 | 0.45 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.101 | disturbed |
| dotnet | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0030 | 3 | 3.6% | 0.011 | 0.12 | 0.11 | 0.03 | 0.82 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| dotnet | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0058 | 3 | 9.5% | 0.017 | 0.17 | 0.16 | 0.05 | 0.78 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.1638 | 3 | 15.6% | 0.372 | 0.12 | 3.57 | 0.03 | 0.44 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.083 | disturbed |
| dotnet | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.1850 | 3 | 6.8% | 0.377 | 0.13 | 3.76 | 0.04 | 0.44 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.088 | disturbed |
| dotnet | loop | va | shipped | 23 | 1 | f32 | ok | 0.0249 | 3 | 1.1% | 0.049 | 0.12 | 0.20 | 0.04 | 0.83 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.006 | disturbed |
| dotnet | loop | va | shipped | 23 | 1 | f64 | ok | 0.0271 | 3 | 7.5% | 0.051 | 0.96 | 0.25 | 0.02 | 0.22 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.006 | disturbed |
| dotnet | loop | va | timing | 6647 | 8 | f32 | ok | 0.2866 | 3 | 8.9% | 0.911 | 0.12 | 7.10 | 0.06 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.282 | disturbed |
| dotnet | loop | va | timing | 6647 | 8 | f64 | ok | 0.3451 | 3 | 20.4% | 0.949 | 0.16 | 8.29 | 0.05 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.287 | disturbed |
| dotnet | recursive | dv01 | shipped |  | 1 |  | ok | 0.6201 | 1 | not measured: one pass | 0.669 | 2.63 | 3.62 | 0.24 | 0.92 | 308 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 3.4738 | 1 | not measured: one pass | 5.659 | 7.56 | 63.51 | 0.42 | 0.48 | 441 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.686 | disturbed |
| dotnet | recursive | myga | shipped |  | 1 |  | ok | 0.0134 | 1 | not measured: one pass | 0.189 | 3.90 | 0.28 | 0.10 | 0.07 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.7995 | 1 | not measured: one pass | 1.684 | 1.83 | 15.82 | 0.10 | 0.46 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.519 | disturbed |
| dotnet | recursive | ulsg | shipped |  | 1 |  | ok | 0.0113 | 1 | not measured: one pass | 0.046 | 0.15 | 0.14 | 0.02 | 0.66 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.9982 | 1 | not measured: one pass | 1.957 | 2.47 | 20.39 | 0.14 | 0.47 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.634 | disturbed |
| dotnet | recursive | va | shipped |  | 1 |  | ok | 0.0455 | 1 | not measured: one pass | 0.092 | 0.23 | 0.29 | 0.03 | 0.78 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | va | timing6647 | 6647 | 8 |  | ok | 1.1120 | 1 | not measured: one pass | 1.983 | 2.69 | 21.74 | 0.11 | 0.47 | 89 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.609 | disturbed |
| incumbent | recursive | dv01 | shipped |  | 1 |  | ok | 0.1423 | 1 | not measured: one pass | 0.139 | 1.42 | 1.14 | 0.18 | 0.67 | 406 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.4060 | 1 | not measured: one pass | 1.407 | 4.36 | 23.52 | 1.87 | 0.41 | 460 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.032 | disturbed |
| incumbent | recursive | myga | shipped |  | 1 |  | ok | 0.0032 | 1 | not measured: one pass | 0.003 | 1.39 | 0.47 | 0.09 | 0.33 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5297 | 1 | not measured: one pass | 0.677 | 2.45 | 11.13 | 0.27 | 0.38 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.408 | disturbed |
| incumbent | recursive | ulsg | shipped |  | 1 |  | ok | 0.0028 | 1 | not measured: one pass | 0.003 | 0.49 | 0.41 | 0.05 | 0.83 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.6536 | 1 | not measured: one pass | 0.646 | 2.25 | 11.79 | 0.23 | 0.42 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.523 | disturbed |
| incumbent | recursive | va | shipped |  | 1 |  | ok | 0.0124 | 1 | not measured: one pass | 0.012 | 0.66 | 0.59 | 0.05 | 0.86 | 110 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.8136 | 1 | not measured: one pass | 0.796 | 4.81 | 22.40 | 0.32 | 0.44 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.645 | disturbed |
| jax | loop | dv01 | shipped | 14 | 1 | f32 | ok | 1.0810 | 3 | 3.2% | 1.089 | 15.02 | 19.35 | 0.28 | 1.00 | 703 | 3 | n/a | n/a | 0.2877 | 128 | 1 | n/a | not measured: not reported | 0.176 | disturbed |
| jax | loop | dv01 | shipped | 14 | 1 | f64 | ok | 1.3290 | 3 | 1.7% | 1.463 | 17.32 | 22.70 | 0.38 | 0.99 | 698 | 4 | n/a | n/a | 0.2901 | 128 | 1 | n/a | not measured: not reported | 0.215 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 3.4303 | 3 | 2.5% | 3.511 | 12.47 | 57.45 | 0.45 | 0.27 | 536 | 3 | n/a | n/a | 0.2570 | 1024 | 2 | n/a | not measured: not reported | 2.271 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 4.6679 | 3 | 3.4% | 4.442 | 12.91 | 72.04 | 0.50 | 0.28 | 567 | 5 | n/a | n/a | 0.2943 | 1024 | 2 | n/a | not measured: not reported | 2.774 | disturbed |
| jax | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0338 | 3 | 29.7% | 0.042 | 8.54 | 8.41 | 0.24 | 0.97 | 586 | 26 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.003 | disturbed |
| jax | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0273 | 3 | 33.8% | 0.036 | 6.18 | 5.96 | 0.27 | 0.94 | 541 | 26 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.003 | disturbed |
| jax | loop | myga | timing | 11200 | 8 | f32 | ok | 0.3229 | 3 | 2.2% | 0.339 | 7.92 | 15.39 | 0.37 | 0.21 | 445 | 4 | n/a | n/a | not measured: not reported | 4096 | 3 | n/a | not measured: not reported | 0.359 | disturbed |
| jax | loop | myga | timing | 11200 | 8 | f64 | ok | 0.2720 | 3 | 4.3% | 0.287 | 5.42 | 11.30 | 0.26 | 0.22 | 405 | 4 | n/a | n/a | not measured: not reported | 4096 | 3 | n/a | not measured: not reported | 0.441 | disturbed |
| jax | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0500 | 3 | 35.6% | 0.066 | 7.20 | 7.17 | 0.26 | 0.96 | 549 | 43 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.002 | disturbed |
| jax | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0472 | 3 | 9.0% | 0.059 | 5.57 | 5.55 | 0.23 | 0.96 | 508 | 43 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.003 | disturbed |
| jax | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.2576 | 3 | 11.0% | 0.279 | 6.65 | 12.75 | 0.32 | 0.21 | 411 | 3 | n/a | n/a | not measured: not reported | 4096 | 3 | n/a | not measured: not reported | 0.300 | disturbed |
| jax | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.2275 | 3 | 4.3% | 0.238 | 5.35 | 10.72 | 0.31 | 0.21 | 384 | 3 | n/a | n/a | not measured: not reported | 4096 | 3 | n/a | not measured: not reported | 0.502 | disturbed |
| jax | loop | va | shipped | 23 | 1 | f32 | ok | 0.1499 | 3 | 5.5% | 0.184 | 39.14 | 39.03 | 0.69 | 0.98 | 1218 | 78 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.021 | disturbed |
| jax | loop | va | shipped | 23 | 1 | f64 | ok | 0.1165 | 3 | 16.5% | 0.129 | 32.77 | 32.44 | 0.75 | 0.97 | 1100 | 79 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.032 | disturbed |
| jax | loop | va | timing | 6647 | 8 | f32 | ok | 0.8973 | 3 | 5.5% | 0.941 | 35.26 | 56.60 | 0.69 | 0.18 | 991 | 5 | n/a | n/a | not measured: not reported | 4096 | 2 | n/a | not measured: not reported | 1.069 | disturbed |
| jax | loop | va | timing | 6647 | 8 | f64 | ok | 0.7219 | 3 | 5.7% | 0.802 | 26.09 | 43.05 | 0.63 | 0.18 | 856 | 8 | n/a | n/a | not measured: not reported | 4096 | 2 | n/a | not measured: not reported | 1.574 | disturbed |
| julia | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0294 | 3 | 0.4% | 3.727 | 3.73 | 7.36 | 0.25 | 0.98 | 504 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.049 | disturbed |
| julia | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0378 | 3 | 2.1% | 3.380 | 3.90 | 7.21 | 0.20 | 0.98 | 522 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.049 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.6618 | 3 | 31.9% | 4.008 | 4.05 | 21.83 | 0.33 | 0.26 | 535 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.639 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.7470 | 3 | 0.4% | 4.224 | 3.42 | 21.58 | 0.30 | 0.27 | 540 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.627 | disturbed |
| julia | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0010 | 3 | 4.1% | 4.675 | 3.35 | 7.81 | 0.30 | 0.97 | 594 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0010 | 3 | 27.6% | 4.212 | 3.34 | 7.37 | 0.24 | 0.98 | 593 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1413 | 3 | 1.3% | 4.477 | 3.87 | 10.76 | 0.24 | 0.15 | 573 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.113 | disturbed |
| julia | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1863 | 3 | 2.9% | 4.660 | 3.76 | 11.48 | 0.29 | 0.16 | 571 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.128 | disturbed |
| julia | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0012 | 3 | 61.5% | 1.602 | 3.30 | 4.77 | 0.24 | 0.97 | 404 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0008 | 3 | 57.4% | 1.581 | 3.31 | 4.79 | 0.19 | 0.98 | 403 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.1169 | 3 | 3.5% | 1.575 | 3.64 | 7.09 | 0.21 | 0.16 | 425 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.133 | disturbed |
| julia | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.1194 | 3 | 2.9% | 1.647 | 4.10 | 7.67 | 0.24 | 0.16 | 429 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.111 | disturbed |
| julia | loop | va | shipped | 23 | 1 | f32 | ok | 0.0036 | 3 | 37.7% | 34.385 | 4.25 | 37.78 | 0.79 | 0.98 | 1601 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| julia | loop | va | shipped | 23 | 1 | f64 | ok | 0.0067 | 3 | 10.1% | 34.526 | 3.81 | 37.47 | 0.75 | 0.98 | 1494 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| julia | loop | va | timing | 6647 | 8 | f32 | ok | 0.1722 | 3 | 2.7% | 30.715 | 4.41 | 38.47 | 0.88 | 0.13 | 1582 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.129 | disturbed |
| julia | loop | va | timing | 6647 | 8 | f64 | ok | 0.1775 | 3 | 6.5% | 34.512 | 4.50 | 42.39 | 0.84 | 0.13 | 1604 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.139 | disturbed |
| julia | recursive | dv01 | shipped |  | 1 |  | ok | 0.1639 | 1 | not measured: one pass | 0.169 | 0.94 | 0.91 | 0.09 | 0.71 | 299 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 3.1987 | 1 | not measured: one pass | 3.449 | 7.17 | 49.60 | 0.40 | 0.45 | 535 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.967 | disturbed |
| julia | recursive | myga | shipped |  | 1 |  | ok | 0.0048 | 1 | not measured: one pass | 0.006 | 12.71 | 0.25 | 0.17 | 0.02 | 243 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | - |
| julia | recursive | myga | timing11200 | 11200 | 8 |  | ok | 1.1182 | 1 | not measured: one pass | 1.123 | 2.88 | 16.78 | 0.19 | 0.41 | 277 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.562 | - |
| julia | recursive | ulsg | shipped |  | 1 |  | ok | 0.0045 | 1 | not measured: one pass | 0.006 | 0.96 | 0.22 | 0.08 | 0.23 | 253 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 1.0494 | 1 | not measured: one pass | 1.106 | 2.62 | 16.49 | 0.24 | 0.43 | 294 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.670 | disturbed |
| julia | recursive | va | shipped |  | 1 |  | ok | 0.0482 | 1 | not measured: one pass | 0.050 | 0.64 | 0.40 | 0.07 | 0.54 | 276 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.9625 | 1 | not measured: one pass | 1.221 | 2.35 | 15.55 | 0.20 | 0.43 | 300 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.646 | disturbed |
| mojo | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0397 | 3 | 49.2% | 0.056 | 0.05 | 0.24 | 0.03 | 0.91 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.032 | disturbed |
| mojo | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0372 | 3 | 9.8% | 0.041 | 0.04 | 0.19 | 0.01 | 0.95 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.046 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.7324 | 3 | 12.0% | 0.849 | 0.04 | 12.13 | 0.03 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.417 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.8210 | 3 | 3.9% | 0.874 | 0.04 | 12.98 | 0.05 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.599 | disturbed |
| mojo | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0013 | 3 | 18.2% | 0.002 | 0.06 | 0.05 | 0.01 | 0.85 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| mojo | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0015 | 3 | 15.2% | 0.002 | 0.05 | 0.05 | 0.01 | 0.89 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| mojo | loop | myga | timing | 11200 | 8 | f32 | ok | 0.2311 | 3 | 5.7% | 0.226 | 0.05 | 3.65 | 0.06 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.084 | disturbed |
| mojo | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1912 | 3 | 7.7% | 0.215 | 0.05 | 3.16 | 0.03 | 0.46 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.104 | disturbed |
| mojo | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0004 | 3 | 21.7% | 0.001 | 0.04 | 0.03 | 0.01 | 0.79 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| mojo | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0004 | 3 | 20.0% | 0.001 | 0.05 | 0.05 | 0.01 | 0.99 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| mojo | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.1099 | 3 | 4.1% | 0.110 | 0.04 | 1.74 | 0.03 | 0.45 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.058 | disturbed |
| mojo | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.1269 | 3 | 31.1% | 0.132 | 0.05 | 2.21 | 0.04 | 0.45 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.070 | disturbed |
| mojo | loop | va | shipped | 23 | 1 | f32 | ok | 0.0025 | 3 | 52.2% | 0.005 | 0.06 | 0.04 | 0.04 | 0.59 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| mojo | loop | va | shipped | 23 | 1 | f64 | ok | 0.0026 | 3 | 44.5% | 0.005 | 0.06 | 0.05 | 0.03 | 0.71 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| mojo | loop | va | timing | 6647 | 8 | f32 | ok | 0.1725 | 3 | 16.4% | 0.217 | 0.06 | 2.96 | 0.06 | 0.45 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.120 | disturbed |
| mojo | loop | va | timing | 6647 | 8 | f64 | ok | 0.2078 | 3 | 14.6% | 0.236 | 0.06 | 3.58 | 0.04 | 0.46 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.119 | disturbed |
| mojo | recursive | dv01 | shipped |  | 1 |  | ok | 0.1928 | 1 | not measured: one pass | 0.219 | 1.10 | 1.07 | 0.06 | 0.71 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 4.4165 | 1 | not measured: one pass | 4.505 | 9.60 | 69.32 | 0.96 | 0.47 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.292 | disturbed |
| mojo | recursive | myga | shipped |  | 1 |  | ok | 0.0056 | 1 | not measured: one pass | 0.009 | 0.21 | 0.06 | 0.01 | 0.27 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | myga | timing11200 | 11200 | 8 |  | ok | 1.2595 | 1 | not measured: one pass | 1.247 | 2.80 | 19.06 | 0.32 | 0.45 | 138 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.939 | disturbed |
| mojo | recursive | ulsg | shipped |  | 1 |  | ok | 0.0051 | 1 | not measured: one pass | 0.007 | 0.10 | 0.05 | 0.01 | 0.44 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 1.8700 | 1 | not measured: one pass | 1.527 | 4.71 | 27.86 | 0.41 | 0.43 | 190 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.038 | disturbed |
| mojo | recursive | va | shipped |  | 1 |  | ok | 0.0237 | 1 | not measured: one pass | 0.027 | 0.41 | 0.14 | 0.02 | 0.30 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | va | timing6647 | 6647 | 8 |  | ok | 1.5113 | 1 | not measured: one pass | 1.622 | 3.45 | 23.69 | 0.54 | 0.45 | 249 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.173 | disturbed |
| rust | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0477 | 3 | 4.5% | 0.047 | 0.02 | 0.21 | 0.01 | 0.96 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.032 | disturbed |
| rust | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0341 | 3 | 7.3% | 0.034 | 0.02 | 0.15 | 0.01 | 0.94 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.041 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.7904 | 3 | 5.7% | 0.812 | 0.02 | 12.93 | 0.03 | 0.49 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.415 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.8031 | 3 | 7.7% | 0.808 | 0.02 | 13.15 | 0.01 | 0.49 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.527 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0009 | 3 | 19.0% | 0.001 | 0.02 | 0.02 | 0.00 | 0.90 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0007 | 3 | 38.7% | 0.001 | 0.02 | 0.02 | 0.01 | 0.81 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1261 | 3 | 6.8% | 0.153 | 0.02 | 2.14 | 0.02 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.077 | disturbed |
| rust | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1254 | 3 | 0.3% | 0.129 | 0.02 | 2.02 | 0.00 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.104 | disturbed |
| rust | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0007 | 3 | 39.0% | 0.000 | 0.02 | 0.01 | 0.01 | 0.57 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| rust | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0004 | 3 | 59.3% | 0.000 | 0.02 | 0.01 | 0.01 | 0.73 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| rust | loop | ulsg | timing | 9000 | 8 | f32 | ok | 0.1009 | 3 | 0.9% | 0.101 | 0.02 | 1.60 | 0.01 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.060 | disturbed |
| rust | loop | ulsg | timing | 9000 | 8 | f64 | ok | 0.1173 | 3 | 3.2% | 0.125 | 0.02 | 1.93 | 0.01 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.073 | disturbed |
| rust | loop | va | shipped | 23 | 1 | f32 | ok | 0.0032 | 3 | 32.9% | 0.002 | 0.02 | 0.02 | 0.02 | 0.44 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| rust | loop | va | shipped | 23 | 1 | f64 | ok | 0.0053 | 3 | 34.1% | 0.004 | 0.03 | 0.04 | 0.01 | 0.78 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| rust | loop | va | timing | 6647 | 8 | f32 | ok | 0.1594 | 3 | 1.4% | 0.165 | 0.02 | 2.57 | 0.01 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.123 | disturbed |
| rust | loop | va | timing | 6647 | 8 | f64 | ok | 0.1836 | 3 | 11.7% | 0.212 | 0.02 | 3.20 | 0.01 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.133 | disturbed |
| rust | recursive | dv01 | shipped |  | 1 |  | ok | 0.0820 | 1 | not measured: one pass | 0.087 | 0.40 | 0.48 | 0.04 | 0.84 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.5957 | 1 | not measured: one pass | 2.119 | 5.16 | 32.26 | 0.37 | 0.45 | 162 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.174 | disturbed |
| rust | recursive | myga | shipped |  | 1 |  | ok | 0.0028 | 1 | not measured: one pass | 0.005 | 0.66 | 0.04 | 0.01 | 0.06 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5636 | 1 | not measured: one pass | 0.571 | 1.88 | 10.82 | 0.06 | 0.45 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.406 | disturbed |
| rust | recursive | ulsg | shipped |  | 1 |  | ok | 0.0024 | 1 | not measured: one pass | 0.003 | 0.07 | 0.03 | 0.01 | 0.39 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.6618 | 1 | not measured: one pass | 0.623 | 2.13 | 12.08 | 0.03 | 0.44 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.424 | disturbed |
| rust | recursive | va | shipped |  | 1 |  | ok | 0.0081 | 1 | not measured: one pass | 0.012 | 0.12 | 0.07 | 0.02 | 0.51 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.6101 | 1 | not measured: one pass | 0.617 | 2.31 | 12.53 | 0.06 | 0.44 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.437 | disturbed |

## Builds

generate s and compile s as the back end reports them (generate_s, build_s); rebuild: the same build command once more with nothing changed; generated source and artefacts: files under the back end's folder written by the build (tool-chain folders not counted). Recursive builds ran all at once (information only).

| platform | kind | model | prec | status | wall s | generate s | compile s | rebuild, no change s | peak RSS MB | CPU s | generated lines | artefacts MB | pgo | pgo train s | log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | recursive-build | myga |  | ok | 26.65 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 610 | 18.0 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/myga/clean.log |
| julia | recursive-build | ulsg |  | ok | 26.48 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 619 | 17.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/unseen/clean.log |
| julia | recursive-build | va |  | ok | 33.29 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 710 | 22.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/va/clean.log |
| julia | loop-build | myga | f64 | ok | 12.25 | 4.95 | 4.99 | 7.09 | 625 | 12.2 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-myga-f64.log |
| julia | loop-build | myga | f32 | ok | 12.13 | 4.71 | 5.18 | not measured: not run | 636 | 12.1 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-myga-f32.log |
| julia | loop-build | ulsg | f64 | ok | 9.05 | 4.82 | 1.88 | not measured: not run | 485 | 9.1 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-ulsg-f64.log |
| julia | loop-build | ulsg | f32 | ok | 8.46 | 4.39 | 1.89 | not measured: not run | 468 | 8.5 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-ulsg-f32.log |
| julia | loop-build | va | f64 | ok | 43.26 | 5.06 | 35.80 | not measured: not run | 1668 | 43.2 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-va-f64.log |
| julia | loop-build | va | f32 | ok | 42.47 | 4.81 | 35.31 | not measured: not run | 1644 | 42.3 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-va-f32.log |
| julia | loop-build | dv01 | f64 | ok | 12.76 | 5.53 | 4.32 | not measured: not run | 540 | 12.8 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-dv01-f64.log |
| julia | loop-build | dv01 | f32 | ok | 10.72 | 4.78 | 3.33 | not measured: not run | 538 | 10.7 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-dv01-f32.log |
| rust | recursive-build | myga |  | ok | 36.30 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 288 | 23.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/myga/clean.log |
| rust | recursive-build | ulsg |  | ok | 34.88 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 283 | 23.0 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/unseen/clean.log |
| rust | recursive-build | va |  | ok | 30.68 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 292 | 27.2 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/va/clean.log |
| rust | loop-build | myga | f64 | ok | 16.64 | 0.03 | 16.55 | 8.40 | 340 | 21.0 | 2256 | 40.9 | off | not measured: not reported | rust/logs/loop-build-myga-f64.log |
| rust | loop-build | myga | f32 | ok | 8.26 | 0.03 | 8.17 | not measured: not run | 241 | 8.2 | 2251 | 3.2 | off | not measured: not reported | rust/logs/loop-build-myga-f32.log |
| rust | loop-build | ulsg | f64 | ok | 8.92 | 0.04 | 8.81 | not measured: not run | 230 | 8.9 | 2004 | 3.1 | off | not measured: not reported | rust/logs/loop-build-ulsg-f64.log |
| rust | loop-build | ulsg | f32 | ok | 7.42 | 0.03 | 7.34 | not measured: not run | 236 | 7.4 | 2004 | 3.1 | off | not measured: not reported | rust/logs/loop-build-ulsg-f32.log |
| rust | loop-build | va | f64 | ok | 27.47 | 0.05 | 27.35 | not measured: not run | 364 | 27.3 | 4769 | 3.6 | off | not measured: not reported | rust/logs/loop-build-va-f64.log |
| rust | loop-build | va | f32 | ok | 27.76 | 0.05 | 27.64 | not measured: not run | 366 | 27.6 | 4769 | 3.3 | off | not measured: not reported | rust/logs/loop-build-va-f32.log |
| rust | loop-build | dv01 | f64 | ok | 10.54 | 0.03 | 10.45 | not measured: not run | 246 | 10.5 | 2548 | 5.1 | off | not measured: not reported | rust/logs/loop-build-dv01-f64.log |
| rust | loop-build | dv01 | f32 | ok | 10.52 | 0.04 | 10.40 | not measured: not run | 244 | 10.5 | 2548 | 2.5 | off | not measured: not reported | rust/logs/loop-build-dv01-f32.log |
| dotnet | recursive-build | myga |  | ok | 30.78 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 329 | 17.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/myga/clean.log |
| dotnet | recursive-build | ulsg |  | ok | 26.69 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 327 | 14.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/unseen/clean.log |
| dotnet | recursive-build | va |  | ok | 24.59 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 330 | 14.6 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/va/clean.log |
| dotnet | loop-build | myga | f64 | ok | 3.57 | 0.10 | 3.36 | 2.79 | 191 | 4.5 | 2437 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f64.log |
| dotnet | loop-build | myga | f32 | ok | 2.99 | 0.07 | 2.82 | not measured: not run | 191 | 3.7 | 2437 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f32.log |
| dotnet | loop-build | ulsg | f64 | ok | 3.24 | 0.07 | 3.01 | not measured: not run | 190 | 4.2 | 2095 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-ulsg-f64.log |
| dotnet | loop-build | ulsg | f32 | ok | 3.49 | 0.08 | 3.26 | not measured: not run | 191 | 4.5 | 2095 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-ulsg-f32.log |
| dotnet | loop-build | va | f64 | ok | 4.51 | 0.12 | 4.26 | not measured: not run | 191 | 5.8 | 5309 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-va-f64.log |
| dotnet | loop-build | va | f32 | ok | 4.34 | 0.11 | 4.09 | not measured: not run | 191 | 5.5 | 5309 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-va-f32.log |
| dotnet | loop-build | dv01 | f64 | ok | 3.38 | 0.09 | 3.20 | not measured: not run | 190 | 4.4 | 2726 | 0.6 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f64.log |
| dotnet | loop-build | dv01 | f32 | ok | 3.02 | 0.11 | 2.80 | not measured: not run | 191 | 3.9 | 2726 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f32.log |
| dotnet | loop-build (PILOT_HOIST=1) | myga | f64 | ok | 2.77 | 0.08 | 2.59 | 2.79 | 183 | 3.5 | 2459 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-myga-f64.log |
| dotnet | loop-build (PILOT_HOIST=1) | dv01 | f64 | ok | 3.52 | 0.10 | 3.29 | not measured: not run | 182 | 4.7 | 2780 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-dv01-f64.log |
| codon | recursive-build | myga |  | ok | 40.23 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 700 | 27.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/myga/clean.log |
| codon | recursive-build | ulsg |  | ok | 40.18 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 700 | 26.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/unseen/clean.log |
| codon | recursive-build | va |  | ok | 33.04 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 781 | 29.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/va/clean.log |
| codon | loop-build | myga | f64 | ok | 7.59 | 0.02 | 7.55 | 7.76 | 488 | 7.9 | 2282 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-myga-f64.log |
| codon | loop-build | myga | f32 | ok | 11.44 | 0.02 | 11.38 | not measured: not run | 486 | 11.8 | 2282 | 0.4 | not measured: not reported | not measured: not reported | codon/logs/loop-build-myga-f32.log |
| codon | loop-build | ulsg | f64 | ok | 9.13 | 0.01 | 9.08 | not measured: not run | 478 | 9.5 | 2022 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-ulsg-f64.log |
| codon | loop-build | ulsg | f32 | ok | 8.89 | 0.02 | 8.83 | not measured: not run | 488 | 9.3 | 2022 | 0.2 | not measured: not reported | not measured: not reported | codon/logs/loop-build-ulsg-f32.log |
| codon | loop-build | va | f64 | ok | 12.40 | 0.02 | 12.33 | not measured: not run | 641 | 12.8 | 4976 | 0.6 | not measured: not reported | not measured: not reported | codon/logs/loop-build-va-f64.log |
| codon | loop-build | va | f32 | ok | 12.67 | 0.02 | 12.61 | not measured: not run | 652 | 13.1 | 4976 | 0.2 | not measured: not reported | not measured: not reported | codon/logs/loop-build-va-f32.log |
| codon | loop-build | dv01 | f64 | ok | 24.44 | 0.02 | 24.40 | not measured: not run | 582 | 24.8 | 2554 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-dv01-f64.log |
| codon | loop-build | dv01 | f32 | ok | 19.92 | 0.02 | 19.87 | not measured: not run | 588 | 20.2 | 2554 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-dv01-f32.log |
| mojo | recursive-build | myga |  | ok | 51.51 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 482 | 33.3 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/myga/clean.log |
| mojo | recursive-build | ulsg |  | ok | 44.66 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 487 | 31.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/unseen/clean.log |
| mojo | recursive-build | va |  | ok | 38.55 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 742 | 48.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/va/clean.log |
| mojo | loop-build | myga | f64 | ok | 14.49 | 0.03 | 7.41 | 6.14 | 334 | 14.9 | 3090 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-myga-f64.log |
| mojo | loop-build | myga | f32 | ok | 10.16 | 0.04 | 8.03 | not measured: not run | 331 | 13.8 | 3090 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-myga-f32.log |
| mojo | loop-build | ulsg | f64 | ok | 8.56 | 0.03 | 6.58 | not measured: not run | 351 | 11.6 | 2984 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-ulsg-f64.log |
| mojo | loop-build | ulsg | f32 | ok | 8.10 | 0.03 | 6.29 | not measured: not run | 331 | 11.4 | 2984 | 0.6 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-ulsg-f32.log |
| mojo | loop-build | va | f64 | ok | 26.84 | 0.04 | 23.73 | not measured: not run | 401 | 29.6 | 6309 | 0.8 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-va-f64.log |
| mojo | loop-build | va | f32 | ok | 26.89 | 0.04 | 24.75 | not measured: not run | 439 | 30.9 | 6309 | 0.8 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-va-f32.log |
| mojo | loop-build | dv01 | f64 | ok | 8.99 | 0.03 | 7.17 | not measured: not run | 336 | 12.0 | 3786 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-dv01-f64.log |
| mojo | loop-build | dv01 | f32 | ok | 10.89 | 0.04 | 9.00 | not measured: not run | 334 | 13.9 | 3786 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-dv01-f32.log |
| cpp | build | asset |  | ok | 3.69 | not measured: not reported | not measured: not reported | not measured: not run | 119 | 3.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | cpp/logs/asset-build.log |
| cpp | loop-build | myga | f64 | ok | 4.18 | 0.05 | 4.11 | 5.79 | 192 | 7.2 | 4827 | 1.5 | off | 0.00 | cpp/logs/loop-build-myga-f64.log |
| cpp | loop-build | myga | f32 | ok | 4.59 | 0.04 | 4.52 | not measured: not run | 194 | 7.5 | 4830 | 1.6 | off | 0.00 | cpp/logs/loop-build-myga-f32.log |
| cpp | loop-build | ulsg | f64 | ok | 2.96 | 0.04 | 2.90 | not measured: not run | 185 | 4.4 | 4426 | 1.1 | off | 0.00 | cpp/logs/loop-build-ulsg-f64.log |
| cpp | loop-build | ulsg | f32 | ok | 3.20 | 0.04 | 3.14 | not measured: not run | 187 | 4.8 | 4429 | 1.4 | off | 0.00 | cpp/logs/loop-build-ulsg-f32.log |
| cpp | loop-build | va | f64 | ok | 16.74 | 0.05 | 16.66 | not measured: not run | 241 | 31.7 | 9965 | 1.8 | off | 0.00 | cpp/logs/loop-build-va-f64.log |
| cpp | loop-build | va | f32 | ok | 27.90 | 0.08 | 27.80 | not measured: not run | 604 | 48.9 | 9968 | 2.4 | off | 0.00 | cpp/logs/loop-build-va-f32.log |
| cpp | loop-build | dv01 | f64 | ok | 4.62 | 0.05 | 4.55 | not measured: not run | 195 | 8.7 | 5380 | 1.3 | off | 0.00 | cpp/logs/loop-build-dv01-f64.log |
| cpp | loop-build | dv01 | f32 | ok | 6.54 | 0.05 | 6.47 | not measured: not run | 196 | 12.3 | 5383 | 1.3 | off | 0.00 | cpp/logs/loop-build-dv01-f32.log |
| jax | loop-build | myga | f64 | ok | 5.61 | 0.00 | 3.71 | 4.47 | 430 | 4.7 | 2529 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-myga-f64.log |
| jax | loop-build | myga | f32 | ok | 4.80 | 0.00 | 3.80 | not measured: not run | 432 | 4.7 | 2529 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-myga-f32.log |
| jax | loop-build | ulsg | f64 | ok | 4.02 | 0.00 | 3.03 | not measured: not run | 360 | 4.0 | 2127 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-ulsg-f64.log |
| jax | loop-build | ulsg | f32 | ok | 4.03 | 0.00 | 3.04 | not measured: not run | 364 | 4.0 | 2127 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-ulsg-f32.log |
| jax | loop-build | va | f64 | ok | 19.91 | 0.01 | 18.56 | not measured: not run | 858 | 19.9 | 6676 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-va-f64.log |
| jax | loop-build | va | f32 | ok | 15.67 | 0.01 | 14.53 | not measured: not run | 860 | 15.6 | 6676 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-va-f32.log |
| jax | loop-build | dv01 | f64 | ok | 12.24 | 0.01 | 11.13 | not measured: not run | 703 | 12.2 | 3088 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-dv01-f64.log |
| jax | loop-build | dv01 | f32 | ok | 11.14 | 0.01 | 10.09 | not measured: not run | 704 | 11.1 | 3088 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-dv01-f32.log |
| jax | loop-build (PILOT_JAX_MEMO_ALL=1) | myga | f64 | ok | 3.68 | 0.00 | 2.76 | 4.47 | 367 | 3.7 | 0 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/extra-loop-build-myga-f64.log |
| jax | loop-build (PILOT_JAX_MEMO_ALL=1) | dv01 | f64 | ok | 11.51 | 0.00 | 10.44 | not measured: not run | 698 | 11.5 | 0 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/extra-loop-build-dv01-f64.log |
| incumbent | recursive-build | myga |  | ok | 124.00 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 557 | 94.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/myga/clean.log |
| incumbent | recursive-build | ulsg |  | ok | 79.33 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 532 | 85.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/unseen/clean.log |
| incumbent | recursive-build | va |  | ok | 149.30 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 819 | 156.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/va/clean.log |

## Data preparation

| platform | model | status | wall s | prepare s | output MB | peak RSS MB |
|---|---|---|---|---|---|---|
| julia | myga | ok | 7.25 | 3.167 | not measured: not kept | 394 |
| julia | ulsg | ok | 6.17 | 2.683 | not measured: not kept | 426 |
| julia | va | ok | 8.15 | 4.885 | not measured: not kept | 468 |
| julia | dv01 | ok | 6.59 | 2.779 | not measured: not kept | 411 |
| rust | myga | ok | 13.44 | 0.005 | not measured: not kept | 259 |
| rust | ulsg | ok | 0.03 | 0.006 | not measured: not kept | 71 |
| rust | va | ok | 0.03 | 0.009 | not measured: not kept | 71 |
| rust | dv01 | ok | 0.03 | 0.006 | not measured: not kept | 71 |
| dotnet | myga | ok | 3.08 | not measured: not reported | not measured: not kept | 190 |
| dotnet | ulsg | ok | 0.12 | not measured: not reported | not measured: not kept | 71 |
| dotnet | va | ok | 0.21 | not measured: not reported | not measured: not kept | 71 |
| dotnet | dv01 | ok | 0.11 | not measured: not reported | not measured: not kept | 72 |
| codon | myga | ok | 38.28 | 0.010 | not measured: not kept | 685 |
| codon | ulsg | ok | 11.79 | 0.013 | not measured: not kept | 581 |
| codon | va | ok | 14.75 | 0.020 | not measured: not kept | 594 |
| codon | dv01 | ok | 0.06 | 0.012 | not measured: not kept | 72 |
| mojo | myga | failed | 0.02 | not measured: not reported | not measured: not kept | 72 |
| mojo | myga | ok | 0.06 | 0.019 | not measured: not kept | 72 |
| mojo | ulsg | failed | 0.03 | not measured: not reported | not measured: not kept | 72 |
| mojo | ulsg | ok | 0.06 | 0.012 | not measured: not kept | 72 |
| mojo | va | failed | 0.02 | not measured: not reported | not measured: not kept | 72 |
| mojo | va | ok | 0.08 | 0.024 | not measured: not kept | 72 |
| mojo | dv01 | failed | 0.03 | not measured: not reported | not measured: not kept | 73 |
| mojo | dv01 | ok | 0.11 | 0.065 | not measured: not kept | 73 |
| cpp | myga | ok | 8.76 | 0.001 | not measured: not kept | 194 |
| cpp | ulsg | ok | 0.01 | 0.001 | not measured: not kept | 73 |
| cpp | va | ok | 0.01 | 0.003 | not measured: not kept | 73 |
| cpp | dv01 | ok | 0.01 | 0.001 | not measured: not kept | 73 |
| jax | myga | ok | 3.34 | 3.191 | not measured: not kept | 78 |
| jax | ulsg | ok | 0.37 | 0.215 | not measured: not kept | 77 |
| jax | va | ok | 0.41 | 0.256 | not measured: not kept | 89 |
| jax | dv01 | ok | 0.76 | 0.598 | not measured: not kept | 79 |

## Set-up

not measured: no setup.json (setup_wsl.sh writes it)
