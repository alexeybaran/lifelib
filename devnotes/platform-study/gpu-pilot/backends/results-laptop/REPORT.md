# Laptop benchmark under WSL2: report (stage full, after the laptop fixes and the phase 3 rerun)

Branch `claude/loop-gpu-pilot`; gated code 52211287, branch head at the run 0925d0bc (the only later change is
3 lines of `backends/PROMPT-LAPTOP-WSL.md`). Toolkit kit ref cac62ffa.

This revision follows the laptop fixes 1 to 9 (`FIXES-LAPTOP.md`; commits 4f485ff8, 07ddb561, dc9c4f3e, 1141e044,
fbce83a0, adf45eb6, 26f84b3f, fd4be97d and this one). The tables are copied unchanged from `summary-full.md`,
`DIAGNOSTICS.md` and `results-full.json`, as the last `run_platforms.py --stage full --recheck` wrote them, or are
computed from those files.

**Where the numbers come from:**

| run | when (UTC, 2026-12-11) | what it gives in this report |
|---|---|---|
| Original run (`--stage full`) | 00:03 to 01:40 | Phase 1: builds, shipped-book checks (GPU shipped books too). Phase 2: CPU loop, recursive, asset step, placement, workers. The CPU and recursive tables. |
| Fix reruns (fixes 2b, 3, 4, 5, 7) | 02:02 to 02:52 | The loop f32 shipped cells (2b); Mojo recursive MYGA, ULSG, VA (5); .NET DV01 data-prep and loop shipped f64 (5); Mojo GPU shipped books (7). Their GPU large-book cells are superseded by the phase 3 rerun. |
| **Phase 3 rerun** (fix 9) | GPU builds 03:03 to 03:13, phase 3 03:13 to 03:47 | **The GPU result of record:** every GPU cell at 100,000 and 1,000,000 policies (DV01: twins1050, 10,500, 35,000), the labelled extras, the GPU precision tests, both GPU calibrations. All seven platforms, clean builds, final code. |

The original phase 3 results are kept in `before-fixes/original-phase3/`: journal records, drift series, GPU
totals, DV01 sensitivities, and `phase3-original.tsv`, every cell with its time and check. Earlier versions of the
verdicts are in `before-fixes/original-run/`.

## Machine and conditions

| item | value |
|---|---|
| CPU | AMD Ryzen 7 5800H (8 cores, 16 logical processors) |
| GPU | NVIDIA GeForce RTX 3070 Laptop GPU, 8192 MiB |
| driver | 621.47 (Windows); CUDA 13.5 as reported by nvidia-smi; NVIDIA-SMI inside WSL 620.85.01 |
| Windows | Windows 11 Pro 10.0.26300 |
| WSL | WSL 3.0.5, WSL2; `.wslconfig`: memory=24GB, processors=16 |
| Linux | Ubuntu 24.04.5 LTS, kernel 6.18.58.1-microsoft-standard-WSL2; 23.5 GB visible, 16 logical CPUs |
| system Python | 3.12.3 (gcc 13.3.0) |
| power | on mains, Windows power mode "Best performance": original run confirmed by the owner; fix 5 and the phase 3 rerun read from Windows (battery status on AC, AC overlay Best performance) |
| original run | `run_platforms.py --stage full`, 102.6 min elapsed against 97.9 predicted (phase 1: 37.3 against 30.6; phase 2: 31.9 against 28.9; phase 3: 33.3 against 38.5) |
| phase 3 rerun | 43.4 min elapsed: GPU builds 9.5 min against 8.0 predicted, phase 3 33.9 min against 30.5. Other programs closed by the owner first (the Windows Settings app and the NVIDIA overlay were still listed as windows) |

No tool chain complained that the driver or CUDA version was too new or unsupported.

## Summary of the verdicts

- **Everything passes.** Every platform passes every check of every form, and every precision test:
  - julia, rust, dotnet, codon and mojo: data-prep 4/4, loop/GPU checks 47/47, recursive 12/12, precision 15/15;
  - cpp: 47/47 and 15/15; jax: 44/44 and 16/16; the incumbent: recursive 12/12.
- **What changed from the original run** (`FIXES-LAPTOP.md`):
  - Large-book VA: the totals tolerance of a book of N (fix 1).
  - The precision test's files rule and the loop f32 test (fix 2).
  - Julia GPU DV01's CS01 (fix 3).
  - Mojo GPU DV01's host memory (fix 4).
  - Cells that had never run: Mojo recursive, .NET DV01 f64 (fix 5).
  - The DV01 books without a reference, now checked across back ends (fix 6).
  - Mojo's GPU form built with contraction off (fix 7, coordinator's decision A).
  - The GPU calibration in f32 and f64 (fix 8).
  - The clean phase 3 rerun (fix 9).
- **Still open:** nothing fails. Information:
  - The GPU calibration rose again right after cpp's cells, by +22.4% (f32). Its 60-second repeat read +0.7%, and
    the f64 calibration read +1.2% at the same moment. See "Phase 3 rerun".
  - 24 cells differ from the original phase 3 by more than 10%: 11 of cpp's (all faster now), Mojo's f64 cells
    (slower: contraction off) and some of JAX's.
- **Other:** incumbent PGO none. No run was refused for a build stamp. Nothing was cut; three JAX GPU f64 cells at
  1,000,000 policies were skipped by prediction, in both runs.

### Best platform per model and form

From the combined tables below:
- GPU columns: the phase 3 rerun;
- loop and recursive columns: the original run;
- check: pass (f64), or the largest relative difference against the reference (f32).

| model | form | best platform | seconds @ policies | policies/s | x incumbent | check | next best |
|---|---|---|---|---|---|---|---|
| myga | recursive 1w | rust | 2.712 s @ 11,200 | 4,130 | x1.1 | pass | codon 3,315/s |
| myga | recursive 8w | rust | 0.503 s @ 11,200 | 22,262 | x1.2 | pass | codon 19,700/s |
| myga | loop f64 1w | cpp | 0.555 s @ 11,200 | 20,190 | x5.5 | pass | codon 18,649/s |
| myga | loop f64 8w | cpp | 0.862 s @ 100,000 | 115,969 | x6.2 | pass | rust 102,573/s |
| myga | loop f32 8w | rust | 0.910 s @ 100,000 | 109,849 | x5.9 | rel 1.5e-05 | cpp 108,135/s |
| myga | GPU f32 | julia | 0.537 s @ 1,000,000 | 1,862,382 | x99.3 | rel 1.5e-05 | codon 1,538,274/s |
| myga | GPU f64 | rust | 2.566 s @ 1,000,000 | 389,678 | x20.8 | pass | codon 380,631/s |
| myga | incumbent recursive 8w (baseline) | incumbent | 0.597 s @ 11,200 | 18,757 | x1 | | |
| ulsg | recursive 1w | rust | 2.869 s @ 9,000 | 3,137 | x1.2 | pass | codon 2,523/s |
| ulsg | recursive 8w | rust | 0.541 s @ 9,000 | 16,643 | x1.2 | pass | codon 13,692/s |
| ulsg | loop f64 1w | cpp | 0.381 s @ 9,000 | 23,625 | x8.9 | pass | rust 20,144/s |
| ulsg | loop f64 8w | cpp | 0.730 s @ 100,000 | 136,898 | x10.1 | pass | rust 124,138/s |
| ulsg | loop f32 8w | cpp | 0.733 s @ 100,000 | 136,470 | x10.1 | rel 2.3e-05 | rust 119,738/s |
| ulsg | GPU f32 | julia | 0.439 s @ 1,000,000 | 2,279,737 | x168.6 | rel 2.4e-05 | dotnet 2,213,399/s |
| ulsg | GPU f64 | julia | 2.108 s @ 1,000,000 | 474,459 | x35.1 | pass | cpp 473,452/s |
| ulsg | incumbent recursive 8w (baseline) | incumbent | 0.666 s @ 9,000 | 13,523 | x1 | | |
| va | recursive 1w | rust | 2.605 s @ 6,647 | 2,551 | x1.4 | pass | codon 1,713/s |
| va | recursive 8w | rust | 0.510 s @ 6,647 | 13,026 | x1.5 | pass | dotnet 9,579/s |
| va | loop f64 1w | cpp | 0.651 s @ 6,647 | 10,207 | x5.5 | pass | codon 8,475/s |
| va | loop f64 8w | cpp | 1.794 s @ 100,000 | 55,735 | x6.3 | pass | rust 49,010/s |
| va | loop f32 8w | cpp | 1.736 s @ 100,000 | 57,614 | x6.5 | rel 1.0e-04 | rust 48,913/s |
| va | GPU f32 | cpp | 2.967 s @ 1,000,000 | 337,023 | x38.2 | rel 1.0e-04 | codon 293,307/s |
| va | GPU f64 | rust | 6.802 s @ 1,000,000 | 147,008 | x16.7 | pass | codon 141,911/s |
| va | incumbent recursive 8w (baseline) | incumbent | 0.754 s @ 6,647 | 8,814 | x1 | | |
| dv01 | recursive 1w | rust | 7.846 s @ 1,050 | 134 | x0.8 | pass | codon 121/s |
| dv01 | recursive 8w | codon | 1.484 s @ 1,050 | 708 | x0.9 | pass | rust 677/s |
| dv01 | loop f64 1w | cpp | 2.888 s @ 1,050 | 364 | x2.2 | pass | codon 352/s |
| dv01 | loop f64 8w | cpp | 0.454 s @ 1,050 | 2,313 | x3.0 | pass | julia 2,156/s |
| dv01 | loop f32 8w | julia | 0.411 s @ 1,050 | 2,554 | x3.3 | rel 1.8e-01 | cpp 2,492/s |
| dv01 | GPU f32 | julia | 0.392 s @ 35,000 | 89,180 | x115.6 | n/a | dotnet 88,758/s |
| dv01 | GPU f64 | dotnet | 1.522 s @ 10,500 | 6,900 | x8.9 | pass | rust 6,893/s |
| dv01 | incumbent recursive 8w (baseline) | incumbent | 1.361 s @ 1,050 | 772 | x1 | | |

### Pass / fail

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

Original run, as first written. It had fewer cells: before fix 2b there was no loop f32 shipped cell, nor its
precision test.

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 4/4 | 39/44 | - | 12/12 | 4/12 | 0 |
| rust | 4/4 | 40/44 | - | 12/12 | 6/12 | 0 |
| dotnet | 3/4 | 38/44 | - | 12/12 | 5/12 | 5 |
| codon | 4/4 | 40/44 | - | 12/12 | 6/12 | 0 |
| mojo | 4/4 | 35/44 | - | 3/12 | 4/12 | 9 |
| incumbent | 0/0 | 0/0 | - | 12/12 | 0/0 | 0 |
| cpp | 4/4 | 40/44 | - | 0/0 | 6/12 | 0 |
| jax | 4/4 | 40/41 | - | 0/0 | 6/12 | 0 |

## Combined tables per model

Each cell is the best timed pass at the largest book that form ran; policies/s; `x` is the speed-up over the
incumbent's recursive row on the same number of workers (GPU against 8). Checks: pass/FAIL (f64), largest
relative difference (f32), n/a (no reference for that book). Explanation from `summary-full.md`:

Stage `full`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

Source of each column:
- **recursive 1w, 8w:** the original run, except Mojo's MYGA, ULSG and VA (fix 5 rerun).
- **loop f64 1w, 8w; loop f32 8w:** the original run.
- **GPU f32, GPU f64:** the phase 3 rerun, every platform.
- **GPU f32 / loop f64 8w:** the rerun's GPU against the original run's loop.

### myga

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

### ulsg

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

### va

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

### dv01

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

Notes on these tables:
- Mojo's GPU columns are built with contraction off (fix 7). Its contraction cost is in "Mojo's contraction setting"
  below.
- Mojo's recursive MYGA, ULSG and VA (fix 5 rerun) run at x0.4 to x0.6 of the incumbent. Its recursive DV01, from
  the original run, is at x0.3. So the slow recursive Mojo is not peculiar to the rerun; it was not investigated.
- DV01's GPU columns show the 35,000 and 10,500 books, which have no reference (n/a here). The 10,500 f64 cells
  are judged against the other back ends (next section; all pass, phase 3 rerun).

### DV01 books without a reference: each platform against the median of the others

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

## Phase 3 rerun (the GPU result of record)

**How.**
- `--forget` marked the GPU builds, the phase 3 GPU runs and the labelled extras of all seven platforms (218
  journal records) for rerun.
- Then: `--platforms julia,rust,dotnet,codon,mojo,cpp,jax --parts gpu,precision,extras --only '^(gpu-run \S+
  (100000|1000000|twins1050|10500|35000) |extra )' --no-report --calibrate phase3-rerun`, then `--recheck`.
- Clean start: each platform's GPU model build folders were removed (Codon, Mojo and JAX keep one build folder for
  all models, so theirs was removed whole). Then every GPU build f64 and f32, every phase 3 cell, the labelled
  extras, the GPU precision tests, and the GPU calibration in f32 and f64 (fix 8).
- Phases 1 and 2 were not rerun. The GPU precision tests read the shipped-book GPU outputs of phase 1, which this
  rerun did not repeat: the original run's, and Mojo's from fix 7.

**Calibrations** (cpp, MYGA, 100,000; best of 3). Change against the first of each series:

| when | original f32 s | change | rerun f32 s | change | rerun f64 s | change |
|---|---|---|---|---|---|---|
| phase 3 start | 0.0673 | +0.0% | 0.0685 | +0.0% | 0.2662 | +0.0% |
| after julia | 0.0666 | -1.0% | 0.0684 | -0.3% | 0.2658 | -0.2% |
| after rust | 0.0689 | +2.3% | 0.0691 | +0.8% | 0.2693 | +1.2% |
| after dotnet | 0.0690 | +2.5% | 0.0688 | +0.3% | 0.2690 | +1.0% |
| after codon | 0.0682 | +1.4% | 0.0695 | +1.4% | 0.2716 | +2.0% |
| after mojo | 0.0686 | +2.0% | 0.0696 | +1.5% | 0.2877 | +8.1% |
| after mojo, repeated after 60 s | - | - | - | - | 0.2729 | +2.5% |
| after cpp | 0.0839 | +24.7% | 0.0839 | +22.4% | 0.2694 | +1.2% |
| after cpp, repeated after 60 s | - | - | 0.0690 | +0.7% | - | - |
| after jax | 0.0713 | +6.0% | 0.0695 | +1.4% | 0.2706 | +1.6% |
| phase 3 end | 0.0714 | +6.1% | 0.0696 | +1.5% | 0.2696 | +1.3% |

- The +22.4% after cpp came back to +0.7% on its 60-second repeat. At the same moment the f64 calibration read
  +1.2%.
- A likely cause, not proven: cpp's labelled extra (`PILOT_GPU_UNSORTED=1`, MYGA 1,000,000 f32) rebuilds cpp's
  MYGA GPU f32 binary with the switch and then rebuilds it without. That binary is the f32 calibration's own, so
  the "after cpp" calibration is the first run of a freshly built binary. The f64 calibration binary is not
  rebuilt, and it did not rise.
- The original run's +24.7% after cpp is the same pattern. Its later +6.0% and +6.1% (after jax, at the end) did not
  recur: +1.4% and +1.5% in the rerun.
- The f64 calibration read +8.1% after Mojo and +2.5% on its repeat. Mojo's last cells were its contraction-on
  extra (ULSG 1,000,000).
- So in the rerun, no calibration stayed more than 2.5% off the first beyond its repeat.

**Cells that differ from the original phase 3 by more than 10%.** Calibrations are given as best s (change against
the first of the series):

| platform | model | book | prec | original s | rerun s | change | original calibration f32 after the platform | rerun calibration f32 after | rerun calibration f64 after |
|---|---|---|---|---|---|---|---|---|---|
| julia | myga | 1000000 | f64 | 2.7125 | 3.0882 | +13.9% | 0.0666 (-1.0%) | 0.0684 (-0.3%) | 0.2658 (-0.2%) |
| julia | myga | 1000000 | f32 | 0.6453 | 0.5369 | -16.8% | 0.0666 (-1.0%) | 0.0684 (-0.3%) | 0.2658 (-0.2%) |
| dotnet | va | 100000 | f32 | 0.5269 | 0.4036 | -23.4% | 0.0690 (+2.5%) | 0.0688 (+0.3%) | 0.2690 (+1.0%) |
| dotnet | va | 1000000 | f32 | 5.3543 | 4.1748 | -22.0% | 0.0690 (+2.5%) | 0.0688 (+0.3%) | 0.2690 (+1.0%) |
| mojo | myga | 100000 | f64 | 0.3199 | 0.4174 | +30.5% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | myga | 1000000 | f64 | 3.8304 | 4.4070 | +15.1% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | ulsg | 1000000 | f64 | 3.4279 | 4.3219 | +26.1% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| mojo | dv01 | 10500 | f64 | 2.7306 | 3.3415 | +22.4% | 0.0686 (+2.0%) | 0.0696 (+1.5%) | 0.2877 (+8.1%), 0.2729 (+2.5%) |
| cpp | myga | 100000 | f64 | 0.3037 | 0.2684 | -11.6% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 1000000 | f64 | 3.5468 | 2.7146 | -23.5% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 100000 | f32 | 0.0790 | 0.0695 | -12.1% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | myga | 1000000 | f32 | 0.8116 | 0.6596 | -18.7% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | ulsg | 100000 | f64 | 0.2964 | 0.2104 | -29.0% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | ulsg | 1000000 | f64 | 3.4624 | 2.1121 | -39.0% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 100000 | f64 | 0.7816 | 0.6387 | -18.3% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 1000000 | f64 | 9.9379 | 8.0798 | -18.7% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | va | 100000 | f32 | 0.3579 | 0.3171 | -11.4% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | dv01 | twins1050 | f64 | 0.1923 | 0.1427 | -25.8% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| cpp | dv01 | 10500 | f64 | 2.2235 | 1.8256 | -17.9% | 0.0839 (+24.7%) | 0.0839 (+22.4%), 0.0690 (+0.7%) | 0.2694 (+1.2%) |
| jax | myga | 1000000 | f32 | 2.0562 | 2.3124 | +12.5% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | ulsg | 100000 | f32 | 0.3773 | 0.4288 | +13.7% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | dv01 | twins1050 | f32 | 0.4159 | 0.4725 | +13.6% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | dv01 | 35000 | f32 | 6.4050 | 5.1243 | -20.0% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |
| jax | myga PILOT_JAX_MEMO_ALL=1 | 100000 | f32 | 0.2151 | 0.2379 | +10.6% | 0.0713 (+6.0%) | 0.0695 (+1.4%) | 0.2706 (+1.6%) |

Reading these:
- **cpp:** all 11 cells faster now, by 12% to 39%. In the original run cpp's cells ran 01:26:28 to 01:27:48, just
  before the +24.7% calibration. The calibration just before them, after mojo, read +2.0%.
  - Since the rerun points to the calibration's own rebuild as the cause of the +24.7%, that reading does not
    explain the slow cells.
  - Why cpp's original cells were slower is not known.
- **Mojo f64:** MYGA, ULSG 1,000,000 and DV01 10,500 are 15% to 30% slower now. That is the contraction-off setting
  (fix 7); the original run had contraction on. ULSG 1,000,000 f64 costs +42% in this run (next section).
- **dotnet VA f32:** 22% to 23% faster. **julia MYGA:** f64 1,000,000 +14%, f32 1,000,000 -17%. **JAX:** four f32
  cells, -20% to +14%, and its memo extra +11%.
  - The calibrations around them were within 2.5% in both runs.
  - The causes were not investigated. JAX's GPU times vary most from run to run.
- Every other GPU cell and extra is within 10% of the original: 102 of the 126 compared. The two Mojo
  contraction-on extras are new, so there was nothing to compare them with.

## Mojo's contraction setting (fix 7)

The same rerun, ULSG 1,000,000. Mojo's GPU form is built with `--fp-mode contract=off`, and the labelled extra
`PILOT_GPU_CONTRACT=fast` builds it with contraction on (the old behaviour). The cost of the setting:

| ULSG 1,000,000 | contraction off (the setting) s | contraction on (PILOT_GPU_CONTRACT=fast) s | cost of off | check off | check on |
|---|---|---|---|---|---|
| f64 | 4.322 | 3.045 | +41.9% | pass | FAIL |
| f32 | 1.064 | 1.079 | -1.3% | rel 2.4e-05 | rel 4.1e-03 |

- With contraction on, ULSG f64 fails its check (policies 0 and 4: round_n flips), and ULSG f32 is at 4.1e-03
  against the others' 2.4e-05.
- An earlier, separate measurement at 100,000 (fix 4, 3 reps) gave f64 0.295 s off against 0.243 s on (+21%),
  and f32 0.108 s both.
- Mojo's contraction-on ULSG 1,000,000 f64 has taken different times in different sessions: 3.43 s in the original
  run, 2.44 to 2.61 s after fix 4, and 3.04 s in this rerun. Its f64 times vary between sessions more than the
  calibration does, so the +42% is this rerun's figure, not a constant.
- MYGA, VA and DV01 f64 have no contraction-on extra. Against the original run (contraction on) they are +15% to
  +30% (MYGA), +4% to +7% (VA) and +2% to +22% (DV01) slower, but across two runs.

## Labelled extras: gain or loss of each switch

The same cell without the switch:
- GPU: the phase 3 rerun's main cell;
- loop: the original run's phase 2 cell (the extra itself ran in the phase 3 rerun).

A negative change means the switch is faster.

| platform | switch | model | form | book | workers | prec | with the switch s | without s (source) | change | check with the switch |
|---|---|---|---|---|---|---|---|---|---|---|
| julia | PILOT_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.6759 | 0.5369 (phase 3 rerun) | +25.9% | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | myga | gpu | 100000 | 1 | f32 | 0.1112 | 0.1134 (phase 3 rerun) | -2.0% | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | dv01 | gpu | twins1050 | 1 | f32 | 0.0295 | 0.0255 (phase 3 rerun) | +15.8% | f32: information |
| rust | RB_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.2915 | 1.1213 (phase 3 rerun) | +15.2% | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | myga | loop | timing | 1 | f64 | 0.7818 | 1.1146 (original run, phase 2) | -29.9% | pass |
| dotnet | PILOT_HOIST=1 | dv01 | loop | twins1050 | 1 | f64 | 3.6957 | 4.6351 (original run, phase 2) | -20.3% | n/a |
| dotnet | PILOT_HOIST=1 | myga | gpu | 100000 | 1 | f32 | 0.0956 | 0.0769 (phase 3 rerun) | +24.4% | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.0187 | 0.0169 (phase 3 rerun) | +10.9% | f32: information |
| dotnet | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.0268 | 0.7611 (phase 3 rerun) | +34.9% | rel 1.5e-05 |
| codon | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.8241 | 0.6501 (phase 3 rerun) | +26.8% | rel 1.5e-05 |
| mojo | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.3868 | 1.1666 (phase 3 rerun) | +18.9% | rel 1.5e-05 |
| mojo | PILOT_GPU_CONTRACT=fast | ulsg | gpu | 1000000 | 1 | f64 | 3.0449 | 4.3219 (phase 3 rerun) | -29.5% | FAIL |
| mojo | PILOT_GPU_CONTRACT=fast | ulsg | gpu | 1000000 | 1 | f32 | 1.0787 | 1.0645 (phase 3 rerun) | +1.3% | rel 4.1e-03 |
| cpp | PILOT_GPU_UNSORTED=1 | myga | gpu | 1000000 | 1 | f32 | 1.0176 | 0.6596 (phase 3 rerun) | +54.3% | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | loop | timing | 1 | f64 | 2.0180 | 2.1659 (original run, phase 2) | -6.8% | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | loop | twins1050 | 1 | f64 | 18.1824 | 17.7569 (original run, phase 2) | +2.4% | n/a |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | gpu | 100000 | 1 | f32 | 0.2379 | 0.2274 (phase 3 rerun) | +4.6% | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.4196 | 0.4725 (phase 3 rerun) | -11.2% | f32: information |
| jax | PILOT_JAX_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 2.2626 | 2.3124 (phase 3 rerun) | -2.2% | rel 1.5e-05 |

- **Horizon order turned off** (julia, rust, dotnet, codon, mojo, cpp: `*SORT=0` / `UNSORTED=1`, MYGA 1,000,000
  f32): every back end is slower without it, by 15% (rust) to 54% (cpp). JAX's switch changes little (-2.2%).
- **Rust `RB_GPU_MATHS=libm`:** MYGA -2.0%, DV01 twins1050 f32 +15.8%.
- **.NET `PILOT_HOIST=1`:** loop faster (MYGA timing -30%, DV01 -20%, against phase 2), GPU slower (+24%, +11%).
- **JAX `PILOT_JAX_MEMO_ALL=1`:** loop MYGA -6.8%, DV01 +2.4%; GPU MYGA +4.6%, DV01 -11.2%.
- **Mojo `PILOT_GPU_CONTRACT=fast`:** f64 -29.5% (the setting costs +42%), f32 +1.3%. Its f64 check FAILs.

### Labelled extras (not in the main tables)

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

### GPU: fixed cost and per-policy cost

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

Source: the phase 3 rerun.

### Drift (calibration commands)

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

Source:
- rows without a prefix: the original run;
- rows marked `phase3-rerun:`: the phase 3 rerun (f32 and f64).

The same series side by side are under "Phase 3 rerun". In the original run, the GPU cells in the window of its
+24.7% reading were these:
- cpp's phase 3 GPU cells (01:26:28 to 01:27:48 UTC) ran between the "after mojo" (+2.0%) and "after cpp" (+24.7%)
  calibrations.
- jax's (01:27:54 to 01:39:41) ran between "after cpp" and "after jax" (+6.0%).
- julia, rust, dotnet, codon and mojo ran earlier, while it read -1.0% to +2.5%.

### Profile guidance of the recursive builds

- julia: recursive: the kit's main entry
- rust: recursive: the kit's main entry
- dotnet: .NET recursive: the kit's main entry, PILOT_VARIANT=tuned-pgo (run.sh default): the JIT dynamic PGO on; no build-time PGO
- codon: recursive: the kit's main entry
- mojo: recursive: the kit's main entry
- incumbent: incumbent PGO: none (verified from compile log: 2 compile command lines (asset_first.log, asset_tuned.log), none with -fprofile-generate or -fprofile-use; the model builds print no compile commands, so also: no -fprofile in the build code (src/pgo.py not run) or in CFLAGS, 0 .gcda profile files, 0 built modules with gcov instrumentation)

### Recursive builds (the kit; information only: on the laptop the six platforms build at once)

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

Source: the original run; Mojo's rows from fix 5's rerun of the kit build.

### Asset step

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

Source: the original run.

### Worker placement (start of phase 2)

MYGA 100,000 f64 on 8 workers with the back end's default placement and with the alternative; the faster is used for that platform's 8- and 16-worker loop cells. Task size: as the back end reports it (no task-size switch was named, so none was tried). .NET and Rust have no placement switch.

| platform | default s | alternative | alternative s | used | task size reported |
|---|---|---|---|---|---|
| julia | 1.1368 | PILOT_PIN=0 | 1.1309 | alternative | not measured: not reported |
| codon | 0.9953 | PILOT_BIND_CORES=1 | 0.9572 | alternative | not measured: not reported |
| mojo | 1.0669 | PILOT_PIN=0 | 1.0565 | alternative | 1563 |
| cpp | 0.8712 | OMP_PLACES=cores OMP_PROC_BIND=spread | 0.8656 | alternative | 1563 |
| jax | 0.8700 | PILOT_JAX_CPU_PIN=none | 0.9002 | default | 4096 |

### Workers: loop f64 per-policy rates on 1, 8 and 16 workers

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

Source of both tables: the original run.

### Skipped by prediction (pass above 30 s)

- jax gpu myga 1000000 x1 f64: predicted 65 s
- jax gpu ulsg 1000000 x1 f64: predicted 47 s
- jax gpu va 1000000 x1 f64: predicted 75 s

The same three JAX cells were skipped by prediction in the phase 3 rerun (predicted 62, 46 and 78 s). Nothing was
cut.

## Precision tests

| platform | model | form | book | against | verdict | substantive sub-tests | worst ratio | failing sub-tests |
|---|---|---|---|---|---|---|---|---|
| julia | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.406 |  |
| julia | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.406 |  |
| julia | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.345 |  |
| julia | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.345 |  |
| julia | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.359 |  |
| julia | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.359 |  |
| julia | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| julia | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| julia | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| julia | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| julia | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| julia | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| julia | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.291 |  |
| julia | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| julia | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| rust | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.402 |  |
| rust | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.402 |  |
| rust | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.342 |  |
| rust | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.342 |  |
| rust | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.357 |  |
| rust | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.357 |  |
| rust | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| rust | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| rust | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| rust | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| rust | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| rust | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| rust | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| rust | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| rust | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| dotnet | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.406 |  |
| dotnet | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.406 |  |
| dotnet | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.342 |  |
| dotnet | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.342 |  |
| dotnet | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.357 |  |
| dotnet | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.357 |  |
| dotnet | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| dotnet | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| dotnet | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| dotnet | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| dotnet | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| dotnet | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| dotnet | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.291 |  |
| dotnet | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| dotnet | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| codon | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.402 |  |
| codon | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.402 |  |
| codon | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.342 |  |
| codon | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.342 |  |
| codon | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.356 |  |
| codon | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.356 |  |
| codon | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| codon | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| codon | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| codon | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| codon | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| codon | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| codon | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| codon | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| codon | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| mojo | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.446 |  |
| mojo | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.446 |  |
| mojo | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.374 |  |
| mojo | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.374 |  |
| mojo | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.406 |  |
| mojo | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.406 |  |
| mojo | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| mojo | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| mojo | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| mojo | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| mojo | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.291 |  |
| mojo | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.291 |  |
| cpp | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.316 |  |
| cpp | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.316 |  |
| cpp | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.342 |  |
| cpp | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.342 |  |
| cpp | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.356 |  |
| cpp | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.356 |  |
| cpp | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| cpp | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| cpp | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| cpp | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| cpp | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| cpp | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| cpp | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| cpp | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| cpp | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| jax | dv01 | loop | twins1050 | own f64 | PASS | 2/2 pass | 0.237 |  |
| jax | dv01 | loop | twins1050 | reference f64 | PASS | 2/2 pass | 0.237 |  |
| jax | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.284 |  |
| jax | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.284 |  |
| jax | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.239 |  |
| jax | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.239 |  |
| jax | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| jax | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| jax | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| jax | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| jax | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| jax | ulsg | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| jax | va | loop | shipped | own f64 | PASS | 6/6 pass | 0.295 |  |
| jax | va | loop | shipped | reference f64 | PASS | 6/6 pass | 0.295 |  |
| jax | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.305 |  |
| jax | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.305 |  |

Sources:
- the GPU tests: run again in the phase 3 rerun, on the shipped-book outputs of phase 1 (the original run's, and
  Mojo's from fix 7);
- the loop tests: the fix reruns (2b; DV01 from the original run).

The full per-test table (every sub-test, value, limit and ratio) is the section "Precision tests, every test" of
`summary-full.md`.

Changes from the original run:
- Fix 2a: the files rule. Every GPU f32 test of MYGA, ULSG and VA had been marked FAIL only because neither folder
  has a timing book.
- Fix 2b: the loop f32 test now runs.
- Fixes 3, 4 and 5: the DV01 tests of Julia, Mojo and .NET pass.
- Fix 7: Mojo ULSG GPU f32 against the reference passes (0.129; was 4.11).

## Large-book VA verdicts (resolved by fix 1)

In the original run, all 25 VA cells at 100,000 and 1,000,000 policies failed, each on one value of 14,700:
withdrawals at month 212.
- All seven back ends compute 2.307522182342608 for shipped policy 15 at that month.
- The reference holds 2.3075221816706493 (relative 2.9e-10, within the shipped check).
- The runner's reference of a book of N repeats the shipped policies, so the difference grew past the fixed totals
  tolerance (2.9e-6 against 2.0e-6 at 100,000).
- Fix 1 carries the per-value tolerance through the repeats. The cells pass with largest error / tolerance 0.0020,
  in the original run's outputs and in the phase 3 rerun's.
- Its absolute part (N x 1e-6) is loose for totals of small magnitude; see Recommendations.
- The totals of every 100,000- and 1,000,000-policy cell are in `totals/<platform>/<model>/<variant>/`, with
  `totals/SHA256SUMS`. The GPU ones are now the phase 3 rerun's; the original run's GPU totals are in
  `before-fixes/original-phase3/totals/`.

## Failures and check failures

### Failed commands

None: no command failed in the fix reruns or the phase 3 rerun. In the original run 15 commands failed:
- .NET DV01 data-prep, loop shipped f64 and GPU shipped f64: `models/dv01/inputs/` did not exist yet.
- Mojo's recursive MYGA, ULSG and VA builds (pandas missing for the system python3; the runner took `run_all.sh`'s
  exit code 0) and their 9 runs.

All were rerun in fix 5 and pass. The coordinator's runner (be923fff) now makes the DV01 inputs first, judges the
kit build from `steps.tsv`, and puts the toolkit Python first on PATH for kit commands.

### Check failures of completed runs (f64)

None: every completed f64 cell passes its check.

The only failing check anywhere is the labelled extra Mojo `PILOT_GPU_CONTRACT=fast` ULSG 1,000,000 f64: contraction
on, kept to measure the setting's cost.

## Anomalies (DIAGNOSTICS.md), each with its evidence

Counts per section, after the recheck (original run, fix reruns and the phase 3 rerun together):

| section | entries |
|---|---|
| skipped | 3 |
| disturbed | 428 |
| start-up > 10 s | 72 |
| prediction off > 2x | 91 |
| pass spread > 10% | 63 |
| implicit build | 24 |
| drift > 5% | 3 |
| > 2x from the other platforms' median | 59 |
| asset | 4 |
| 8-worker speed-up < 4x | 2 |

- disturbed: the 1-minute load before the command was above 1.0. Most follow 8- and 16-worker runs of the
  benchmark itself, or the builds just before a rerun's cells; information.
- drift > 5%: see "Phase 3 rerun" and "Drift".
- precision ratio > 0.8:
  - none
- 8-worker speed-up < 4x:
  - codon recursive va: 3.97x
  - jax loop f64 dv01: 3.55x (per-policy rates)
- asset:
  - julia: process 0: first five warm runs 0.0383 s against last five 0.0335 s
  - julia: process 1: first five warm runs 0.0389 s against last five 0.0325 s
  - julia: process 2: first five warm runs 0.0393 s against last five 0.0331 s
  - rust: process medians 0.0417, 0.0397, 0.0404 differ by more than 5%
- outside tolerance, start-up > 10 s, prediction off > 2x, pass spread > 10%, > 2x from the other platforms'
  median, implicit build: listed in full in `DIAGNOSTICS.md`.

## Set-up and fixes

Set-up: `bash backends/setup_wsl.sh` ended "set-up: finished WITH PROBLEMS: recursive-rust recursive-dotnet
recursive-codon recursive-mojo". After set-up fixes S1 to S4 it ended "set-up: OK".
- The loop/GPU back ends set up first time: julia 10 s, rust 12 s, dotnet 10 s, codon 431 s, mojo 1 s, cpp 3 s,
  jax 5 s.
- The recursive set-up took 1336 s.

Set-up fixes (installation only):
- S1: `python3-numpy` for the system python3.
- S2: `pilot-package/unseen-inputs` fetched by hand.
- S3: the owner corrected the GitHub token.
- S4: a Python 3.13 venv (`~/claude/py313-venv`, the hash-locked numpy 2.5.3 and pandas 3.0.5) for the Mojo
  recursive set-up. Also passed as `--toolkit-python` in the reruns.
- S5: `models/dv01/inputs/` made during phase 1.

Fixes after the run (`FIXES-LAPTOP.md`; each back end changed has a line in `backends/ASSEMBLED.md`):

| fix | fault | change | result |
|---|---|---|---|
| 1 | totals of a book of N judged with the per-value tolerance | runner: `Refs.totals_tol`, `--recheck` | 25 VA cells FAIL -> pass |
| 2a | precision test failed a file missing in both folders | `precision/precision_check.py` | 41 GPU f32 tests FAIL -> PASS |
| 2b | loop f32 precision test never ran (no shipped book) | runner `plan()`; `--only`, `--no-report`, `--forget` | 21 cells rerun, 22 tests PASS |
| 3 | Julia GPU DV01: `part_cf` not zeroed between chunks | `julia/src/gpu_nested.jl` line 207 | Julia DV01 all pass |
| 4 | Mojo GPU DV01: host report read freed lists | back end replaced by e3c646ed; `mojo/drv/dv01_gpu.mojo` `gpu()` | DV01 all pass; ULSG traced to contraction |
| 5 | cells that never ran (Mojo recursive; .NET DV01 f64) | none (coordinator's runner be923fff) | all pass |
| 6 | DV01 books without a reference never judged | runner: `dv01_cross` | 10,500 f64: all seven pass |
| 7 | Mojo GPU ULSG: contraction flips round_n (decision A) | `mojo/adapter.py` `gpu_fp()`: contract=off; `mojo/drv/gpu_main.mojo` host_err | Mojo 47/47, 15/15; device pow 1.98 ulp |
| 8 | GPU calibration f32 only, not repeated (decision B) | runner: f32 and f64 calibration, repeat after 60 s, `--calibrate` | used in fix 9 |
| 9 | phase 3 on the final code (decision C) | none; clean rerun of phase 3 | the GPU result of record |

## Recommendations

1. Calibration binary: build the GPU calibration in its own folder (or skip cpp's MYGA labelled extra), so that no
   labelled extra rebuilds it. The +22.4% / +24.7% "after cpp" readings look like a first run after that rebuild,
   not drift.
2. Fix 1's carried tolerance: its absolute part (N x 1e-6) is loose for totals of small magnitude.
   - Carrying the relative part alone would not admit the VA value, so a tighter rule needs the reference's
     policy-15 withdrawals at month 212 recomputed first.
   - The coordinator's call.
3. cpp's original phase 3 cells were 12% to 39% slower than in the rerun, with no calibration to explain it. For
   timing comparisons across platforms, use the phase 3 rerun.
4. Mojo: its contraction-off GPU setting costs +42% on ULSG 1,000,000 f64 and nothing in f32. A contraction-on
   build with per-function protection of the model's rounding (not available in Mojo now: `--fp-mode` is per
   build) would recover it.
5. `setup_wsl.sh`: check `unseen-inputs` and `va-inputs` separately; and fetch the toolkit with one credential
   entry (the set-up asked about 8 times).
6. Add a reference for the DV01 10,500 and 35,000 books, or keep fix 6's cross-back-end check as the verdict.
