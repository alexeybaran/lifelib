# Laptop benchmark under WSL2: report (stage full, revised after the laptop fixes)

Branch `claude/loop-gpu-pilot`; gated code 52211287, branch head at the run 0925d0bc (the only later change is
3 lines of `backends/PROMPT-LAPTOP-WSL.md`). Toolkit kit ref cac62ffa.

This revision follows the laptop fixes 1 to 6 (`FIXES-LAPTOP.md`; commits 4f485ff8, 07ddb561, dc9c4f3e, 1141e044,
fbce83a0, adf45eb6). The tables are copied unchanged from `summary-full.md`, `DIAGNOSTICS.md` and
`results-full.json` as the last `run_platforms.py --stage full --recheck` wrote them.
- Most numbers come from the original run (2026-12-11, 00:03 to 01:40 UTC).
- The cells listed under "Which numbers come from reruns" were run again after a fix, between 02:02 and 02:35 UTC.
  Their records replace the original ones in the tables; the replaced records are kept in `results-full.json`
  (`replaced_by_rerun`) and in `before-fixes/`.
- The verdicts as the original run first wrote them are in `before-fixes/original-run/` and in the table
  "Original run" below.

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
| power | on mains, Windows power mode "Best performance" (original run: confirmed by the owner; fix 5's reruns: read from Windows, AC and the Best performance overlay) |
| run | `run_platforms.py --stage full`, 102.6 min elapsed against 97.9 predicted (phase 1: 37.3 against 30.6; phase 2: 31.9 against 28.9; phase 3: 33.3 against 38.5) |

No tool chain complained that the driver or CUDA version was too new or unsupported.

## Summary of the verdicts (corrected)

- **Recursive form:** every platform passes every check, julia, rust, dotnet, codon, mojo and the incumbent 12/12
  each. Mojo's recursive MYGA, ULSG and VA come from a rerun (fix 5): in the original run their builds had failed
  for want of pandas, and the runner had not noticed.
- **Loop and GPU forms:** every cell passes on every back end, except Mojo's GPU ULSG f64 (shipped, 100,000 and
  1,000,000 policies).
  - The cause is traced to FMA contraction in Mojo's device code (fix 4). It is left at the platform's declared
    build mode, pending the coordinator's decision.
  - The large-book VA cells now pass. Their failure was the totals tolerance of a book of N, not the back ends
    (fix 1).
  - DV01 now passes everywhere:
    - Julia's CS01 at more than one chunk (fix 3);
    - Mojo's host report reading freed memory (fix 4);
    - the 10,500-policy books, now checked across back ends (fix 6);
    - .NET's DV01 f64 cells, which had never run (fix 5).
- **Precision tests:** all pass except Mojo GPU ULSG f32 against the reference f64 (monthly totals 4.1e-03 against
  1e-03; the same contraction cause). The "files: timing totals" failures were the test's files rule (fix 2a). The
  single-level loop f32 test now runs (fix 2b).
- **Other:** incumbent PGO none. No run was refused for a build stamp. Nothing was cut; three JAX GPU f64 cells at
  1,000,000 policies were skipped by prediction.

### Pass / fail

| platform | data-prep | loop/GPU checks pass | gpu-check-cpu ok | recursive checks pass | precision tests pass | errors |
|---|---|---|---|---|---|---|
| julia | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| rust | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| dotnet | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| codon | 4/4 | 47/47 | - | 12/12 | 15/15 | 0 |
| mojo | 4/4 | 44/47 | - | 12/12 | 14/15 | 0 |
| incumbent | 0/0 | 0/0 | - | 12/12 | 0/0 | 0 |
| cpp | 4/4 | 47/47 | - | 0/0 | 15/15 | 0 |
| jax | 4/4 | 44/44 | - | 0/0 | 16/16 | 0 |

Stage `full`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

Original run, as first written (fewer cells: before fix 2b there was no loop f32 shipped cell, nor its precision
test):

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

## Which numbers come from reruns

Every other number in this report comes from the original run.

| fix | cells run again | when (UTC) | build |
|---|---|---|---|
| 2b | loop f32 shipped book, 1 worker, MYGA, ULSG and VA, all seven back ends: 21 new cells (not in the original run) | 02:02-02:03 | the original run's loop f32 builds |
| 3 | Julia GPU DV01: shipped, twins1050 and 10,500 f64; shipped, twins1050 and 35,000 f32 | 02:13-02:15 | clean, with the fix |
| 5 | Mojo recursive MYGA, ULSG, VA: the kit build, shipped checks, timing books at 1 and 8 workers | 02:22-02:25 | the kit, clean |
| 5 | .NET DV01: data-prep, loop shipped f64, GPU shipped f64 | 02:24-02:25 | the original run's builds |
| 4 | Mojo GPU ULSG: shipped, 100,000 and 1,000,000, f64 and f32 | 02:31-02:32 | clean, toolkit e3c646ed, default build mode |
| 4 | Mojo GPU DV01: shipped, twins1050 and 10,500 f64; shipped, twins1050 and 35,000 f32 | 02:35 | clean, e3c646ed with the fix |

The precision tests of the models above were run again with their cells. No drift calibration was taken during the
reruns. They ran after the original run's calibration window.

Times of the rerun cells against the original run's (best seconds):

| platform | model | book | precision | original | rerun | change |
|---|---|---|---|---|---|---|
| julia | dv01 | shipped | f64 | 0.0369 | 0.0211 | -42.6% |
| julia | dv01 | shipped | f32 | 0.0208 | 0.0257 | +23.6% |
| julia | dv01 | twins1050 | f64 | 0.1619 | 0.1590 | -1.8% |
| julia | dv01 | 10500 | f64 | 1.8160 | 1.7934 | -1.2% |
| julia | dv01 | twins1050 | f32 | 0.0151 | 0.0156 | +3.3% |
| julia | dv01 | 35000 | f32 | 0.3918 | 0.3868 | -1.3% |
| mojo | ulsg | shipped | f64 | 0.0168 | 0.0166 | -1.2% |
| mojo | ulsg | shipped | f32 | 0.0052 | 0.0055 | +6.2% |
| mojo | ulsg | 100000 | f64 | 0.3401 | 0.2702 | -20.6% |
| mojo | ulsg | 1000000 | f64 | 3.4279 | 2.4586 | -28.3% |
| mojo | ulsg | 100000 | f32 | 0.1068 | 0.1085 | +1.5% |
| mojo | ulsg | 1000000 | f32 | 1.0747 | 1.0866 | +1.1% |
| mojo | dv01 | shipped | f64 | 0.0244 | 0.0257 | +5.4% |
| mojo | dv01 | shipped | f32 | 0.0063 | 0.0063 | +0.9% |
| mojo | dv01 | twins1050 | f64 | 0.2659 | 0.1780 | -33.1% |
| mojo | dv01 | 10500 | f64 | 2.7306 | 1.7487 | -36.0% |
| mojo | dv01 | twins1050 | f32 | 0.0275 | 0.0229 | -16.6% |
| mojo | dv01 | 35000 | f32 | 0.9080 | 0.7917 | -12.8% |

The shipped books are one small chunk (tens of milliseconds), so their changes are noise.

Observation (not acted on): Mojo's GPU f64 cells at 100,000 and more ran 20% to 36% faster in the rerun. Its f32
cells changed by about 1% (DV01 f32: 13% to 17%). Julia's DV01 f64 cells changed by 1% to 2%.
- The code is not the cause. The original run's own ULSG f64 binary (toolkit 6f81a68f, kept outside the
  repository) ran ULSG 1,000,000 f64 in 2.439 s and 2.546 s afterwards. e3c646ed's ran it in 2.475 s and
  2.612 s. In the original run, at 01:25 UTC, it had taken 3.428 s.
- So in the original run Mojo's f64 cells ran while the GPU was slower in f64. The GPU calibration (cpp MYGA
  f32) read +2.0% just after them, so an f32 calibration does not show this.
- The Mojo GPU f64 cells of the original run (MYGA, VA; ULSG and DV01 before the rerun) may therefore be slow by a
  similar amount. They were not rerun.

## Combined tables per model

Each cell is the best timed pass at the largest book that form ran; policies/s; `x` is the speed-up over the
incumbent's recursive row on the same number of workers (GPU against 8). Checks: pass/FAIL (f64), largest
relative difference (f32), n/a (no reference for that book). Explanation from `summary-full.md`:

Stage `full`. Seconds are the best timed pass (recursive: the kit's warm pass, the best of three in one process; loop: best of PILOT_REPS after a warm-up; GPU: kernel time over every chunk). Each cell is the largest book the form ran on that platform (policies shown); policies/s = policies / seconds. Speed-up (x) = the incumbent's recursive seconds per policy on the same number of workers (1 or 8; GPU against 8) / the cell's. A GPU speed-up over the CPU loop compares per-policy rates: the GPU's at its largest book with the loop's at 100,000 (DV01: twins1050), the largest CPU book. Checks: pass/FAIL of the checker (f64), the largest relative difference (f32), or n/a (a book without a reference).

### myga

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.070 s @ 11,200 (3,649/s; pass) | 0.597 s @ 11,200 (18,757/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 3.912 s @ 11,200 (2,863/s, x0.8; pass) | 0.796 s @ 11,200 (14,062/s, x0.7; pass) | 0.744 s @ 11,200 (15,051/s, x4.1; pass) | 1.120 s @ 100,000 (89,322/s, x4.8; pass) | 0.949 s @ 100,000 (105,389/s, x5.6; rel 1.5e-05) | 0.645 s @ 1,000,000 (1,549,775/s, x82.6; rel 1.5e-05) | 2.713 s @ 1,000,000 (368,660/s, x19.7; pass) | x17.4 |
| rust | 2.712 s @ 11,200 (4,130/s, x1.1; pass) | 0.503 s @ 11,200 (22,262/s, x1.2; pass) | 0.622 s @ 11,200 (17,994/s, x4.9; pass) | 0.975 s @ 100,000 (102,573/s, x5.5; pass) | 0.910 s @ 100,000 (109,849/s, x5.9; rel 1.5e-05) | 1.115 s @ 1,000,000 (896,946/s, x47.8; rel 1.5e-05) | 2.516 s @ 1,000,000 (397,499/s, x21.2; pass) | x8.7 |
| dotnet | 3.581 s @ 11,200 (3,127/s, x0.9; pass) | 0.657 s @ 11,200 (17,043/s, x0.9; pass) | 1.115 s @ 11,200 (10,049/s, x2.8; pass) | 1.570 s @ 100,000 (63,701/s, x3.4; pass) | 1.558 s @ 100,000 (64,194/s, x3.4; rel 1.5e-05) | 0.759 s @ 1,000,000 (1,318,310/s, x70.3; rel 1.5e-05) | 3.193 s @ 1,000,000 (313,229/s, x16.7; pass) | x20.7 |
| codon | 3.379 s @ 11,200 (3,315/s, x0.9; pass) | 0.569 s @ 11,200 (19,700/s, x1.1; pass) | 0.601 s @ 11,200 (18,649/s, x5.1; pass) | 0.983 s @ 100,000 (101,774/s, x5.4; pass) | 1.002 s @ 100,000 (99,769/s, x5.3; rel 1.5e-05) | 0.658 s @ 1,000,000 (1,520,452/s, x81.1; rel 1.5e-05) | 2.525 s @ 1,000,000 (395,993/s, x21.1; pass) | x14.9 |
| mojo | 6.867 s @ 11,200 (1,631/s, x0.4; pass) | 1.312 s @ 11,200 (8,538/s, x0.5; pass) | 0.704 s @ 11,200 (15,907/s, x4.4; pass) | 1.057 s @ 100,000 (94,652/s, x5.0; pass) | 0.989 s @ 100,000 (101,150/s, x5.4; rel 1.5e-05) | 1.149 s @ 1,000,000 (870,522/s, x46.4; rel 1.5e-05) | 3.830 s @ 1,000,000 (261,070/s, x13.9; pass) | x9.2 |
| cpp | n/a | n/a | 0.555 s @ 11,200 (20,190/s, x5.5; pass) | 0.862 s @ 100,000 (115,969/s, x6.2; pass) | 0.925 s @ 100,000 (108,135/s, x5.8; rel 1.5e-05) | 0.812 s @ 1,000,000 (1,232,173/s, x65.7; rel 1.5e-05) | 3.547 s @ 1,000,000 (281,941/s, x15.0; pass) | x10.6 |
| jax | n/a | n/a | 2.166 s @ 11,200 (5,171/s, x1.4; pass) | 0.882 s @ 25,000 (28,341/s, x1.5; pass) | 1.084 s @ 25,000 (23,057/s, x1.2; rel 1.5e-05) | 2.056 s @ 1,000,000 (486,345/s, x25.9; rel 1.5e-05) | 6.500 s @ 100,000 (15,385/s, x0.8; pass) | x17.2 |

### ulsg

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.382 s @ 9,000 (2,661/s; pass) | 0.666 s @ 9,000 (13,523/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 4.416 s @ 9,000 (2,038/s, x0.8; pass) | 0.729 s @ 9,000 (12,342/s, x0.9; pass) | 0.578 s @ 9,000 (15,576/s, x5.9; pass) | 1.044 s @ 100,000 (95,794/s, x7.1; pass) | 0.960 s @ 100,000 (104,188/s, x7.7; rel 2.3e-05) | 0.453 s @ 1,000,000 (2,208,207/s, x163.3; rel 2.4e-05) | 2.208 s @ 1,000,000 (452,824/s, x33.5; pass) | x23.1 |
| rust | 2.869 s @ 9,000 (3,137/s, x1.2; pass) | 0.541 s @ 9,000 (16,643/s, x1.2; pass) | 0.447 s @ 9,000 (20,144/s, x7.6; pass) | 0.806 s @ 100,000 (124,138/s, x9.2; pass) | 0.835 s @ 100,000 (119,738/s, x8.9; rel 2.3e-05) | 1.109 s @ 1,000,000 (901,907/s, x66.7; rel 2.4e-05) | 2.250 s @ 1,000,000 (444,473/s, x32.9; pass) | x7.3 |
| dotnet | 4.069 s @ 9,000 (2,212/s, x0.8; pass) | 0.708 s @ 9,000 (12,717/s, x0.9; pass) | 0.955 s @ 9,000 (9,423/s, x3.5; pass) | 1.749 s @ 100,000 (57,190/s, x4.2; pass) | 1.761 s @ 100,000 (56,786/s, x4.2; rel 2.3e-05) | 0.449 s @ 1,000,000 (2,224,806/s, x164.5; rel 2.4e-05) | 2.329 s @ 1,000,000 (429,345/s, x31.7; pass) | x38.9 |
| codon | 3.567 s @ 9,000 (2,523/s, x0.9; pass) | 0.657 s @ 9,000 (13,692/s, x1.0; pass) | 0.486 s @ 9,000 (18,525/s, x7.0; pass) | 0.968 s @ 100,000 (103,257/s, x7.6; pass) | 0.978 s @ 100,000 (102,259/s, x7.6; rel 2.3e-05) | 0.723 s @ 1,000,000 (1,382,492/s, x102.2; rel 2.4e-05) | 2.280 s @ 1,000,000 (438,535/s, x32.4; pass) | x13.4 |
| mojo | 6.865 s @ 9,000 (1,311/s, x0.5; pass) | 1.377 s @ 9,000 (6,538/s, x0.5; pass) | 0.469 s @ 9,000 (19,184/s, x7.2; pass) | 0.892 s @ 100,000 (112,076/s, x8.3; pass) | 0.871 s @ 100,000 (114,789/s, x8.5; rel 2.3e-05) | 1.087 s @ 1,000,000 (920,332/s, x68.1; rel 4.1e-03) | 2.459 s @ 1,000,000 (406,737/s, x30.1; FAIL) | x8.2 |
| cpp | n/a | n/a | 0.381 s @ 9,000 (23,625/s, x8.9; pass) | 0.730 s @ 100,000 (136,898/s, x10.1; pass) | 0.733 s @ 100,000 (136,470/s, x10.1; rel 2.3e-05) | 0.754 s @ 1,000,000 (1,326,786/s, x98.1; rel 2.4e-05) | 3.462 s @ 1,000,000 (288,815/s, x21.4; pass) | x9.7 |
| jax | n/a | n/a | 1.742 s @ 9,000 (5,166/s, x1.9; pass) | 0.984 s @ 25,000 (25,394/s, x1.9; pass) | 0.949 s @ 25,000 (26,341/s, x1.9; rel 2.2e-05) | 3.932 s @ 1,000,000 (254,341/s, x18.8; rel 2.2e-05) | 4.670 s @ 100,000 (21,415/s, x1.6; pass) | x10.0 |

### va

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 3.554 s @ 6,647 (1,870/s; pass) | 0.754 s @ 6,647 (8,814/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 4.329 s @ 6,647 (1,536/s, x0.8; pass) | 0.831 s @ 6,647 (8,002/s, x0.9; pass) | 1.014 s @ 6,647 (6,555/s, x3.5; pass) | 2.628 s @ 100,000 (38,053/s, x4.3; pass) | 2.389 s @ 100,000 (41,862/s, x4.7; rel 9.5e-05) | 3.859 s @ 1,000,000 (259,138/s, x29.4; rel 1.0e-04) | 10.411 s @ 1,000,000 (96,052/s, x10.9; pass) | x6.8 |
| rust | 2.605 s @ 6,647 (2,551/s, x1.4; pass) | 0.510 s @ 6,647 (13,026/s, x1.5; pass) | 0.793 s @ 6,647 (8,384/s, x4.5; pass) | 2.040 s @ 100,000 (49,010/s, x5.6; pass) | 2.044 s @ 100,000 (48,913/s, x5.5; rel 1.0e-04) | 3.917 s @ 1,000,000 (255,270/s, x29.0; rel 1.0e-04) | 6.613 s @ 1,000,000 (151,207/s, x17.2; pass) | x5.2 |
| dotnet | 3.965 s @ 6,647 (1,676/s, x0.9; pass) | 0.694 s @ 6,647 (9,579/s, x1.1; pass) | 1.612 s @ 6,647 (4,123/s, x2.2; pass) | 4.143 s @ 100,000 (24,139/s, x2.7; pass) | 4.166 s @ 100,000 (24,005/s, x2.7; rel 9.5e-05) | 5.354 s @ 1,000,000 (186,766/s, x21.2; rel 1.0e-04) | 7.566 s @ 1,000,000 (132,177/s, x15.0; pass) | x7.7 |
| codon | 3.879 s @ 6,647 (1,713/s, x0.9; pass) | 0.978 s @ 6,647 (6,798/s, x0.8; pass) | 0.784 s @ 6,647 (8,475/s, x4.5; pass) | 2.210 s @ 100,000 (45,247/s, x5.1; pass) | 2.189 s @ 100,000 (45,685/s, x5.2; rel 1.0e-04) | 3.435 s @ 1,000,000 (291,147/s, x33.0; rel 1.0e-04) | 6.860 s @ 1,000,000 (145,765/s, x16.5; pass) | x6.4 |
| mojo | 6.525 s @ 6,647 (1,019/s, x0.5; pass) | 1.327 s @ 6,647 (5,008/s, x0.6; pass) | 0.808 s @ 6,647 (8,225/s, x4.4; pass) | 2.336 s @ 100,000 (42,804/s, x4.9; pass) | 2.235 s @ 100,000 (44,742/s, x5.1; rel 1.0e-04) | 3.845 s @ 1,000,000 (260,061/s, x29.5; rel 1.0e-04) | 9.600 s @ 1,000,000 (104,167/s, x11.8; pass) | x6.1 |
| cpp | n/a | n/a | 0.651 s @ 6,647 (10,207/s, x5.5; pass) | 1.794 s @ 100,000 (55,735/s, x6.3; pass) | 1.736 s @ 100,000 (57,614/s, x6.5; rel 1.0e-04) | 3.137 s @ 1,000,000 (318,813/s, x36.2; rel 1.0e-04) | 9.938 s @ 1,000,000 (100,625/s, x11.4; pass) | x5.7 |
| jax | n/a | n/a | 5.050 s @ 6,647 (1,316/s, x0.7; pass) | 1.159 s @ 6,647 (5,738/s, x0.7; pass) | 1.120 s @ 6,647 (5,935/s, x0.7; rel 1.0e-04) | 17.722 s @ 1,000,000 (56,426/s, x6.4; rel 1.0e-04) | 7.458 s @ 100,000 (13,409/s, x1.5; pass) | x9.8 |

### dv01

| platform | recursive 1w | recursive 8w | loop f64 1w | loop f64 8w | loop f32 8w | GPU f32 | GPU f64 | GPU f32 / loop f64 8w |
|---|---|---|---|---|---|---|---|---|
| incumbent (baseline) | 6.308 s @ 1,050 (166/s; pass) | 1.361 s @ 1,050 (772/s; pass) | n/a | n/a | n/a | n/a | n/a |  |
| julia | 13.809 s @ 1,050 (76/s, x0.5; pass) | 2.575 s @ 1,050 (408/s, x0.5; pass) | 3.203 s @ 1,050 (328/s, x2.0; pass) | 0.487 s @ 1,050 (2,156/s, x2.8; pass) | 0.411 s @ 1,050 (2,554/s, x3.3; rel 1.8e-01) | 0.387 s @ 35,000 (90,476/s, x117.2; n/a) | 1.793 s @ 10,500 (5,855/s, x7.6; pass) | x42.0 |
| rust | 7.846 s @ 1,050 (134/s, x0.8; pass) | 1.551 s @ 1,050 (677/s, x0.9; pass) | 3.155 s @ 1,050 (333/s, x2.0; pass) | 0.501 s @ 1,050 (2,098/s, x2.7; pass) | 0.462 s @ 1,050 (2,274/s, x2.9; rel 1.7e-01) | 0.817 s @ 35,000 (42,840/s, x55.5; n/a) | 1.456 s @ 10,500 (7,210/s, x9.3; pass) | x20.4 |
| dotnet | 9.889 s @ 1,050 (106/s, x0.6; pass) | 1.958 s @ 1,050 (536/s, x0.7; pass) | 4.635 s @ 1,050 (227/s, x1.4; pass) | 0.697 s @ 1,050 (1,506/s, x2.0; pass) | 0.664 s @ 1,050 (1,581/s, x2.0; rel 1.8e-01) | 0.392 s @ 35,000 (89,214/s, x115.6; n/a) | 1.522 s @ 10,500 (6,899/s, x8.9; pass) | x59.3 |
| codon | 8.700 s @ 1,050 (121/s, x0.7; pass) | 1.484 s @ 1,050 (708/s, x0.9; pass) | 2.983 s @ 1,050 (352/s, x2.1; pass) | 0.493 s @ 1,050 (2,128/s, x2.8; pass) | 0.476 s @ 1,050 (2,207/s, x2.9; rel 1.7e-01) | 0.625 s @ 35,000 (55,982/s, x72.5; n/a) | 1.920 s @ 10,500 (5,468/s, x7.1; pass) | x26.3 |
| mojo | 24.675 s @ 1,050 (43/s, x0.3; pass) | 4.481 s @ 1,050 (234/s, x0.3; pass) | 3.338 s @ 1,050 (315/s, x1.9; pass) | 0.582 s @ 1,050 (1,804/s, x2.3; pass) | 0.511 s @ 1,050 (2,053/s, x2.7; rel 1.7e-01) | 0.792 s @ 35,000 (44,210/s, x57.3; n/a) | 1.749 s @ 10,500 (6,004/s, x7.8; pass) | x24.5 |
| cpp | n/a | n/a | 2.888 s @ 1,050 (364/s, x2.2; pass) | 0.454 s @ 1,050 (2,313/s, x3.0; pass) | 0.421 s @ 1,050 (2,492/s, x3.2; rel 1.7e-01) | 0.644 s @ 35,000 (54,329/s, x70.4; n/a) | 2.224 s @ 10,500 (4,722/s, x6.1; pass) | x23.5 |
| jax | n/a | n/a | 17.757 s @ 1,050 (59/s, x0.4; pass) | 4.999 s @ 1,050 (210/s, x0.3; pass) | 3.761 s @ 1,050 (279/s, x0.4; rel 1.7e-01) | 6.405 s @ 35,000 (5,464/s, x7.1; n/a) | 9.152 s @ 10,500 (1,147/s, x1.5; pass) | x26.0 |

Notes on these tables:
- From reruns (see above):
  - Mojo's recursive MYGA, ULSG and VA columns;
  - Mojo's GPU ULSG and DV01 columns;
  - Julia's GPU DV01 columns.
  
  Every other cell is from the original run.
- Mojo's recursive MYGA, ULSG and VA (rerun) run at x0.4 to x0.6 of the incumbent. Its recursive DV01, from the
  original run, is at x0.3. So the slow recursive Mojo is not peculiar to the rerun; it was not investigated.
- Mojo GPU ULSG f64 "FAIL": FMA contraction (fix 4), pending the coordinator. Its GPU f32 cell's 4.1e-03 is the
  same cause; the other back ends give 2.4e-05.
- DV01's GPU columns show the 35,000 and 10,500 books, which have no reference (n/a here). The 10,500 f64 cells
  are judged against the other back ends (next section; all pass). The twins1050 GPU verdicts are in "Pass / fail".

### DV01 books without a reference: each platform against the median of the others

Per value, with the tolerance of the shipped book carried through the N/14 repeats (laptop fix 6): dv01 and cs01 within (N/14) x (1e-6 + 1e-7 x |shipped reference|), liability_pv per policy within 1e-12 x |shipped reference|. f64: verdict; f32: information (largest error / tolerance; the precision test judges f32). 'vs N/14 x shipped' is information: the exact-arithmetic value of the book.

| model | precision | book | platform | others | dv01 within | cs01 within | liability_pv within | largest err / tol (dv01, cs01, liability_pv) | vs N/14 x shipped: largest err / tol (dv01, cs01) | result |
|---|---|---|---|---|---|---|---|---|---|---|
| dv01 | f32 | 35000 | codon | 6 | 17/36 | 12/36 | 1325000/1365000 | 5.91e+03, 352, 1.62e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | cpp | 6 | 17/36 | 17/36 | 1325000/1365000 | 5.91e+03, 176, 1.62e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | dotnet | 6 | 24/36 | 12/36 | 1342500/1365000 | 6.75e+03, 352, 7.07e+04 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | jax | 6 | 1/36 | 8/36 | 477500/1365000 | 4.11e+04, 1.11e+03, 1.84e+06 | 1.25e+05, 7.55e+03 | information |
| dv01 | f32 | 35000 | julia | 6 | 19/36 | 17/36 | 1310000/1365000 | 1.35e+04, 176, 4.55e+05 | 1.01e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | mojo | 6 | 1/36 | 14/36 | 477500/1365000 | 4.54e+04, 176, 2.32e+06 | 1.09e+05, 6.44e+03 | information |
| dv01 | f32 | 35000 | rust | 6 | 24/36 | 17/36 | 1342500/1365000 | 6.75e+03, 176, 7.07e+04 | 1.01e+05, 6.44e+03 | information |
| dv01 | f64 | 10500 | codon | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.29e-07, 0.000424 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | cpp | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.21e-07, 0.000424 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | dotnet | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.29e-07, 0.000423 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | jax | 6 | 36/36 | 36/36 | 409500/409500 | 2.83e-05, 6.28e-07, 0.00305 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | julia | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.21e-07, 0.00151 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | mojo | 6 | 36/36 | 36/36 | 409500/409500 | 0, 3.19e-07, 0.00212 | 0.239, 0.000296 | pass |
| dv01 | f64 | 10500 | rust | 6 | 36/36 | 36/36 | 409500/409500 | 0, 6.22e-07, 0.000423 | 0.239, 0.000296 | pass |

### GPU: fixed cost and per-policy cost

A line through the kernel times at the two largest-apart books: time = fixed + slope x policies.

Device memory per 1,000 policies is derived the same way from the two books' peak device memory (the back end's peak_device_mb, else the sampler's).

| platform | model | precision | books | fixed s | slope s per policy | policies/s (slope) | implied s for 10,000 | device MB per 1,000 policies (derived) | warp lane use (largest book) |
|---|---|---|---|---|---|---|---|---|---|
| julia | myga | f32 | 100,000 and 1,000,000 | -0.0054 | 6.506e-07 | 1,536,943 | 0.0011 | 0.356 | not measured: not reported |
| julia | myga | f64 | 100,000 and 1,000,000 | -0.0172 | 2.730e-06 | 366,339 | 0.0101 | 0.498 | not measured: not reported |
| julia | ulsg | f32 | 100,000 and 1,000,000 | 0.0062 | 4.467e-07 | 2,238,773 | 0.0106 | 0.356 | not measured: not reported |
| julia | ulsg | f64 | 100,000 and 1,000,000 | 0.0105 | 2.198e-06 | 454,982 | 0.0325 | 0.462 | not measured: not reported |
| julia | va | f32 | 100,000 and 1,000,000 | 0.0136 | 3.845e-06 | 260,055 | 0.0521 | 0.782 | not measured: not reported |
| julia | va | f64 | 100,000 and 1,000,000 | 0.1121 | 1.030e-05 | 97,097 | 0.2151 | 1.138 | not measured: not reported |
| rust | myga | f32 | 100,000 and 1,000,000 | 0.0013 | 1.114e-06 | 897,987 | 0.0124 | 0.284 | not measured: not reported |
| rust | myga | f64 | 100,000 and 1,000,000 | 0.0047 | 2.511e-06 | 398,250 | 0.0299 | 0.284 | not measured: not reported |
| rust | ulsg | f32 | 100,000 and 1,000,000 | 0.0024 | 1.106e-06 | 903,894 | 0.0135 | 0.213 | not measured: not reported |
| rust | ulsg | f64 | 100,000 and 1,000,000 | 0.0146 | 2.235e-06 | 447,384 | 0.0370 | 0.213 | not measured: not reported |
| rust | va | f32 | 100,000 and 1,000,000 | -0.0560 | 3.973e-06 | 251,675 | -0.0162 | 0.284 | not measured: not reported |
| rust | va | f64 | 100,000 and 1,000,000 | -0.0205 | 6.634e-06 | 150,741 | 0.0459 | 0.391 | not measured: not reported |
| dotnet | myga | f32 | 100,000 and 1,000,000 | 0.0007 | 7.578e-07 | 1,319,583 | 0.0083 | 0.252 | not measured: not reported |
| dotnet | myga | f64 | 100,000 and 1,000,000 | 0.0091 | 3.183e-06 | 314,122 | 0.0409 | 0.320 | not measured: not reported |
| dotnet | ulsg | f32 | 100,000 and 1,000,000 | 0.0027 | 4.468e-07 | 2,238,314 | 0.0072 | 0.179 | not measured: not reported |
| dotnet | ulsg | f64 | 100,000 and 1,000,000 | -0.0003 | 2.329e-06 | 429,291 | 0.0230 | 0.229 | not measured: not reported |
| dotnet | va | f32 | 100,000 and 1,000,000 | -0.0095 | 5.364e-06 | 186,434 | 0.0441 | 0.317 | not measured: not reported |
| dotnet | va | f64 | 100,000 and 1,000,000 | -0.0767 | 7.642e-06 | 130,851 | -0.0003 | 0.427 | not measured: not reported |
| codon | myga | f32 | 100,000 and 1,000,000 | 0.0000 | 6.577e-07 | 1,520,513 | 0.0066 | 0.329 | not measured: not reported |
| codon | myga | f64 | 100,000 and 1,000,000 | 0.0061 | 2.519e-06 | 396,947 | 0.0313 | 0.316 | not measured: not reported |
| codon | ulsg | f32 | 100,000 and 1,000,000 | -0.0001 | 7.234e-07 | 1,382,282 | 0.0071 | 0.294 | not measured: not reported |
| codon | ulsg | f64 | 100,000 and 1,000,000 | 0.0180 | 2.262e-06 | 442,020 | 0.0406 | 0.218 | not measured: not reported |
| codon | va | f32 | 100,000 and 1,000,000 | 0.0088 | 3.426e-06 | 291,893 | 0.0430 | 0.318 | not measured: not reported |
| codon | va | f64 | 100,000 and 1,000,000 | 0.0179 | 6.842e-06 | 146,146 | 0.0863 | 0.424 | not measured: not reported |
| mojo | myga | f32 | 100,000 and 1,000,000 | -0.0021 | 1.151e-06 | 868,928 | 0.0094 | 0.259 | not measured: not reported |
| mojo | myga | f64 | 100,000 and 1,000,000 | -0.0701 | 3.901e-06 | 256,376 | -0.0311 | 0.328 | not measured: not reported |
| mojo | ulsg | f32 | 100,000 and 1,000,000 | -0.0002 | 1.087e-06 | 920,169 | 0.0107 | 0.187 | not measured: not reported |
| mojo | ulsg | f64 | 100,000 and 1,000,000 | 0.0270 | 2.432e-06 | 411,258 | 0.0513 | 0.237 | not measured: not reported |
| mojo | va | f32 | 100,000 and 1,000,000 | -0.0244 | 3.870e-06 | 258,421 | 0.0143 | 0.324 | not measured: not reported |
| mojo | va | f64 | 100,000 and 1,000,000 | -0.2526 | 9.853e-06 | 101,495 | -0.1541 | 0.435 | not measured: not reported |
| cpp | myga | f32 | 100,000 and 1,000,000 | -0.0024 | 8.139e-07 | 1,228,598 | 0.0058 | 0.237 | not measured: not reported |
| cpp | myga | f64 | 100,000 and 1,000,000 | -0.0567 | 3.604e-06 | 277,507 | -0.0206 | 0.306 | not measured: not reported |
| cpp | ulsg | f32 | 100,000 and 1,000,000 | -0.0003 | 7.540e-07 | 1,326,311 | 0.0073 | 0.162 | not measured: not reported |
| cpp | ulsg | f64 | 100,000 and 1,000,000 | -0.0554 | 3.518e-06 | 284,269 | -0.0202 | 0.216 | not measured: not reported |
| cpp | va | f32 | 100,000 and 1,000,000 | 0.0491 | 3.088e-06 | 323,886 | 0.0800 | 0.309 | not measured: not reported |
| cpp | va | f64 | 100,000 and 1,000,000 | -0.2357 | 1.017e-05 | 98,293 | -0.1340 | 0.419 | not measured: not reported |
| jax | myga | f32 | 100,000 and 1,000,000 | 0.0325 | 2.024e-06 | 494,165 | 0.0528 | 0.227 | not measured: not reported |
| jax | ulsg | f32 | 100,000 and 1,000,000 | -0.0177 | 3.949e-06 | 253,202 | 0.0218 | 0.176 | not measured: not reported |
| jax | va | f32 | 100,000 and 1,000,000 | -0.0568 | 1.778e-05 | 56,246 | 0.1210 | 0.305 | not measured: not reported |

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

Mojo's rows come from fix 5's rerun of the kit build, with the toolkit Python 3.13 first on PATH.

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

### Labelled extras (not in the main tables)

The same cell with a back end's switch on, built with it and rebuilt without it afterwards.

| platform | switch | model | form | book | workers | prec | best s | policies/s | check |
|---|---|---|---|---|---|---|---|---|---|
| julia | PILOT_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.693 | 1,444,010 | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | myga | gpu | 100000 | 1 | f32 | 0.111 | 904,347 | rel 1.5e-05 |
| rust | RB_GPU_MATHS=libm | dv01 | gpu | twins1050 | 1 | f32 | 0.028 | 37,877 | rel 1.7e-01 |
| rust | RB_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.297 | 771,017 | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | myga | loop | timing | 1 | f64 | 0.771 | 14,525 | pass |
| dotnet | PILOT_HOIST=1 | dv01 | loop | twins1050 | 1 | f64 | 3.841 | 273 | pass |
| dotnet | PILOT_HOIST=1 | myga | gpu | 100000 | 1 | f32 | 0.093 | 1,077,922 | rel 1.5e-05 |
| dotnet | PILOT_HOIST=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.019 | 56,636 | rel 1.8e-01 |
| dotnet | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.058 | 945,563 | rel 1.5e-05 |
| codon | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 0.827 | 1,208,830 | rel 1.5e-05 |
| mojo | PILOT_GPU_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 1.428 | 700,338 | rel 1.5e-05 |
| cpp | PILOT_GPU_UNSORTED=1 | myga | gpu | 1000000 | 1 | f32 | 1.018 | 981,963 | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | loop | timing | 1 | f64 | 1.992 | 5,624 | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | loop | twins1050 | 1 | f64 | 18.386 | 57 | pass |
| jax | PILOT_JAX_MEMO_ALL=1 | myga | gpu | 100000 | 1 | f32 | 0.215 | 465,003 | rel 1.5e-05 |
| jax | PILOT_JAX_MEMO_ALL=1 | dv01 | gpu | twins1050 | 1 | f32 | 0.386 | 2,719 | rel 1.8e-01 |
| jax | PILOT_JAX_SORT=0 | myga | gpu | 1000000 | 1 | f32 | 2.273 | 439,882 | rel 1.5e-05 |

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

GPU calibration drift: reported here, not acted on.
- The GPU calibration (cpp MYGA 100,000 f32) stayed within -1.0% to +2.5% through julia, rust, dotnet, codon and
  mojo.
- It read 0.0839 s, +24.7%, at 01:27:54 UTC, after cpp, then +6.0% after jax (01:39:41) and +6.1% at the end of
  phase 3.
- The GPU cells that ran in that window:
  - Between the "after mojo" (+2.0%, 01:26:28) and "after cpp" (+24.7%) calibrations: cpp's phase 3 GPU cells,
    01:26:28 to 01:27:48, the large books of MYGA, ULSG and VA (100,000 and 1,000,000, f32 and f64) and DV01
    (twins1050, 10,500 f64; twins1050, 35,000 f32).
  - Between "after cpp" and "after jax" (+6.0%): jax's phase 3 GPU cells, 01:27:54 to 01:36:40, and its labelled
    extras to 01:39:41.
- Julia, rust, dotnet, codon and mojo ran their phase 3 GPU cells before 01:26:28. Their calibrations read -1.0% to
  +2.5%; but see the Mojo f64 observation above.
- The calibration runs right after the cells of cpp, its own back end; the next calibration, after jax's 12
  minutes, is still +6.0%.
- No cell was rerun for this.

### Skipped by prediction (pass above 30 s)

- jax gpu myga 1000000 x1 f64: predicted 65 s
- jax gpu ulsg 1000000 x1 f64: predicted 47 s
- jax gpu va 1000000 x1 f64: predicted 75 s

Nothing was cut: the plan was predicted at 97.9 min, under the 120 min budget.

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
| mojo | dv01 | gpu | shipped | own f64 | PASS | 2/2 pass | 0.378 |  |
| mojo | dv01 | gpu | shipped | reference f64 | PASS | 2/2 pass | 0.378 |  |
| mojo | dv01 | gpu | twins1050 | own f64 | PASS | 2/2 pass | 0.395 |  |
| mojo | dv01 | gpu | twins1050 | reference f64 | PASS | 2/2 pass | 0.395 |  |
| mojo | myga | loop | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | myga | gpu | shipped | own f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | myga | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.127 |  |
| mojo | ulsg | loop | shipped | reference f64 | PASS | 4/4 pass | 0.129 |  |
| mojo | ulsg | gpu | shipped | own f64 | PASS | 4/4 pass | 0.129 |  |
| mojo | ulsg | gpu | shipped | reference f64 | FAIL | 3/4 pass | 4.110 | (i) monthly totals, shipped book |
| mojo | va | loop | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
| mojo | va | gpu | shipped | own f64 | PASS | 4/4 pass | 0.295 |  |
| mojo | va | gpu | shipped | reference f64 | PASS | 4/4 pass | 0.295 |  |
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

The full per-test table (every sub-test, value, limit and ratio) is the section "Precision tests, every test" of
`summary-full.md`.

Changes from the original run (`FIXES-LAPTOP.md`):
- Fix 2a: every GPU f32 test of MYGA, ULSG and VA had been marked FAIL only on "files: timing totals: missing in
  reference". The GPU runs write no timing book, so neither folder had the file. `precision_check.py` now fails
  a file only when exactly one folder lacks it. 41 of those 42 tests now pass with unchanged substantive results.
  The 42nd, Mojo GPU ULSG against the reference, fails on substance.
- Fix 2b: the single-level loop f32 test (MYGA, ULSG, VA) now runs, from the new loop f32 shipped cells; all 22
  pass.
- Fixes 3, 4 and 5: the DV01 tests of Julia GPU twins1050, Mojo GPU shipped and twins1050, and .NET GPU shipped
  against its own f64 now pass.

## Large-book VA verdicts (resolved by fix 1)

In the original run, all 25 VA cells at 100,000 and 1,000,000 policies failed: the CPU loop at 8 and 16 workers
(julia, rust, dotnet, codon, mojo, cpp) and the GPU f64 cells (all seven back ends). Each failed on exactly one of
14,700 values. They now pass, each with largest error / tolerance 0.0020. The original records are in
`before-fixes/original-run/` and in `results-full.json` (`check_before_recheck`).

Cause, traced from the outputs:
- The one value is `withdrawals` at month 212. Every back end gives the same total to 15 digits (100,000 policies:
  10033.106448825662 to ...665; reference 10033.106445903983, relative difference 2.912e-10).
- It comes from one policy of the shipped book, policy 15 (of 23), withdrawals at month 212.
  - All seven back ends compute 2.307522182342608 (CPU and GPU f64).
  - The reference's `results_shipped.bin` holds 2.3075221816706493, a relative difference of 2.9e-10.
  - In the shipped check that is within tolerance (absolute 6.7e-10 against the allowed 1e-6).
- The runner builds the reference of a book of N by repeating the shipped policies (`Refs.totals`). At N =
  100,000 policy 15 appears 4,347 or 4,348 times, so the difference grew to 2.9e-6, above the old allowance of
  1e-6 + 1e-10 x 10033 = 2.0e-6.
- Fix 1: `Refs.totals_tol(N)` carries the per-value tolerance through the repeats: sum over shipped policies of
  count x (1e-6 + 1e-10 x |value|).
  - Its absolute part, N x 1e-6, is loose for totals of small magnitude: up to about 0.1 of the total at 100,000
    and 1.0 at 1,000,000. This is noted for the coordinator in `FIXES-LAPTOP.md`.
- The totals files of every 100,000- and 1,000,000-policy cell (CPU and GPU, all platforms, 137 files) are in
  `totals/<platform>/<model>/<variant>/`, with `totals/SHA256SUMS`. They are copies, unchanged, of the files the
  runner wrote under the ignored `<platform>/tmp/`.

## Failures and check failures

### Failed commands

None now.

In the original run 15 commands failed:
- .NET DV01: data-prep, loop shipped f64, GPU shipped f64.
- Mojo recursive: the MYGA, ULSG and VA builds and their 9 runs.

All were rerun (fix 5) and pass. Causes:
- .NET DV01: `models/dv01/inputs/` did not exist. It is not in git; the other back ends make it at build time,
  .NET did not. It was made by hand during phase 1 (set-up fix S5 below), after those commands had failed. The
  coordinator's runner (be923fff) now makes it before any command.
- Mojo recursive MYGA, ULSG and VA: the kit's build steps failed (steps.tsv: build_myga, build_unseen, build_va
  and prep_* exit 1).
  - `builds/mojo/myga/build_myga.log` shows `File ".../src/pilot/mojo/tools/frontend.py", line 29: import pandas` /
    `ModuleNotFoundError: No module named 'pandas'`.
  - Mojo's `run.sh` calls a bare `python3` for its front end; in the run that was the system Python 3.12.3 without
    pandas.
  - The runner logged the kit build as ok, because it took the exit code of `run_all.sh`, which is 0 even when a
    step fails.
  - The coordinator's runner now judges the kit build from `steps.tsv` and puts the toolkit Python first on PATH for
    kit commands.

### Check failures of completed runs (f64)

| platform | form | model | book | precision | best s | result (checker lines or figures) |
|---|---|---|---|---|---|---|
| mojo | gpu | ulsg | shipped | f64 | 0.017 | values 102195, within_tolerance 100605, bit_equal 87989, max_abs_diff 358.7, max_rel_diff 0.04178, max_rel_diff_significant 0.005399 |
| mojo | gpu | ulsg | 100000 | f64 | 0.270 | values 11355, within_tolerance 10445, bit_equal 6241, max_abs_diff 4.132e+06, max_rel_diff 0.1023, max_rel_diff_significant 0.004107 |
| mojo | gpu | ulsg | 1000000 | f64 | 2.459 | values 11355, within_tolerance 10445, bit_equal 6236, max_abs_diff 4.132e+07, max_rel_diff 0.1036, max_rel_diff_significant 0.004109 |

- Mojo GPU ULSG (shipped, 100,000, 1,000,000) is Mojo's alone: julia, rust, dotnet, codon, cpp and jax pass.
  - Built with `PILOT_GPU_CONTRACT=off` (`--fp-mode contract=off`), all three pass: shipped 102,195 of 102,195
    within, max relative 4.5e-14. Its f32 gives the others' figures (state per policy 1.29e-04).
  - The f64 kernel takes 21% longer (100,000: 0.243 s against 0.295 s).
  - `PILOT_GPU_SORT=0` and `PILOT_GPU_MATHGUARD=1` change nothing. Details in `FIXES-LAPTOP.md`, fix 4.
- Decision needed: whether Mojo's GPU form (or ULSG alone) is to be built with contraction off. It is now the
  platform's declared build mode ("contract=fast (FMA fusion on), no fast-math"), so it was not changed as a fix.

## Anomalies (DIAGNOSTICS.md), each with its evidence

Counts per section, after the recheck:

| section | entries |
|---|---|
| skipped | 3 |
| disturbed | 408 |
| start-up > 10 s | 72 |
| prediction off > 2x | 115 |
| pass spread > 10% | 60 |
| implicit build | 24 |
| drift > 5% | 1 |
| precision ratio > 0.8 | 1 |
| > 2x from the other platforms' median | 58 |
| asset | 4 |
| 8-worker speed-up < 4x | 2 |
| outside tolerance | 1 |

- disturbed: the 1-minute load before the command was above 1.0. Most follow 8- and 16-worker runs of the
  benchmark itself (load1 during runs 1.5 to 2.6, CPU at 3193.9 MHz throughout); information.
- drift > 5%: the GPU calibration; see "Drift" above. The CPU calibration stayed within -3.9% to +0%.
- precision ratio > 0.8:
  - mojo ulsg gpu shipped f32 vs reference f64: (i) monthly totals, shipped book: 4.110e-03 against 1.0e-03 (ratio 4.11)
- 8-worker speed-up < 4x:
  - codon recursive va: 3.97x
  - jax loop f64 dv01: 3.55x (per-policy rates)
- asset:
  - julia: process 0: first five warm runs 0.0383 s against last five 0.0335 s
  - julia: process 1: first five warm runs 0.0389 s against last five 0.0325 s
  - julia: process 2: first five warm runs 0.0393 s against last five 0.0331 s
  - rust: process medians 0.0417, 0.0397, 0.0404 differ by more than 5%
- outside tolerance: listed in `DIAGNOSTICS.md`.
- start-up > 10 s, prediction off > 2x, pass spread > 10%, > 2x from the other platforms' median, implicit build:
  listed in full in `DIAGNOSTICS.md`.

## Set-up and fixes

Set-up: `bash backends/setup_wsl.sh` ended "set-up: finished WITH PROBLEMS: recursive-rust recursive-dotnet
recursive-codon recursive-mojo". After set-up fixes S1 to S4 it ended "set-up: OK".
- The loop/GPU back ends set up first time: julia 10 s, rust 12 s, dotnet 10 s, codon 431 s, mojo 1 s, cpp 3 s,
  jax 5 s.
- The recursive set-up took 1336 s.

Set-up fixes (installation matters only; no model, generated, toolkit, checker or threshold change):
1. S1: `apt-get install python3-numpy` (1.26.4) for the system python3. The recursive Rust set-up's
   `tools/prep.py` had failed with `ModuleNotFoundError: No module named 'numpy'`.
2. S2: `pilot-package/unseen-inputs` fetched by hand (`git fetch ... origin pilot/task-u-dotnet`, then
   `git archive FETCH_HEAD pilot-package/unseen-inputs | tar -x`).
   - One credential entry was refused during the set-up, and the script skips that fetch once `va-inputs` exists.
   - Recursive dotnet and codon had failed with `FileNotFoundError` on `.../pilot-package/unseen-inputs/results.json`.
3. S3: GitHub access. The first toolkit clone failed with HTTP 403: the token did not include the toolkit
   repository. The owner corrected the token.
4. S4: Mojo recursive set-up. pip refused pandas 3.0.5 on a hash mismatch: the lock was written for Python 3.13,
   and the system python3 is 3.12.
   - Fix: a Python 3.13.18 venv (`~/claude/py313-venv`, with `requirements-prep.lock` installed
     `--require-hashes`: numpy 2.5.3, pandas 3.0.5), first on PATH for the Mojo recursive set-up only.
   - The lock and the hash check were not changed.
   - Fix 5's rerun passes the same venv as `--toolkit-python`.
5. S5: during phase 1, `backends/.venv/bin/python models/dv01/make_inputs.py` made `models/dv01/inputs/`.

Fixes after the run (`FIXES-LAPTOP.md`; each back end changed has a line in `backends/ASSEMBLED.md`):

| fix | fault | change | result |
|---|---|---|---|
| 1 | totals of a book of N judged with the per-value tolerance | runner: `Refs.totals_tol`, `--recheck` | 25 VA cells FAIL -> pass |
| 2a | precision test failed a file missing in both folders | `precision/precision_check.py` | 41 GPU f32 tests FAIL -> PASS |
| 2b | loop f32 precision test never ran (no shipped book) | runner `plan()`; `--only`, `--no-report`, `--forget` | 21 cells rerun, 22 tests PASS |
| 3 | Julia GPU DV01: `part_cf` not zeroed between chunks | `julia/src/gpu_nested.jl` line 207 | Julia DV01 all pass; rerun |
| 4 | Mojo GPU DV01: host report read freed lists | back end replaced by e3c646ed; `mojo/drv/dv01_gpu.mojo` `gpu()` | DV01 all pass; ULSG traced to contraction, not changed |
| 5 | cells that never ran (Mojo recursive; .NET DV01 f64) | none (coordinator's runner be923fff) | all pass; rerun |
| 6 | DV01 books without a reference never judged | runner: `dv01_cross` | 10,500 f64: all seven pass (Mojo after fix 4) |

## Recommendations

1. Mojo GPU ULSG: decide whether Mojo's GPU form is built with contraction off (ULSG passes; f64 kernel +21%), or
   ULSG is accepted as failing under the declared mode.
2. Fix 1's carried tolerance: its absolute part (N x 1e-6) is loose for totals of small magnitude.
   - Carrying the relative part alone would not admit the VA value, so a tighter rule needs the reference's
     policy-15 withdrawals at month 212 recomputed first. That is the one value where the reference differs from
     all seven back ends.
   - The coordinator's call.
3. Mojo `drv/gpu_main.mojo` reads `host_err` through the same origin-less pointer pattern as fix 4. It feeds only
   the error summary, and its outputs are not affected. Worth the same `_ = host_err^` in the toolkit.
4. Drift: the GPU calibration is f32. Mojo's f64 cells ran 20% to 36% slower in the original run than an hour
   later, with the same binary, unseen by the calibration. An f64 calibration in phase 3 would catch this.
5. `setup_wsl.sh`: check `unseen-inputs` and `va-inputs` separately; and fetch the toolkit with one credential
   entry (the set-up asked about 8 times).
6. Add a reference for the DV01 10,500 and 35,000 books, or keep fix 6's cross-back-end check as the verdict.
