# Laptop benchmark, stage quick

Machine: {"os": "Ubuntu 24.04.5 LTS", "kernel": "6.18.44-fc-v1478", "wsl": false, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "logical_cpus": 4, "threads_per_core": "1", "memory_gb": 15.7, "gpu": null, "cuda_driver": null, "python3": "3.13.18", "gcc": "gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0", "taskset": true} (full record: environment.json)

0.3 min elapsed against 2.2 predicted. Anomalies: DIAGNOSTICS.md; output agreement: agreement.md; every command: runs.jsonl; machine state at 1 Hz: samples.csv.

Predicted minutes, stage quick (what is left in this folder):

| platform | recursive | asset | loop | precision | extra | calibration | total |
|---|---|---|---|---|---|---|---|
| rust | 0.0 | 0.2 | 0.0 | 0.1 | n/a | n/a | 0.3 |
| cpp | n/a | 0.5 | 0.0 | 0.1 | n/a | n/a | 0.6 |
| dotnet | 0.0 | 0.2 | 0.0 | 0.1 | 0.5 | n/a | 0.8 |
| incumbent | 0.0 | 0.2 | n/a | n/a | n/a | n/a | 0.2 |
| (calibration) | n/a | n/a | n/a | n/a | n/a | 0.4 | 0.4 |
| **all** | **0.0** | **1.0** | **0.0** | **0.3** | **0.5** | **0.4** | **2.2** |

## Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| rust | 2/2 | 8/8 | - | 4/4 | 6/6 | 0 |
| dotnet | 2/2 | 8/8 | - | 4/4 | 6/6 | 0 |
| incumbent | 0/0 | 0/0 | - | 4/4 | 0/0 | 0 |
| cpp | 2/2 | 8/8 | - | 0/0 | 6/6 | 0 |

Stage `quick`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

## myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 0.805 s @ 11,200 (13,909/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| rust | - | 0.608 s @ 11,200 (18,416/s, x1.3; pass) | - | 0.171 s @ 11,200 (65,661/s, x4.7; pass) | 0.191 s @ 11,200 (58,554/s, x4.2; rel 1.5e-05) | - | - |  |
| dotnet | - | 0.827 s @ 11,200 (13,540/s, x1.0; pass) | - | 0.199 s @ 11,200 (56,141/s, x4.0; pass) | 0.196 s @ 11,200 (57,089/s, x4.1; rel 1.5e-05) | - | - |  |
| cpp | n/a | n/a | - | 0.195 s @ 11,200 (57,583/s, x4.1; pass) | 0.164 s @ 11,200 (68,204/s, x4.9; rel 1.5e-05) | - | - |  |

## dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | - | 2.032 s @ 1,050 (517/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| rust | - | 1.722 s @ 1,050 (610/s, x1.2; pass) | - | 0.776 s @ 1,050 (1,354/s, x2.6; pass) | 0.904 s @ 1,050 (1,162/s, x2.2; rel 1.8e-01) | - | - |  |
| dotnet | - | 3.314 s @ 1,050 (317/s, x0.6; pass) | - | 0.981 s @ 1,050 (1,070/s, x2.1; pass) | 0.810 s @ 1,050 (1,296/s, x2.5; rel 1.7e-01) | - | - |  |
| cpp | n/a | n/a | - | 0.805 s @ 1,050 (1,304/s, x2.5; pass) | 0.830 s @ 1,050 (1,265/s, x2.4; rel 1.7e-01) | - | - |  |

## Profile guidance of the recursive builds

- rust: recursive: the kit's main entry
- dotnet: .NET recursive: the kit's main entry, PILOT_VARIANT=tuned-pgo (run.sh default): the JIT dynamic PGO on; no build-time PGO
- incumbent: incumbent PGO: none (verified from compile log: 2 compile command lines (asset_first.log, asset_tuned.log), none with -fprofile-generate or -fprofile-use; the model builds print no compile commands, so also: no -fprofile in the build code (src/pgo.py not run) or in CFLAGS, 0 .gcda profile files, 0 built modules with gcov instrumentation)

## Recursive builds (the kit; information only: on the laptop the six platforms build at once)

| platform | model | clean build s | native prep s | peak build MB |
|---|---|---|---|---|
| rust | myga | 13.7 | 0.1 | 371 |
| rust | ulsg | 15.8 | 0.1 | 372 |
| rust | va | 20.3 | 0.1 | 368 |
| dotnet | myga | 25.0 |  | 343 |
| dotnet | ulsg | 26.9 |  | 341 |
| dotnet | va | 30.6 |  | 344 |
| incumbent | myga | 124.4 |  | 557 |
| incumbent | ulsg | 96.5 |  | 532 |
| incumbent | va | 196.0 |  | 822 |

## Recursive runs (first and warm pass, peak memory, check)

| platform | model | book | workers | first s | warm s | process s | peak MB | check |
|---|---|---|---|---|---|---|---|---|
| rust | myga | shipped | 1 | 0.008 | 0.003 | 0.054 | 7 | pass |
| rust | myga | timing11200 | 8 | 0.563 | 0.608 | 2.408 | 13 | pass |
| rust | dv01 | shipped | 1 | 0.104 | 0.084 | 0.373 | 24 | pass |
| rust | dv01 | twins1050 | 8 | 1.702 | 1.722 | 6.937 | 162 | pass |
| dotnet | myga | shipped | 1 | 0.096 | 0.020 | 0.605 | 43 | pass |
| dotnet | myga | timing11200 | 8 | 1.876 | 0.827 | 4.814 | 58 | pass |
| dotnet | dv01 | shipped | 1 | 0.721 | 0.490 | 2.585 | 130 | pass |
| dotnet | dv01 | twins1050 | 8 | 4.923 | 3.314 | 15.700 | 413 | pass |
| incumbent | myga | shipped | 1 | 0.006 | 0.005 | 0.907 | 92 | pass |
| incumbent | myga | timing11200 | 8 | 0.949 | 0.805 | 4.727 | 738 | pass |
| incumbent | dv01 | shipped | 1 | 0.218 | 0.206 | 1.826 | 406 | pass |
| incumbent | dv01 | twins1050 | 8 | 2.109 | 2.032 | 10.917 | 3781 | pass |


## Asset step

1 worker, 3 separate processes per platform, each a first run and the entry's warm runs (25 at a2302972); placement left to the operating system (not pinned). first: median over the processes; warm minimum, median and 10th-90th percentile over every warm run; the processes' medians side by side. The asset step has no loop-converted or GPU form (not applicable).

| platform | first s | warm min s | warm median s | p10-p90 s | process medians s | warm runs | checks | check (first process) | run peak MB | start-up s | build s | build peak MB | flags used | loop / GPU form | anomalies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rust | 0.0517 | 0.0498 | 0.0500 | 0.0499-0.0772 | 0.0500, 0.0498, 0.0839 | 3 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 42 | not measured: needs every warm run (the entry reports the best only) | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0500, 0.0498, 0.0839 differ by more than 5% |
| dotnet | 0.1380 | 0.0965 | 0.1029 | 0.0978-0.1053 | 0.1059, 0.1029, 0.0965 | 3 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 61 | not measured: needs every warm run (the entry reports the best only) | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.1059, 0.1029, 0.0965 differ by more than 5% |
| incumbent | 0.0642 | 0.0412 | 0.0447 | 0.0419-0.0519 | 0.0447, 0.0537, 0.0412 | 3 | pass/pass/pass | asset_months 102000/102000 in tol., 102000 bit-equal; asset_units 1125/1125 in tol., 1125 bit-equal; solve bit-equal | 81 | not measured: needs every warm run (the entry reports the best only) | not measured: built in the kit's set-up (not timed separately) | not measured: built in the kit's set-up | not measured: the kit's build | not applicable | process medians 0.0447, 0.0537, 0.0412 differ by more than 5% |
| cpp | 0.0534 | 0.0407 | 0.0425 | 0.0411-0.0484 | 0.0499, 0.0425, 0.0407 | 3 | pass/pass/pass | asset_months 102000/102000 in tol., 56598 bit-equal; asset_units 1125/1125 in tol., 904 bit-equal; solve bit-equal | 50 | not measured: needs every warm run (the entry reports the best only) | 2.7 | 168 | -std=gnu++17 -O3 -march=native -fno-fast-math | not applicable | process medians 0.0499, 0.0425, 0.0407 differ by more than 5% |

## Labelled extras (not in the main tables)

The same cell with a back end's switch on, built with it and rebuilt without it afterwards.

| platform | switch | model | form | book | workers | prec | best s | policies/s | check |
|---|---|---|---|---|---|---|---|---|---|
| dotnet | PILOT_HOIST=1 | myga | loop | timing | 1 | f64 | 0.674 | 16,625 | pass |
| dotnet | PILOT_HOIST=1 | dv01 | loop | twins1050 | 1 | f64 | 3.206 | 327 | pass |

## Drift (calibration commands)

| calibration | when | best s | change against the first |
|---|---|---|---|
| cpu cpp myga timing x1 f64 | after cpp | 0.5904 | +0.0% |
| cpu cpp myga timing x1 f64 | after dotnet | 0.7293 | +23.5% |
| cpu cpp myga timing x1 f64 | after incumbent | 0.7631 | +29.3% |
| cpu cpp myga timing x1 f64 | phase 1 end | 0.6117 | +3.6% |
| cpu cpp myga timing x1 f64 | phase 1 start | 0.5921 | +0.3% |
| cpu cpp myga timing x1 f64 | after rust | 0.8176 | +38.5% |
| cpu cpp myga timing x1 f64 | after cpp | 0.7544 | +27.8% |
| cpu cpp myga timing x1 f64 | after dotnet | 0.5983 | +1.4% |
| cpu cpp myga timing x1 f64 | after incumbent | 0.6020 | +2.0% |
| cpu cpp myga timing x1 f64 | phase 1 end | 0.8278 | +40.2% |

## Precision tests, every test

| platform | model | form | book | variant | against | test | value | limit | ratio | result |
|---|---|---|---|---|---|---|---|---|---|---|
| rust | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 9.08e-07 | 1e-05 | 0.091 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| rust | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| rust | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| rust | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0018678894201108048 | 0.005 | 0.374 | PASS |
| rust | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.349397164483375e-05 | 0.005 | 0.011 | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| rust | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6306849059319084e-05 | 0.005 | 0.005 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0020286085871952866 | 0.005 | 0.406 | PASS |
| rust | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6306849062943155e-05 | 0.005 | 0.005 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, shipped book | 7.71e-07 | 1e-05 | 0.077 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (ii) cash-flow sums, timing book | 7.71e-07 | 1e-05 | 0.077 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | loop | shipped | f32 | own f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, shipped book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (i) monthly totals, timing book | 1.27e-04 | 0.001 | 0.127 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, shipped book | 7.71e-07 | 1e-05 | 0.077 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (ii) cash-flow sums, timing book | 7.71e-07 | 1e-05 | 0.077 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iii) state per policy, shipped book | 1.37e-05 | 0.001 | 0.014 | PASS |
| dotnet | myga | loop | shipped | f32 | reference f64 | (iv) discrete outcomes, shipped book | - | - | - | PASS |
| dotnet | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.0014836778013149995 | 0.005 | 0.297 | PASS |
| dotnet | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.350935213396859e-05 | 0.005 | 0.011 | PASS |
| dotnet | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0014836778017976763 | 0.005 | 0.297 | PASS |
| dotnet | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.350935213377669e-05 | 0.005 | 0.011 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.001483637546513579 | 0.005 | 0.297 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.629762727841764e-05 | 0.005 | 0.005 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.001483637544724398 | 0.005 | 0.297 | PASS |
| dotnet | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.6297627281800107e-05 | 0.005 | 0.005 | PASS |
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
| cpp | dv01 | loop | shipped | f32 | own f64 | total DV01 at time 0 (relative) | 0.001331615158441061 | 0.005 | 0.266 | PASS |
| cpp | dv01 | loop | shipped | f32 | own f64 | total CS01 at time 0 (relative) | 5.353299456764328e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | loop | shipped | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0013316151560273089 | 0.005 | 0.266 | PASS |
| cpp | dv01 | loop | shipped | f32 | reference f64 | total CS01 at time 0 (relative) | 5.353299456745138e-05 | 0.005 | 0.011 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total DV01 at time 0 (relative) | 0.0013714799158578812 | 0.005 | 0.274 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | own f64 | total CS01 at time 0 (relative) | 2.6273102271067013e-05 | 0.005 | 0.005 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total DV01 at time 0 (relative) | 0.0013714799159309171 | 0.005 | 0.274 | PASS |
| cpp | dv01 | loop | twins1050 | f32 | reference f64 | total CS01 at time 0 (relative) | 2.627310227444948e-05 | 0.005 | 0.005 | PASS |


## Every timed command

best: the best timed pass; spread: (slowest - fastest) / fastest over the timed passes; start-up: wall minus the warm-up (first) pass and every timed pass; CPU eff.: user CPU / wall / workers; peak RSS: the largest resident set of any process of the tree (wait4; recursive: the kit's measure); GPU MB: the back end's peak_device_mb, else the sampler's maximum minus the baseline (marked s); power: mean GPU power over the command (sampler). Flags: disturbed (1-minute load above 1.0 before it, or another GPU process).

| platform | form | model | book | policies | workers | prec | status | best s | passes | spread | warm-up s | start-up s | user s | sys s | CPU eff. | peak RSS MB | GPU MB | GPU W | transfer s | report s | chunk | launches | predicted s | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cpp | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0324 | 3 | 21.0% | 0.034 | 0.01 | 0.14 | 0.01 | 0.93 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.025 | disturbed |
| cpp | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0357 | 3 | 4.7% | 0.038 | 0.01 | 0.16 | 0.00 | 0.99 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.040 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.8299 | 3 | 6.5% | 0.863 | 0.01 | 13.48 | 0.00 | 0.49 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.329 | disturbed |
| cpp | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.8053 | 3 | 7.2% | 0.828 | 0.01 | 12.78 | 0.01 | 0.48 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.522 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0008 | 3 | 3.4% | 0.001 | 0.01 | 0.01 | 0.00 | 0.94 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0008 | 3 | 15.5% | 0.001 | 0.01 | 0.01 | 0.00 | 0.95 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| cpp | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1642 | 3 | 4.7% | 0.160 | 0.01 | 2.51 | 0.00 | 0.47 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.074 | disturbed |
| cpp | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1945 | 3 | 11.0% | 0.216 | 0.01 | 3.19 | 0.01 | 0.48 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.096 | disturbed |
| dotnet | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0589 | 3 | 96.9% | 0.130 | 0.10 | 0.56 | 0.01 | 1.08 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.029 | disturbed |
| dotnet | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0911 | 3 | 2.0% | 0.218 | 0.14 | 0.65 | 0.03 | 1.01 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.036 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.8101 | 3 | 13.2% | 1.187 | 0.12 | 13.46 | 0.03 | 0.44 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.371 | disturbed |
| dotnet | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.9811 | 3 | 5.4% | 1.327 | 0.12 | 16.45 | 0.04 | 0.46 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.466 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0095 | 3 | 7.3% | 0.020 | 0.15 | 0.15 | 0.04 | 0.78 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0042 | 3 | 7.2% | 0.013 | 0.11 | 0.11 | 0.01 | 0.86 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| dotnet | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1962 | 3 | 14.5% | 0.577 | 0.12 | 4.71 | 0.04 | 0.44 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.093 | disturbed |
| dotnet | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1995 | 3 | 4.8% | 0.461 | 0.10 | 4.13 | 0.04 | 0.44 | 51 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.101 | disturbed |
| dotnet | recursive | dv01 | shipped |  | 1 |  | ok | 0.4900 | 1 | not measured: one pass | 0.721 | 2.39 | 3.31 | 0.23 | 0.92 | 308 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 3.3139 | 1 | not measured: one pass | 4.923 | 7.54 | 59.93 | 0.32 | 0.47 | 412 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.686 | disturbed |
| dotnet | recursive | myga | shipped |  | 1 |  | ok | 0.0195 | 1 | not measured: one pass | 0.096 | 0.75 | 0.37 | 0.11 | 0.43 | 71 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| dotnet | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.8272 | 1 | not measured: one pass | 1.876 | 2.19 | 18.28 | 0.06 | 0.47 | 58 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.519 | disturbed |
| incumbent | recursive | dv01 | shipped |  | 1 |  | ok | 0.2059 | 1 | not measured: one pass | 0.218 | 1.49 | 1.59 | 0.23 | 0.83 | 406 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 2.0323 | 1 | not measured: one pass | 2.109 | 6.86 | 37.65 | 1.94 | 0.43 | 460 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.032 | disturbed |
| incumbent | recursive | myga | shipped |  | 1 |  | ok | 0.0053 | 1 | not measured: one pass | 0.006 | 0.99 | 0.70 | 0.10 | 0.70 | 92 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | disturbed |
| incumbent | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.8053 | 1 | not measured: one pass | 0.949 | 3.05 | 15.50 | 0.32 | 0.40 | 85 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.408 | disturbed |
| rust | loop | dv01 | shipped | 14 | 1 | f32 | ok | 0.0459 | 3 | 1.8% | 0.043 | 0.02 | 0.20 | 0.01 | 0.98 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.032 | disturbed |
| rust | loop | dv01 | shipped | 14 | 1 | f64 | ok | 0.0362 | 3 | 2.7% | 0.042 | 0.03 | 0.16 | 0.01 | 0.90 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.041 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f32 | ok | 0.9039 | 3 | 7.7% | 0.907 | 0.02 | 13.92 | 0.00 | 0.46 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.415 | disturbed |
| rust | loop | dv01 | twins1050 | 1050 | 8 | f64 | ok | 0.7757 | 3 | 14.0% | 0.881 | 0.02 | 12.75 | 0.01 | 0.47 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.527 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f32 | ok | 0.0009 | 3 | 15.8% | 0.001 | 0.02 | 0.02 | 0.01 | 0.70 | 49 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | shipped | 14 | 1 | f64 | ok | 0.0008 | 3 | 27.4% | 0.001 | 0.02 | 0.02 | 0.00 | 0.98 | 43 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.001 | disturbed |
| rust | loop | myga | timing | 11200 | 8 | f32 | ok | 0.1913 | 3 | 8.6% | 0.207 | 0.02 | 3.12 | 0.02 | 0.48 | 50 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.077 | disturbed |
| rust | loop | myga | timing | 11200 | 8 | f64 | ok | 0.1706 | 3 | 8.9% | 0.154 | 0.02 | 2.67 | 0.01 | 0.47 | 49 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.104 | disturbed |
| rust | recursive | dv01 | shipped |  | 1 |  | ok | 0.0838 | 1 | not measured: one pass | 0.104 | 0.34 | 0.40 | 0.06 | 0.76 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | - |
| rust | recursive | dv01 | twins1050 | 1050 | 8 |  | ok | 1.7216 | 1 | not measured: one pass | 1.702 | 5.29 | 32.00 | 0.38 | 0.46 | 162 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 1.174 | - |
| rust | recursive | myga | shipped |  | 1 |  | ok | 0.0030 | 1 | not measured: one pass | 0.008 | 0.13 | 0.05 | 0.01 | 0.34 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | not measured: no prediction | - |
| rust | recursive | myga | timing11200 | 11200 | 8 |  | ok | 0.6082 | 1 | not measured: one pass | 0.563 | 1.92 | 10.93 | 0.04 | 0.44 | 42 | n/a | n/a | n/a | not measured: not reported | not measured: not reported | not measured: not reported | 0.406 | - |

## Builds

generate s and compile s as the back end reports them (generate_s, build_s); rebuild: the same build command once more with nothing changed; generated source and artefacts: files under the back end's folder written by the build (tool-chain folders not counted). Recursive builds ran all at once (information only).

| platform | kind | model | prec | status | wall s | generate s | compile s | rebuild, no change s | peak RSS MB | CPU s | generated lines | artefacts MB | pgo | pgo train s | log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rust | recursive-build | myga |  | ok | 13.72 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 371 | 24.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/myga/clean.log |
| rust | recursive-build | ulsg |  | ok | 15.77 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 372 | 28.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/unseen/clean.log |
| rust | recursive-build | va |  | ok | 20.26 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 368 | 31.8 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/rust/va/clean.log |
| rust | loop-build | myga | f64 | ok | 4.36 | 0.04 | 4.26 | 2.72 | 185 | 3.5 | 2151 | 2.5 | not measured: not reported | not measured: not reported | rust/logs/loop-build-myga-f64.log |
| rust | loop-build | myga | f32 | ok | 3.25 | 0.04 | 3.15 | 3.18 | 190 | 3.2 | 2151 | 3.3 | not measured: not reported | not measured: not reported | rust/logs/loop-build-myga-f32.log |
| rust | loop-build | dv01 | f64 | ok | 2.99 | 0.04 | 2.89 | 3.00 | 204 | 3.0 | 2424 | 2.5 | not measured: not reported | not measured: not reported | rust/logs/loop-build-dv01-f64.log |
| rust | loop-build | dv01 | f32 | ok | 3.48 | 0.04 | 3.36 | 4.20 | 204 | 3.5 | 2424 | 2.5 | not measured: not reported | not measured: not reported | rust/logs/loop-build-dv01-f32.log |
| cpp | build | asset |  | ok | 2.69 | not measured: not reported | not measured: not reported | not measured: not run | 168 | 2.3 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | cpp/logs/asset-build.log |
| cpp | loop-build | myga | f64 | ok | 4.08 | 0.05 | 3.99 | 3.76 | 235 | 4.0 | 4529 | 0.5 | not measured: not reported | not measured: not reported | cpp/logs/loop-build-myga-f64.log |
| cpp | loop-build | myga | f32 | ok | 4.63 | 0.05 | 4.56 | 4.23 | 237 | 4.6 | 4532 | 1.1 | not measured: not reported | not measured: not reported | cpp/logs/loop-build-myga-f32.log |
| cpp | loop-build | dv01 | f64 | ok | 5.06 | 0.06 | 4.97 | 4.92 | 254 | 4.9 | 5024 | 1.1 | not measured: not reported | not measured: not reported | cpp/logs/loop-build-dv01-f64.log |
| cpp | loop-build | dv01 | f32 | ok | 4.71 | 0.04 | 4.64 | 5.30 | 256 | 4.6 | 5027 | 0.6 | not measured: not reported | not measured: not reported | cpp/logs/loop-build-dv01-f32.log |
| dotnet | recursive-build | myga |  | ok | 25.01 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 343 | 17.1 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/myga/clean.log |
| dotnet | recursive-build | ulsg |  | ok | 26.94 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 341 | 17.7 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/unseen/clean.log |
| dotnet | recursive-build | va |  | ok | 30.58 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 344 | 20.4 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/dotnet/va/clean.log |
| dotnet | loop-build | myga | f64 | ok | 4.02 | 0.08 | 3.82 | 3.57 | 181 | 4.5 | 2438 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f64.log |
| dotnet | loop-build | myga | f32 | ok | 3.62 | 0.09 | 3.39 | 3.29 | 182 | 4.6 | 2438 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-myga-f32.log |
| dotnet | loop-build | dv01 | f64 | ok | 3.48 | 0.10 | 3.25 | 3.52 | 182 | 4.4 | 2765 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f64.log |
| dotnet | loop-build | dv01 | f32 | ok | 3.89 | 0.14 | 3.64 | 3.40 | 183 | 5.2 | 2765 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/loop-build-dv01-f32.log |
| dotnet | loop-build (PILOT_HOIST=1) | myga | f64 | ok | 3.11 | 0.07 | 2.92 | 3.57 | 182 | 3.8 | 2438 | 0.2 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-myga-f64.log |
| dotnet | loop-build (PILOT_HOIST=1) | dv01 | f64 | ok | 3.29 | 0.12 | 3.05 | 3.52 | 182 | 4.2 | 2765 | 0.3 | not measured: not reported | not measured: not reported | dotnet/logs/extra-loop-build-dv01-f64.log |
| incumbent | recursive-build | myga |  | ok | 124.37 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 557 | 108.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/myga/clean.log |
| incumbent | recursive-build | ulsg |  | ok | 96.52 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 532 | 103.0 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/unseen/clean.log |
| incumbent | recursive-build | va |  | ok | 196.03 | not measured: not reported | not measured: not reported | not measured: recursive builds are not repeated | 822 | 204.9 | not measured: recursive: not measured | not measured: recursive: not measured | not measured: not reported | not measured: not reported | kit: builds/incumbent/va/clean.log |

## Data preparation

| platform | model | status | wall s | prepare s | output MB | peak RSS MB |
|---|---|---|---|---|---|---|
| rust | myga | ok | 0.04 | 0.015 | not measured: not kept | 42 |
| rust | dv01 | ok | 0.02 | 0.006 | not measured: not kept | 50 |
| cpp | myga | ok | 0.02 | 0.001 | not measured: not kept | 50 |
| cpp | dv01 | ok | 0.01 | 0.001 | not measured: not kept | 51 |
| dotnet | myga | ok | 0.26 | not measured: not reported | not measured: not kept | 51 |
| dotnet | dv01 | ok | 0.13 | not measured: not reported | not measured: not kept | 51 |

## Set-up

not measured: no setup.json (setup_wsl.sh writes it)
