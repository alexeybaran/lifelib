# Laptop benchmark, stage quick

Machine: {"os": "Ubuntu 24.04.5 LTS", "kernel": "6.18.44-fc-v1478", "wsl": false, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "logical_cpus": 4, "threads_per_core": "1", "memory_gb": 15.7, "gpu": null, "cuda_driver": null, "python3": "3.13.18", "gcc": "gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", "taskset": true} (full record: environment.json)

9.3 min elapsed against 9.7 predicted. Anomalies: DIAGNOSTICS.md; output agreement: agreement.md; every command: runs.jsonl; machine state at 1 Hz: samples.csv.

Predicted minutes, stage quick:

| platform | recursive | asset | total |
|---|---|---|---|
| julia | 1.0 | 0.2 | 1.2 |
| rust | 0.6 | 0.2 | 0.8 |
| dotnet | 0.6 | 0.2 | 0.8 |
| codon | 1.1 | 0.2 | 1.2 |
| mojo | 1.2 | 0.2 | 1.4 |
| cpp | n/a | 0.5 | 0.5 |
| jax | n/a | 0.0 | 0.0 |
| incumbent | 3.6 | 0.2 | 3.8 |
| **all** | **8.1** | **1.5** | **9.7** |

## Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| rust | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| dotnet | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| codon | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| mojo | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| incumbent | 0/0 | 0/0 | - | 8/8 | 0/0 | 0 |
| cpp | 0/0 | 0/0 | - | 0/0 | 0/0 | 0 |
| jax | 0/0 | 0/0 | - | 0/0 | 0/0 | 0 |

Stage `quick`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

## myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.558 s @ 11,200 (20,065/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 0.796 s @ 11,200 (14,065/s, x0.7; pass) | - | - | - | - | - |  |
| rust | - | 0.533 s @ 11,200 (21,006/s, x1.0; pass) | - | - | - | - | - |  |
| dotnet | - | 0.714 s @ 11,200 (15,690/s, x0.8; pass) | - | - | - | - | - |  |
| codon | - | 0.683 s @ 11,200 (16,390/s, x0.8; pass) | - | - | - | - | - |  |
| mojo | - | 1.254 s @ 11,200 (8,932/s, x0.4; pass) | - | - | - | - | - |  |
| cpp | n/a | n/a | - | - | - | - | - |  |
| jax | n/a | n/a | - | - | - | - | - |  |

## ulsg

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.631 s @ 9,000 (14,258/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 0.897 s @ 9,000 (10,032/s, x0.7; pass) | - | - | - | - | - |  |
| rust | - | 0.571 s @ 9,000 (15,750/s, x1.1; pass) | - | - | - | - | - |  |
| dotnet | - | 0.822 s @ 9,000 (10,950/s, x0.8; pass) | - | - | - | - | - |  |
| codon | - | 0.707 s @ 9,000 (12,732/s, x0.9; pass) | - | - | - | - | - |  |
| mojo | - | 1.409 s @ 9,000 (6,389/s, x0.4; pass) | - | - | - | - | - |  |
| cpp | n/a | n/a | - | - | - | - | - |  |
| jax | n/a | n/a | - | - | - | - | - |  |

## va

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.855 s @ 6,647 (7,771/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 0.962 s @ 6,647 (6,906/s, x0.9; pass) | - | - | - | - | - |  |
| rust | - | 0.552 s @ 6,647 (12,033/s, x1.5; pass) | - | - | - | - | - |  |
| dotnet | - | 0.808 s @ 6,647 (8,226/s, x1.1; pass) | - | - | - | - | - |  |
| codon | - | 0.941 s @ 6,647 (7,065/s, x0.9; pass) | - | - | - | - | - |  |
| mojo | - | 1.553 s @ 6,647 (4,281/s, x0.6; pass) | - | - | - | - | - |  |
| cpp | n/a | n/a | - | - | - | - | - |  |
| jax | n/a | n/a | - | - | - | - | - |  |

## dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 1.387 s @ 1,050 (757/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | - | 3.073 s @ 1,050 (342/s, x0.5; pass) | - | - | - | - | - |  |
| rust | - | 1.501 s @ 1,050 (699/s, x0.9; pass) | - | - | - | - | - |  |
| dotnet | - | 2.240 s @ 1,050 (469/s, x0.6; pass) | - | - | - | - | - |  |
| codon | - | 1.823 s @ 1,050 (576/s, x0.8; pass) | - | - | - | - | - |  |
| mojo | - | 4.336 s @ 1,050 (242/s, x0.3; pass) | - | - | - | - | - |  |
| cpp | n/a | n/a | - | - | - | - | - |  |
| jax | n/a | n/a | - | - | - | - | - |  |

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
| julia | myga | shipped | 1 | 0.005 | 0.004 | 0.278 | 256 | pass |
| julia | myga | timing11200 | 8 | 0.785 | 0.796 | 3.532 | 286 | pass |
| julia | ulsg | shipped | 1 | 0.005 | 0.005 | 0.283 | 261 | pass |
| julia | ulsg | timing9000 | 8 | 0.968 | 0.897 | 4.024 | 301 | pass |
| julia | va | shipped | 1 | 0.051 | 0.050 | 0.506 | 285 | pass |
| julia | va | timing6647 | 8 | 1.026 | 0.962 | 4.289 | 304 | pass |
| julia | dv01 | shipped | 1 | 0.172 | 0.167 | 0.987 | 306 | pass |
| julia | dv01 | twins1050 | 8 | 3.066 | 3.073 | 12.744 | 515 | pass |
| rust | myga | shipped | 1 | 0.004 | 0.003 | 0.017 | 8 | pass |
| rust | myga | timing11200 | 8 | 0.554 | 0.533 | 2.194 | 13 | pass |
| rust | ulsg | shipped | 1 | 0.004 | 0.003 | 0.016 | 7 | pass |
| rust | ulsg | timing9000 | 8 | 0.589 | 0.571 | 2.402 | 15 | pass |
| rust | va | shipped | 1 | 0.012 | 0.009 | 0.052 | 18 | pass |
| rust | va | timing6647 | 8 | 0.561 | 0.552 | 2.278 | 30 | pass |
| rust | dv01 | shipped | 1 | 0.083 | 0.081 | 0.341 | 24 | pass |
| rust | dv01 | twins1050 | 8 | 1.622 | 1.501 | 6.228 | 163 | pass |
| dotnet | myga | shipped | 1 | 0.053 | 0.012 | 0.153 | 45 | pass |
| dotnet | myga | timing11200 | 8 | 1.384 | 0.714 | 3.673 | 62 | pass |
| dotnet | ulsg | shipped | 1 | 0.046 | 0.012 | 0.137 | 47 | pass |
| dotnet | ulsg | timing9000 | 8 | 1.375 | 0.822 | 4.018 | 88 | pass |
| dotnet | va | shipped | 1 | 0.094 | 0.047 | 0.310 | 63 | pass |
| dotnet | va | timing6647 | 8 | 1.583 | 0.808 | 4.138 | 90 | pass |
| dotnet | dv01 | shipped | 1 | 0.416 | 0.360 | 1.550 | 131 | pass |
| dotnet | dv01 | twins1050 | 8 | 3.904 | 2.240 | 10.965 | 452 | pass |
| codon | myga | shipped | 1 | 0.005 | 0.004 | 0.028 | 18 | pass |
| codon | myga | timing11200 | 8 | 0.726 | 0.683 | 2.799 | 49 | pass |
| codon | ulsg | shipped | 1 | 0.006 | 0.004 | 0.027 | 21 | pass |
| codon | ulsg | timing9000 | 8 | 0.766 | 0.707 | 2.902 | 42 | pass |
| codon | va | shipped | 1 | 0.020 | 0.017 | 0.090 | 44 | pass |
| codon | va | timing6647 | 8 | 1.040 | 0.941 | 3.978 | 132 | pass |
| codon | dv01 | shipped | 1 | 0.121 | 0.102 | 0.447 | 73 | pass |
| codon | dv01 | twins1050 | 8 | 2.006 | 1.823 | 7.551 | 396 | pass |
| mojo | myga | shipped | 1 | 0.007 | 0.006 | 0.040 | 14 | pass |
| mojo | myga | timing11200 | 8 | 1.264 | 1.254 | 5.184 | 353 | pass |
| mojo | ulsg | shipped | 1 | 0.007 | 0.005 | 0.034 | 14 | pass |
| mojo | ulsg | timing9000 | 8 | 1.475 | 1.409 | 5.889 | 454 | pass |
| mojo | va | shipped | 1 | 0.023 | 0.018 | 0.101 | 29 | pass |
| mojo | va | timing6647 | 8 | 1.544 | 1.553 | 6.490 | 648 | pass |
| mojo | dv01 | shipped | 1 | 0.221 | 0.194 | 0.818 | 73 | pass |
| mojo | dv01 | twins1050 | 8 | 4.390 | 4.336 | 17.503 | 624 | pass |
| incumbent | myga | shipped | 1 | 0.003 | 0.003 | 0.465 | 98 | pass |
| incumbent | myga | timing11200 | 8 | 0.570 | 0.558 | 3.328 | 784 | pass |
| incumbent | ulsg | shipped | 1 | 0.003 | 0.003 | 0.406 | 95 | pass |
| incumbent | ulsg | timing9000 | 8 | 0.657 | 0.631 | 3.525 | 743 | pass |
| incumbent | va | shipped | 1 | 0.011 | 0.012 | 0.582 | 116 | pass |
| incumbent | va | timing6647 | 8 | 0.850 | 0.855 | 6.578 | 862 | pass |
| incumbent | dv01 | shipped | 1 | 0.141 | 0.137 | 1.237 | 413 | pass |
| incumbent | dv01 | twins1050 | 8 | 1.515 | 1.387 | 7.004 | 3843 | pass |


## Asset step

1 worker, 3 separate processes per platform, each a first run and the entry's warm runs (25 at cac62ffa); placement left to the operating system (not pinned). first: median over the processes; warm minimum, median and 10th-90th percentile over every warm run; the processes' medians side by side. The asset step has no loop-converted or GPU form (not applicable).

| platform | first s | warm min s | warm median s | p10-p90 s | process medians s | warm runs | checks | check (first process) | run peak MB | start-up s | build s | build peak MB | flags used | loop / GPU form | anomalies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | 0.0352 | 0.0312 | 0.0341 | 0.0329-0.0545 | 0.0346, 0.0346, 0.0333 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 297 | 0.366 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 0: first five warm runs 0.0419 s against last five 0.0337 s; process 1: first five warm runs 0.0417 s against last five 0.0335 s; process 2: first five warm runs 0.0394 s against last five 0.0340 s |
| rust | 0.0383 | 0.0363 | 0.0405 | 0.0370-0.0436 | 0.0410, 0.0408, 0.0372 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 42 | 0.014 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0410, 0.0408, 0.0372 differ by more than 5%; process 0: first five warm runs 0.0420 s against last five 0.0394 s |
| dotnet | 0.0796 | 0.0537 | 0.0564 | 0.0552-0.0612 | 0.0565, 0.0558, 0.0569 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 74 | 0.105 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 2: first five warm runs 0.0564 s against last five 0.0597 s |
| codon | 0.0487 | 0.0411 | 0.0452 | 0.0420-0.0460 | 0.0454, 0.0452, 0.0445 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 42 | 0.022 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 2: first five warm runs 0.0451 s against last five 0.0416 s |
| mojo | 0.0382 | 0.0349 | 0.0362 | 0.0353-0.0379 | 0.0354, 0.0362, 0.0368 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 44 | 0.028 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process 1: first five warm runs 0.0359 s against last five 0.0379 s |
| incumbent | 0.0364 | 0.0312 | 0.0350 | 0.0333-0.0363 | 0.0350, 0.0350, 0.0348 | 75 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 78 | 0.050 | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | - |
| cpp | 0.0345 | 0.0336 | 0.0338 | 0.0337-0.0339 | 0.0336, 0.0338, 0.0339 | 3 | pass/pass/pass | asset_months 102000/102000 in tol., 56598 bit-equal; asset_units 1125/1125 in tol., 904 bit-equal; solve bit-equal | 44 | not measured: needs every warm run (the entry reports the best only) | 2.3 | 168 | -std=gnu++17 -O3 -march=native -fno-fast-math | not applicable | the entry reports its best warm run only: minimum and median are over the processes' best runs |
| jax | not implemented | | | | | | | | | | | | | | | not applicable | |



## Every timed command

best: the best timed pass; spread: (slowest - fastest) / fastest over the timed passes; start-up: wall minus the warm-up (first) pass and every timed pass; CPU eff.: user CPU / wall / workers; peak RSS: the largest resident set of any process of the tree (wait4; recursive: the kit's measure); GPU MB: the back end's peak_device_mb, else the sampler's maximum minus the baseline (marked s); power: mean GPU power over the command (sampler). Flags: disturbed (1-minute load above 1.0 before it, or another GPU process).

| platform | form | model | book | policies | workers | prec | status | best s | passes | spread | warm-up s | start-up s | user s | sys s | CPU eff. | peak RSS MB | GPU MB | GPU W | transfer s | report s | chunk | launches | predicted s | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| codon | recursive | dv01 | shipped |  | 1 |  | ok | 0.1016 | 1 | not measured: one pass | 0.121 | 0.45 | 0.58 | 0.05 | 0.87 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.8234 | 1 | not measured: one pass | 2.006 | 12.64 | 37.98 | 0.37 | 0.29 | 396 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.463 | disturbed |
| codon | recursive | myga | shipped |  | 1 |  | ok | 0.0043 | 1 | not measured: one pass | 0.005 | 0.10 | 0.05 | 0.03 | 0.44 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.6833 | 1 | not measured: one pass | 0.726 | 4.65 | 14.40 | 0.08 | 0.30 | 49 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.523 | disturbed |
| codon | recursive | ulsg | shipped |  | 1 |  | ok | 0.0042 | 1 | not measured: one pass | 0.006 | 0.10 | 0.06 | 0.02 | 0.54 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.7069 | 1 | not measured: one pass | 0.766 | 4.92 | 15.03 | 0.07 | 0.29 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.547 | disturbed |
| codon | recursive | va | shipped |  | 1 |  | ok | 0.0166 | 1 | not measured: one pass | 0.020 | 0.16 | 0.13 | 0.03 | 0.67 | 44 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| codon | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.9409 | 1 | not measured: one pass | 1.040 | 6.35 | 19.93 | 0.13 | 0.30 | 132 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.684 | disturbed |
| dotnet | recursive | dv01 | shipped |  | 1 |  | ok | 0.3600 | 1 | not measured: one pass | 0.416 | 1.67 | 2.27 | 0.13 | 0.93 | 309 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 2.2395 | 1 | not measured: one pass | 3.904 | 4.89 | 41.70 | 0.28 | 0.47 | 452 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.686 | disturbed |
| dotnet | recursive | myga | shipped |  | 1 |  | ok | 0.0122 | 1 | not measured: one pass | 0.053 | 0.28 | 0.22 | 0.08 | 0.62 | 72 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.7138 | 1 | not measured: one pass | 1.384 | 1.63 | 13.98 | 0.05 | 0.47 | 62 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.519 | disturbed |
| dotnet | recursive | ulsg | shipped |  | 1 |  | ok | 0.0115 | 1 | not measured: one pass | 0.046 | 0.15 | 0.13 | 0.02 | 0.62 | 47 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.8219 | 1 | not measured: one pass | 1.375 | 1.87 | 15.26 | 0.08 | 0.47 | 88 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.634 | disturbed |
| dotnet | recursive | va | shipped |  | 1 |  | ok | 0.0472 | 1 | not measured: one pass | 0.094 | 0.24 | 0.30 | 0.02 | 0.79 | 63 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.8080 | 1 | not measured: one pass | 1.583 | 1.80 | 15.55 | 0.08 | 0.46 | 90 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.609 | disturbed |
| incumbent | recursive | dv01 | shipped |  | 1 |  | ok | 0.1366 | 1 | not measured: one pass | 0.141 | 1.03 | 1.06 | 0.20 | 0.81 | 413 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.3869 | 1 | not measured: one pass | 1.515 | 4.18 | 23.58 | 1.69 | 0.42 | 467 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.032 | disturbed |
| incumbent | recursive | myga | shipped |  | 1 |  | ok | 0.0030 | 1 | not measured: one pass | 0.003 | 0.52 | 0.42 | 0.07 | 0.81 | 98 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5582 | 1 | not measured: one pass | 0.570 | 2.26 | 10.73 | 0.24 | 0.40 | 91 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.408 | disturbed |
| incumbent | recursive | ulsg | shipped |  | 1 |  | ok | 0.0028 | 1 | not measured: one pass | 0.003 | 0.46 | 0.40 | 0.03 | 0.86 | 94 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.6312 | 1 | not measured: one pass | 0.657 | 2.31 | 11.96 | 0.20 | 0.42 | 85 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.523 | disturbed |
| incumbent | recursive | va | shipped |  | 1 |  | ok | 0.0123 | 1 | not measured: one pass | 0.011 | 0.62 | 0.55 | 0.05 | 0.85 | 116 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.8553 | 1 | not measured: one pass | 0.850 | 4.94 | 22.86 | 0.32 | 0.43 | 97 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.645 | disturbed |
| julia | recursive | dv01 | shipped |  | 1 |  | ok | 0.1673 | 1 | not measured: one pass | 0.172 | 0.71 | 0.89 | 0.11 | 0.84 | 308 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 3.0730 | 1 | not measured: one pass | 3.066 | 6.66 | 47.02 | 0.37 | 0.46 | 515 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.967 | disturbed |
| julia | recursive | myga | shipped |  | 1 |  | ok | 0.0044 | 1 | not measured: one pass | 0.005 | 0.32 | 0.23 | 0.06 | 0.69 | 258 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.7963 | 1 | not measured: one pass | 0.785 | 2.00 | 12.01 | 0.17 | 0.42 | 288 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.562 | disturbed |
| julia | recursive | ulsg | shipped |  | 1 |  | ok | 0.0049 | 1 | not measured: one pass | 0.005 | 0.32 | 0.21 | 0.08 | 0.66 | 263 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.8971 | 1 | not measured: one pass | 0.968 | 2.22 | 14.04 | 0.18 | 0.43 | 304 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.670 | disturbed |
| julia | recursive | va | shipped |  | 1 |  | ok | 0.0498 | 1 | not measured: one pass | 0.051 | 0.45 | 0.42 | 0.10 | 0.75 | 285 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| julia | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.9624 | 1 | not measured: one pass | 1.026 | 2.35 | 15.10 | 0.19 | 0.44 | 306 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.646 | disturbed |
| mojo | recursive | dv01 | shipped |  | 1 |  | ok | 0.1942 | 1 | not measured: one pass | 0.221 | 0.78 | 1.06 | 0.08 | 0.88 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 4.3359 | 1 | not measured: one pass | 4.390 | 8.89 | 64.73 | 1.05 | 0.46 | 73 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 3.292 | disturbed |
| mojo | recursive | myga | shipped |  | 1 |  | ok | 0.0061 | 1 | not measured: one pass | 0.007 | 0.10 | 0.06 | 0.00 | 0.57 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | myga | timing11200 | 11200 | 8 |  | ok | 1.2539 | 1 | not measured: one pass | 1.264 | 2.74 | 19.22 | 0.24 | 0.46 | 138 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.939 | disturbed |
| mojo | recursive | ulsg | shipped |  | 1 |  | ok | 0.0050 | 1 | not measured: one pass | 0.007 | 0.08 | 0.05 | 0.01 | 0.53 | 43 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 1.4086 | 1 | not measured: one pass | 1.475 | 3.10 | 21.79 | 0.37 | 0.46 | 190 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.038 | disturbed |
| mojo | recursive | va | shipped |  | 1 |  | ok | 0.0177 | 1 | not measured: one pass | 0.023 | 0.14 | 0.12 | 0.01 | 0.65 | 43 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| mojo | recursive | va | timing6647 | 6647 | 8 |  | ok | 1.5527 | 1 | not measured: one pass | 1.544 | 3.47 | 23.55 | 0.68 | 0.45 | 249 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.173 | disturbed |
| rust | recursive | dv01 | shipped |  | 1 |  | ok | 0.0806 | 1 | not measured: one pass | 0.083 | 0.32 | 0.38 | 0.06 | 0.78 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.5014 | 1 | not measured: one pass | 1.622 | 4.79 | 29.20 | 0.39 | 0.46 | 163 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.174 | disturbed |
| rust | recursive | myga | shipped |  | 1 |  | ok | 0.0028 | 1 | not measured: one pass | 0.004 | 0.07 | 0.03 | 0.01 | 0.44 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.5332 | 1 | not measured: one pass | 0.554 | 1.81 | 10.53 | 0.02 | 0.45 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.406 | disturbed |
| rust | recursive | ulsg | shipped |  | 1 |  | ok | 0.0026 | 1 | not measured: one pass | 0.004 | 0.07 | 0.03 | 0.01 | 0.41 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | ulsg | timing9000 | 9000 | 8 |  | ok | 0.5714 | 1 | not measured: one pass | 0.589 | 1.95 | 11.26 | 0.01 | 0.45 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.424 | disturbed |
| rust | recursive | va | shipped |  | 1 |  | ok | 0.0087 | 1 | not measured: one pass | 0.012 | 0.11 | 0.07 | 0.02 | 0.49 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| rust | recursive | va | timing6647 | 6647 | 8 |  | ok | 0.5524 | 1 | not measured: one pass | 0.561 | 1.99 | 11.33 | 0.04 | 0.46 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.437 | disturbed |

## Builds

generate s and compile s as the back end reports them (generate_s, build_s); rebuild: the same build command once more with nothing changed; generated source and artefacts: files under the back end's folder written by the build (tool-chain folders not counted). Recursive builds ran all at once (information only).

| platform | kind | model | prec | status | wall s | generate s | compile s | rebuild, no change s | peak RSS MB | CPU s | generated lines | artefacts MB | pgo | pgo train s | log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| julia | recursive-build | myga |  | ok | 26.65 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 610 | 18.0 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/myga/clean.log |
| julia | recursive-build | ulsg |  | ok | 26.48 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 619 | 17.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/unseen/clean.log |
| julia | recursive-build | va |  | ok | 33.29 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 710 | 22.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/julia/va/clean.log |
| rust | recursive-build | myga |  | ok | 36.30 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 288 | 23.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/myga/clean.log |
| rust | recursive-build | ulsg |  | ok | 34.88 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 283 | 23.0 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/unseen/clean.log |
| rust | recursive-build | va |  | ok | 30.68 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 292 | 27.2 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/va/clean.log |
| dotnet | recursive-build | myga |  | ok | 30.78 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 329 | 17.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/myga/clean.log |
| dotnet | recursive-build | ulsg |  | ok | 26.69 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 327 | 14.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/unseen/clean.log |
| dotnet | recursive-build | va |  | ok | 24.59 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 330 | 14.6 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/va/clean.log |
| codon | recursive-build | myga |  | ok | 40.23 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 700 | 27.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/myga/clean.log |
| codon | recursive-build | ulsg |  | ok | 40.18 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 700 | 26.5 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/unseen/clean.log |
| codon | recursive-build | va |  | ok | 33.04 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 781 | 29.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/codon/va/clean.log |
| mojo | recursive-build | myga |  | ok | 51.51 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 482 | 33.3 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/myga/clean.log |
| mojo | recursive-build | ulsg |  | ok | 44.66 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 487 | 31.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/unseen/clean.log |
| mojo | recursive-build | va |  | ok | 38.55 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 742 | 48.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/mojo/va/clean.log |
| cpp | build | asset |  | ok | 2.25 | not measured: not reported | not measured: not reported | not measured: not run | 168 | 2.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | cpp/logs/asset-build.log |
| incumbent | recursive-build | myga |  | ok | 124.00 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 557 | 94.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/myga/clean.log |
| incumbent | recursive-build | ulsg |  | ok | 79.33 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 532 | 85.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/unseen/clean.log |
| incumbent | recursive-build | va |  | ok | 149.30 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 819 | 156.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/va/clean.log |

## Set-up

not measured: no setup.json (setup_wsl.sh writes it)
