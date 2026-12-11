# Laptop benchmark, stage full

Machine: {"os": "Ubuntu 24.04.5 LTS", "kernel": "6.18.58.1-microsoft-standard-WSL2", "wsl": true, "cpu_model": "AMD Ryzen 7 5800H with Radeon Graphics", "logical_cpus": 16, "threads_per_core": "2", "memory_gb": 23.5, "gpu": "NVIDIA GeForce RTX 3070 Laptop GPU, 621.47, 8192 MiB", "cuda_driver": null, "python3": "3.12.3", "gcc": "gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", "taskset": true} (full record: environment.json)

102.6 min elapsed against 97.9 predicted. Anomalies: DIAGNOSTICS.md; output agreement: agreement.md; every command: runs.jsonl; machine state at 1 Hz: samples.csv.

Predicted minutes, stage full:

| platform | 1 recursive builds (all at once)* | 1 data-prep, loop builds | 1 GPU builds* | 1 shipped checks (GPU*) | 2 CPU runs | 3 GPU runs*, precision | total |
|---|---|---|---|---|---|---|---|
| julia | 0.6 | 2.3 | 1.8 | 1.6 | 6.6 | 4.9 | 17.7 |
| rust | 0.4 | 0.5 | 0.5 | 0.8 | 2.2 | 4.9 | 9.4 |
| dotnet | 0.3 | 0.5 | 0.5 | 0.8 | 3.2 | 5.4 | 10.7 |
| codon | 0.8 | 2.0 | 1.3 | 0.8 | 2.6 | 4.8 | 12.4 |
| mojo | 0.7 | 1.8 | 1.7 | 0.8 | 4.2 | 4.9 | 14.2 |
| cpp | n/a | 0.8 | 0.6 | 0.8 | 1.6 | 4.7 | 8.5 |
| jax | n/a | 1.5 | 1.5 | 1.6 | 5.9 | 7.5 | 17.9 |
| incumbent | 3.0 | n/a | n/a | 0.2 | 1.8 | n/a | 5.0 |
| (calibration) | n/a | n/a | n/a | n/a | 0.7 | 1.3 | 2.0 |
| **all** | **5.8** | **9.4** | **8.0** | **7.4** | **28.9** | **38.5** | **97.9** |

* assumed, nothing measured yet: the six recursive builds at once take max(longest, sum / 3); gpu-build as long as loop-build; each gpu-run 2 s plus the reference route's compile time plus its passes at the reference routes' rates (laptop, Windows); the precision test 3 s.

JAX ladder (predicted): myga f64 -> 25000; myga f32 -> 25000; myga f64 -> 100000; ulsg f64 -> 25000; ulsg f32 -> 25000; ulsg f64 -> 100000; va f64 -> timing; va f32 -> timing; va f64 -> 25000; myga f64 -> 25000

Re-judged from the saved outputs at 2026-12-11T01:57:26Z (runner --recheck; nothing was run): 25 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:04:39Z (runner --recheck; nothing was run): 62 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:05:05Z (runner --recheck; nothing was run): 0 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:06:05Z (runner --recheck; nothing was run): 0 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:07:23Z (runner --recheck; nothing was run): 0 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:08:13Z (runner --recheck; nothing was run): 0 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:17:28Z (runner --recheck; nothing was run): 10 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:20:12Z (runner --recheck; nothing was run): 7 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:25:32Z (runner --recheck; nothing was run): 13 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:38:52Z (runner --recheck; nothing was run): 19 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T02:52:20Z (runner --recheck; nothing was run): 35 verdicts changed (results-full.json: rechecked).

Re-judged from the saved outputs at 2026-12-11T03:47:33Z (runner --recheck; nothing was run): 212 verdicts changed (results-full.json: rechecked).

## Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| rust | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| dotnet | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| codon | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| mojo | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| incumbent | 0/0 | 0/0 | - | 12/12 | 0/0 | 0 |
| cpp | 4/4 | 47/47 | - | 0/0 | 15/15 | 0 |
| jax | 4/4 | 44/44 | - | 0/0 | 16/16 | 0 |

Stage `full`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

## myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.070 s @ 11,200 (3,649/s; pass) | 0.597 s @ 11,200 (18,757/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 3.912 s @ 11,200 (2,863/s, x0.8; pass) | 0.796 s @ 11,200 (14,062/s, x0.7; pass) | 0.744 s @ 11,200 (15,051/s, x4.1; pass) | 1.120 s @ 100,000 (89,322/s, x4.8; pass) | 0.949 s @ 100,000 (105,389/s, x5.6; rel 1.5e-05) | 0.537 s @ 1,000,000 (1,862,382/s, x99.3; rel 1.5e-05) | 3.088 s @ 1,000,000 (323,808/s, x17.3; pass) | x20.9 |
| rust | 2.712 s @ 11,200 (4,130/s, x1.1; pass) | 0.503 s @ 11,200 (22,262/s, x1.2; pass) | 0.622 s @ 11,200 (17,994/s, x4.9; pass) | 0.975 s @ 100,000 (102,573/s, x5.5; pass) | 0.910 s @ 100,000 (109,849/s, x5.9; rel 1.5e-05) | 1.121 s @ 1,000,000 (891,800/s, x47.5; rel 1.5e-05) | 2.566 s @ 1,000,000 (389,678/s, x20.8; pass) | x8.7 |
| dotnet | 3.581 s @ 11,200 (3,127/s, x0.9; pass) | 0.657 s @ 11,200 (17,043/s, x0.9; pass) | 1.115 s @ 11,200 (10,049/s, x2.8; pass) | 1.570 s @ 100,000 (63,701/s, x3.4; pass) | 1.558 s @ 100,000 (64,194/s, x3.4; rel 1.5e-05) | 0.761 s @ 1,000,000 (1,313,962/s, x70.1; rel 1.5e-05) | 3.218 s @ 1,000,000 (310,719/s, x16.6; pass) | x20.6 |
| codon | 3.379 s @ 11,200 (3,315/s, x0.9; pass) | 0.569 s @ 11,200 (19,700/s, x1.1; pass) | 0.601 s @ 11,200 (18,649/s, x5.1; pass) | 0.983 s @ 100,000 (101,774/s, x5.4; pass) | 1.002 s @ 100,000 (99,769/s, x5.3; rel 1.5e-05) | 0.650 s @ 1,000,000 (1,538,274/s, x82.0; rel 1.5e-05) | 2.627 s @ 1,000,000 (380,631/s, x20.3; pass) | x15.1 |
| mojo | 6.867 s @ 11,200 (1,631/s, x0.4; pass) | 1.312 s @ 11,200 (8,538/s, x0.5; pass) | 0.704 s @ 11,200 (15,907/s, x4.4; pass) | 1.057 s @ 100,000 (94,652/s, x5.0; pass) | 0.989 s @ 100,000 (101,150/s, x5.4; rel 1.5e-05) | 1.167 s @ 1,000,000 (857,218/s, x45.7; rel 1.5e-05) | 4.407 s @ 1,000,000 (226,914/s, x12.1; pass) | x9.1 |
| cpp | n/a | n/a | 0.555 s @ 11,200 (20,190/s, x5.5; pass) | 0.862 s @ 100,000 (115,969/s, x6.2; pass) | 0.925 s @ 100,000 (108,135/s, x5.8; rel 1.5e-05) | 0.660 s @ 1,000,000 (1,516,143/s, x80.8; rel 1.5e-05) | 2.715 s @ 1,000,000 (368,372/s, x19.6; pass) | x13.1 |
| jax | n/a | n/a | 2.166 s @ 11,200 (5,171/s, x1.4; pass) | 0.882 s @ 25,000 (28,341/s, x1.5; pass) | 1.084 s @ 25,000 (23,057/s, x1.2; rel 1.5e-05) | 2.312 s @ 1,000,000 (432,450/s, x23.1; rel 1.5e-05) | 6.229 s @ 100,000 (16,055/s, x0.9; pass) | x15.3 |

## ulsg

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.382 s @ 9,000 (2,661/s; pass) | 0.666 s @ 9,000 (13,523/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 4.416 s @ 9,000 (2,038/s, x0.8; pass) | 0.729 s @ 9,000 (12,342/s, x0.9; pass) | 0.578 s @ 9,000 (15,576/s, x5.9; pass) | 1.044 s @ 100,000 (95,794/s, x7.1; pass) | 0.960 s @ 100,000 (104,188/s, x7.7; rel 2.3e-05) | 0.439 s @ 1,000,000 (2,279,737/s, x168.6; rel 2.4e-05) | 2.108 s @ 1,000,000 (474,459/s, x35.1; pass) | x23.8 |
| rust | 2.869 s @ 9,000 (3,137/s, x1.2; pass) | 0.541 s @ 9,000 (16,643/s, x1.2; pass) | 0.447 s @ 9,000 (20,144/s, x7.6; pass) | 0.806 s @ 100,000 (124,138/s, x9.2; pass) | 0.835 s @ 100,000 (119,738/s, x8.9; rel 2.3e-05) | 1.135 s @ 1,000,000 (881,331/s, x65.2; rel 2.4e-05) | 2.155 s @ 1,000,000 (464,071/s, x34.3; pass) | x7.1 |
| dotnet | 4.069 s @ 9,000 (2,212/s, x0.8; pass) | 0.708 s @ 9,000 (12,717/s, x0.9; pass) | 0.955 s @ 9,000 (9,423/s, x3.5; pass) | 1.749 s @ 100,000 (57,190/s, x4.2; pass) | 1.761 s @ 100,000 (56,786/s, x4.2; rel 2.3e-05) | 0.452 s @ 1,000,000 (2,213,399/s, x163.7; rel 2.4e-05) | 2.315 s @ 1,000,000 (431,892/s, x31.9; pass) | x38.7 |
| codon | 3.567 s @ 9,000 (2,523/s, x0.9; pass) | 0.657 s @ 9,000 (13,692/s, x1.0; pass) | 0.486 s @ 9,000 (18,525/s, x7.0; pass) | 0.968 s @ 100,000 (103,257/s, x7.6; pass) | 0.978 s @ 100,000 (102,259/s, x7.6; rel 2.3e-05) | 0.725 s @ 1,000,000 (1,378,494/s, x101.9; rel 2.4e-05) | 2.392 s @ 1,000,000 (417,985/s, x30.9; pass) | x13.4 |
| mojo | 6.865 s @ 9,000 (1,311/s, x0.5; pass) | 1.377 s @ 9,000 (6,538/s, x0.5; pass) | 0.469 s @ 9,000 (19,184/s, x7.2; pass) | 0.892 s @ 100,000 (112,076/s, x8.3; pass) | 0.871 s @ 100,000 (114,789/s, x8.5; rel 2.3e-05) | 1.064 s @ 1,000,000 (939,417/s, x69.5; rel 2.4e-05) | 4.322 s @ 1,000,000 (231,382/s, x17.1; pass) | x8.4 |
| cpp | n/a | n/a | 0.381 s @ 9,000 (23,625/s, x8.9; pass) | 0.730 s @ 100,000 (136,898/s, x10.1; pass) | 0.733 s @ 100,000 (136,470/s, x10.1; rel 2.3e-05) | 0.761 s @ 1,000,000 (1,313,785/s, x97.2; rel 2.4e-05) | 2.112 s @ 1,000,000 (473,452/s, x35.0; pass) | x9.6 |
| jax | n/a | n/a | 1.742 s @ 9,000 (5,166/s, x1.9; pass) | 0.984 s @ 25,000 (25,394/s, x1.9; pass) | 0.949 s @ 25,000 (26,341/s, x1.9; rel 2.2e-05) | 3.807 s @ 1,000,000 (262,693/s, x19.4; rel 2.2e-05) | 4.628 s @ 100,000 (21,606/s, x1.6; pass) | x10.3 |

## va

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.554 s @ 6,647 (1,870/s; pass) | 0.754 s @ 6,647 (8,814/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 4.329 s @ 6,647 (1,536/s, x0.8; pass) | 0.831 s @ 6,647 (8,002/s, x0.9; pass) | 1.014 s @ 6,647 (6,555/s, x3.5; pass) | 2.628 s @ 100,000 (38,053/s, x4.3; pass) | 2.389 s @ 100,000 (41,862/s, x4.7; rel 9.5e-05) | 4.062 s @ 1,000,000 (246,182/s, x27.9; rel 1.0e-04) | 10.373 s @ 1,000,000 (96,403/s, x10.9; pass) | x6.5 |
| rust | 2.605 s @ 6,647 (2,551/s, x1.4; pass) | 0.510 s @ 6,647 (13,026/s, x1.5; pass) | 0.793 s @ 6,647 (8,384/s, x4.5; pass) | 2.040 s @ 100,000 (49,010/s, x5.6; pass) | 2.044 s @ 100,000 (48,913/s, x5.5; rel 1.0e-04) | 3.858 s @ 1,000,000 (259,226/s, x29.4; rel 1.0e-04) | 6.802 s @ 1,000,000 (147,008/s, x16.7; pass) | x5.3 |
| dotnet | 3.965 s @ 6,647 (1,676/s, x0.9; pass) | 0.694 s @ 6,647 (9,579/s, x1.1; pass) | 1.612 s @ 6,647 (4,123/s, x2.2; pass) | 4.143 s @ 100,000 (24,139/s, x2.7; pass) | 4.166 s @ 100,000 (24,005/s, x2.7; rel 9.5e-05) | 4.175 s @ 1,000,000 (239,533/s, x27.2; rel 1.0e-04) | 7.576 s @ 1,000,000 (132,003/s, x15.0; pass) | x9.9 |
| codon | 3.879 s @ 6,647 (1,713/s, x0.9; pass) | 0.978 s @ 6,647 (6,798/s, x0.8; pass) | 0.784 s @ 6,647 (8,475/s, x4.5; pass) | 2.210 s @ 100,000 (45,247/s, x5.1; pass) | 2.189 s @ 100,000 (45,685/s, x5.2; rel 1.0e-04) | 3.409 s @ 1,000,000 (293,307/s, x33.3; rel 1.0e-04) | 7.047 s @ 1,000,000 (141,911/s, x16.1; pass) | x6.5 |
| mojo | 6.525 s @ 6,647 (1,019/s, x0.5; pass) | 1.327 s @ 6,647 (5,008/s, x0.6; pass) | 0.808 s @ 6,647 (8,225/s, x4.4; pass) | 2.336 s @ 100,000 (42,804/s, x4.9; pass) | 2.235 s @ 100,000 (44,742/s, x5.1; rel 1.0e-04) | 3.885 s @ 1,000,000 (257,405/s, x29.2; rel 9.5e-05) | 10.030 s @ 1,000,000 (99,698/s, x11.3; pass) | x6.0 |
| cpp | n/a | n/a | 0.651 s @ 6,647 (10,207/s, x5.5; pass) | 1.794 s @ 100,000 (55,735/s, x6.3; pass) | 1.736 s @ 100,000 (57,614/s, x6.5; rel 1.0e-04) | 2.967 s @ 1,000,000 (337,023/s, x38.2; rel 1.0e-04) | 8.080 s @ 1,000,000 (123,766/s, x14.0; pass) | x6.0 |
| jax | n/a | n/a | 5.050 s @ 6,647 (1,316/s, x0.7; pass) | 1.159 s @ 6,647 (5,738/s, x0.7; pass) | 1.120 s @ 6,647 (5,935/s, x0.7; rel 1.0e-04) | 17.715 s @ 1,000,000 (56,450/s, x6.4; rel 1.0e-04) | 7.756 s @ 100,000 (12,892/s, x1.5; pass) | x9.8 |

## dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 6.308 s @ 1,050 (166/s; pass) | 1.361 s @ 1,050 (772/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 13.809 s @ 1,050 (76/s, x0.5; pass) | 2.575 s @ 1,050 (408/s, x0.5; pass) | 3.203 s @ 1,050 (328/s, x2.0; pass) | 0.487 s @ 1,050 (2,156/s, x2.8; pass) | 0.411 s @ 1,050 (2,554/s, x3.3; rel 1.8e-01) | 0.392 s @ 35,000 (89,180/s, x115.6; n/a) | 1.705 s @ 10,500 (6,158/s, x8.0; pass) | x41.4 |
| rust | 7.846 s @ 1,050 (134/s, x0.8; pass) | 1.551 s @ 1,050 (677/s, x0.9; pass) | 3.155 s @ 1,050 (333/s, x2.0; pass) | 0.501 s @ 1,050 (2,098/s, x2.7; pass) | 0.462 s @ 1,050 (2,274/s, x2.9; rel 1.7e-01) | 0.829 s @ 35,000 (42,223/s, x54.7; n/a) | 1.523 s @ 10,500 (6,893/s, x8.9; pass) | x20.1 |
| dotnet | 9.889 s @ 1,050 (106/s, x0.6; pass) | 1.958 s @ 1,050 (536/s, x0.7; pass) | 4.635 s @ 1,050 (227/s, x1.4; pass) | 0.697 s @ 1,050 (1,506/s, x2.0; pass) | 0.664 s @ 1,050 (1,581/s, x2.0; rel 1.8e-01) | 0.394 s @ 35,000 (88,758/s, x115.0; n/a) | 1.522 s @ 10,500 (6,900/s, x8.9; pass) | x59.0 |
| codon | 8.700 s @ 1,050 (121/s, x0.7; pass) | 1.484 s @ 1,050 (708/s, x0.9; pass) | 2.983 s @ 1,050 (352/s, x2.1; pass) | 0.493 s @ 1,050 (2,128/s, x2.8; pass) | 0.476 s @ 1,050 (2,207/s, x2.9; rel 1.7e-01) | 0.635 s @ 35,000 (55,115/s, x71.4; n/a) | 1.964 s @ 10,500 (5,346/s, x6.9; pass) | x25.9 |
| mojo | 24.675 s @ 1,050 (43/s, x0.3; pass) | 4.481 s @ 1,050 (234/s, x0.3; pass) | 3.338 s @ 1,050 (315/s, x1.9; pass) | 0.582 s @ 1,050 (1,804/s, x2.3; pass) | 0.511 s @ 1,050 (2,053/s, x2.7; rel 1.7e-01) | 0.909 s @ 35,000 (38,504/s, x49.9; n/a) | 3.342 s @ 10,500 (3,142/s, x4.1; pass) | x21.3 |
| cpp | n/a | n/a | 2.888 s @ 1,050 (364/s, x2.2; pass) | 0.454 s @ 1,050 (2,313/s, x3.0; pass) | 0.421 s @ 1,050 (2,492/s, x3.2; rel 1.7e-01) | 0.647 s @ 35,000 (54,113/s, x70.1; n/a) | 1.826 s @ 10,500 (5,752/s, x7.5; pass) | x23.4 |
| jax | n/a | n/a | 17.757 s @ 1,050 (59/s, x0.4; pass) | 4.999 s @ 1,050 (210/s, x0.3; pass) | 3.761 s @ 1,050 (279/s, x0.4; rel 1.7e-01) | 5.124 s @ 35,000 (6,830/s, x8.9; n/a) | 8.997 s @ 10,500 (1,167/s, x1.5; pass) | x32.5 |

## GPU: fixed cost and per-policy cost

A line through the kernel times at the two largest-apart books: time = fixed + slope x policies.

Device memory per 1,000 policies is derived the same way from the two books' peak device memory (the back end's peak_device_mb, else the sampler's).

| platform | model | precision | books | fixed s | slope s per policy | policies/s (slope) | implied s for 10,000 | device MB per 1,000 policies (derived) | warp lane use (largest book) |
|---|---|---|---|---|---|---|---|---|---|
| julia | myga | f32 | 100,000 and 1,000,000 | 0.0008 | 5.362e-07 | 1,865,000 | 0.0061 | 0.356 | not measured: not reported |
| julia | myga | f64 | 100,000 and 1,000,000 | -0.0600 | 3.148e-06 | 317,635 | -0.0285 | 0.498 | not measured: not reported |
| julia | ulsg | f32 | 100,000 and 1,000,000 | 0.0065 | 4.322e-07 | 2,313,993 | 0.0108 | 0.356 | not measured: not reported |
| julia | ulsg | f64 | 100,000 and 1,000,000 | 0.0016 | 2.106e-06 | 474,809 | 0.0226 | 0.462 | not measured: not reported |
| julia | va | f32 | 100,000 and 1,000,000 | -0.0003 | 4.062e-06 | 246,162 | 0.0403 | 0.782 | not measured: not reported |
| julia | va | f64 | 100,000 and 1,000,000 | 0.1422 | 1.023e-05 | 97,743 | 0.2445 | 1.138 | not measured: not reported |
| rust | myga | f32 | 100,000 and 1,000,000 | 0.0014 | 1.120e-06 | 892,945 | 0.0126 | 0.284 | not measured: not reported |
| rust | myga | f64 | 100,000 and 1,000,000 | 0.0151 | 2.551e-06 | 391,982 | 0.0406 | 0.284 | not measured: not reported |
| rust | ulsg | f32 | 100,000 and 1,000,000 | -0.0011 | 1.136e-06 | 880,446 | 0.0102 | 0.213 | not measured: not reported |
| rust | ulsg | f64 | 100,000 and 1,000,000 | 0.0279 | 2.127e-06 | 470,150 | 0.0491 | 0.213 | not measured: not reported |
| rust | va | f32 | 100,000 and 1,000,000 | -0.0562 | 3.914e-06 | 255,507 | -0.0170 | 0.284 | not measured: not reported |
| rust | va | f64 | 100,000 and 1,000,000 | -0.0268 | 6.829e-06 | 146,431 | 0.0415 | 0.391 | not measured: not reported |
| dotnet | myga | f32 | 100,000 and 1,000,000 | 0.0009 | 7.602e-07 | 1,315,522 | 0.0085 | 0.252 | not measured: not reported |
| dotnet | myga | f64 | 100,000 and 1,000,000 | 0.0078 | 3.211e-06 | 311,477 | 0.0399 | 0.320 | not measured: not reported |
| dotnet | ulsg | f32 | 100,000 and 1,000,000 | 0.0036 | 4.481e-07 | 2,231,408 | 0.0081 | 0.179 | not measured: not reported |
| dotnet | ulsg | f64 | 100,000 and 1,000,000 | 0.0016 | 2.314e-06 | 432,192 | 0.0247 | 0.229 | not measured: not reported |
| dotnet | va | f32 | 100,000 and 1,000,000 | -0.0155 | 4.190e-06 | 238,650 | 0.0264 | 0.317 | not measured: not reported |
| dotnet | va | f64 | 100,000 and 1,000,000 | -0.0678 | 7.643e-06 | 130,833 | 0.0087 | 0.427 | not measured: not reported |
| codon | myga | f32 | 100,000 and 1,000,000 | -0.0010 | 6.511e-07 | 1,535,857 | 0.0055 | 0.329 | not measured: not reported |
| codon | myga | f64 | 100,000 and 1,000,000 | 0.0028 | 2.624e-06 | 381,030 | 0.0290 | 0.316 | not measured: not reported |
| codon | ulsg | f32 | 100,000 and 1,000,000 | 0.0002 | 7.252e-07 | 1,378,839 | 0.0074 | 0.294 | not measured: not reported |
| codon | ulsg | f64 | 100,000 and 1,000,000 | 0.0025 | 2.390e-06 | 418,431 | 0.0264 | 0.215 | not measured: not reported |
| codon | va | f32 | 100,000 and 1,000,000 | 0.0127 | 3.397e-06 | 294,405 | 0.0467 | 0.321 | not measured: not reported |
| codon | va | f64 | 100,000 and 1,000,000 | -0.0223 | 7.069e-06 | 141,465 | 0.0484 | 0.423 | not measured: not reported |
| mojo | myga | f32 | 100,000 and 1,000,000 | -0.0049 | 1.171e-06 | 853,608 | 0.0068 | 0.259 | not measured: not reported |
| mojo | myga | f64 | 100,000 and 1,000,000 | -0.0259 | 4.433e-06 | 225,588 | 0.0184 | 0.328 | not measured: not reported |
| mojo | ulsg | f32 | 100,000 and 1,000,000 | -0.0001 | 1.065e-06 | 939,286 | 0.0105 | 0.187 | not measured: not reported |
| mojo | ulsg | f64 | 100,000 and 1,000,000 | -0.0894 | 4.411e-06 | 226,693 | -0.0453 | 0.237 | not measured: not reported |
| mojo | va | f32 | 100,000 and 1,000,000 | -0.0526 | 3.938e-06 | 253,963 | -0.0133 | 0.324 | not measured: not reported |
| mojo | va | f64 | 100,000 and 1,000,000 | -0.2448 | 1.028e-05 | 97,323 | -0.1421 | 0.435 | not measured: not reported |
| cpp | myga | f32 | 100,000 and 1,000,000 | 0.0039 | 6.556e-07 | 1,525,207 | 0.0105 | 0.237 | not measured: not reported |
| cpp | myga | f64 | 100,000 and 1,000,000 | -0.0034 | 2.718e-06 | 367,915 | 0.0238 | 0.307 | not measured: not reported |
| cpp | ulsg | f32 | 100,000 and 1,000,000 | -0.0014 | 7.626e-07 | 1,311,365 | 0.0062 | 0.166 | not measured: not reported |
| cpp | ulsg | f64 | 100,000 and 1,000,000 | -0.0009 | 2.113e-06 | 473,250 | 0.0202 | 0.214 | not measured: not reported |
| cpp | va | f32 | 100,000 and 1,000,000 | 0.0226 | 2.945e-06 | 339,610 | 0.0520 | 0.312 | not measured: not reported |
| cpp | va | f64 | 100,000 and 1,000,000 | -0.1881 | 8.268e-06 | 120,951 | -0.1054 | 0.416 | not measured: not reported |
| jax | myga | f32 | 100,000 and 1,000,000 | -0.0043 | 2.317e-06 | 431,655 | 0.0189 | 0.227 | not measured: not reported |
| jax | ulsg | f32 | 100,000 and 1,000,000 | 0.0534 | 3.753e-06 | 266,433 | 0.0910 | 0.176 | not measured: not reported |
| jax | va | f32 | 100,000 and 1,000,000 | -0.0198 | 1.773e-05 | 56,387 | 0.1576 | 0.305 | not measured: not reported |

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
| julia | myga | 22.7 |  | 625 |
| julia | ulsg | 18.1 |  | 612 |
| julia | va | 21.7 |  | 706 |
| rust | myga | 17.8 | 0.1 | 314 |
| rust | ulsg | 14.9 | 0.1 | 333 |
| rust | va | 18.5 | 0.1 | 339 |
| dotnet | myga | 13.0 |  | 352 |
| dotnet | ulsg | 11.0 |  | 336 |
| dotnet | va | 12.1 |  | 347 |
| codon | myga | 41.7 | 0.1 | 698 |
| codon | ulsg | 32.7 | 0.1 | 700 |
| codon | va | 33.0 | 0.1 | 780 |
| mojo | myga | 0.6 | 0.1 | 43 |
| mojo | ulsg | 0.4 | 0.1 | 43 |
| mojo | va | 0.5 | 0.1 | 44 |
| incumbent | myga | 113.5 |  | 545 |
| incumbent | ulsg | 82.2 |  | 535 |
| incumbent | va | 154.0 |  | 822 |

## Recursive runs (first and warm pass, peak memory, check)

| platform | model | book | workers | first s | warm s | process s | peak MB | check |
|---|---|---|---|---|---|---|---|---|
| julia | myga | shipped | 1 | 0.006 | 0.006 | 0.303 | 253 | pass |
| julia | ulsg | shipped | 1 | 0.006 | 0.006 | 0.316 | 259 | pass |
| julia | va | shipped | 1 | 0.055 | 0.055 | 0.510 | 281 | pass |
| julia | dv01 | shipped | 1 | 0.204 | 0.193 | 1.141 | 303 | pass |
| julia | myga | timing11200 | 1 | 4.024 | 3.912 | 16.276 | 257 | pass |
| julia | myga | timing11200 | 8 | 0.743 | 0.796 | 3.523 | 284 | pass |
| julia | ulsg | timing9000 | 1 | 4.523 | 4.416 | 18.168 | 288 | pass |
| julia | ulsg | timing9000 | 8 | 0.798 | 0.729 | 3.461 | 300 | pass |
| julia | va | timing6647 | 1 | 4.460 | 4.329 | 17.906 | 276 | pass |
| julia | va | timing6647 | 8 | 0.925 | 0.831 | 3.919 | 297 | pass |
| julia | dv01 | twins1050 | 1 | 13.842 | 13.809 | 56.056 | 328 | pass |
| julia | dv01 | twins1050 | 8 | 2.627 | 2.575 | 11.039 | 498 | pass |
| rust | myga | shipped | 1 | 0.005 | 0.004 | 0.022 | 7 | pass |
| rust | ulsg | shipped | 1 | 0.005 | 0.003 | 0.019 | 7 | pass |
| rust | va | shipped | 1 | 0.014 | 0.010 | 0.059 | 18 | pass |
| rust | dv01 | shipped | 1 | 0.112 | 0.105 | 0.434 | 24 | pass |
| rust | myga | timing11200 | 1 | 2.844 | 2.712 | 11.041 | 9 | pass |
| rust | myga | timing11200 | 8 | 0.518 | 0.503 | 2.099 | 13 | pass |
| rust | ulsg | timing9000 | 1 | 2.880 | 2.869 | 11.510 | 8 | pass |
| rust | ulsg | timing9000 | 8 | 0.532 | 0.541 | 2.272 | 15 | pass |
| rust | va | timing6647 | 1 | 2.654 | 2.605 | 10.511 | 14 | pass |
| rust | va | timing6647 | 8 | 0.518 | 0.510 | 2.112 | 29 | pass |
| rust | dv01 | twins1050 | 1 | 7.932 | 7.846 | 31.597 | 36 | pass |
| rust | dv01 | twins1050 | 8 | 1.528 | 1.551 | 6.215 | 162 | pass |
| dotnet | myga | shipped | 1 | 0.066 | 0.027 | 0.212 | 45 | pass |
| dotnet | ulsg | shipped | 1 | 0.064 | 0.025 | 0.199 | 48 | pass |
| dotnet | va | shipped | 1 | 0.144 | 0.092 | 0.504 | 63 | pass |
| dotnet | dv01 | shipped | 1 | 0.845 | 0.700 | 3.315 | 76 | pass |
| dotnet | myga | timing11200 | 1 | 5.496 | 3.581 | 16.375 | 53 | pass |
| dotnet | myga | timing11200 | 8 | 0.961 | 0.657 | 3.069 | 60 | pass |
| dotnet | ulsg | timing9000 | 1 | 7.122 | 4.069 | 19.706 | 53 | pass |
| dotnet | ulsg | timing9000 | 8 | 1.071 | 0.708 | 3.408 | 88 | pass |
| dotnet | va | timing6647 | 1 | 6.111 | 3.965 | 18.245 | 61 | pass |
| dotnet | va | timing6647 | 8 | 1.036 | 0.694 | 3.279 | 93 | pass |
| dotnet | dv01 | twins1050 | 1 | 11.983 | 9.889 | 42.198 | 100 | pass |
| dotnet | dv01 | twins1050 | 8 | 2.550 | 1.958 | 8.651 | 391 | pass |
| codon | myga | shipped | 1 | 0.008 | 0.005 | 0.035 | 15 | pass |
| codon | ulsg | shipped | 1 | 0.008 | 0.005 | 0.033 | 22 | pass |
| codon | va | shipped | 1 | 0.023 | 0.017 | 0.090 | 37 | pass |
| codon | dv01 | shipped | 1 | 0.139 | 0.117 | 0.544 | 58 | pass |
| codon | myga | timing11200 | 1 | 3.396 | 3.379 | 13.599 | 19 | pass |
| codon | myga | timing11200 | 8 | 0.585 | 0.569 | 2.349 | 40 | pass |
| codon | ulsg | timing9000 | 1 | 3.607 | 3.567 | 14.360 | 21 | pass |
| codon | ulsg | timing9000 | 8 | 0.644 | 0.657 | 2.830 | 57 | pass |
| codon | va | timing6647 | 1 | 3.881 | 3.879 | 15.577 | 49 | pass |
| codon | va | timing6647 | 8 | 1.046 | 0.978 | 4.034 | 136 | pass |
| codon | dv01 | twins1050 | 1 | 8.808 | 8.700 | 35.141 | 91 | pass |
| codon | dv01 | twins1050 | 8 | 1.433 | 1.484 | 5.966 | 397 | pass |
| mojo | myga | shipped | 1 | 0.010 | 0.009 | 0.051 | 14 | pass |
| mojo | ulsg | shipped | 1 | 0.010 | 0.007 | 0.045 | 14 | pass |
| mojo | va | shipped | 1 | 0.028 | 0.023 | 0.124 | 29 | pass |
| mojo | dv01 | shipped | 1 | 0.363 | 0.319 | 1.351 | 73 | pass |
| mojo | myga | timing11200 | 1 | 6.939 | 6.867 | 27.755 | 31 | pass |
| mojo | myga | timing11200 | 8 | 1.379 | 1.312 | 5.707 | 371 | pass |
| mojo | ulsg | timing9000 | 1 | 7.056 | 6.865 | 28.001 | 37 | pass |
| mojo | ulsg | timing9000 | 8 | 1.442 | 1.377 | 5.789 | 471 | pass |
| mojo | va | timing6647 | 1 | 6.793 | 6.525 | 26.488 | 54 | pass |
| mojo | va | timing6647 | 8 | 1.417 | 1.327 | 5.693 | 666 | pass |
| mojo | dv01 | twins1050 | 1 | 25.337 | 24.675 | 99.535 | 105 | pass |
| mojo | dv01 | twins1050 | 8 | 4.697 | 4.481 | 18.387 | 643 | pass |
| incumbent | myga | shipped | 1 | 0.004 | 0.004 | 0.511 | 92 | pass |
| incumbent | ulsg | shipped | 1 | 0.004 | 0.004 | 0.497 | 89 | pass |
| incumbent | va | shipped | 1 | 0.013 | 0.014 | 0.697 | 111 | pass |
| incumbent | dv01 | shipped | 1 | 0.177 | 0.178 | 1.550 | 406 | pass |
| incumbent | myga | timing11200 | 1 | 3.014 | 3.070 | 13.112 | 116 | pass |
| incumbent | myga | timing11200 | 8 | 0.557 | 0.597 | 3.476 | 749 | pass |
| incumbent | ulsg | timing9000 | 1 | 3.372 | 3.382 | 14.266 | 99 | pass |
| incumbent | ulsg | timing9000 | 8 | 0.717 | 0.666 | 3.549 | 695 | pass |
| incumbent | va | timing6647 | 1 | 3.592 | 3.554 | 23.568 | 127 | pass |
| incumbent | va | timing6647 | 8 | 0.815 | 0.754 | 5.868 | 839 | pass |
| incumbent | dv01 | twins1050 | 1 | 6.304 | 6.308 | 26.209 | 624 | pass |
| incumbent | dv01 | twins1050 | 8 | 1.381 | 1.361 | 6.902 | 3779 | pass |

## Skipped by prediction (pass above 30 s)

- jax gpu myga 1000000 x1 f64: predicted 65 s
- jax gpu ulsg 1000000 x1 f64: predicted 47 s
- jax gpu va 1000000 x1 f64: predicted 75 s


## DV01 books without a reference: each platform against the median of the others

Per value, with the tolerance of the shipped book carried through the N/14 repeats (laptop fix 6): dv01 and cs01 within (N/14) x (1e-6 + 1e-7 x |shipped reference|), liability_pv per policy within 1e-12 x |shipped reference|. f64: verdict; f32: information (largest error / tolerance; the precision test judges f32). 'vs N/14 x shipped' is information: the exact-arithmetic value of the book.

| model | precision | book | platform | others | dv01 within | cs01 within | liability_pv within | largest err / tol (dv01, cs01, liability_pv) | vs N/14 x shipped: largest err / tol (dv01, cs01) | result |
|---|---|---|---|---|---|---|---|---|---|---|
| dv01 | f32 | 35000 | codon | 6 | 17/36 | 12/36 | 1322500/1365000 | 6.75e+03, 352, 1.62e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | cpp | 6 | 17/36 | 17/36 | 1322500/1365000 | 6.75e+03, 176, 1.62e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | dotnet | 6 | 23/36 | 12/36 | 1347500/1365000 | 3.37e+03, 352, 4.06e+04 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | jax | 6 | 1/36 | 8/36 | 482500/1365000 | 4.11e+04, 1.11e+03, 1.84e+06 | 1.25e+05, 7.55e+03 | information |
| dv01 | f32 | 35000 | julia | 6 | 18/36 | 17/36 | 1317500/1365000 | 1.01e+04, 176, 4.55e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | mojo | 6 | 2/36 | 15/36 | 470000/1365000 | 7.26e+04, 176, 3.45e+06 | 1.07e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | rust | 6 | 23/36 | 17/36 | 1347500/1365000 | 3.37e+03, 176, 4.06e+04 | 1.01e+05, 6.44e+03 | information |
| dv01 | f64 | 10500 | codon | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.28e-07, 0.000424 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | cpp | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.22e-07, 0.000424 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | dotnet | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.28e-07, 0.000423 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | jax | 6 | 36/36 | 36/36 | 409500/409500 | 2.83e-05, 6.27e-07, 0.00305 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | julia | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.22e-07, 0.00151 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | mojo | 6 | 36/36 | 36/36 | 409500/409500 | 2.83e-05, 3.19e-07, 0.00305 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | rust | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.22e-07, 0.000423 | 0.239, 0.000296 | pass |

## Asset step

1 worker, 3 separate processes per platform, each a first run and the entry's warm runs (25 at cac62ffa); placement left to the operating system (not pinned). first: median over the processes; warm minimum, median and 10th-90th percentile over every warm run; the processes' medians side by side. The asset step has no loop-converted or GPU form (not applicable).

| platform | first s | warm min s | warm median s | p10-p90 s | process medians s | warm runs | checks | check (first process) | run peak MB | start-up s | build s | build peak MB | flags used | loop / GPU form | anomalies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | 0.0362 | 0.0317 | 0.0334 | 0.0325-0.0484 | 0.0339, 0.0333, 0.0329 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 297 | 0.380 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 0: first five warm runs 0.0383 s against last five 0.0335 s; process 1: first five warm runs 0.0389 s against last five 0.0325 s; process 2: first five warm runs 0.0393 s against last five 0.0331 s |
| rust | 0.0414 | 0.0391 | 0.0406 | 0.0395-0.0420 | 0.0417, 0.0397, 0.0404 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 87 | 0.018 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0417, 0.0397, 0.0404 differ by more than 5% |
| dotnet | 0.0869 | 0.0584 | 0.0609 | 0.0597-0.0626 | 0.0611, 0.0604, 0.0612 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 87 | 0.119 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| codon | 0.0818 | 0.0444 | 0.0457 | 0.0451-0.0470 | 0.0467, 0.0456, 0.0455 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 87 | 0.044 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| mojo | 0.0390 | 0.0368 | 0.0376 | 0.0370-0.0383 | 0.0377, 0.0376, 0.0372 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 87 | 0.031 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| incumbent | 0.0331 | 0.0315 | 0.0328 | 0.0323-0.0337 | 0.0328, 0.0324, 0.0334 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 87 | 0.053 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| cpp | 0.0324 | 0.0309 | 0.0317 | 0.0310-0.0324 | 0.0313, 0.0315, 0.0322 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 56560 bit-equal; asset_units 1125/1125 in tol., 904 bit-equal; solve bit-equal | 87 | not measured: needs every warm run (the entry reports the best only) | 3.0 | 118 | -std=gnu++17 -O3 -march=native -flto=auto -fno-fast-math | not applicable | - |
| jax | not implemented | | | | | | | | | | | | | | | not applicable | |

## Labelled extras (not in the main tables)

The same cell with a back end's switch on, built with it and rebuilt without it afterwards.

| platform | switch | model | form | book | workers | prec | best s | policies/s | check |
|---|---|---|---|---|---|---|---|---|---|
| julia | PILOT_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.676 | 1,479,493 | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | myga | gpu | 100000 | 1 | f32 | 0.111 | 899,515 | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | dv01 | gpu | twins1050 | 1 | f32 | 0.029 | 35,625 | FAIL |
| rust | RB_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.291 | 774,297 | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | myga | loop | timing | 1 | f64 | 0.782 | 14,326 | pass |
| dotnet | PILOT_HOIST=1 | dv01 | loop | twins1050 | 1 | f64 | 3.696 | 284 | FAIL |
| dotnet | PILOT_HOIST=1 | myga | gpu | 100000 | 1 | f32 | 0.096 | 1,045,507 | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.019 | 56,141 | FAIL |
| dotnet | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.027 | 973,890 | rel 1.5e-05 |
| codon | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.824 | 1,213,378 | rel 1.5e-05 |
| mojo | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.387 | 721,086 | rel 1.5e-05 |
| mojo | PILOT_GPU_CONTRACT=fast | ulsg | gpu | 1000000 | 1 | f64 | 3.045 | 328,421 | FAIL |
| mojo | PILOT_GPU_CONTRACT=fast | ulsg | gpu | 1000000 | 1 | f32 | 1.079 | 927,057 | rel 4.1e-03 |
| cpp | PILOT_GPU_UNSORTED=1 | myga | gpu | 1000000 | 1 | f32 | 1.018 | 982,698 | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | loop | timing | 1 | f64 | 2.018 | 5,550 | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | loop | twins1050 | 1 | f64 | 18.182 | 58 | FAIL |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | gpu | 100000 | 1 | f32 | 0.238 | 420,422 | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.420 | 2,502 | FAIL |
| jax | PILOT_JAX_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 2.263 | 441,966 | rel 1.5e-05 |

## Drift (calibration commands)

| calibration | when | best s | change against the first |
|---|---|---|---|
| cpu cpp myga timing x1 f64 | phase 2 start | 0.5792 | +0.0% |
| cpu cpp myga timing x1 f64 | after julia | 0.5699 | -1.6% |
| cpu cpp myga timing x1 f64 | after rust | 0.5657 | -2.3% |
| cpu cpp myga timing x1 f64 | after dotnet | 0.5642 | -2.6% |
| cpu cpp myga timing x1 f64 | after codon | 0.5685 | -1.8% |
| cpu cpp myga timing x1 f64 | after mojo | 0.5657 | -2.3% |
| cpu cpp myga timing x1 f64 | after cpp | 0.5676 | -2.0% |
| cpu cpp myga timing x1 f64 | after jax | 0.5661 | -2.3% |
| cpu cpp myga timing x1 f64 | after incumbent | 0.5744 | -0.8% |
| cpu cpp myga timing x1 f64 | phase 2 end | 0.5564 | -3.9% |
| gpu cpp myga 100000 f32 | phase 3 start | 0.0673 | +0.0% |
| gpu cpp myga 100000 f32 | after julia | 0.0666 | -1.0% |
| gpu cpp myga 100000 f32 | after rust | 0.0689 | +2.3% |
| gpu cpp myga 100000 f32 | after dotnet | 0.0690 | +2.5% |
| gpu cpp myga 100000 f32 | after codon | 0.0682 | +1.4% |
| gpu cpp myga 100000 f32 | after mojo | 0.0686 | +2.0% |
| gpu cpp myga 100000 f32 | after cpp | 0.0839 | +24.7% |
| gpu cpp myga 100000 f32 | after jax | 0.0713 | +6.0% |
| gpu cpp myga 100000 f32 | phase 3 end | 0.0714 | +6.1% |
| phase3-rerun: gpu cpp myga 100000 f32 | phase 3 start | 0.0685 | +0.0% |
| phase3-rerun: gpu cpp myga 100000 f32 | after julia | 0.0684 | -0.3% |
| phase3-rerun: gpu cpp myga 100000 f32 | after rust | 0.0691 | +0.8% |
| phase3-rerun: gpu cpp myga 100000 f32 | after dotnet | 0.0688 | +0.3% |
| phase3-rerun: gpu cpp myga 100000 f32 | after codon | 0.0695 | +1.4% |
| phase3-rerun: gpu cpp myga 100000 f32 | after mojo | 0.0696 | +1.5% |
| phase3-rerun: gpu cpp myga 100000 f32 | after cpp | 0.0839 | +22.4% |
| phase3-rerun: gpu cpp myga 100000 f32 | after cpp, repeated after 60 s | 0.0690 | +0.7% |
| phase3-rerun: gpu cpp myga 100000 f32 | after jax | 0.0695 | +1.4% |
| phase3-rerun: gpu cpp myga 100000 f32 | phase 3 end | 0.0696 | +1.5% |
| phase3-rerun: gpu cpp myga 100000 f64 | phase 3 start | 0.2662 | +0.0% |
| phase3-rerun: gpu cpp myga 100000 f64 | after julia | 0.2658 | -0.2% |
| phase3-rerun: gpu cpp myga 100000 f64 | after rust | 0.2693 | +1.2% |
| phase3-rerun: gpu cpp myga 100000 f64 | after dotnet | 0.2690 | +1.0% |
| phase3-rerun: gpu cpp myga 100000 f64 | after codon | 0.2716 | +2.0% |
| phase3-rerun: gpu cpp myga 100000 f64 | after mojo | 0.2877 | +8.1% |
| phase3-rerun: gpu cpp myga 100000 f64 | after mojo, repeated after 60 s | 0.2729 | +2.5% |
| phase3-rerun: gpu cpp myga 100000 f64 | after cpp | 0.2694 | +1.2% |
| phase3-rerun: gpu cpp myga 100000 f64 | after jax | 0.2706 | +1.6% |
| phase3-rerun: gpu cpp myga 100000 f64 | phase 3 end | 0.2696 | +1.3% |

## Worker placement (start of phase 2)

MYGA 100,000 f64 on 8 workers with the back end's default placement and with the alternative; the faster is used for that platform's 8- and 16-worker loop cells. Task size: as the back end reports it (no task-size switch was named, so none was tried). .NET and Rust have no placement switch.

| platform | default s | alternative | alternative s | used | task size reported |
|---|---|---|---|---|---|
| julia | 1.1368 | PILOT_PIN=0 | 1.1309 | alternative | not measured: not reported |
| codon | 0.9953 | PILOT_BIND_CORES=1 | 0.9572 | alternative | not measured: not reported |
| mojo | 1.0669 | PILOT_PIN=0 | 1.0565 | alternative | 1563 |
| cpp | 0.8712 | OMP_PLACES=cores OMP_PROC_BIND=spread | 0.8656 | alternative | 1563 |
| jax | 0.8700 | PILOT_JAX_CPU_PIN=none | 0.9002 | default | 4096 |

## Workers: loop f64 per-policy rates on 1, 8 and 16 workers

Policies/s at the largest book each ran (1 worker: the timing book; 8 and 16: 100,000, DV01 twins1050). 16 workers is information: the laptop has 8 cores and 16 logical processors.

| platform | model | 1 worker | 8 workers | 16 workers | 8 / 1 | 16 / 8 |
|---|---|---|---|---|---|---|
| julia | myga | 15,051 | 89,322 | 128,709 | 5.93x | 1.44x |
| julia | ulsg | 15,576 | 95,794 | 141,896 | 6.15x | 1.48x |
| julia | va | 6,555 | 38,053 | 50,535 | 5.81x | 1.33x |
| julia | dv01 | 328 | 2,156 | 3,182 | 6.58x | 1.48x |
| rust | myga | 17,994 | 102,573 | 147,790 | 5.70x | 1.44x |
| rust | ulsg | 20,144 | 124,138 | 183,087 | 6.16x | 1.47x |
| rust | va | 8,384 | 49,010 | 64,789 | 5.85x | 1.32x |
| rust | dv01 | 333 | 2,098 | 3,206 | 6.30x | 1.53x |
| dotnet | myga | 10,049 | 63,701 | 95,444 | 6.34x | 1.50x |
| dotnet | ulsg | 9,423 | 57,190 | 88,725 | 6.07x | 1.55x |
| dotnet | va | 4,123 | 24,139 | 31,628 | 5.86x | 1.31x |
| dotnet | dv01 | 227 | 1,506 | 2,337 | 6.65x | 1.55x |
| codon | myga | 18,649 | 101,774 | 148,153 | 5.46x | 1.46x |
| codon | ulsg | 18,525 | 103,257 | 156,662 | 5.57x | 1.52x |
| codon | va | 8,475 | 45,247 | 63,834 | 5.34x | 1.41x |
| codon | dv01 | 352 | 2,128 | 2,664 | 6.05x | 1.25x |
| mojo | myga | 15,907 | 94,652 | 134,872 | 5.95x | 1.42x |
| mojo | ulsg | 19,184 | 112,076 | 167,490 | 5.84x | 1.49x |
| mojo | va | 8,225 | 42,804 | 58,870 | 5.20x | 1.38x |
| mojo | dv01 | 315 | 1,804 | 2,505 | 5.73x | 1.39x |
| cpp | myga | 20,190 | 115,969 | 174,502 | 5.74x | 1.50x |
| cpp | ulsg | 23,625 | 136,898 | 202,089 | 5.79x | 1.48x |
| cpp | va | 10,207 | 55,735 | 80,260 | 5.46x | 1.44x |
| cpp | dv01 | 364 | 2,313 | 3,016 | 6.36x | 1.30x |
| jax | myga | 5,171 | 28,341 | 35,951 | 5.48x | 1.27x |
| jax | ulsg | 5,166 | 25,394 | 32,466 | 4.92x | 1.28x |
| jax | va | 1,316 | 5,738 | 6,688 | 4.36x | 1.17x |
| jax | dv01 | 59 | 210 | 313 | 3.55x | 1.49x |

## Precision tests, every test

| platform | model | form | book | variant | against | test | value | limit | ratio | result |
|---|---|---|---|---|---|---|---|---|---|---|
| julia | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| julia | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.630684905907748e-05 | 0.005 | 0.005 | PASS |
| julia | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| julia | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6306849062943155e-05 | 0.005 | 0.005 | PASS |
| julia | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017260910019648175 | 0.005 | 0.345 | PASS |
| julia | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.354114878703292e-05 | 0.005 | 0.011 | PASS |
| julia | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001726091002929937 | 0.005 | 0.345 | PASS |
| julia | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.354114878684103e-05 | 0.005 | 0.011 | PASS |
| julia | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017956658195551237 | 0.005 | 0.359 | PASS |
| julia | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.62872641869599e-05 | 0.005 | 0.005 | PASS |
| julia | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017956658197011337 | 0.005 | 0.359 | PASS |
| julia | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6287264190704772e-05 | 0.005 | 0.005 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| julia | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| julia | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| julia | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| julia | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| julia | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| julia | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| julia | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| julia | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| julia | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| julia | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| julia | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| julia | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| julia | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| julia | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| julia | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| julia | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| julia | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| julia | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| julia | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| julia | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| julia | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| julia | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| julia | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| julia | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| julia | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020113535672349266 | 0.005 | 0.402 | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273102270946212e-05 | 0.005 | 0.005 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.002011353567380905 | 0.005 | 0.402 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.627310227444948e-05 | 0.005 | 0.005 | PASS |
| rust | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017107580185162907 | 0.005 | 0.342 | PASS |
| rust | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.354167316576367e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001710758019481425 | 0.005 | 0.342 | PASS |
| rust | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.354167316576367e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017827245546943357 | 0.005 | 0.357 | PASS |
| rust | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6286450912345828e-05 | 0.005 | 0.005 | PASS |
| rust | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017827245548403473 | 0.005 | 0.357 | PASS |
| rust | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.62864509162115e-05 | 0.005 | 0.005 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| rust | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| rust | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| rust | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| rust | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| rust | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| rust | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| rust | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| rust | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| rust | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| rust | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| rust | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| rust | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| rust | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| rust | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| rust | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| rust | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6306849059198283e-05 | 0.005 | 0.005 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6306849062943155e-05 | 0.005 | 0.005 | PASS |
| dotnet | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017107580185162907 | 0.005 | 0.342 | PASS |
| dotnet | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 6.207782645897448e-05 | 0.005 | 0.012 | PASS |
| dotnet | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001710758019481425 | 0.005 | 0.342 | PASS |
| dotnet | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 6.207782645149053e-05 | 0.005 | 0.012 | PASS |
| dotnet | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017827245546943357 | 0.005 | 0.357 | PASS |
| dotnet | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 1.3959722309670656e-05 | 0.005 | 0.003 | PASS |
| dotnet | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017827245548403473 | 0.005 | 0.357 | PASS |
| dotnet | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 1.3959722319697373e-05 | 0.005 | 0.003 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| dotnet | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| dotnet | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| dotnet | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| dotnet | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| dotnet | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| dotnet | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| dotnet | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| dotnet | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| dotnet | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| dotnet | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| dotnet | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| dotnet | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| dotnet | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| dotnet | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| dotnet | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020113535672349266 | 0.005 | 0.402 | PASS |
| codon | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273102270704608e-05 | 0.005 | 0.005 | PASS |
| codon | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.002011353567380905 | 0.005 | 0.402 | PASS |
| codon | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.627310227444948e-05 | 0.005 | 0.005 | PASS |
| codon | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017077167656008804 | 0.005 | 0.342 | PASS |
| codon | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 6.207730787418807e-05 | 0.005 | 0.012 | PASS |
| codon | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017077167665660177 | 0.005 | 0.342 | PASS |
| codon | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 6.207730786670412e-05 | 0.005 | 0.012 | PASS |
| codon | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017784107997407396 | 0.005 | 0.356 | PASS |
| codon | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 1.3960127473392375e-05 | 0.005 | 0.003 | PASS |
| codon | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017784107998867521 | 0.005 | 0.356 | PASS |
| codon | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 1.396012748341909e-05 | 0.005 | 0.003 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| codon | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| codon | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| codon | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| codon | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| codon | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| codon | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| codon | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| codon | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| codon | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| codon | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| codon | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| codon | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| codon | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| codon | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| codon | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| codon | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| codon | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| codon | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| codon | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| codon | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| codon | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.002231355069868325 | 0.005 | 0.446 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273192800403122e-05 | 0.005 | 0.005 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0022313550700142717 | 0.005 | 0.446 | PASS |
| mojo | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6273192804027193e-05 | 0.005 | 0.005 | PASS |
| mojo | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| mojo | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.3460192936465666e-05 | 0.005 | 0.011 | PASS |
| mojo | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| mojo | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.34601929456766e-05 | 0.005 | 0.011 | PASS |
| mojo | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| mojo | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.630212891051384e-05 | 0.005 | 0.005 | PASS |
| mojo | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| mojo | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6302128903990512e-05 | 0.005 | 0.005 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| mojo | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| mojo | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.98e-07 | 1e-05 | 0.060 | PASS |
| mojo | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| mojo | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| mojo | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.98e-07 | 1e-05 | 0.060 | PASS |
| mojo | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| mojo | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| mojo | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| mojo | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| mojo | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| mojo | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| mojo | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.48e-05 | 0.001 | 0.035 | PASS |
| mojo | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.36e-07 | 1e-05 | 0.014 | PASS |
| mojo | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| mojo | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| mojo | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| mojo | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| mojo | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| mojo | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| mojo | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| mojo | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| mojo | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.47e-05 | 0.001 | 0.095 | PASS |
| mojo | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.91e-06 | 1e-05 | 0.291 | PASS |
| mojo | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-05 | 0.001 | 0.013 | PASS |
| mojo | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0015785401535939661 | 0.005 | 0.316 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.627527446690479e-05 | 0.005 | 0.005 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0015785401537034974 | 0.005 | 0.316 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6275274470528857e-05 | 0.005 | 0.005 | PASS |
| cpp | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017077167656008804 | 0.005 | 0.342 | PASS |
| cpp | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.354115458116915e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017077167665660177 | 0.005 | 0.342 | PASS |
| cpp | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.354115458097725e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0017784107997407396 | 0.005 | 0.356 | PASS |
| cpp | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6286856076067543e-05 | 0.005 | 0.005 | PASS |
| cpp | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0017784107998867521 | 0.005 | 0.356 | PASS |
| cpp | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.628685607993322e-05 | 0.005 | 0.005 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| cpp | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| cpp | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| cpp | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| cpp | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| cpp | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.02e-07 | 1e-05 | 0.070 | PASS |
| cpp | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| cpp | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| cpp | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| cpp | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| cpp | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.48e-05 | 0.001 | 0.045 | PASS |
| cpp | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.79e-07 | 1e-05 | 0.018 | PASS |
| cpp | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| cpp | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| cpp | va | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| cpp | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| cpp | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| cpp | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| cpp | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 9.95e-05 | 0.001 | 0.100 | PASS |
| cpp | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 2.95e-06 | 1e-05 | 0.295 | PASS |
| cpp | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.36e-05 | 0.001 | 0.014 | PASS |
| cpp | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0011859884520131943 | 0.005 | 0.237 | PASS |
| jax | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6266660510713526e-05 | 0.005 | 0.005 | PASS |
| jax | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0011859884529263139 | 0.005 | 0.237 | PASS |
| jax | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.62666605145792e-05 | 0.005 | 0.005 | PASS |
| jax | dv01 | gpu | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0014218389932417871 | 0.005 | 0.284 | PASS |
| jax | dv01 | gpu | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 7.331989921447829e-05 | 0.005 | 0.015 | PASS |
| jax | dv01 | gpu | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001421838992517727 | 0.005 | 0.284 | PASS |
| jax | dv01 | gpu | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 7.331989920680236e-05 | 0.005 | 0.015 | PASS |
| jax | dv01 | gpu | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.001197491799469235 | 0.005 | 0.239 | PASS |
| jax | dv01 | gpu | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 4.820527823358338e-06 | 0.005 | 0.001 | PASS |
| jax | dv01 | gpu | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001197491799469235 | 0.005 | 0.239 | PASS |
| jax | dv01 | gpu | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 4.8205278333851445e-06 | 0.005 | 0.001 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.64e-07 | 1e-05 | 0.056 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| jax | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | myga | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| jax | myga | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 5.98e-07 | 1e-05 | 0.060 | PASS |
| jax | myga | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| jax | myga | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | myga | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| jax | myga | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| jax | myga | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 5.98e-07 | 1e-05 | 0.060 | PASS |
| jax | myga | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| jax | myga | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 4.33e-05 | 0.001 | 0.043 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.78e-07 | 1e-05 | 0.018 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| jax | ulsg | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | ulsg | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| jax | ulsg | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 3.50e-05 | 0.001 | 0.035 | PASS |
| jax | ulsg | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 1.37e-07 | 1e-05 | 0.014 | PASS |
| jax | ulsg | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| jax | ulsg | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | ulsg | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| jax | ulsg | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 3.50e-05 | 0.001 | 0.035 | PASS |
| jax | ulsg | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 1.37e-07 | 1e-05 | 0.014 | PASS |
| jax | ulsg | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.29e-04 | 0.001 | 0.129 | PASS |
| jax | ulsg | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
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
| jax | va | gpu | shipped | f32 | own f64 | files: timing totals | - | - | - | PASS |
| jax | va | gpu | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.04e-04 | 0.001 | 0.104 | PASS |
| jax | va | gpu | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 3.05e-06 | 1e-05 | 0.305 | PASS |
| jax | va | gpu | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.42e-05 | 0.001 | 0.014 | PASS |
| jax | va | gpu | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| jax | va | gpu | shipped | f32 | reference f64 | files: timing totals | - | - | - | PASS |
| jax | va | gpu | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.04e-04 | 0.001 | 0.104 | PASS |
| jax | va | gpu | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 3.05e-06 | 1e-05 | 0.305 | PASS |
| jax | va | gpu | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.42e-05 | 0.001 | 0.014 | PASS |
| jax | va | gpu | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |


## Every timed command

best: the best timed pass; spread: (slowest - fastest) / fastest over the timed passes; start-up: wall minus the warm-up (first) pass and every timed pass; CPU eff.: user CPU / wall / workers; peak RSS: the largest resident set of any process of the tree (wait4; recursive: the kit's measure); GPU MB: the back end's peak_device_mb, else the sampler's maximum minus the baseline (marked s); power: mean GPU power over the command (sampler). Flags: disturbed (1-minute load above 1.0 before it, or another GPU process).

| platform | form | model | book | policies | workers | prec | status | best s | passes | spread | warm-up s | start-up s | user s | sys s | CPU eff. | peak RSS MB | GPU MB | GPU W | transfer s | report s | chunk | launches | warp lane use | book order | predicted s | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| codon | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0051 | 3 | 0.4% | 0.005 | 1.20 | 2.00 | 0.21 | 1.64 | 181 | 0 | 21 | 0.0030 | 0.0002 | 128 | 4 | not measured: not reported | descending projection horizon | 0.001 | - |
| codon | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0193 | 3 | 14.0% | 0.022 | 1.86 | 2.73 | 0.23 | 1.40 | 204 | 1 | 28 | 0.0030 | 0.0002 | 128 | 4 | not measured: not reported | descending projection horizon | 0.009 | - |
| codon | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0207 | 3 | 3.0% | 0.021 | 0.35 | 1.45 | 0.12 | 3.37 | 113 | 1 | 67 | 0.0029 | 0.0010 | 1152 | 4 | not measured: not reported | descending projection horizon | 0.038 | disturbed |
| codon | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.1852 | 3 | 3.1% | 0.186 | 0.83 | 2.59 | 0.12 | 1.64 | 113 | 1 | 78 | 0.0035 | 0.0011 | 1152 | 4 | not measured: not reported | descending projection horizon | 0.676 | disturbed |
| codon | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 1.9642 | 1 | not measured: one pass | 1.964 | 2.59 | 7.46 | 0.14 | 1.14 | 118 | 6 | 68 | 0.0064 | 0.0037 | 1280 | 28 | not measured: not reported | descending projection horizon | 6.763 | disturbed |
| codon | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.6350 | 3 | 0.1% | 0.636 | 1.04 | 4.56 | 0.12 | 1.27 | 129 | 19 | 91 | 0.0120 | 0.0097 | 11648 | 13 | not measured: not reported | descending projection horizon | 1.254 | disturbed |
| codon | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0065 | 3 | 1.0% | 0.007 | 0.87 | 1.75 | 0.20 | 1.95 | 172 | 2 | 18 | 0.0051 | 0.0009 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0171 | 3 | 0.1% | 0.017 | 1.11 | 1.95 | 0.25 | 1.65 | 183 | 2 | 16 | 0.0050 | 0.0011 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.0641 | 3 | 0.7% | 0.064 | 0.42 | 1.69 | 0.14 | 2.50 | 142 | 72 | 117 | 0.0121 | 0.0003 | 100096 | 2 | not measured: not reported | descending projection horizon | 0.083 | disturbed |
| codon | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.2652 | 3 | 0.5% | 0.266 | 0.81 | 2.84 | 0.15 | 1.51 | 148 | 66 | 113 | 0.0177 | 0.0003 | 73600 | 4 | not measured: not reported | descending projection horizon | 0.253 | disturbed |
| codon | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 0.6501 | 3 | 0.6% | 0.645 | 1.55 | 5.10 | 0.28 | 1.23 | 390 | 368 | 114 | 0.0559 | 0.0003 | 262144 | 8 | not measured: not reported | descending projection horizon | 0.827 | disturbed |
| codon | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 2.6272 | 3 | 2.5% | 2.572 | 4.86 | 16.05 | 0.35 | 1.04 | 464 | 351 | 123 | 0.0717 | 0.0002 | 80000 | 26 | not measured: not reported | descending projection horizon | 2.525 | disturbed |
| codon | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0039 | 3 | 1.4% | 0.004 | 0.74 | 1.50 | 0.20 | 1.99 | 157 | 2 | 18 | 0.0039 | 0.0012 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0165 | 3 | 0.3% | 0.016 | 0.85 | 1.74 | 0.21 | 1.90 | 166 | 2 | 18 | 0.0039 | 0.0012 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.0727 | 3 | 0.2% | 0.073 | 0.45 | 1.72 | 0.15 | 2.32 | 133 | 85 | 98 | 0.0112 | 0.0007 | 100096 | 2 | not measured: not reported | descending projection horizon | 0.072 | disturbed |
| codon | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.2415 | 3 | 7.7% | 0.233 | 0.80 | 2.80 | 0.14 | 1.56 | 137 | 68 | 102 | 0.0119 | 0.0006 | 68096 | 4 | not measured: not reported | descending projection horizon | 0.228 | disturbed |
| codon | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 0.7254 | 3 | 0.1% | 0.725 | 1.63 | 5.38 | 0.24 | 1.19 | 291 | 349 | 98 | 0.0413 | 0.0006 | 262144 | 8 | not measured: not reported | descending projection horizon | 0.723 | disturbed |
| codon | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 2.3924 | 3 | 5.6% | 2.384 | 5.14 | 15.71 | 0.29 | 1.05 | 341 | 262 | 101 | 0.0531 | 0.0007 | 60416 | 34 | not measured: not reported | descending projection horizon | 2.280 | disturbed |
| codon | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0331 | 3 | 0.1% | 0.033 | 3.01 | 3.85 | 0.28 | 1.23 | 255 | 7 | 33 | 0.0069 | 0.0043 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0463 | 3 | 9.4% | 0.050 | 3.88 | 4.76 | 0.31 | 1.17 | 272 | 8 | 29 | 0.0078 | 0.0039 | 128 | 2 | not measured: not reported | descending projection horizon | 0.000 | disturbed |
| codon | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.3524 | 3 | 0.2% | 0.354 | 1.29 | 3.64 | 0.16 | 1.35 | 160 | 64 | 86 | 0.0176 | 0.0006 | 36352 | 6 | not measured: not reported | descending projection horizon | 0.343 | disturbed |
| codon | gpu | va | 100000 | 100000 | 1 | f64 | ok | 0.6846 | 3 | 5.8% | 0.684 | 1.77 | 5.46 | 0.16 | 1.20 | 173 | 66 | 94 | 0.0216 | 0.0007 | 25600 | 8 | not measured: not reported | descending projection horizon | 0.686 | disturbed |
| codon | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 3.4094 | 1 | not measured: one pass | 3.371 | 8.57 | 16.28 | 0.33 | 1.06 | 476 | 353 | 86 | 0.0722 | 0.0006 | 48640 | 42 | not measured: not reported | descending projection horizon | 3.435 | disturbed |
| codon | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 7.0466 | 1 | not measured: one pass | 7.018 | 13.54 | 28.18 | 0.55 | 1.02 | 647 | 447 | 88 | 0.0950 | 0.0007 | 29056 | 70 | not measured: not reported | descending projection horizon | 6.860 | disturbed |
| codon | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0358 | 3 | 0.4% | 0.036 | 0.04 | 0.16 | 0.02 | 0.89 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.041 | - |
| codon | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 2.9830 | 1 | not measured: one pass | 3.027 | 0.04 | 6.00 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.068 | disturbed |
| codon | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.4758 | 3 | 22.3% | 0.550 | 0.04 | 17.40 | 0.16 | 1.01 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.404 | disturbed |
| codon | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.4933 | 3 | 11.6% | 0.586 | 0.04 | 17.57 | 0.16 | 1.01 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.514 | disturbed |
| codon | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.3941 | 3 | 3.4% | 0.456 | 0.04 | 26.25 | 0.44 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.257 | disturbed |
| codon | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0011 | 3 | 66.1% | 0.002 | 0.07 | 0.01 | 0.04 | 0.18 | 77 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| codon | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0010 | 3 | 85.5% | 0.003 | 0.04 | 0.02 | 0.02 | 0.57 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| codon | loop | myga | timing | 11200 | 1 | f64 | ok | 0.6006 | 3 | 1.0% | 0.599 | 0.03 | 2.44 | 0.02 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.578 | disturbed |
| codon | loop | myga | 100000 | 100000 | 8 | f32 | ok | 1.0023 | 3 | 8.7% | 1.071 | 0.04 | 34.09 | 0.19 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.675 | disturbed |
| codon | loop | myga | 100000 | 100000 | 8 | f64 | ok | 0.9826 | 3 | 4.5% | 1.039 | 0.03 | 32.54 | 0.20 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.925 | disturbed |
| codon | loop | myga | 100000 | 100000 | 16 | f64 | ok | 0.6750 | 3 | 1.9% | 0.722 | 0.04 | 43.91 | 0.07 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.462 | disturbed |
| codon | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0010 | 3 | 58.0% | 0.002 | 0.05 | 0.02 | 0.01 | 0.41 | 77 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| codon | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0009 | 3 | 68.7% | 0.002 | 0.04 | 0.02 | 0.01 | 0.43 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| codon | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.4858 | 3 | 0.5% | 0.491 | 0.03 | 1.96 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.402 | disturbed |
| codon | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 0.9779 | 3 | 2.0% | 1.018 | 0.04 | 31.81 | 0.15 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.595 | disturbed |
| codon | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 0.9685 | 3 | 5.8% | 1.028 | 0.03 | 32.02 | 0.14 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.931 | disturbed |
| codon | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 0.6383 | 3 | 1.7% | 0.694 | 0.04 | 41.59 | 0.19 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.465 | disturbed |
| codon | loop | va | shipped | 23 | 1 | f32 | ok | 0.0038 | 3 | 130.6% | 0.007 | 0.06 | 0.04 | 0.03 | 0.43 | 77 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| codon | loop | va | shipped | 23 | 1 | f64 | ok | 0.0041 | 3 | 54.0% | 0.007 | 0.04 | 0.04 | 0.02 | 0.57 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| codon | loop | va | timing | 6647 | 1 | f64 | ok | 0.7843 | 3 | 2.5% | 0.807 | 0.04 | 3.21 | 0.02 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.535 | disturbed |
| codon | loop | va | 100000 | 100000 | 8 | f32 | ok | 2.1889 | 3 | 5.6% | 2.165 | 0.04 | 70.76 | 0.33 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.534 | disturbed |
| codon | loop | va | 100000 | 100000 | 8 | f64 | ok | 2.2101 | 3 | 4.2% | 2.197 | 0.04 | 72.17 | 0.33 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.034 | disturbed |
| codon | loop | va | 100000 | 100000 | 16 | f64 | ok | 1.5666 | 3 | 2.4% | 1.610 | 0.05 | 101.20 | 0.12 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.017 | disturbed |
| codon | recursive | dv01 | shipped |  | 1 |  | ok | 0.1173 | 1 | not measured: one pass | 0.139 | 0.53 | 0.63 | 0.13 | 0.80 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 8.6998 | 1 | not measured: one pass | 8.808 | 27.79 | 45.17 | 0.10 | 1.00 | 91 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 8.484 | disturbed |
| codon | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.4839 | 1 | not measured: one pass | 1.433 | 13.29 | 57.91 | 0.69 | 0.45 | 397 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.500 | disturbed |
| codon | recursive | myga | shipped |  | 1 |  | ok | 0.0049 | 1 | not measured: one pass | 0.008 | 0.12 | 0.07 | 0.03 | 0.50 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | myga | timing11200 | 11200 | 1 |  | ok | 3.3790 | 1 | not measured: one pass | 3.396 | 11.11 | 17.79 | 0.05 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.036 | disturbed |
| codon | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5685 | 1 | not measured: one pass | 0.585 | 5.58 | 24.71 | 0.11 | 0.46 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.583 | disturbed |
| codon | recursive | ulsg | shipped |  | 1 |  | ok | 0.0055 | 1 | not measured: one pass | 0.008 | 0.12 | 0.06 | 0.03 | 0.48 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 3.5671 | 1 | not measured: one pass | 3.607 | 11.72 | 18.71 | 0.05 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.171 | disturbed |
| codon | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.6573 | 1 | not measured: one pass | 0.644 | 6.04 | 28.75 | 0.11 | 0.49 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.615 | disturbed |
| codon | recursive | va | shipped |  | 1 |  | ok | 0.0168 | 1 | not measured: one pass | 0.023 | 0.18 | 0.13 | 0.04 | 0.59 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | va | timing6647 | 6647 | 1 |  | ok | 3.8794 | 1 | not measured: one pass | 3.881 | 12.65 | 20.25 | 0.09 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.969 | disturbed |
| codon | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.9778 | 1 | not measured: one pass | 1.046 | 6.86 | 38.18 | 0.22 | 0.54 | 135 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.669 | disturbed |
| cpp | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0049 | 3 | 15.0% | 0.005 | 1.01 | 0.77 | 0.16 | 0.75 | 204 | 0 | 51 | 0.0028 | 0.0014 | 128 | 3 | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| cpp | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0200 | 3 | 13.9% | 0.023 | 1.50 | 1.30 | 0.16 | 0.82 | 226 | 0 | 20 | 0.0042 | 0.0017 | 128 | 3 | not measured: not reported | not measured: not reported | 0.009 | disturbed |
| cpp | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0222 | 3 | 2.5% | 0.021 | 0.32 | 0.19 | 0.12 | 0.46 | 156 | 1 | 76 | 0.0031 | 0.0013 | 1152 | 3 | not measured: not reported | not measured: not reported | 0.038 | - |
| cpp | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.1427 | 3 | 0.4% | 0.148 | 0.45 | 0.77 | 0.15 | 0.75 | 156 | 1 | 63 | 0.0031 | 0.0016 | 1152 | 3 | not measured: not reported | not measured: not reported | 0.676 | - |
| cpp | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 1.8256 | 1 | not measured: one pass | 1.778 | 0.48 | 3.84 | 0.13 | 0.94 | 157 | 8 | 80 | 0.0074 | 0.0045 | 1408 | 24 | not measured: not reported | not measured: not reported | 6.763 | - |
| cpp | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.6468 | 3 | 0.1% | 0.646 | 0.35 | 2.69 | 0.12 | 0.91 | 165 | 23 | 93 | 0.0150 | 0.0110 | 12416 | 9 | not measured: not reported | not measured: not reported | 1.254 | - |
| cpp | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0071 | 3 | 1.0% | 0.008 | 0.88 | 0.66 | 0.13 | 0.72 | 198 | 2 | 51 | 0.0034 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0175 | 3 | 4.9% | 0.018 | 0.98 | 0.76 | 0.17 | 0.72 | 210 | 2 | 20 | 0.0035 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.0695 | 3 | 0.1% | 0.069 | 0.33 | 0.39 | 0.11 | 0.63 | 170 | 147 | 131 | 0.0145 | not measured: not reported | 262144 | 2 | not measured: not reported | horizon (longest first) | 0.102 | - |
| cpp | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.2684 | 3 | 0.5% | 0.269 | 0.38 | 1.17 | 0.14 | 0.81 | 177 | 60 | 90 | 0.0183 | not measured: not reported | 62720 | 4 | not measured: not reported | horizon (longest first) | 0.355 | - |
| cpp | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 0.6596 | 3 | 4.7% | 0.684 | 0.63 | 2.97 | 0.25 | 0.89 | 401 | 360 | 117 | 0.0605 | not measured: not reported | 262144 | 8 | not measured: not reported | horizon (longest first) | 1.018 | - |
| cpp | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 2.7146 | 1 | not measured: one pass | 2.710 | 0.75 | 5.68 | 0.31 | 0.92 | 474 | 336 | 121 | 0.0741 | not measured: not reported | 66048 | 32 | not measured: not reported | horizon (longest first) | 3.547 | - |
| cpp | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0050 | 3 | 12.7% | 0.005 | 0.62 | 0.36 | 0.15 | 0.56 | 185 | 2 | 48 | 0.0034 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0167 | 3 | 6.1% | 0.018 | 0.71 | 0.52 | 0.15 | 0.66 | 191 | 2 | 23 | 0.0030 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.0749 | 3 | 0.2% | 0.075 | 0.33 | 0.39 | 0.13 | 0.62 | 162 | 132 | 130 | 0.0093 | not measured: not reported | 171392 | 2 | not measured: not reported | horizon (longest first) | 0.075 | - |
| cpp | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.2104 | 3 | 0.4% | 0.210 | 0.36 | 0.98 | 0.12 | 0.82 | 169 | 61 | 111 | 0.0115 | not measured: not reported | 57856 | 4 | not measured: not reported | horizon (longest first) | 0.346 | - |
| cpp | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 0.7612 | 3 | 0.2% | 0.759 | 0.53 | 3.25 | 0.21 | 0.91 | 328 | 282 | 119 | 0.0414 | not measured: not reported | 173568 | 12 | not measured: not reported | horizon (longest first) | 0.754 | - |
| cpp | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 2.1121 | 1 | not measured: one pass | 2.090 | 0.62 | 4.53 | 0.26 | 0.94 | 382 | 253 | 121 | 0.0516 | not measured: not reported | 58368 | 36 | not measured: not reported | horizon (longest first) | 3.462 | - |
| cpp | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0384 | 3 | 4.0% | 0.038 | 4.29 | 4.11 | 0.22 | 0.92 | 298 | 7 | 34 | 0.0052 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0465 | 3 | 25.1% | 0.058 | 5.50 | 5.40 | 0.26 | 0.94 | 316 | 8 | 35 | 0.0056 | not measured: not reported | 1024 | 2 | not measured: not reported | horizon (longest first) | 0.000 | disturbed |
| cpp | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.3171 | 3 | 0.5% | 0.329 | 0.47 | 1.53 | 0.13 | 0.87 | 183 | 58 | 94 | 0.0181 | not measured: not reported | 30336 | 8 | not measured: not reported | horizon (longest first) | 0.314 | - |
| cpp | gpu | va | 100000 | 100000 | 1 | f64 | ok | 0.6387 | 3 | 0.5% | 0.621 | 0.53 | 2.79 | 0.13 | 0.91 | 197 | 64 | 114 | 0.0230 | not measured: not reported | 23680 | 10 | not measured: not reported | horizon (longest first) | 0.994 | - |
| cpp | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 2.9672 | 1 | not measured: one pass | 2.910 | 0.83 | 6.38 | 0.31 | 0.95 | 508 | 338 | 102 | 0.0736 | not measured: not reported | 40832 | 50 | not measured: not reported | horizon (longest first) | 3.137 | - |
| cpp | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 8.0798 | 1 | not measured: one pass | 7.783 | 1.10 | 16.16 | 0.52 | 0.95 | 619 | 438 | 103 | 0.1001 | not measured: not reported | 27904 | 72 | not measured: not reported | horizon (longest first) | 9.938 | - |
| cpp | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0359 | 3 | 0.5% | 0.036 | 0.01 | 0.14 | 0.01 | 0.93 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.040 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 2.8876 | 1 | not measured: one pass | 2.862 | 0.01 | 5.74 | 0.01 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.027 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.4213 | 3 | 2.5% | 0.450 | 0.01 | 12.97 | 0.01 | 0.93 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.329 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.4540 | 3 | 4.8% | 0.492 | 0.01 | 13.96 | 0.00 | 0.92 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.498 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.3481 | 3 | 0.2% | 0.347 | 0.01 | 18.21 | 0.01 | 0.81 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.249 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0009 | 3 | 18.6% | 0.001 | 0.03 | 0.01 | 0.00 | 0.30 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0008 | 3 | 4.5% | 0.001 | 0.01 | 0.01 | 0.01 | 0.34 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | timing | 11200 | 1 | f64 | ok | 0.5547 | 3 | 0.5% | 0.574 | 0.01 | 2.27 | 0.00 | 1.01 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.556 | disturbed |
| cpp | loop | myga | 100000 | 100000 | 8 | f32 | ok | 0.9248 | 3 | 3.9% | 0.912 | 0.01 | 28.55 | 0.01 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.657 | disturbed |
| cpp | loop | myga | 100000 | 100000 | 8 | f64 | ok | 0.8623 | 3 | 6.7% | 0.848 | 0.01 | 27.17 | 0.01 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.854 | disturbed |
| cpp | loop | myga | 100000 | 100000 | 16 | f64 | ok | 0.5731 | 3 | 8.2% | 0.573 | 0.01 | 37.08 | 0.01 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.427 | disturbed |
| cpp | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0005 | 3 | 23.9% | 0.001 | 0.02 | 0.00 | 0.01 | 0.13 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| cpp | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0004 | 3 | 4.8% | 0.000 | 0.01 | 0.00 | 0.00 | 0.25 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| cpp | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.3810 | 3 | 0.7% | 0.388 | 0.01 | 1.54 | 0.00 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.489 | disturbed |
| cpp | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 0.7328 | 3 | 2.2% | 0.774 | 0.01 | 22.87 | 0.01 | 0.95 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.575 | disturbed |
| cpp | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 0.7305 | 3 | 4.2% | 0.777 | 0.01 | 23.07 | 0.01 | 0.95 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.730 | disturbed |
| cpp | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 0.4948 | 3 | 0.8% | 0.493 | 0.01 | 31.46 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.365 | disturbed |
| cpp | loop | va | shipped | 23 | 1 | f32 | ok | 0.0026 | 3 | 12.2% | 0.003 | 0.04 | 0.02 | 0.02 | 0.32 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| cpp | loop | va | shipped | 23 | 1 | f64 | ok | 0.0028 | 3 | 8.5% | 0.003 | 0.03 | 0.02 | 0.02 | 0.45 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| cpp | loop | va | timing | 6647 | 1 | f64 | ok | 0.6512 | 3 | 25.6% | 0.657 | 0.02 | 2.77 | 0.01 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.918 | disturbed |
| cpp | loop | va | 100000 | 100000 | 8 | f32 | ok | 1.7357 | 3 | 3.7% | 1.700 | 0.02 | 54.24 | 0.01 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.519 | disturbed |
| cpp | loop | va | 100000 | 100000 | 8 | f64 | ok | 1.7942 | 3 | 9.3% | 1.883 | 0.02 | 56.79 | 0.03 | 0.95 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.689 | disturbed |
| cpp | loop | va | 100000 | 100000 | 16 | f64 | ok | 1.2459 | 3 | 1.0% | 1.251 | 0.02 | 79.45 | 0.03 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.845 | disturbed |
| dotnet | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0067 | 3 | 0.4% | 0.007 | 5.02 | 5.53 | 0.66 | 1.10 | 480 | 96 | 28 | 0.0133 | 0.0000 | 128 | 4 | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| dotnet | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0245 | 3 | 0.1% | 0.024 | 3.09 | 3.30 | 0.55 | 1.04 | 388 | 96 | 27 | 0.0161 | 0.0000 | 128 | 4 | not measured: not reported | not measured: not reported | 0.009 | disturbed |
| dotnet | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0169 | 3 | 0.8% | 0.017 | 2.98 | 3.33 | 0.50 | 1.09 | 385 | 97 | 78 | 0.0149 | 0.0002 | 1152 | 4 | not measured: not reported | not measured: not reported | 0.038 | disturbed |
| dotnet | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.1382 | 3 | 0.0% | 0.149 | 3.16 | 4.08 | 0.49 | 1.10 | 392 | 97 | 67 | 0.0141 | 0.0002 | 1152 | 4 | not measured: not reported | not measured: not reported | 0.676 | disturbed |
| dotnet | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 1.5217 | 1 | not measured: one pass | 1.524 | 3.26 | 6.60 | 0.52 | 1.05 | 392 | 101 | 66 | 0.0183 | 0.0014 | 1408 | 25 | not measured: not reported | not measured: not reported | 6.763 | disturbed |
| dotnet | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.3943 | 3 | 4.1% | 0.420 | 3.51 | 6.12 | 0.61 | 1.19 | 412 | 110 | 70 | 0.0264 | 0.0051 | 15872 | 10 | not measured: not reported | not measured: not reported | 1.254 | disturbed |
| dotnet | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0153 | 3 | 0.4% | 0.015 | 3.51 | 3.75 | 0.58 | 1.05 | 411 | 125 | 27 | 0.0132 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0262 | 3 | 0.1% | 0.026 | 3.84 | 4.12 | 0.56 | 1.05 | 434 | 125 | 27 | 0.0149 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.0769 | 3 | 2.8% | 0.092 | 2.70 | 3.46 | 0.44 | 1.14 | 379 | 149 | 73 | 0.0251 | not measured: not reported | 134528 | 2 | not measured: not reported | sorted by projection horizon | 0.106 | disturbed |
| dotnet | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.3289 | 3 | 0.1% | 0.370 | 2.82 | 4.50 | 0.62 | 1.08 | 370 | 156 | 74 | 0.0317 | not measured: not reported | 49024 | 6 | not measured: not reported | sorted by projection horizon | 0.319 | disturbed |
| dotnet | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 0.7611 | 3 | 0.4% | 0.771 | 3.22 | 6.76 | 0.62 | 1.08 | 636 | 376 | 83 | 0.0787 | not measured: not reported | 187776 | 12 | not measured: not reported | sorted by projection horizon | 1.058 | disturbed |
| dotnet | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 3.2183 | 1 | not measured: one pass | 3.283 | 3.32 | 10.26 | 0.74 | 1.04 | 672 | 444 | 89 | 0.0924 | not measured: not reported | 54400 | 38 | not measured: not reported | sorted by projection horizon | 3.193 | disturbed |
| dotnet | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0108 | 3 | 0.5% | 0.011 | 2.25 | 2.18 | 0.43 | 0.95 | 316 | 179 | 29 | 0.0149 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0223 | 3 | 0.3% | 0.022 | 2.30 | 2.15 | 0.44 | 0.90 | 318 | 179 | 22 | 0.0132 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.0485 | 3 | 6.8% | 0.052 | 1.88 | 1.99 | 0.32 | 0.95 | 297 | 195 | 99 | 0.0219 | not measured: not reported | 197376 | 2 | not measured: not reported | sorted by projection horizon | 0.045 | disturbed |
| dotnet | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.2330 | 3 | 0.8% | 0.252 | 2.02 | 2.95 | 0.35 | 0.99 | 289 | 200 | 85 | 0.0244 | not measured: not reported | 48384 | 6 | not measured: not reported | sorted by projection horizon | 0.233 | disturbed |
| dotnet | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 0.4518 | 3 | 4.5% | 0.471 | 2.21 | 4.08 | 0.49 | 1.00 | 480 | 357 | 72 | 0.0560 | not measured: not reported | 211328 | 10 | not measured: not reported | sorted by projection horizon | 0.449 | disturbed |
| dotnet | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 2.3154 | 3 | 2.1% | 2.347 | 2.32 | 11.40 | 0.53 | 0.98 | 474 | 406 | 104 | 0.0682 | not measured: not reported | 49280 | 42 | not measured: not reported | sorted by projection horizon | 2.329 | disturbed |
| dotnet | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0345 | 3 | 23.4% | 0.043 | 15.45 | 17.00 | 1.77 | 1.09 | 1577 | 236 | 25 | 0.0186 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0490 | 3 | 20.5% | 0.061 | 16.12 | 17.78 | 1.93 | 1.09 | 1580 | 237 | 24 | 0.0240 | not measured: not reported | 1024 | 2 | not measured: not reported | sorted by projection horizon | 0.000 | disturbed |
| dotnet | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.4036 | 3 | 2.1% | 0.427 | 11.07 | 15.19 | 1.45 | 1.19 | 1310 | 262 | 54 | 0.0538 | not measured: not reported | 41856 | 6 | not measured: not reported | sorted by projection horizon | 0.535 | disturbed |
| dotnet | gpu | va | 100000 | 100000 | 1 | f64 | ok | 0.6966 | 3 | 0.8% | 0.711 | 10.54 | 14.94 | 1.81 | 1.12 | 1478 | 274 | 59 | 0.0678 | not measured: not reported | 26112 | 8 | not measured: not reported | sorted by projection horizon | 0.757 | disturbed |
| dotnet | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 4.1748 | 1 | not measured: one pass | 4.172 | 11.46 | 21.96 | 1.68 | 1.11 | 1525 | 547 | 69 | 0.2518 | not measured: not reported | 48768 | 42 | not measured: not reported | sorted by projection horizon | 5.354 | disturbed |
| dotnet | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 7.5756 | 1 | not measured: one pass | 7.504 | 11.05 | 27.80 | 1.90 | 1.06 | 1813 | 659 | 80 | 0.3636 | not measured: not reported | 32256 | 64 | not measured: not reported | sorted by projection horizon | 7.566 | disturbed |
| dotnet | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0803 | 3 | 7.7% | 0.216 | 0.14 | 0.56 | 0.04 | 0.93 | 47 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.051 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 4.6351 | 3 | 2.3% | 4.919 | 0.14 | 19.00 | 0.04 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.703 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.6642 | 3 | 1.8% | 0.826 | 0.13 | 22.66 | 0.05 | 0.95 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.371 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.6974 | 3 | 3.3% | 0.868 | 0.13 | 23.98 | 0.08 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.799 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.4493 | 3 | 0.7% | 0.623 | 0.15 | 30.73 | 0.10 | 0.91 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.400 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0079 | 3 | 5.1% | 0.017 | 0.19 | 0.14 | 0.04 | 0.62 | 75 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0083 | 3 | 7.6% | 0.018 | 0.13 | 0.13 | 0.03 | 0.78 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | timing | 11200 | 1 | f64 | ok | 1.1146 | 3 | 0.2% | 1.280 | 0.14 | 4.75 | 0.03 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.585 | disturbed |
| dotnet | loop | myga | 100000 | 100000 | 8 | f32 | ok | 1.5578 | 3 | 2.0% | 1.759 | 0.13 | 51.60 | 0.10 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.829 | disturbed |
| dotnet | loop | myga | 100000 | 100000 | 8 | f64 | ok | 1.5698 | 3 | 3.6% | 1.784 | 0.13 | 52.44 | 0.06 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.716 | disturbed |
| dotnet | loop | myga | 100000 | 100000 | 16 | f64 | ok | 1.0477 | 3 | 0.3% | 1.257 | 0.13 | 69.40 | 0.10 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.858 | disturbed |
| dotnet | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0047 | 3 | 0.2% | 0.013 | 0.13 | 0.12 | 0.03 | 0.75 | 75 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0048 | 3 | 1.1% | 0.014 | 0.13 | 0.13 | 0.02 | 0.82 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.9551 | 3 | 0.6% | 1.113 | 0.13 | 4.10 | 0.04 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.509 | disturbed |
| dotnet | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 1.7610 | 3 | 1.4% | 1.949 | 0.13 | 57.57 | 0.08 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.926 | disturbed |
| dotnet | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 1.7485 | 3 | 3.2% | 1.902 | 0.13 | 56.95 | 0.09 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.830 | disturbed |
| dotnet | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 1.1271 | 3 | 0.1% | 1.289 | 0.13 | 73.96 | 0.08 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.915 | disturbed |
| dotnet | loop | va | shipped | 23 | 1 | f32 | ok | 0.0405 | 3 | 4.9% | 0.072 | 0.16 | 0.30 | 0.04 | 0.86 | 75 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.006 | disturbed |
| dotnet | loop | va | shipped | 23 | 1 | f64 | ok | 0.0404 | 3 | 1.9% | 0.073 | 0.14 | 0.29 | 0.04 | 0.85 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.006 | disturbed |
| dotnet | loop | va | timing | 6647 | 1 | f64 | ok | 1.6123 | 3 | 2.1% | 1.889 | 0.14 | 7.13 | 0.04 | 1.03 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.663 | disturbed |
| dotnet | loop | va | 100000 | 100000 | 8 | f32 | ok | 4.1658 | 1 | not measured: one pass | 4.774 | 0.13 | 70.91 | 0.08 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 4.244 | disturbed |
| dotnet | loop | va | 100000 | 100000 | 8 | f64 | ok | 4.1427 | 1 | not measured: one pass | 4.592 | 0.14 | 69.41 | 0.10 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 4.182 | disturbed |
| dotnet | loop | va | 100000 | 100000 | 16 | f64 | ok | 3.1617 | 3 | 6.5% | 3.569 | 0.14 | 211.29 | 0.19 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.091 | disturbed |
| dotnet | recursive | dv01 | shipped |  | 1 |  | ok | 0.7000 | 1 | not measured: one pass | 0.845 | 3.06 | 4.44 | 0.14 | 0.96 | 83 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 9.8895 | 1 | not measured: one pass | 11.983 | 20.40 | 42.18 | 0.11 | 1.00 | 100 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 9.778 | disturbed |
| dotnet | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.9582 | 1 | not measured: one pass | 2.550 | 4.20 | 66.19 | 0.60 | 0.95 | 391 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.705 | disturbed |
| dotnet | recursive | myga | shipped |  | 1 |  | ok | 0.0275 | 1 | not measured: one pass | 0.066 | 0.33 | 0.30 | 0.08 | 0.72 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | myga | timing11200 | 11200 | 1 |  | ok | 3.5814 | 1 | not measured: one pass | 5.496 | 7.36 | 16.38 | 0.09 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.009 | disturbed |
| dotnet | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.6571 | 1 | not measured: one pass | 0.961 | 1.50 | 23.53 | 0.08 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.617 | disturbed |
| dotnet | recursive | ulsg | shipped |  | 1 |  | ok | 0.0250 | 1 | not measured: one pass | 0.064 | 0.15 | 0.19 | 0.02 | 0.78 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 4.0687 | 1 | not measured: one pass | 7.122 | 8.56 | 19.69 | 0.04 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.678 | disturbed |
| dotnet | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.7077 | 1 | not measured: one pass | 1.071 | 1.69 | 26.34 | 0.17 | 0.95 | 88 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.702 | disturbed |
| dotnet | recursive | va | shipped |  | 1 |  | ok | 0.0923 | 1 | not measured: one pass | 0.144 | 0.31 | 0.47 | 0.05 | 0.86 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | va | timing6647 | 6647 | 1 |  | ok | 3.9653 | 1 | not measured: one pass | 6.111 | 8.22 | 18.14 | 0.05 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.534 | disturbed |
| dotnet | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.6939 | 1 | not measured: one pass | 1.036 | 1.60 | 25.01 | 0.20 | 0.94 | 93 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.684 | disturbed |
| incumbent | recursive | dv01 | shipped |  | 1 |  | ok | 0.1777 | 1 | not measured: one pass | 0.177 | 1.27 | 1.23 | 0.30 | 0.76 | 406 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 6.3081 | 1 | not measured: one pass | 6.304 | 13.66 | 25.61 | 0.63 | 0.97 | 624 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 5.987 | disturbed |
| incumbent | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.3606 | 1 | not measured: one pass | 1.381 | 4.24 | 43.75 | 4.79 | 0.78 | 460 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.088 | disturbed |
| incumbent | recursive | myga | shipped |  | 1 |  | ok | 0.0043 | 1 | not measured: one pass | 0.004 | 0.57 | 0.44 | 0.10 | 0.76 | 92 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | myga | timing11200 | 11200 | 1 |  | ok | 3.0697 | 1 | not measured: one pass | 3.014 | 7.11 | 13.10 | 0.13 | 0.99 | 116 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.366 | disturbed |
| incumbent | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5971 | 1 | not measured: one pass | 0.557 | 2.39 | 21.07 | 0.48 | 0.74 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.529 | disturbed |
| incumbent | recursive | ulsg | shipped |  | 1 |  | ok | 0.0040 | 1 | not measured: one pass | 0.004 | 0.56 | 0.44 | 0.09 | 0.76 | 89 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 3.3822 | 1 | not measured: one pass | 3.372 | 7.57 | 14.09 | 0.11 | 0.98 | 99 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.033 | disturbed |
| incumbent | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.6655 | 1 | not measured: one pass | 0.717 | 2.23 | 22.91 | 0.44 | 0.79 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.583 | disturbed |
| incumbent | recursive | va | shipped |  | 1 |  | ok | 0.0141 | 1 | not measured: one pass | 0.013 | 0.74 | 0.62 | 0.09 | 0.80 | 112 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | va | timing6647 | 6647 | 1 |  | ok | 3.5544 | 1 | not measured: one pass | 3.592 | 16.50 | 23.49 | 0.11 | 0.99 | 127 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.740 | disturbed |
| incumbent | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.7542 | 1 | not measured: one pass | 0.815 | 4.38 | 38.28 | 0.58 | 0.80 | 95 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.613 | disturbed |
| jax | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.3251 | 3 | 20.9% | 0.219 | 25.48 | 30.33 | 12.93 | 1.13 | 1090 | 160 | 29 | 0.0017 | 3.4654 | 128 | 1 | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| jax | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.4907 | 3 | 22.5% | 0.350 | 25.12 | 31.56 | 12.90 | 1.16 | 1071 | 144 | 35 | 0.0007 | 3.5681 | 128 | 1 | not measured: not reported | not measured: not reported | 0.009 | disturbed |
| jax | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.4725 | 3 | 7.1% | 0.529 | 30.87 | 44.47 | 14.27 | 1.35 | 1323 | 162 | 43 | 0.0018 | 3.5167 | 1152 | 1 | not measured: not reported | not measured: not reported | 0.038 | disturbed |
| jax | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 1.1516 | 3 | 8.9% | 0.973 | 33.38 | 50.19 | 13.57 | 1.32 | 1292 | 258 | 47 | 0.0030 | 3.7114 | 384 | 3 | not measured: not reported | not measured: not reported | 0.676 | disturbed |
| jax | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 8.9972 | 1 | not measured: one pass | 8.866 | 30.72 | 64.66 | 10.78 | 1.33 | 1354 | 258 | 54 | 0.0484 | 3.6689 | 384 | 28 | not measured: not reported | not measured: not reported | 6.763 | disturbed |
| jax | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 5.1243 | 3 | 8.9% | 5.579 | 37.61 | 74.82 | 16.20 | 1.26 | 1378 | 162 | 64 | 0.0408 | 3.5431 | 1408 | 25 | not measured: not reported | not measured: not reported | 1.254 | disturbed |
| jax | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0330 | 3 | 22.4% | 0.045 | 5.28 | 10.12 | 1.41 | 1.86 | 979 | 40 | 31 | 0.0353 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0679 | 3 | 24.2% | 0.101 | 6.93 | 11.21 | 1.52 | 1.54 | 1018 | 40 | 32 | 0.0346 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.2274 | 3 | 0.4% | 0.434 | 12.72 | 23.85 | 2.83 | 1.72 | 1142 | 120 | 45 | 0.0025 | not measured: not reported | 38272 | 3 | not measured: not reported | not measured: not reported | 0.227 | - |
| jax | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 6.2288 | 1 | not measured: one pass | 6.401 | 16.70 | 26.41 | 12.59 | 0.90 | 1126 | 127 | 56 | 0.0017 | not measured: not reported | 2176 | 46 | not measured: not reported | not measured: not reported | 6.500 | - |
| jax | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 2.3124 | 3 | 0.1% | 2.517 | 13.26 | 25.25 | 10.12 | 1.11 | 1565 | 324 | 71 | 0.0016 | not measured: not reported | 37888 | 27 | not measured: not reported | not measured: not reported | 2.273 | disturbed |
| jax | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0408 | 3 | 30.8% | 0.069 | 4.70 | 7.57 | 1.63 | 1.54 | 966 | 96 | 39 | 0.0632 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0666 | 3 | 24.3% | 0.094 | 4.33 | 7.31 | 1.31 | 1.57 | 964 | 96 | 30 | 0.0586 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.4288 | 3 | 0.4% | 0.681 | 9.05 | 16.08 | 3.61 | 1.46 | 995 | 98 | 56 | 0.0028 | not measured: not reported | 24704 | 5 | not measured: not reported | not measured: not reported | 0.393 | disturbed |
| jax | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 4.6284 | 1 | not measured: one pass | 4.852 | 13.59 | 21.95 | 10.06 | 0.95 | 1219 | 118 | 60 | 0.0027 | not measured: not reported | 4736 | 22 | not measured: not reported | not measured: not reported | 4.670 | disturbed |
| jax | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 3.8067 | 1 | not measured: one pass | 4.144 | 9.28 | 17.29 | 7.98 | 1.00 | 1337 | 256 | 76 | 0.0027 | not measured: not reported | 24960 | 41 | not measured: not reported | not measured: not reported | 3.932 | disturbed |
| jax | gpu | va | shipped | 23 | 1 | f32 | ok | 0.1319 | 3 | 11.1% | 0.353 | 14.82 | 30.95 | 3.83 | 1.99 | 1520 | 82 | 27 | 0.0861 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | va | shipped | 23 | 1 | f64 | ok | 0.1718 | 3 | 6.4% | 0.504 | 15.12 | 31.24 | 3.58 | 1.93 | 1520 | 98 | 28 | 0.0964 | not measured: not reported | 128 | 1 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| jax | gpu | va | 100000 | 100000 | 1 | f32 | ok | 1.7537 | 3 | 0.2% | 2.047 | 40.24 | 84.63 | 12.03 | 1.78 | 1644 | 128 | 40 | 0.0016 | not measured: not reported | 11264 | 9 | not measured: not reported | not measured: not reported | 1.772 | disturbed |
| jax | gpu | va | 100000 | 100000 | 1 | f64 | ok | 7.7565 | 1 | not measured: one pass | 8.085 | 44.58 | 89.45 | 20.11 | 1.48 | 1775 | 142 | 45 | 0.0041 | not measured: not reported | 4992 | 21 | not measured: not reported | not measured: not reported | 7.458 | disturbed |
| jax | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 17.7149 | 1 | not measured: one pass | 17.682 | 40.28 | 90.11 | 36.02 | 1.19 | 2040 | 402 | 66 | 0.0036 | not measured: not reported | 11520 | 87 | not measured: not reported | not measured: not reported | 17.722 | disturbed |
| jax | loop | dv01 | shipped | 14 | 1 | f64 | ok | 1.9337 | 3 | 1.4% | 1.934 | 17.71 | 25.80 | 0.84 | 1.01 | 1081 | 4 | n/a | n/a | 0.4216 | 128 | 1 | n/a | not measured: not reported | 0.215 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 17.7569 | 1 | not measured: one pass | 17.902 | 16.11 | 52.12 | 0.81 | 1.01 | 1084 | 4 | n/a | n/a | 0.4053 | 128 | 9 | n/a | not measured: not reported | 16.089 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 3.7606 | 3 | 4.3% | 4.124 | 13.56 | 94.03 | 0.99 | 0.40 | 955 | 3 | n/a | n/a | 0.3969 | 1024 | 2 | n/a | not measured: not reported | 2.271 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 4.9993 | 1 | not measured: one pass | 5.217 | 12.94 | 68.86 | 0.98 | 0.37 | 955 | 5 | n/a | n/a | 0.4178 | 1024 | 2 | n/a | not measured: not reported | 3.062 | disturbed |
| jax | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 3.3539 | 3 | 4.4% | 3.421 | 13.63 | 132.40 | 1.90 | 0.30 | 972 | 5 | n/a | n/a | 0.4059 | 2048 | 1 | n/a | not measured: not reported | 1.531 | disturbed |
| jax | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0500 | 3 | 22.6% | 0.058 | 11.77 | 9.97 | 1.38 | 0.83 | 946 | 26 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.004 | disturbed |
| jax | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0407 | 3 | 29.0% | 0.057 | 8.62 | 8.09 | 0.64 | 0.92 | 893 | 26 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.003 | disturbed |
| jax | loop | myga | timing | 11200 | 1 | f64 | ok | 2.1659 | 3 | 0.6% | 2.182 | 5.95 | 14.13 | 0.43 | 0.96 | 846 | 4 | n/a | n/a | not measured: not reported | 512 | 22 | n/a | not measured: not reported | 2.561 | disturbed |
| jax | loop | myga | 25000 | 25000 | 8 | f32 | ok | 1.0843 | 3 | 7.0% | 1.134 | 9.50 | 37.96 | 1.11 | 0.34 | 895 | 7 | n/a | n/a | not measured: not reported | 4096 | 7 | n/a | not measured: not reported | 0.802 | disturbed |
| jax | loop | myga | 25000 | 25000 | 8 | f64 | ok | 0.8821 | 3 | 10.1% | 0.904 | 6.11 | 29.45 | 0.98 | 0.38 | 827 | 9 | n/a | n/a | not measured: not reported | 4096 | 7 | n/a | not measured: not reported | 0.834 | disturbed |
| jax | loop | myga | 100000 | 100000 | 16 | f64 | ok | 2.7816 | 3 | 3.2% | 2.919 | 6.66 | 122.88 | 7.15 | 0.43 | 1223 | 32 | n/a | n/a | not measured: not reported | 8192 | 13 | n/a | not measured: not reported | 1.667 | disturbed |
| jax | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0698 | 3 | 24.1% | 0.095 | 8.52 | 7.96 | 0.77 | 0.90 | 886 | 43 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.002 | disturbed |
| jax | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0634 | 3 | 35.1% | 0.092 | 7.08 | 6.60 | 0.81 | 0.89 | 845 | 43 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.003 | disturbed |
| jax | loop | ulsg | timing | 9000 | 1 | f64 | ok | 1.7422 | 3 | 1.8% | 1.754 | 8.29 | 14.90 | 0.34 | 0.97 | 789 | 3 | n/a | n/a | not measured: not reported | 512 | 18 | n/a | not measured: not reported | 2.914 | disturbed |
| jax | loop | ulsg | 25000 | 25000 | 8 | f32 | ok | 0.9491 | 3 | 3.3% | 1.008 | 7.41 | 32.63 | 0.93 | 0.36 | 844 | 6 | n/a | n/a | not measured: not reported | 4096 | 7 | n/a | not measured: not reported | 0.832 | disturbed |
| jax | loop | ulsg | 25000 | 25000 | 8 | f64 | ok | 0.9845 | 3 | 0.1% | 0.936 | 5.93 | 31.23 | 1.00 | 0.40 | 813 | 7 | n/a | n/a | not measured: not reported | 4096 | 7 | n/a | not measured: not reported | 0.834 | disturbed |
| jax | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 3.0801 | 3 | 10.2% | 3.127 | 6.28 | 140.65 | 7.22 | 0.46 | 1125 | 24 | n/a | n/a | not measured: not reported | 8192 | 13 | n/a | not measured: not reported | 1.669 | disturbed |
| jax | loop | va | shipped | 23 | 1 | f32 | ok | 0.2146 | 3 | 11.3% | 0.238 | 44.05 | 43.20 | 1.71 | 0.96 | 1550 | 78 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.022 | disturbed |
| jax | loop | va | shipped | 23 | 1 | f64 | ok | 0.1975 | 3 | 15.3% | 0.243 | 34.30 | 33.35 | 1.75 | 0.95 | 1420 | 79 | n/a | n/a | not measured: not reported | 128 | 1 | n/a | not measured: not reported | 0.032 | disturbed |
| jax | loop | va | timing | 6647 | 1 | f64 | ok | 5.0499 | 1 | not measured: one pass | 5.072 | 24.98 | 33.76 | 1.25 | 0.96 | 1268 | 8 | n/a | n/a | not measured: not reported | 512 | 13 | n/a | not measured: not reported | 9.132 | disturbed |
| jax | loop | va | timing | 6647 | 8 | f32 | ok | 1.1200 | 3 | 14.3% | 1.138 | 40.37 | 80.50 | 1.46 | 0.22 | 1349 | 5 | n/a | n/a | not measured: not reported | 4096 | 2 | n/a | not measured: not reported | 1.069 | disturbed |
| jax | loop | va | timing | 6647 | 8 | f64 | ok | 1.1585 | 3 | 8.9% | 1.232 | 28.36 | 69.19 | 1.14 | 0.26 | 1155 | 8 | n/a | n/a | not measured: not reported | 4096 | 2 | n/a | not measured: not reported | 0.871 | disturbed |
| jax | loop | va | 25000 | 25000 | 16 | f64 | ok | 3.7379 | 3 | 1.9% | 3.737 | 30.93 | 250.56 | 3.34 | 0.34 | 1370 | 17 | n/a | n/a | not measured: not reported | 8192 | 4 | n/a | not measured: not reported | 1.637 | disturbed |
| julia | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0257 | 3 | 0.0% | 0.029 | 16.21 | 15.63 | 1.11 | 0.96 | 1564 | 32 | 22 | 1.2662 | 0.2586 | 128 | 3 | not measured: not reported | book | 0.001 | - |
| julia | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0211 | 3 | 0.6% | 0.094 | 16.22 | 15.55 | 1.26 | 0.95 | 1545 | 32 | 23 | 1.2449 | 0.2487 | 128 | 3 | not measured: not reported | book | 0.009 | - |
| julia | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0151 | 3 | 320.3% | 0.067 | 16.67 | 16.07 | 1.28 | 0.95 | 1551 | 32 | 31 | 1.2259 | 0.2654 | 896 | 6 | not measured: not reported | horizon | 0.038 | disturbed |
| julia | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.1627 | 3 | 0.1% | 0.167 | 17.53 | 17.35 | 1.17 | 0.95 | 1546 | 32 | 36 | 1.2736 | 0.2902 | 512 | 9 | not measured: not reported | horizon | 0.676 | disturbed |
| julia | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 1.7052 | 1 | not measured: one pass | 1.705 | 17.11 | 19.94 | 1.21 | 0.97 | 1563 | 32 | 40 | 1.2250 | 0.2805 | 640 | 51 | not measured: not reported | horizon | 6.763 | disturbed |
| julia | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.3925 | 3 | 0.0% | 0.637 | 17.22 | 18.28 | 1.22 | 0.96 | 1573 | 32 | 36 | 1.2459 | 0.2898 | 896 | 120 | not measured: not reported | horizon | 1.254 | disturbed |
| julia | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0081 | 3 | 2.5% | 0.224 | 15.04 | 14.51 | 1.23 | 0.95 | 1558 | 32 | 23 | 1.4114 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0190 | 3 | 2.9% | 0.231 | 15.39 | 14.79 | 1.26 | 0.94 | 1543 | 32 | 24 | 1.3766 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.0544 | 3 | 13.7% | 0.072 | 17.54 | 17.04 | 1.33 | 0.96 | 1553 | 128 | 34 | 1.3139 | not measured: not reported | 9600 | 22 | not measured: not reported | horizon | 0.069 | disturbed |
| julia | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.2548 | 3 | 0.1% | 0.435 | 17.54 | 17.72 | 1.56 | 0.95 | 1567 | 128 | 41 | 1.3040 | not measured: not reported | 10240 | 20 | not measured: not reported | horizon | 0.271 | disturbed |
| julia | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 0.5369 | 3 | 0.1% | 0.622 | 34.86 | 35.13 | 1.81 | 0.95 | 1895 | 448 | 29 | 1.3516 | not measured: not reported | 9472 | 212 | not measured: not reported | horizon | 0.693 | disturbed |
| julia | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 3.0882 | 3 | 0.2% | 3.163 | 34.78 | 45.30 | 2.27 | 0.96 | 1912 | 576 | 42 | 1.3820 | not measured: not reported | 7808 | 258 | not measured: not reported | horizon | 2.713 | disturbed |
| julia | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0083 | 3 | 7.8% | 0.231 | 13.67 | 13.30 | 1.18 | 0.96 | 1545 | 32 | 22 | 1.3302 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0205 | 3 | 0.2% | 0.240 | 14.59 | 14.14 | 1.25 | 0.95 | 1546 | 32 | 24 | 1.4403 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.0497 | 3 | 9.4% | 0.061 | 15.84 | 15.29 | 1.16 | 0.95 | 1548 | 128 | 36 | 1.3081 | not measured: not reported | 9728 | 22 | not measured: not reported | horizon | 0.045 | disturbed |
| julia | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.2122 | 3 | 0.5% | 0.258 | 15.92 | 16.03 | 1.26 | 0.95 | 1538 | 192 | 33 | 1.2920 | not measured: not reported | 10240 | 20 | not measured: not reported | horizon | 0.221 | disturbed |
| julia | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 0.4386 | 3 | 0.8% | 0.486 | 30.48 | 31.11 | 1.64 | 0.96 | 1762 | 448 | 28 | 1.3102 | not measured: not reported | 9728 | 206 | not measured: not reported | horizon | 0.453 | disturbed |
| julia | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 2.1077 | 3 | 1.3% | 2.107 | 30.32 | 37.65 | 1.65 | 0.97 | 1816 | 608 | 43 | 1.3352 | not measured: not reported | 9984 | 202 | not measured: not reported | horizon | 2.208 | disturbed |
| julia | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0370 | 3 | 2.4% | 0.427 | 20.84 | 20.62 | 1.29 | 0.96 | 1644 | 32 | 21 | 1.3707 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0575 | 3 | 77.1% | 0.478 | 21.35 | 21.18 | 1.36 | 0.96 | 1639 | 44 | 22 | 1.3400 | not measured: not reported | 128 | 2 | not measured: not reported | book | 0.000 | disturbed |
| julia | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.4059 | 3 | 0.1% | 0.456 | 24.87 | 25.54 | 1.54 | 0.96 | 1671 | 320 | 34 | 1.3098 | not measured: not reported | 4992 | 42 | not measured: not reported | horizon | 0.386 | disturbed |
| julia | gpu | va | 100000 | 100000 | 1 | f64 | ok | 1.1653 | 3 | 0.4% | 1.200 | 25.03 | 28.57 | 1.65 | 0.96 | 1737 | 448 | 37 | 1.3203 | not measured: not reported | 3712 | 54 | not measured: not reported | horizon | 1.041 | disturbed |
| julia | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 4.0620 | 1 | not measured: one pass | 4.050 | 46.17 | 52.41 | 2.38 | 0.97 | 2050 | 1024 | 32 | 1.4226 | not measured: not reported | 5760 | 348 | not measured: not reported | horizon | 3.859 | disturbed |
| julia | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 10.3731 | 1 | not measured: one pass | 10.296 | 47.22 | 65.72 | 2.56 | 0.97 | 2134 | 1472 | 42 | 1.4889 | not measured: not reported | 4480 | 448 | not measured: not reported | horizon | 10.411 | disturbed |
| julia | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0375 | 3 | 5.5% | 3.335 | 3.77 | 7.43 | 0.36 | 1.03 | 537 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.049 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 3.2032 | 1 | not measured: one pass | 6.828 | 4.03 | 14.17 | 0.39 | 1.01 | 534 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.638 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.4111 | 3 | 3.0% | 3.620 | 3.82 | 24.85 | 0.52 | 0.36 | 553 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.639 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.4869 | 3 | 3.8% | 3.756 | 3.81 | 28.18 | 0.46 | 0.39 | 548 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.552 | disturbed |
| julia | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.3300 | 3 | 7.4% | 3.821 | 3.84 | 42.22 | 0.49 | 0.30 | 559 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.276 | disturbed |
| julia | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0012 | 3 | 1832.5% | 4.564 | 4.10 | 8.14 | 0.85 | 0.94 | 623 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0012 | 3 | 4.3% | 4.349 | 3.40 | 7.86 | 0.42 | 1.01 | 592 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | myga | timing | 11200 | 1 | f64 | ok | 0.7441 | 3 | 4.3% | 5.650 | 3.59 | 11.66 | 0.46 | 1.01 | 592 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.740 | disturbed |
| julia | loop | myga | 100000 | 100000 | 8 | f32 | ok | 0.9489 | 3 | 3.6% | 5.536 | 5.10 | 40.83 | 0.56 | 0.38 | 600 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.005 | disturbed |
| julia | loop | myga | 100000 | 100000 | 8 | f64 | ok | 1.1195 | 3 | 6.8% | 5.981 | 4.85 | 45.84 | 0.42 | 0.40 | 582 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.146 | disturbed |
| julia | loop | myga | 100000 | 100000 | 16 | f64 | ok | 0.7769 | 3 | 4.8% | 5.347 | 5.15 | 60.31 | 0.60 | 0.29 | 588 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.573 | disturbed |
| julia | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0007 | 3 | 8.5% | 1.817 | 3.54 | 5.60 | 0.26 | 1.04 | 452 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0009 | 3 | 57.2% | 1.763 | 3.58 | 5.62 | 0.27 | 1.05 | 449 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| julia | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.5778 | 3 | 1.0% | 2.521 | 3.70 | 8.18 | 0.31 | 1.03 | 450 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.644 | disturbed |
| julia | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 0.9598 | 3 | 4.5% | 2.787 | 4.80 | 37.66 | 0.32 | 0.45 | 422 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.472 | disturbed |
| julia | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 1.0439 | 3 | 2.9% | 2.662 | 4.74 | 39.65 | 0.35 | 0.47 | 437 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.107 | disturbed |
| julia | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 0.7047 | 3 | 3.1% | 2.426 | 4.85 | 50.78 | 0.46 | 0.34 | 438 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.553 | disturbed |
| julia | loop | va | shipped | 23 | 1 | f32 | ok | 0.0048 | 3 | 3.1% | 31.074 | 3.95 | 33.88 | 1.67 | 0.97 | 1669 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| julia | loop | va | shipped | 23 | 1 | f64 | ok | 0.0047 | 3 | 4.7% | 29.528 | 3.82 | 32.45 | 1.46 | 0.97 | 1629 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| julia | loop | va | timing | 6647 | 1 | f64 | ok | 1.0141 | 3 | 0.6% | 32.795 | 4.18 | 38.95 | 1.66 | 0.97 | 1640 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.805 | disturbed |
| julia | loop | va | 100000 | 100000 | 8 | f32 | ok | 2.3888 | 3 | 5.8% | 34.575 | 5.87 | 116.39 | 1.77 | 0.30 | 1495 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.936 | disturbed |
| julia | loop | va | 100000 | 100000 | 8 | f64 | ok | 2.6279 | 3 | 2.9% | 33.678 | 5.81 | 121.35 | 1.74 | 0.32 | 1670 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.630 | disturbed |
| julia | loop | va | 100000 | 100000 | 16 | f64 | ok | 1.9788 | 3 | 5.2% | 32.130 | 5.67 | 165.94 | 1.91 | 0.24 | 1665 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.315 | disturbed |
| julia | recursive | dv01 | shipped |  | 1 |  | ok | 0.1935 | 1 | not measured: one pass | 0.204 | 0.80 | 0.99 | 0.15 | 0.83 | 306 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 13.8088 | 1 | not measured: one pass | 13.842 | 28.48 | 55.92 | 0.18 | 1.00 | 328 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 11.409 | disturbed |
| julia | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 2.5754 | 1 | not measured: one pass | 2.627 | 5.90 | 79.68 | 0.72 | 0.90 | 498 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.381 | disturbed |
| julia | recursive | myga | shipped |  | 1 |  | ok | 0.0055 | 1 | not measured: one pass | 0.006 | 0.34 | 0.19 | 0.13 | 0.55 | 255 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | myga | timing11200 | 11200 | 1 |  | ok | 3.9121 | 1 | not measured: one pass | 4.024 | 8.41 | 16.20 | 0.15 | 0.99 | 259 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.262 | disturbed |
| julia | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.7964 | 1 | not measured: one pass | 0.743 | 2.04 | 22.96 | 0.20 | 0.80 | 286 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.674 | disturbed |
| julia | recursive | ulsg | shipped |  | 1 |  | ok | 0.0061 | 1 | not measured: one pass | 0.006 | 0.36 | 0.22 | 0.12 | 0.58 | 262 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 4.4160 | 1 | not measured: one pass | 4.523 | 9.29 | 17.98 | 0.13 | 0.99 | 289 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.887 | disturbed |
| julia | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.7292 | 1 | not measured: one pass | 0.798 | 1.99 | 23.90 | 0.26 | 0.85 | 302 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.761 | disturbed |
| julia | recursive | va | shipped |  | 1 |  | ok | 0.0553 | 1 | not measured: one pass | 0.055 | 0.46 | 0.39 | 0.14 | 0.68 | 283 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | va | timing6647 | 6647 | 1 |  | ok | 4.3287 | 1 | not measured: one pass | 4.460 | 9.18 | 17.75 | 0.15 | 0.99 | 278 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.746 | disturbed |
| julia | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.8306 | 1 | not measured: one pass | 0.925 | 2.22 | 26.25 | 0.26 | 0.83 | 299 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.746 | disturbed |
| mojo | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0066 | 3 | 0.4% | 0.007 | 1.48 | 0.99 | 0.19 | 0.66 | 214 | 0 | 12 | 0.0100 | 0.0121 | 128 | 3 | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| mojo | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0257 | 3 | 17.4% | 0.030 | 1.77 | 1.32 | 0.26 | 0.70 | 223 | 0 | 21 | 0.0097 | 0.0118 | 128 | 3 | not measured: not reported | not measured: not reported | 0.009 | disturbed |
| mojo | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0280 | 3 | 4.0% | 0.028 | 0.36 | 0.20 | 0.14 | 0.41 | 137 | 2 | 65 | 0.0093 | 0.0018 | 1152 | 3 | not measured: not reported | not measured: not reported | 0.038 | disturbed |
| mojo | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.2709 | 3 | 46.3% | 0.269 | 0.61 | 1.55 | 0.14 | 0.84 | 138 | 2 | 71 | 0.0104 | 0.0016 | 896 | 6 | not measured: not reported | not measured: not reported | 0.676 | disturbed |
| mojo | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 3.3415 | 1 | not measured: one pass | 3.576 | 0.68 | 7.24 | 0.16 | 0.95 | 154 | 16 | 64 | 0.0108 | 0.0057 | 768 | 42 | not measured: not reported | not measured: not reported | 6.763 | disturbed |
| mojo | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.9090 | 3 | 0.2% | 0.910 | 0.42 | 3.69 | 0.19 | 0.91 | 200 | 51 | 95 | 0.0131 | 0.0175 | 9728 | 12 | not measured: not reported | not measured: not reported | 1.254 | disturbed |
| mojo | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0078 | 3 | 1.4% | 0.008 | 1.16 | 0.69 | 0.21 | 0.57 | 204 | 2 | 14 | 0.0105 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| mojo | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0207 | 3 | 0.4% | 0.029 | 1.38 | 0.92 | 0.21 | 0.63 | 214 | 2 | 17 | 0.0121 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | - |
| mojo | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.1122 | 3 | 0.4% | 0.111 | 0.37 | 0.53 | 0.15 | 0.64 | 160 | 150 | 91 | 0.0127 | not measured: not reported | 205824 | 2 | not measured: not reported | not measured: not reported | 0.113 | disturbed |
| mojo | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.4174 | 3 | 1.3% | 0.399 | 0.44 | 1.73 | 0.18 | 0.82 | 167 | 157 | 101 | 0.0142 | not measured: not reported | 43136 | 6 | not measured: not reported | not measured: not reported | 0.377 | disturbed |
| mojo | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 1.1666 | 3 | 0.5% | 1.142 | 0.68 | 4.85 | 0.34 | 0.91 | 394 | 383 | 96 | 0.0495 | not measured: not reported | 220416 | 10 | not measured: not reported | not measured: not reported | 1.129 | disturbed |
| mojo | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 4.4070 | 1 | not measured: one pass | 4.331 | 0.94 | 9.02 | 0.58 | 0.93 | 462 | 452 | 95 | 0.0668 | not measured: not reported | 44800 | 46 | not measured: not reported | not measured: not reported | 3.768 | disturbed |
| mojo | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0058 | 3 | 0.5% | 0.010 | 0.37 | 0.08 | 0.15 | 0.19 | 136 | 2 | 14 | 0.0111 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| mojo | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0188 | 3 | 0.2% | 0.026 | 0.35 | 0.14 | 0.14 | 0.32 | 136 | 2 | 10 | 0.0111 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| mojo | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.1063 | 3 | 4.9% | 0.111 | 0.38 | 0.54 | 0.13 | 0.66 | 152 | 196 | 81 | 0.0119 | not measured: not reported | 115328 | 2 | not measured: not reported | not measured: not reported | 0.105 | disturbed |
| mojo | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.3517 | 3 | 11.1% | 0.347 | 0.46 | 1.59 | 0.17 | 0.82 | 158 | 201 | 85 | 0.0137 | not measured: not reported | 33408 | 6 | not measured: not reported | not measured: not reported | 0.283 | disturbed |
| mojo | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 1.0645 | 3 | 0.9% | 1.060 | 0.57 | 4.51 | 0.29 | 0.93 | 321 | 364 | 92 | 0.0349 | not measured: not reported | 114304 | 18 | not measured: not reported | not measured: not reported | 1.048 | disturbed |
| mojo | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 4.3219 | 3 | 0.8% | 4.009 | 0.68 | 17.06 | 0.36 | 0.96 | 371 | 414 | 83 | 0.0439 | not measured: not reported | 36352 | 56 | not measured: not reported | not measured: not reported | 2.833 | disturbed |
| mojo | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0280 | 3 | 25.3% | 0.043 | 4.10 | 3.75 | 0.24 | 0.88 | 294 | 7 | 28 | 0.0126 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| mojo | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0455 | 3 | 24.8% | 0.070 | 4.18 | 3.81 | 0.25 | 0.87 | 310 | 8 | 26 | 0.0134 | not measured: not reported | 128 | 2 | not measured: not reported | not measured: not reported | 0.000 | disturbed |
| mojo | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.3411 | 3 | 4.9% | 0.357 | 0.46 | 1.56 | 0.17 | 0.83 | 174 | 263 | 80 | 0.0146 | not measured: not reported | 29824 | 8 | not measured: not reported | not measured: not reported | 0.329 | disturbed |
| mojo | gpu | va | 100000 | 100000 | 1 | f64 | ok | 0.7827 | 3 | 6.4% | 0.668 | 0.55 | 3.30 | 0.19 | 0.90 | 187 | 275 | 85 | 0.0165 | not measured: not reported | 19584 | 12 | not measured: not reported | not measured: not reported | 0.812 | disturbed |
| mojo | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 3.8849 | 1 | not measured: one pass | 3.777 | 0.79 | 8.02 | 0.41 | 0.95 | 468 | 555 | 85 | 0.0631 | not measured: not reported | 40448 | 50 | not measured: not reported | not measured: not reported | 3.292 | disturbed |
| mojo | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 10.0303 | 1 | not measured: one pass | 10.035 | 1.12 | 20.29 | 0.60 | 0.96 | 580 | 667 | 77 | 0.0825 | not measured: not reported | 21888 | 92 | not measured: not reported | not measured: not reported | 8.121 | disturbed |
| mojo | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0409 | 3 | 0.8% | 0.041 | 0.08 | 0.18 | 0.03 | 0.71 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.046 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 3.3385 | 1 | not measured: one pass | 3.321 | 0.08 | 6.70 | 0.04 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.472 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.5115 | 3 | 15.4% | 0.550 | 0.04 | 15.82 | 0.04 | 0.89 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.417 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.5821 | 3 | 4.0% | 0.638 | 0.04 | 17.69 | 0.07 | 0.90 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.576 | disturbed |
| mojo | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.4191 | 3 | 1.4% | 0.420 | 0.04 | 21.85 | 0.08 | 0.79 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.288 | disturbed |
| mojo | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0010 | 3 | 6.6% | 0.002 | 0.10 | 0.03 | 0.03 | 0.28 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| mojo | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0009 | 3 | 6.5% | 0.002 | 0.08 | 0.02 | 0.02 | 0.29 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| mojo | loop | myga | timing | 11200 | 1 | f64 | ok | 0.7041 | 3 | 2.4% | 0.709 | 0.08 | 2.86 | 0.02 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.601 | disturbed |
| mojo | loop | myga | 100000 | 100000 | 8 | f32 | ok | 0.9886 | 3 | 6.7% | 1.010 | 0.03 | 31.07 | 0.06 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.751 | disturbed |
| mojo | loop | myga | 100000 | 100000 | 8 | f64 | ok | 1.0565 | 3 | 5.9% | 1.093 | 0.04 | 32.91 | 0.06 | 0.93 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.084 | disturbed |
| mojo | loop | myga | 100000 | 100000 | 16 | f64 | ok | 0.7414 | 3 | 6.1% | 0.713 | 0.04 | 44.86 | 0.09 | 0.93 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.542 | disturbed |
| mojo | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0005 | 3 | 5.5% | 0.002 | 0.09 | 0.01 | 0.04 | 0.16 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| mojo | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0005 | 3 | 2.5% | 0.002 | 0.07 | 0.01 | 0.04 | 0.17 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| mojo | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.4691 | 3 | 1.2% | 0.476 | 0.08 | 1.90 | 0.02 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.407 | disturbed |
| mojo | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 0.8712 | 3 | 5.1% | 0.907 | 0.04 | 27.63 | 0.04 | 0.95 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.640 | disturbed |
| mojo | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 0.8923 | 3 | 1.2% | 0.944 | 0.04 | 27.35 | 0.04 | 0.93 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.899 | disturbed |
| mojo | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 0.5971 | 3 | 5.9% | 0.596 | 0.04 | 37.13 | 0.12 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.449 | disturbed |
| mojo | loop | va | shipped | 23 | 1 | f32 | ok | 0.0031 | 3 | 11.6% | 0.007 | 0.10 | 0.04 | 0.03 | 0.37 | 78 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| mojo | loop | va | shipped | 23 | 1 | f64 | ok | 0.0032 | 3 | 22.4% | 0.007 | 0.08 | 0.03 | 0.04 | 0.34 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.002 | disturbed |
| mojo | loop | va | timing | 6647 | 1 | f64 | ok | 0.8081 | 3 | 0.5% | 0.814 | 0.09 | 3.27 | 0.04 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.688 | disturbed |
| mojo | loop | va | 100000 | 100000 | 8 | f32 | ok | 2.2350 | 3 | 2.9% | 2.216 | 0.04 | 67.92 | 0.05 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.803 | disturbed |
| mojo | loop | va | 100000 | 100000 | 8 | f64 | ok | 2.3362 | 3 | 6.8% | 2.328 | 0.04 | 71.97 | 0.06 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.096 | disturbed |
| mojo | loop | va | 100000 | 100000 | 16 | f64 | ok | 1.6986 | 3 | 2.9% | 1.716 | 0.04 | 107.25 | 0.11 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.048 | disturbed |
| mojo | recursive | dv01 | shipped |  | 1 |  | ok | 0.3185 | 1 | not measured: one pass | 0.363 | 1.18 | 1.71 | 0.08 | 0.92 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | - |
| mojo | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 24.6755 | 1 | not measured: one pass | 25.337 | 49.65 | 99.45 | 0.09 | 1.00 | 105 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 19.093 | disturbed |
| mojo | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 4.4807 | 1 | not measured: one pass | 4.697 | 9.33 | 138.43 | 1.77 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 4.254 | disturbed |
| mojo | recursive | myga | shipped |  | 1 |  | ok | 0.0086 | 1 | not measured: one pass | 0.010 | 0.12 | 0.06 | 0.02 | 0.48 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | myga | timing11200 | 11200 | 1 |  | ok | 6.8671 | 1 | not measured: one pass | 6.939 | 14.02 | 27.75 | 0.04 | 1.00 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 5.448 | disturbed |
| mojo | recursive | myga | timing11200 | 11200 | 8 |  | ok | 1.3118 | 1 | not measured: one pass | 1.379 | 3.10 | 38.52 | 0.38 | 0.83 | 140 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.184 | disturbed |
| mojo | recursive | ulsg | shipped |  | 1 |  | ok | 0.0071 | 1 | not measured: one pass | 0.010 | 0.10 | 0.05 | 0.02 | 0.48 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 6.8651 | 1 | not measured: one pass | 7.056 | 14.16 | 28.00 | 0.04 | 1.00 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 6.021 | disturbed |
| mojo | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 1.3766 | 1 | not measured: one pass | 1.442 | 3.06 | 40.52 | 0.51 | 0.86 | 192 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.184 | disturbed |
| mojo | recursive | va | shipped |  | 1 |  | ok | 0.0226 | 1 | not measured: one pass | 0.028 | 0.15 | 0.13 | 0.02 | 0.63 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | va | timing6647 | 6647 | 1 |  | ok | 6.5255 | 1 | not measured: one pass | 6.793 | 13.25 | 26.50 | 0.05 | 1.00 | 54 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 6.801 | disturbed |
| mojo | recursive | va | timing6647 | 6647 | 8 |  | ok | 1.3272 | 1 | not measured: one pass | 1.417 | 3.03 | 39.66 | 0.83 | 0.86 | 250 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.125 | disturbed |
| rust | gpu | dv01 | shipped | 14 | 1 | f32 | ok | 0.0053 | 3 | 0.5% | 0.005 | 1.39 | 0.95 | 0.22 | 0.68 | 180 | 34 | 17 | 0.0202 | 0.0003 | 128 | 3 | not measured: not reported | not measured: not reported | 0.001 | disturbed,implicit build |
| rust | gpu | dv01 | shipped | 14 | 1 | f64 | ok | 0.0231 | 3 | 1.3% | 0.023 | 1.46 | 1.08 | 0.22 | 0.70 | 186 | 34 | 19 | 0.0196 | 0.0003 | 128 | 3 | not measured: not reported | not measured: not reported | 0.009 | disturbed,implicit build |
| rust | gpu | dv01 | twins1050 | 1050 | 1 | f32 | ok | 0.0255 | 3 | 1.1% | 0.026 | 0.35 | 0.20 | 0.15 | 0.43 | 136 | 34 | 101 | 0.0202 | 0.0005 | 9728 | 3 | not measured: not reported | not measured: not reported | 0.038 | disturbed,implicit build |
| rust | gpu | dv01 | twins1050 | 1050 | 1 | f64 | ok | 0.1385 | 3 | 6.3% | 0.129 | 0.53 | 0.84 | 0.12 | 0.78 | 137 | 34 | 107 | 0.0195 | 0.0006 | 2048 | 3 | not measured: not reported | not measured: not reported | 0.676 | disturbed,implicit build |
| rust | gpu | dv01 | 10500 | 10500 | 1 | f64 | ok | 1.5232 | 1 | not measured: one pass | 1.507 | 0.61 | 3.36 | 0.15 | 0.92 | 145 | 34 | 91 | 0.0234 | 0.0026 | 1664 | 21 | not measured: not reported | not measured: not reported | 6.763 | disturbed,implicit build |
| rust | gpu | dv01 | 35000 | 35000 | 1 | f32 | ok | 0.8289 | 3 | 0.1% | 0.823 | 0.36 | 3.36 | 0.17 | 0.91 | 163 | 34 | 104 | 0.0295 | 0.0100 | 9600 | 12 | not measured: not reported | not measured: not reported | 1.254 | disturbed,implicit build |
| rust | gpu | myga | shipped | 14 | 1 | f32 | ok | 0.0074 | 3 | 0.6% | 0.007 | 0.91 | 0.51 | 0.18 | 0.54 | 170 | 34 | 14 | 0.0204 | not measured: not reported | 14 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | myga | shipped | 14 | 1 | f64 | ok | 0.0180 | 3 | 0.2% | 0.023 | 1.05 | 0.60 | 0.22 | 0.53 | 174 | 34 | 14 | 0.0208 | not measured: not reported | 14 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | myga | 100000 | 100000 | 1 | f32 | ok | 0.1134 | 3 | 0.2% | 0.113 | 0.34 | 0.52 | 0.14 | 0.66 | 161 | 98 | 113 | 0.0252 | not measured: not reported | 200192 | 2 | not measured: not reported | horizon | 0.130 | disturbed,implicit build |
| rust | gpu | myga | 100000 | 100000 | 1 | f64 | ok | 0.2702 | 3 | 0.4% | 0.270 | 0.39 | 1.21 | 0.13 | 0.82 | 167 | 128 | 103 | 0.0255 | not measured: not reported | 69760 | 4 | not measured: not reported | horizon | 0.252 | disturbed,implicit build |
| rust | gpu | myga | 1000000 | 1000000 | 1 | f32 | ok | 1.1213 | 3 | 0.1% | 1.121 | 0.56 | 4.63 | 0.24 | 0.92 | 380 | 354 | 128 | 0.0686 | not measured: not reported | 219008 | 10 | not measured: not reported | horizon | 1.297 | disturbed,implicit build |
| rust | gpu | myga | 1000000 | 1000000 | 1 | f64 | ok | 2.5662 | 3 | 0.7% | 2.543 | 0.68 | 10.40 | 0.34 | 0.95 | 449 | 384 | 134 | 0.0874 | not measured: not reported | 74112 | 28 | not measured: not reported | horizon | 2.516 | disturbed,implicit build |
| rust | gpu | ulsg | shipped | 9 | 1 | f32 | ok | 0.0065 | 3 | 0.5% | 0.011 | 0.66 | 0.26 | 0.21 | 0.37 | 164 | 34 | 14 | 0.0204 | not measured: not reported | 9 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | ulsg | shipped | 9 | 1 | f64 | ok | 0.0183 | 3 | 0.5% | 0.025 | 0.68 | 0.34 | 0.20 | 0.45 | 164 | 34 | 14 | 0.0201 | not measured: not reported | 9 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | ulsg | 100000 | 100000 | 1 | f32 | ok | 0.1124 | 3 | 0.1% | 0.112 | 0.35 | 0.54 | 0.13 | 0.68 | 153 | 104 | 139 | 0.0243 | not measured: not reported | 150784 | 2 | not measured: not reported | horizon | 0.111 | disturbed,implicit build |
| rust | gpu | ulsg | 100000 | 100000 | 1 | f64 | ok | 0.2406 | 3 | 3.9% | 0.240 | 0.40 | 1.06 | 0.17 | 0.77 | 158 | 120 | 123 | 0.0250 | not measured: not reported | 59264 | 4 | not measured: not reported | horizon | 0.225 | disturbed,implicit build |
| rust | gpu | ulsg | 1000000 | 1000000 | 1 | f32 | ok | 1.1346 | 3 | 0.3% | 1.133 | 0.52 | 4.71 | 0.22 | 0.93 | 308 | 296 | 124 | 0.0538 | not measured: not reported | 149760 | 14 | not measured: not reported | horizon | 1.109 | disturbed,implicit build |
| rust | gpu | ulsg | 1000000 | 1000000 | 1 | f64 | ok | 2.1548 | 3 | 1.7% | 2.135 | 0.60 | 9.00 | 0.28 | 0.97 | 358 | 312 | 130 | 0.0648 | not measured: not reported | 61312 | 34 | not measured: not reported | horizon | 2.250 | disturbed,implicit build |
| rust | gpu | va | shipped | 23 | 1 | f32 | ok | 0.0366 | 3 | 3.1% | 0.046 | 2.90 | 2.57 | 0.23 | 0.84 | 246 | 34 | 26 | 0.0206 | not measured: not reported | 23 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | va | shipped | 23 | 1 | f64 | ok | 0.0455 | 3 | 26.1% | 0.070 | 3.03 | 2.75 | 0.25 | 0.85 | 258 | 34 | 24 | 0.0219 | not measured: not reported | 23 | 2 | not measured: not reported | horizon | 0.000 | disturbed,implicit build |
| rust | gpu | va | 100000 | 100000 | 1 | f32 | ok | 0.3352 | 3 | 0.6% | 0.330 | 0.43 | 1.56 | 0.12 | 0.89 | 169 | 204 | 110 | 0.0253 | not measured: not reported | 38784 | 6 | not measured: not reported | horizon | 0.392 | disturbed,implicit build |
| rust | gpu | va | 100000 | 100000 | 1 | f64 | ok | 0.6561 | 3 | 1.0% | 0.650 | 0.51 | 2.83 | 0.15 | 0.90 | 183 | 326 | 120 | 0.0288 | not measured: not reported | 26496 | 8 | not measured: not reported | horizon | 0.661 | disturbed,implicit build |
| rust | gpu | va | 1000000 | 1000000 | 1 | f32 | ok | 3.8576 | 1 | not measured: one pass | 3.780 | 0.71 | 8.01 | 0.28 | 0.96 | 448 | 460 | 115 | 0.0811 | not measured: not reported | 48000 | 42 | not measured: not reported | horizon | 3.917 | disturbed,implicit build |
| rust | gpu | va | 1000000 | 1000000 | 1 | f64 | ok | 6.8024 | 1 | not measured: one pass | 6.678 | 0.94 | 13.75 | 0.43 | 0.95 | 561 | 678 | 130 | 0.1218 | not measured: not reported | 31872 | 64 | not measured: not reported | horizon | 6.613 | disturbed,implicit build |
| rust | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0366 | 3 | 0.7% | 0.038 | 0.02 | 0.15 | 0.01 | 0.92 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.041 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 1 | f64 | ok | 3.1553 | 1 | not measured: one pass | 3.069 | 0.02 | 6.21 | 0.00 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 3.054 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.4617 | 3 | 2.0% | 0.458 | 0.02 | 14.57 | 0.01 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.415 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.5006 | 3 | 1.6% | 0.500 | 0.02 | 15.80 | 0.01 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.544 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 16 | f64 | ok | 0.3275 | 3 | 0.4% | 0.338 | 0.02 | 20.12 | 0.02 | 0.94 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.272 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0009 | 3 | 31.3% | 0.001 | 0.03 | 0.01 | 0.01 | 0.13 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0009 | 3 | 26.2% | 0.001 | 0.02 | 0.01 | 0.01 | 0.22 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | timing | 11200 | 1 | f64 | ok | 0.6224 | 3 | 3.7% | 0.628 | 0.02 | 2.56 | 0.00 | 1.01 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.603 | disturbed |
| rust | loop | myga | 100000 | 100000 | 8 | f32 | ok | 0.9103 | 3 | 1.5% | 0.942 | 0.02 | 29.37 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.684 | disturbed |
| rust | loop | myga | 100000 | 100000 | 8 | f64 | ok | 0.9749 | 3 | 3.7% | 0.968 | 0.02 | 31.52 | 0.00 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.958 | disturbed |
| rust | loop | myga | 100000 | 100000 | 16 | f64 | ok | 0.6766 | 3 | 1.3% | 0.678 | 0.02 | 42.72 | 0.03 | 0.97 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.479 | disturbed |
| rust | loop | ulsg | shipped | 9 | 1 | f32 | ok | 0.0005 | 3 | 64.3% | 0.001 | 0.03 | 0.00 | 0.01 | 0.10 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| rust | loop | ulsg | shipped | 9 | 1 | f64 | ok | 0.0005 | 3 | 75.7% | 0.001 | 0.02 | 0.00 | 0.01 | 0.10 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.000 | disturbed |
| rust | loop | ulsg | timing | 9000 | 1 | f64 | ok | 0.4468 | 3 | 1.6% | 0.451 | 0.02 | 1.81 | 0.01 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.421 | disturbed |
| rust | loop | ulsg | 100000 | 100000 | 8 | f32 | ok | 0.8352 | 3 | 4.6% | 0.865 | 0.02 | 26.97 | 0.01 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.668 | disturbed |
| rust | loop | ulsg | 100000 | 100000 | 8 | f64 | ok | 0.8056 | 3 | 4.7% | 0.794 | 0.01 | 25.89 | 0.01 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.856 | disturbed |
| rust | loop | ulsg | 100000 | 100000 | 16 | f64 | ok | 0.5462 | 3 | 1.0% | 0.551 | 0.02 | 34.06 | 0.01 | 0.96 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.428 | disturbed |
| rust | loop | va | shipped | 23 | 1 | f32 | ok | 0.0037 | 3 | 39.1% | 0.003 | 0.04 | 0.03 | 0.01 | 0.45 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| rust | loop | va | shipped | 23 | 1 | f64 | ok | 0.0044 | 3 | 23.9% | 0.003 | 0.02 | 0.02 | 0.01 | 0.56 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.003 | disturbed |
| rust | loop | va | timing | 6647 | 1 | f64 | ok | 0.7928 | 3 | 0.4% | 0.794 | 0.02 | 3.17 | 0.01 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.772 | disturbed |
| rust | loop | va | 100000 | 100000 | 8 | f32 | ok | 2.0444 | 3 | 11.0% | 1.998 | 0.02 | 66.92 | 0.02 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.857 | disturbed |
| rust | loop | va | 100000 | 100000 | 8 | f64 | ok | 2.0404 | 3 | 5.0% | 2.098 | 0.02 | 66.54 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.056 | disturbed |
| rust | loop | va | 100000 | 100000 | 16 | f64 | ok | 1.5435 | 3 | 1.4% | 1.527 | 0.02 | 97.34 | 0.04 | 0.98 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.028 | disturbed |
| rust | recursive | dv01 | shipped |  | 1 |  | ok | 0.1054 | 1 | not measured: one pass | 0.112 | 0.40 | 0.51 | 0.06 | 0.84 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | dv01 | twins1050 | 1050 | 1 |  | ok | 7.8459 | 1 | not measured: one pass | 7.932 | 24.34 | 39.87 | 0.18 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 6.811 | disturbed |
| rust | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.5509 | 1 | not measured: one pass | 1.528 | 4.72 | 56.41 | 0.65 | 0.90 | 162 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 1.353 | disturbed |
| rust | recursive | myga | shipped |  | 1 |  | ok | 0.0036 | 1 | not measured: one pass | 0.005 | 0.08 | 0.03 | 0.02 | 0.36 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | myga | timing11200 | 11200 | 1 |  | ok | 2.7121 | 1 | not measured: one pass | 2.844 | 8.37 | 13.90 | 0.02 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.354 | disturbed |
| rust | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5031 | 1 | not measured: one pass | 0.518 | 1.65 | 18.83 | 0.05 | 0.88 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.468 | disturbed |
| rust | recursive | ulsg | shipped |  | 1 |  | ok | 0.0031 | 1 | not measured: one pass | 0.005 | 0.08 | 0.02 | 0.03 | 0.18 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | ulsg | timing9000 | 9000 | 1 |  | ok | 2.8693 | 1 | not measured: one pass | 2.880 | 8.81 | 14.45 | 0.02 | 0.99 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.457 | disturbed |
| rust | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.5408 | 1 | not measured: one pass | 0.532 | 1.81 | 20.57 | 0.05 | 0.89 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.495 | disturbed |
| rust | recursive | va | shipped |  | 1 |  | ok | 0.0098 | 1 | not measured: one pass | 0.014 | 0.11 | 0.07 | 0.04 | 0.53 | 70 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | va | timing6647 | 6647 | 1 |  | ok | 2.6052 | 1 | not measured: one pass | 2.654 | 8.15 | 13.40 | 0.03 | 1.00 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 2.536 | disturbed |
| rust | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.5103 | 1 | not measured: one pass | 0.518 | 1.83 | 19.26 | 0.05 | 0.84 | 87 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | n/a | not measured: not reported | 0.449 | disturbed |

## Builds

generate s and compile s as the back end reports them (generate_s, build_s); rebuild: the same build command once more with nothing changed; generated source and artefacts: files under the back end's folder written by the build (tool-chain folders not counted). Recursive builds ran all at once (information only).

| platform | kind | model | prec | status | wall s | generate s | compile s | rebuild, no change s | peak RSS MB | CPU s | generated lines | artefacts MB | pgo | pgo train s | log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | recursive-build | myga |  | ok | 22.68 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 625 | 31.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/myga/clean.log |
| julia | recursive-build | ulsg |  | ok | 18.07 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 612 | 26.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/unseen/clean.log |
| julia | recursive-build | va |  | ok | 21.67 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 706 | 32.3 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/va/clean.log |
| julia | loop-build | myga | f64 | ok | 11.82 | 4.85 | 4.62 | 6.92 | 637 | 12.4 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-myga-f64.log |
| julia | loop-build | myga | f32 | ok | 11.67 | 4.73 | 4.58 | not measured: not run | 645 | 12.2 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-myga-f32.log |
| julia | gpu-build | myga | f64 | ok | 18.67 | 4.91 | 3.91 | not measured: not run | 1427 | 18.2 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-myga-f64.log |
| julia | gpu-build | myga | f32 | ok | 16.53 | 5.18 | 3.83 | 11.16 | 1466 | 17.1 | 2233 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-myga-f32.log |
| julia | loop-build | ulsg | f64 | ok | 9.28 | 4.82 | 2.03 | not measured: not run | 488 | 9.9 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-ulsg-f64.log |
| julia | loop-build | ulsg | f32 | ok | 9.38 | 4.95 | 2.04 | not measured: not run | 510 | 9.9 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-ulsg-f32.log |
| julia | gpu-build | ulsg | f64 | ok | 15.09 | 5.00 | 2.84 | not measured: not run | 1435 | 15.6 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-ulsg-f64.log |
| julia | gpu-build | ulsg | f32 | ok | 14.76 | 4.98 | 2.79 | not measured: not run | 1428 | 15.4 | 2122 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-ulsg-f32.log |
| julia | loop-build | va | f64 | ok | 37.42 | 4.92 | 30.07 | not measured: not run | 1655 | 38.0 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-va-f64.log |
| julia | loop-build | va | f32 | ok | 38.52 | 5.22 | 30.67 | not measured: not run | 1532 | 39.1 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-va-f32.log |
| julia | gpu-build | va | f64 | ok | 20.47 | 4.93 | 8.51 | not measured: not run | 1515 | 20.9 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-va-f64.log |
| julia | gpu-build | va | f32 | ok | 19.95 | 4.82 | 8.36 | not measured: not run | 1517 | 20.6 | 5046 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-va-f32.log |
| julia | loop-build | dv01 | f64 | ok | 10.71 | 4.81 | 3.18 | not measured: not run | 548 | 11.2 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-dv01-f64.log |
| julia | loop-build | dv01 | f32 | ok | 10.67 | 4.88 | 3.17 | not measured: not run | 551 | 11.3 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/loop-build-dv01-f32.log |
| julia | gpu-build | dv01 | f64 | ok | 15.99 | 4.91 | 3.48 | not measured: not run | 1454 | 16.6 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-dv01-f64.log |
| julia | gpu-build | dv01 | f32 | ok | 15.77 | 4.85 | 3.55 | not measured: not run | 1449 | 16.3 | 2625 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/gpu-build-dv01-f32.log |
| rust | recursive-build | myga |  | ok | 17.81 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 314 | 34.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/myga/clean.log |
| rust | recursive-build | ulsg |  | ok | 14.87 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 333 | 30.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/unseen/clean.log |
| rust | recursive-build | va |  | ok | 18.50 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 339 | 33.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/va/clean.log |
| rust | loop-build | myga | f64 | ok | 13.47 | 0.03 | 13.37 | 7.25 | 344 | 18.7 | 2256 | 40.9 | off | not measured: not reported | rust/logs/loop-build-myga-f64.log |
| rust | loop-build | myga | f32 | ok | 7.09 | 0.03 | 7.00 | not measured: not run | 245 | 7.1 | 2251 | 3.2 | off | not measured: not reported | rust/logs/loop-build-myga-f32.log |
| rust | gpu-build | myga | f64 | ok | 10.08 | 0.03 | 9.98 | not measured: not run | 246 | 9.4 | 2251 | 4.1 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-myga-f64.log |
| rust | gpu-build | myga | f32 | ok | 8.85 | 0.03 | 8.76 | 8.96 | 245 | 9.0 | 2251 | 4.3 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-myga-f32.log |
| rust | loop-build | ulsg | f64 | ok | 6.59 | 0.03 | 6.50 | not measured: not run | 250 | 6.5 | 2004 | 2.3 | off | not measured: not reported | rust/logs/loop-build-ulsg-f64.log |
| rust | loop-build | ulsg | f32 | ok | 6.53 | 0.03 | 6.45 | not measured: not run | 243 | 6.4 | 2004 | 3.1 | off | not measured: not reported | rust/logs/loop-build-ulsg-f32.log |
| rust | gpu-build | ulsg | f64 | ok | 8.16 | 0.03 | 8.07 | not measured: not run | 244 | 8.1 | 2004 | 3.8 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-ulsg-f64.log |
| rust | gpu-build | ulsg | f32 | ok | 8.13 | 0.03 | 8.05 | not measured: not run | 251 | 8.1 | 2004 | 3.6 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-ulsg-f32.log |
| rust | loop-build | va | f64 | ok | 21.83 | 0.04 | 21.73 | not measured: not run | 386 | 21.8 | 4769 | 3.6 | off | not measured: not reported | rust/logs/loop-build-va-f64.log |
| rust | loop-build | va | f32 | ok | 22.05 | 0.04 | 21.95 | not measured: not run | 384 | 21.9 | 4769 | 4.4 | off | not measured: not reported | rust/logs/loop-build-va-f32.log |
| rust | gpu-build | va | f64 | ok | 25.22 | 0.04 | 25.12 | not measured: not run | 383 | 25.3 | 4769 | 7.3 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-va-f64.log |
| rust | gpu-build | va | f32 | ok | 25.13 | 0.04 | 25.03 | not measured: not run | 374 | 25.2 | 4769 | 7.9 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-va-f32.log |
| rust | loop-build | dv01 | f64 | ok | 7.71 | 0.03 | 7.62 | not measured: not run | 252 | 7.6 | 2548 | 2.5 | off | not measured: not reported | rust/logs/loop-build-dv01-f64.log |
| rust | loop-build | dv01 | f32 | ok | 7.57 | 0.03 | 7.48 | not measured: not run | 254 | 7.5 | 2548 | 3.4 | off | not measured: not reported | rust/logs/loop-build-dv01-f32.log |
| rust | gpu-build | dv01 | f64 | ok | 9.94 | 0.03 | 9.85 | not measured: not run | 253 | 9.9 | 2548 | 7.2 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-dv01-f64.log |
| rust | gpu-build | dv01 | f32 | ok | 9.77 | 0.03 | 9.68 | not measured: not run | 256 | 9.8 | 2548 | 5.9 | not measured: not reported | not measured: not reported | rust/logs/gpu-build-dv01-f32.log |
| dotnet | recursive-build | myga |  | ok | 12.95 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 352 | 28.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/myga/clean.log |
| dotnet | recursive-build | ulsg |  | ok | 11.04 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 336 | 23.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/unseen/clean.log |
| dotnet | recursive-build | va |  | ok | 12.13 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 347 | 24.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/va/clean.log |
| dotnet | loop-build | myga | f64 | ok | 3.37 | 0.09 | 3.16 | 3.30 | 174 | 4.7 | 2437 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f64.log |
| dotnet | loop-build | myga | f32 | ok | 3.40 | 0.09 | 3.18 | not measured: not run | 177 | 4.7 | 2437 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f32.log |
| dotnet | gpu-build | myga | f64 | ok | 5.06 | 0.12 | 4.80 | not measured: not run | 180 | 5.7 | 2340 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-myga-f64.log |
| dotnet | gpu-build | myga | f32 | ok | 3.72 | 0.09 | 3.50 | 3.41 | 196 | 5.2 | 2340 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-myga-f32.log |
| dotnet | loop-build | ulsg | f64 | ok | 3.38 | 0.08 | 3.16 | not measured: not run | 175 | 4.6 | 2095 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-ulsg-f64.log |
| dotnet | loop-build | ulsg | f32 | ok | 3.40 | 0.08 | 3.18 | not measured: not run | 178 | 4.6 | 2095 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-ulsg-f32.log |
| dotnet | gpu-build | ulsg | f64 | ok | 3.72 | 0.08 | 3.50 | not measured: not run | 191 | 5.1 | 1983 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-ulsg-f64.log |
| dotnet | gpu-build | ulsg | f32 | ok | 3.71 | 0.08 | 3.49 | not measured: not run | 190 | 5.1 | 1983 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-ulsg-f32.log |
| dotnet | loop-build | va | f64 | ok | 3.75 | 0.12 | 3.52 | not measured: not run | 171 | 5.1 | 5309 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-va-f64.log |
| dotnet | loop-build | va | f32 | ok | 3.85 | 0.12 | 3.60 | not measured: not run | 181 | 5.2 | 5309 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-va-f32.log |
| dotnet | gpu-build | va | f64 | ok | 4.14 | 0.11 | 3.90 | not measured: not run | 200 | 5.8 | 5032 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-va-f64.log |
| dotnet | gpu-build | va | f32 | ok | 4.05 | 0.11 | 3.80 | not measured: not run | 200 | 5.8 | 5032 | 0.5 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-va-f32.log |
| dotnet | loop-build | dv01 | f64 | ok | 3.62 | 0.10 | 3.38 | not measured: not run | 188 | 5.4 | 2726 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f64.log |
| dotnet | loop-build | dv01 | f32 | ok | 3.52 | 0.10 | 3.25 | not measured: not run | 188 | 5.4 | 2726 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f32.log |
| dotnet | gpu-build | dv01 | f64 | ok | 3.65 | 0.10 | 3.42 | not measured: not run | 195 | 5.7 | 2605 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-dv01-f64.log |
| dotnet | gpu-build | dv01 | f32 | ok | 3.70 | 0.10 | 3.46 | not measured: not run | 195 | 5.7 | 2605 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/gpu-build-dv01-f32.log |
| codon | recursive-build | myga |  | ok | 41.71 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 698 | 43.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/myga/clean.log |
| codon | recursive-build | ulsg |  | ok | 32.72 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 700 | 34.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/unseen/clean.log |
| codon | recursive-build | va |  | ok | 32.97 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 780 | 35.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/va/clean.log |
| codon | loop-build | myga | f64 | ok | 8.26 | 0.04 | 8.18 | 8.34 | 490 | 9.7 | 2282 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-myga-f64.log |
| codon | loop-build | myga | f32 | ok | 8.49 | 0.03 | 8.42 | not measured: not run | 494 | 9.9 | 2282 | 0.4 | not measured: not reported | not measured: not reported | codon/logs/loop-build-myga-f32.log |
| codon | gpu-build | myga | f64 | ok | 31.34 | 0.06 | 10.72 | not measured: not run | 690 | 35.1 | 6209 | 2.0 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-myga-f64.log |
| codon | gpu-build | myga | f32 | ok | 11.13 | 0.05 | 11.04 | 12.04 | 500 | 13.8 | 5284 | 0.9 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-myga-f32.log |
| codon | loop-build | ulsg | f64 | ok | 8.08 | 0.03 | 8.01 | not measured: not run | 480 | 9.5 | 2022 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-ulsg-f64.log |
| codon | loop-build | ulsg | f32 | ok | 8.31 | 0.03 | 8.24 | not measured: not run | 489 | 9.7 | 2022 | 0.3 | not measured: not reported | not measured: not reported | codon/logs/loop-build-ulsg-f32.log |
| codon | gpu-build | ulsg | f64 | ok | 11.26 | 0.07 | 11.15 | not measured: not run | 498 | 14.3 | 4610 | 0.8 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-ulsg-f64.log |
| codon | gpu-build | ulsg | f32 | ok | 11.58 | 0.05 | 11.48 | not measured: not run | 498 | 13.4 | 4618 | 0.6 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-ulsg-f32.log |
| codon | loop-build | va | f64 | ok | 12.41 | 0.04 | 12.32 | not measured: not run | 650 | 14.2 | 4976 | 0.6 | not measured: not reported | not measured: not reported | codon/logs/loop-build-va-f64.log |
| codon | loop-build | va | f32 | ok | 13.04 | 0.05 | 12.94 | not measured: not run | 652 | 14.9 | 4976 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-va-f32.log |
| codon | gpu-build | va | f64 | ok | 12.10 | 0.09 | 11.95 | not measured: not run | 505 | 15.4 | 9786 | 1.3 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-va-f64.log |
| codon | gpu-build | va | f32 | ok | 11.86 | 0.09 | 11.71 | not measured: not run | 504 | 15.4 | 9794 | 2.1 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-va-f32.log |
| codon | loop-build | dv01 | f64 | ok | 20.36 | 0.03 | 20.29 | not measured: not run | 600 | 21.8 | 2554 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/loop-build-dv01-f64.log |
| codon | loop-build | dv01 | f32 | ok | 21.08 | 0.03 | 21.00 | not measured: not run | 588 | 22.6 | 2554 | 1.1 | not measured: not reported | not measured: not reported | codon/logs/loop-build-dv01-f32.log |
| codon | gpu-build | dv01 | f64 | ok | 11.76 | 0.05 | 11.67 | not measured: not run | 543 | 14.4 | 6067 | 1.9 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-dv01-f64.log |
| codon | gpu-build | dv01 | f32 | ok | 11.74 | 0.06 | 11.63 | not measured: not run | 543 | 14.6 | 6083 | 1.6 | not measured: not reported | not measured: not reported | codon/logs/gpu-build-dv01-f32.log |
| mojo | recursive-build | myga |  | ok | 22.01 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 616 | 47.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/myga/clean.log |
| mojo | recursive-build | ulsg |  | ok | 20.02 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 604 | 45.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/unseen/clean.log |
| mojo | recursive-build | va |  | ok | 32.93 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 840 | 72.2 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/va/clean.log |
| mojo | loop-build | myga | f64 | ok | 16.53 | 0.04 | 7.12 | 4.67 | 450 | 33.8 | 3090 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-myga-f64.log |
| mojo | loop-build | myga | f32 | ok | 8.75 | 0.03 | 6.83 | not measured: not run | 431 | 15.3 | 3090 | 0.7 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-myga-f32.log |
| mojo | gpu-build | myga | f64 | ok | 5.19 | 0.04 | 2.98 | not measured: not run | 192 | 6.1 | 3090 | 0.8 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-myga-f64.log |
| mojo | gpu-build | myga | f32 | ok | 5.00 | 0.03 | 3.06 | 4.96 | 192 | 6.0 | 3090 | 1.3 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-myga-f32.log |
| mojo | loop-build | ulsg | f64 | ok | 12.77 | 0.03 | 6.10 | not measured: not run | 490 | 27.1 | 2984 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-ulsg-f64.log |
| mojo | loop-build | ulsg | f32 | ok | 8.09 | 0.03 | 6.14 | not measured: not run | 426 | 14.6 | 2984 | 0.6 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-ulsg-f32.log |
| mojo | gpu-build | ulsg | f64 | ok | 5.03 | 0.03 | 3.17 | not measured: not run | 192 | 6.0 | 2984 | 1.1 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-ulsg-f64.log |
| mojo | gpu-build | ulsg | f32 | ok | 5.05 | 0.03 | 3.15 | not measured: not run | 192 | 6.0 | 2984 | 1.0 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-ulsg-f32.log |
| mojo | loop-build | va | f64 | ok | 29.38 | 0.04 | 21.67 | not measured: not run | 470 | 46.2 | 6309 | 0.8 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-va-f64.log |
| mojo | loop-build | va | f32 | ok | 24.66 | 0.04 | 22.36 | not measured: not run | 510 | 33.3 | 6309 | 1.2 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-va-f32.log |
| mojo | gpu-build | va | f64 | ok | 6.39 | 0.04 | 4.29 | not measured: not run | 196 | 7.5 | 6309 | 1.6 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-va-f64.log |
| mojo | gpu-build | va | f32 | ok | 6.58 | 0.04 | 4.48 | not measured: not run | 196 | 7.6 | 6309 | 2.1 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-va-f32.log |
| mojo | loop-build | dv01 | f64 | ok | 9.81 | 0.03 | 7.72 | not measured: not run | 428 | 16.6 | 3786 | 0.5 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-dv01-f64.log |
| mojo | loop-build | dv01 | f32 | ok | 9.93 | 0.03 | 7.70 | not measured: not run | 432 | 16.6 | 3786 | 0.7 | not measured: not reported | not measured: not reported | mojo/logs/loop-build-dv01-f32.log |
| mojo | gpu-build | dv01 | f64 | ok | 5.19 | 0.03 | 3.28 | not measured: not run | 193 | 6.2 | 3786 | 1.9 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-dv01-f64.log |
| mojo | gpu-build | dv01 | f32 | ok | 5.19 | 0.03 | 3.27 | not measured: not run | 192 | 6.1 | 3786 | 1.8 | not measured: not reported | not measured: not reported | mojo/logs/gpu-build-dv01-f32.log |
| cpp | loop-build | myga | f64 | ok | 5.53 | 0.05 | 5.45 | 5.82 | 192 | 8.7 | 4827 | 1.5 | off | 0.00 | cpp/logs/loop-build-myga-f64.log |
| cpp | loop-build | myga | f32 | ok | 5.23 | 0.04 | 5.16 | not measured: not run | 193 | 8.4 | 4830 | 1.5 | off | 0.00 | cpp/logs/loop-build-myga-f32.log |
| cpp | gpu-build | myga | f64 | ok | 5.05 | not measured: not reported | 0.30 | not measured: not run | 192 | 7.6 | 4827 | 1.5 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-myga-f64.log |
| cpp | gpu-build | myga | f32 | ok | 5.11 | not measured: not reported | 0.09 | 0.11 | 193 | 8.4 | 4830 | 2.0 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-myga-f32.log |
| cpp | loop-build | ulsg | f64 | ok | 3.72 | 0.04 | 3.65 | not measured: not run | 185 | 5.5 | 4426 | 1.1 | off | 0.00 | cpp/logs/loop-build-ulsg-f64.log |
| cpp | loop-build | ulsg | f32 | ok | 3.81 | 0.04 | 3.74 | not measured: not run | 186 | 5.5 | 4429 | 1.4 | off | 0.00 | cpp/logs/loop-build-ulsg-f32.log |
| cpp | gpu-build | ulsg | f64 | ok | 3.28 | not measured: not reported | 0.09 | not measured: not run | 185 | 4.9 | 4426 | 1.7 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-ulsg-f64.log |
| cpp | gpu-build | ulsg | f32 | ok | 3.58 | not measured: not reported | 0.09 | not measured: not run | 186 | 5.1 | 4429 | 1.6 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-ulsg-f32.log |
| cpp | loop-build | va | f64 | ok | 18.79 | 0.06 | 18.70 | not measured: not run | 242 | 36.6 | 9965 | 1.9 | off | 0.00 | cpp/logs/loop-build-va-f64.log |
| cpp | loop-build | va | f32 | ok | 33.24 | 0.07 | 33.15 | not measured: not run | 604 | 56.2 | 9968 | 2.4 | off | 0.00 | cpp/logs/loop-build-va-f32.log |
| cpp | gpu-build | va | f64 | ok | 17.99 | not measured: not reported | 0.15 | not measured: not run | 242 | 35.4 | 9965 | 2.8 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-va-f64.log |
| cpp | gpu-build | va | f32 | ok | 30.49 | not measured: not reported | 0.15 | not measured: not run | 604 | 52.4 | 9968 | 3.8 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-va-f32.log |
| cpp | loop-build | dv01 | f64 | ok | 5.32 | 0.05 | 5.25 | not measured: not run | 194 | 9.8 | 5380 | 1.3 | off | 0.00 | cpp/logs/loop-build-dv01-f64.log |
| cpp | loop-build | dv01 | f32 | ok | 5.65 | 0.05 | 5.58 | not measured: not run | 196 | 10.4 | 5383 | 1.7 | off | 0.00 | cpp/logs/loop-build-dv01-f32.log |
| cpp | gpu-build | dv01 | f64 | ok | 5.03 | not measured: not reported | 0.10 | not measured: not run | 194 | 9.3 | 5380 | 3.1 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-dv01-f64.log |
| cpp | gpu-build | dv01 | f32 | ok | 5.08 | not measured: not reported | 0.10 | not measured: not run | 196 | 9.4 | 5383 | 2.5 | not measured: not reported | not measured: not reported | cpp/logs/gpu-build-dv01-f32.log |
| jax | loop-build | myga | f64 | ok | 8.02 | 0.01 | 4.93 | 6.36 | 806 | 7.5 | 2529 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-myga-f64.log |
| jax | loop-build | myga | f32 | ok | 6.19 | 0.01 | 4.86 | not measured: not run | 821 | 6.1 | 2529 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-myga-f32.log |
| jax | gpu-build | myga | f64 | ok | 3.25 | 0.01 | 0.51 | not measured: not run | 591 | 2.6 | 2529 | 0.4 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-myga-f64.log |
| jax | gpu-build | myga | f32 | ok | 1.64 | 0.01 | 0.50 | 1.62 | 602 | 1.6 | 2529 | 0.8 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-myga-f32.log |
| jax | loop-build | ulsg | f64 | ok | 5.03 | 0.01 | 3.71 | not measured: not run | 757 | 5.0 | 2127 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-ulsg-f64.log |
| jax | loop-build | ulsg | f32 | ok | 5.91 | 0.01 | 4.33 | not measured: not run | 759 | 5.9 | 2127 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-ulsg-f32.log |
| jax | gpu-build | ulsg | f64 | ok | 1.59 | 0.02 | 0.42 | not measured: not run | 600 | 1.6 | 2127 | 0.7 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-ulsg-f64.log |
| jax | gpu-build | ulsg | f32 | ok | 1.54 | 0.01 | 0.41 | not measured: not run | 599 | 1.5 | 4254 | 0.5 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-ulsg-f32.log |
| jax | loop-build | va | f64 | ok | 22.30 | 0.02 | 20.47 | not measured: not run | 1220 | 22.3 | 6676 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-va-f64.log |
| jax | loop-build | va | f32 | ok | 21.17 | 0.02 | 19.16 | not measured: not run | 1228 | 21.0 | 6676 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-va-f32.log |
| jax | gpu-build | va | f64 | ok | 3.84 | 0.03 | 2.58 | not measured: not run | 643 | 3.8 | 8803 | 3.2 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-va-f64.log |
| jax | gpu-build | va | f32 | ok | 3.77 | 0.02 | 2.56 | not measured: not run | 643 | 3.7 | 6676 | 5.9 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-va-f32.log |
| jax | loop-build | dv01 | f64 | ok | 14.31 | 0.01 | 12.61 | not measured: not run | 1069 | 14.2 | 3088 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-dv01-f64.log |
| jax | loop-build | dv01 | f32 | ok | 13.29 | 0.01 | 11.61 | not measured: not run | 1067 | 13.2 | 3088 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/loop-build-dv01-f32.log |
| jax | gpu-build | dv01 | f64 | ok | 2.27 | 0.01 | 1.08 | not measured: not run | 621 | 2.2 | 3088 | 2.9 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-dv01-f64.log |
| jax | gpu-build | dv01 | f32 | ok | 2.24 | 0.01 | 1.05 | not measured: not run | 620 | 2.2 | 3088 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/gpu-build-dv01-f32.log |
| incumbent | recursive-build | myga |  | ok | 113.50 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 545 | 121.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/myga/clean.log |
| incumbent | recursive-build | ulsg |  | ok | 82.17 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 535 | 90.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/unseen/clean.log |
| incumbent | recursive-build | va |  | ok | 153.95 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 822 | 164.2 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/va/clean.log |
| cpp | build | asset |  | ok | 2.99 | not measured: not reported | not measured: not reported | not measured: not run | 118 | 2.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | cpp/logs/asset-build.log |
| julia | gpu-build (PILOT_SORT=0) | myga | f32 | ok | 10.76 | 0.00 | 3.91 | 11.16 | 1447 | 11.4 | 0 | 0.0 | not measured: not reported | not measured: not reported | julia/logs/extra-gpu-build-myga-f32.log |
| rust | gpu-build (RB_GPU_MATHS=libm) | myga | f32 | ok | 9.11 | 0.03 | 9.02 | 8.96 | 247 | 8.9 | 2251 | 3.8 | not measured: not reported | not measured: not reported | rust/logs/extra-gpu-build-myga-f32.log |
| rust | gpu-build (RB_GPU_MATHS=libm) | dv01 | f32 | ok | 9.95 | 0.03 | 9.86 | not measured: not run | 253 | 9.9 | 2548 | 6.4 | not measured: not reported | not measured: not reported | rust/logs/extra-gpu-build-dv01-f32.log |
| rust | gpu-build (RB_GPU_SORT=0) | myga | f32 | ok | 9.00 | 0.03 | 8.90 | 8.96 | 247 | 9.1 | 2251 | 5.4 | not measured: not reported | not measured: not reported | rust/logs/extra-gpu-build-myga-f32.log |
| dotnet | loop-build (PILOT_HOIST=1) | myga | f64 | ok | 3.67 | 0.10 | 3.44 | 3.30 | 176 | 4.8 | 2459 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-myga-f64.log |
| dotnet | loop-build (PILOT_HOIST=1) | dv01 | f64 | ok | 3.53 | 0.10 | 3.30 | not measured: not run | 189 | 5.3 | 2780 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-dv01-f64.log |
| dotnet | gpu-build (PILOT_HOIST=1) | myga | f32 | ok | 3.50 | 0.09 | 3.26 | 3.41 | 191 | 5.0 | 2362 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/extra-gpu-build-myga-f32.log |
| dotnet | gpu-build (PILOT_HOIST=1) | dv01 | f32 | ok | 3.53 | 0.10 | 3.28 | not measured: not run | 194 | 5.5 | 2659 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/extra-gpu-build-dv01-f32.log |
| dotnet | gpu-build (PILOT_GPU_SORT=0) | myga | f32 | ok | 3.40 | 0.08 | 3.18 | 3.41 | 190 | 5.0 | 2340 | 0.4 | not measured: not reported | not measured: not reported | dotnet/logs/extra-gpu-build-myga-f32.log |
| codon | gpu-build (PILOT_GPU_SORT=0) | myga | f32 | ok | 11.15 | 0.05 | 11.06 | 12.04 | 501 | 13.9 | 5284 | 0.5 | not measured: not reported | not measured: not reported | codon/logs/extra-gpu-build-myga-f32.log |
| mojo | gpu-build (PILOT_GPU_SORT=0) | myga | f32 | ok | 5.18 | 0.03 | 3.13 | 4.96 | 193 | 6.1 | 3090 | 0.8 | not measured: not reported | not measured: not reported | mojo/logs/extra-gpu-build-myga-f32.log |
| cpp | gpu-build (PILOT_GPU_UNSORTED=1) | myga | f32 | ok | 0.12 | not measured: not reported | 0.10 | 0.11 | 80 | 0.1 | 0 | 0.2 | not measured: not reported | not measured: not reported | cpp/logs/extra-gpu-build-myga-f32.log |
| jax | loop-build (PILOT_JAX_MEMO_ALL=1) | myga | f64 | ok | 4.75 | 0.00 | 3.46 | 6.36 | 763 | 4.6 | 0 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/extra-loop-build-myga-f64.log |
| jax | loop-build (PILOT_JAX_MEMO_ALL=1) | dv01 | f64 | ok | 12.59 | 0.00 | 11.27 | not measured: not run | 1065 | 12.4 | 0 | 0.0 | not measured: not reported | not measured: not reported | jax/logs/extra-loop-build-dv01-f64.log |
| jax | gpu-build (PILOT_JAX_MEMO_ALL=1) | myga | f32 | ok | 1.65 | 0.00 | 0.48 | 1.62 | 602 | 1.6 | 0 | 0.3 | not measured: not reported | not measured: not reported | jax/logs/extra-gpu-build-myga-f32.log |
| jax | gpu-build (PILOT_JAX_MEMO_ALL=1) | dv01 | f32 | ok | 2.22 | 0.00 | 1.04 | not measured: not run | 618 | 2.2 | 0 | 0.4 | not measured: not reported | not measured: not reported | jax/logs/extra-gpu-build-dv01-f32.log |
| mojo | gpu-build (PILOT_GPU_CONTRACT=fast) | ulsg | f64 | ok | 11.26 | 0.04 | 9.33 | not measured: not run | 569 | 21.9 | 2984 | 1.1 | not measured: not reported | not measured: not reported | mojo/logs/extra-gpu-build-ulsg-f64.log |
| mojo | gpu-build (PILOT_GPU_CONTRACT=fast) | ulsg | f32 | ok | 10.91 | 0.03 | 9.03 | not measured: not run | 540 | 21.9 | 2984 | 0.9 | not measured: not reported | not measured: not reported | mojo/logs/extra-gpu-build-ulsg-f32.log |

## Data preparation

| platform | model | status | wall s | prepare s | output MB | peak RSS MB |
|---|---|---|---|---|---|---|
| julia | myga | ok | 6.94 | 3.035 | not measured: not kept | 413 |
| julia | ulsg | ok | 6.37 | 2.748 | not measured: not kept | 413 |
| julia | va | ok | 7.50 | 3.878 | not measured: not kept | 460 |
| julia | dv01 | ok | 6.53 | 3.013 | not measured: not kept | 408 |
| rust | myga | ok | 4.58 | 0.006 | not measured: not kept | 264 |
| rust | ulsg | ok | 0.02 | 0.005 | not measured: not kept | 70 |
| rust | va | ok | 0.03 | 0.013 | not measured: not kept | 70 |
| rust | dv01 | ok | 0.02 | 0.007 | not measured: not kept | 71 |
| dotnet | myga | ok | 3.38 | not measured: not reported | not measured: not kept | 172 |
| dotnet | ulsg | ok | 0.13 | not measured: not reported | not measured: not kept | 71 |
| dotnet | va | ok | 0.23 | not measured: not reported | not measured: not kept | 71 |
| dotnet | dv01 | ok | 0.18 | not measured: not reported | not measured: not kept | 46 |
| dotnet | dv01 | failed | 0.28 | not measured: not reported | not measured: not kept | 71 |
| dotnet | dv01 | failed | 0.30 | not measured: not reported | not measured: not kept | 71 |
| codon | myga | ok | 33.12 | 0.024 | not measured: not kept | 687 |
| codon | ulsg | ok | 12.76 | 0.017 | not measured: not kept | 586 |
| codon | va | ok | 13.02 | 0.032 | not measured: not kept | 600 |
| codon | dv01 | ok | 0.08 | 0.026 | not measured: not kept | 71 |
| mojo | myga | failed | 0.05 | not measured: not reported | not measured: not kept | 71 |
| mojo | myga | ok | 0.08 | 0.017 | not measured: not kept | 71 |
| mojo | ulsg | failed | 0.05 | not measured: not reported | not measured: not kept | 71 |
| mojo | ulsg | ok | 0.08 | 0.015 | not measured: not kept | 71 |
| mojo | va | failed | 0.05 | not measured: not reported | not measured: not kept | 71 |
| mojo | va | ok | 0.09 | 0.025 | not measured: not kept | 71 |
| mojo | dv01 | failed | 0.06 | not measured: not reported | not measured: not kept | 71 |
| mojo | dv01 | ok | 0.14 | 0.068 | not measured: not kept | 71 |
| cpp | myga | ok | 10.23 | 0.003 | not measured: not kept | 195 |
| cpp | ulsg | ok | 0.01 | 0.003 | not measured: not kept | 71 |
| cpp | va | ok | 0.02 | 0.006 | not measured: not kept | 71 |
| cpp | dv01 | ok | 0.01 | 0.003 | not measured: not kept | 72 |
| jax | myga | ok | 0.64 | 0.412 | not measured: not kept | 80 |
| jax | ulsg | ok | 0.43 | 0.236 | not measured: not kept | 78 |
| jax | va | ok | 0.51 | 0.304 | not measured: not kept | 90 |
| jax | dv01 | ok | 0.48 | 0.260 | not measured: not kept | 80 |

## Set-up (setup_wsl.sh)

| part | platform | wall s | disk MB | result |
|---|---|---|---|---|
| loop/GPU back end | julia | 10 | 4114 | ok |
| loop/GPU back end | rust | 12 | 1774 | ok |
| loop/GPU back end | dotnet | 10 | 981 | ok |
| loop/GPU back end | codon | 431 | 526 | ok |
| loop/GPU back end | mojo | 1 | 1069 | ok |
| loop/GPU back end | cpp | 3 | 437 | ok |
| loop/GPU back end | jax | 5 | 4430 | ok |
| recursive (kit set-up) | julia | 238 | 1178 | ok |
| recursive (kit set-up) | rust | 48 | 706 | ok |
| recursive (kit set-up) | dotnet | 81 | 657 | ok |
| recursive (kit set-up) | codon | 149 | 201 | ok |
| recursive (kit set-up) | mojo | 154 | 936 | ok |
| recursive (kit set-up) | incumbent | 924 | 900 | ok |
