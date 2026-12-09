# Loop pilot: results

Machine: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs, 4 physical cores; Linux-6.18.44-fc-v1422-x86_64-with-glibc2.39; Python 3.13.18; compiler gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0; run 2026-12-09T21:47:57+00:00.

Times are of one run over the book, inputs loaded and library built; best of the timed samples, a sample repeating a short run until it lasts at least the minimum sample time, divided by the count. ns / nominal Cell value = best time / (Cells in the model's formulas x policy-months): the nominal count (the loop form computes fewer values: see REPORT.md). Loop speed-up = recursive time / loop time, same threads.

## Summary across the models (timing books, this machine)

| model | Cells (adjusted) | per month / constants | carried state, bytes per policy | generated loop lines | generate s | compile loop / recursive s | recursive 1 thread s | loop 1 thread s | ratio 1 thread | recursive all cores s | loop all cores s | ratio all cores | loop ns / Cell value (1 thread) | peak MB loop / recursive |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | 127 (0) | 92 / 47 | 296 | 2297 | 0.13 | 0.30 / 0.71 | 2.105 | 0.484 | 4.35 | 0.546 | 0.128 | 4.26 | 0.786 | 36 / 37 |
| ulsg | 135 (3) | 95 / 41 | 708 | 2116 | 0.55 | 0.26 / 0.71 | 2.560 | 0.580 | 4.41 | 0.655 | 0.151 | 4.35 | 0.930 | 35 / 36 |

## MYGA

Cells 127 (0 adjusted, 0 added), instances after specialisation 143: 47 constant per policy, 92 assigned per month, 4 pure functions evaluated on demand, 4 keyed functions. Carried state: 12 Cells, 37 slots (296 bytes per policy). Generated: kernel body 2297 lines, recursive 4014 lines.

| build step | seconds |
|---|---|
| schedule (parse, analyse, order) | 0.062 |
| emit C (loop kernel body + recursive baseline) | 0.043 |
| compile loop_cpu (gcc) | 0.30 |
| compile recursive (gcc) | 0.71 |
| compile gpu_shim (gcc) | 0.44 |

| correctness (model's checker; tolerance 1e-6 + 1e-10 x abs(ref)) | shipped book, per policy: bit-equal / values | timing book totals: bit-equal / values |
|---|---|---|
| recursive | PASS (110,880 / 110,880) | PASS (7,920 / 7,920; max abs diff 0.0e+00) |
| recursive_4threads | (run at 1 thread) | PASS (2,966 / 7,920; max abs diff 5.6e-04) |
| loop_cpu | PASS (110,880 / 110,880) | PASS (7,920 / 7,920; max abs diff 0.0e+00) |
| loop_cpu_4threads | (run at 1 thread) | PASS (2,966 / 7,920; max abs diff 5.6e-04) |

Perturbed book (reference: the recursive form): per policy on 2,000 policies, totals on 11,200; horizons [1, 615].
- loop_cpu: per policy pass (19,680,000 / 19,680,000 bit-equal), totals pass (9,840 / 9,840), error counts equal: True

| timing book | back end | threads | load s | first run s | best s (samples x runs) | policies/s | ns / nominal Cell value | loop speed-up | peak host MB |
|---|---|---|---|---|---|---|---|---|---|
| 11,200 | recursive | 1 | 0.003 | 2.118 | 2.1055 (5 x 1) | 5,319 | 3.418 |  | 37 |
| 11,200 | recursive | 4 | 0.003 | 0.552 | 0.5456 (5 x 1) | 20,527 | 0.886 |  | 41 |
| 11,200 | loop_cpu | 1 | 0.003 | 0.491 | 0.4840 (5 x 2) | 23,138 | 0.786 | 4.35 | 36 |
| 11,200 | loop_cpu | 4 | 0.004 | 0.154 | 0.1280 (5 x 4) | 87,498 | 0.208 | 4.26 | 39 |

Formula change (av_pp: `return (opening + prem_to_av_pp(t) - wd_pp(t)) * (1.0 + credit_rate_mth(t))` -> `return (opening + prem_to_av_pp(t) - wd_pp(t) - 2.5) * (1.0 + credit_rate_mth(t))`): edit 0.001 s, regenerate 0.14 s, compile loop_cpu 0.41 s, recursive 0.73 s, re-run the timing book loop_cpu 0.50 s (recursive 2.20 s). Generated kernel: 4 lines changed. Loop against recursive after the change: 7,920 of 7,920 totals bit-equal; 4,873 totals moved.

## ULSG

Cells 135 (3 adjusted, 1 added), instances after specialisation 143: 41 constant per policy, 95 assigned per month, 0 pure functions evaluated on demand, 7 keyed functions. Carried state: 24 Cells, 92 slots (708 bytes per policy). Generated: kernel body 2116 lines, recursive 3950 lines.

| build step | seconds |
|---|---|
| schedule (parse, analyse, order) | 0.482 |
| emit C (loop kernel body + recursive baseline) | 0.045 |
| compile loop_cpu (gcc) | 0.26 |
| compile recursive (gcc) | 0.71 |
| compile gpu_shim (gcc) | 0.38 |

| correctness (model's checker; tolerance 1e-6 + 1e-10 x abs(ref)) | shipped book, per policy: bit-equal / values | timing book totals: bit-equal / values |
|---|---|---|
| recursive | PASS (102,195 / 102,195) | PASS (11,355 / 11,355; max abs diff 0.0e+00) |
| recursive_4threads | (run at 1 thread) | PASS (6,212 / 11,355; max abs diff 1.9e-03) |
| loop_cpu | PASS (102,195 / 102,195) | PASS (11,355 / 11,355; max abs diff 0.0e+00) |
| loop_cpu_4threads | (run at 1 thread) | PASS (6,212 / 11,355; max abs diff 1.9e-03) |

| timing book | back end | threads | load s | first run s | best s (samples x runs) | policies/s | ns / nominal Cell value | loop speed-up | peak host MB |
|---|---|---|---|---|---|---|---|---|---|
| 9,000 | recursive | 1 | 0.003 | 2.568 | 2.5604 (5 x 1) | 3,515 | 4.104 |  | 36 |
| 9,000 | recursive | 4 | 0.003 | 0.661 | 0.6554 (5 x 1) | 13,732 | 1.050 |  | 42 |
| 9,000 | loop_cpu | 1 | 0.003 | 0.596 | 0.5801 (5 x 1) | 15,515 | 0.930 | 4.41 | 35 |
| 9,000 | loop_cpu | 4 | 0.002 | 0.160 | 0.1507 (5 x 4) | 59,730 | 0.242 | 4.35 | 38 |

