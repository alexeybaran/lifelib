# Run-time budget: where the time of a batch of valuations goes

Rebuilt 2026-12-09 from records W0, W6, W7, W14 and W15. It replaces the six-part table of one
Milestone I projection, which was superseded by plan version 9 and is now dropped. Section 7 maps
the old parts to this table. The unit is now the owner's: **batches of valuations, end to end**
(`../../NEEDS.md`; plan direction 5q).

## Summary

- **The batches, after W15, one process, 5,000 instruments** [M, `w15/RECORD.md` "The three
  workloads"]. Medians.
  - WL-A, capital at one date (6 valuations): **3.50 s**, 1.72 valuations a second. It was
    5.64 s before W15.
  - WL-B, forward balance sheet (9 valuations): **3.65 s**, 2.47 a second. It was 6.64 s.
    Liabilities are projected once, on path 0 at the start; forward valuations re-discount the
    base flows.
  - WL-C, outer scenarios (30 valuations): **12.90 s**, 2.33 a second. It was 21.36 s.
    **Assets with captured liability flows; no liability projection** (the liability package is
    not loaded).
  - Before every batch, about 0.5 s per process: imports and the liability package (0.29 s in
    WL-C, which loads no liability package).
- **One valuation** is about 0.4 to 0.7 s at 5,000. Two parts dominate:
  - the value-table fill: 0.34 s when a rate shift touches every row, 0.05 to 0.08 s when rows
    are reused;
  - the funding solve: 8 or 9 trials at 33 ms, 0.27 to 0.31 s.
  - The scenario set-up is now 0.007 to 0.04 s, and the liability collect at 14 policies
    0.023 s (WL-A only).
- **Parallel**: whole valuations on 4 workers give 5.92 valuations a second [5.82, 6.23] with
  free-threaded threads and 5.00 [4.36, 5.56] with processes, against 1.9 on one [M, `w15` §4].
  This is a 24-valuation batch of WL-A kinds that excludes the book and liability set-up (done
  once before the workers start), so it is not comparable with the serial batch rates above,
  which include the book. The machine was shared.
- **Realistic batches** [I, `w15` "Extrapolation", with the parallel efficiency taken as 0.57 to
  0.79 instead of the point 0.65; section 5]. **No liability projection** (built on WL-B and
  WL-C):
  - 33,000 valuations: 2.5 h on 1 core, 48 to 67 min on 4, 6.0 to 8.3 min on 32;
  - 330,000 valuations: 25 h, 8.0 to 11.1 h and 60 to 83 min.
- **What would move the figures next**, in seconds at stake:
  1. the rate-stress fill (0.34 s per rate valuation);
  2. trials per solve (warm start: 91 to 76 trials over 11 valuations, admissible under the
     decided 1e-7 solve, D2; a batch-time gain is not established, §6);
  3. decision and funding time inside a trial (median 12.95 of 32.9 ms, 3.4 to 27.8 ms by
     trial), which owner directions 5e and 5f say should take no noticeable time: not met.
- **The limits that bound every figure.**
  - Simple policy only; rule and optimiser policies are not in the native model.
  - 14 liability policies, and none at all in WL-C and the extrapolations to 9,000 or more
    valuations.
  - Stresses unverified against the regulation.
  - Liabilities not re-projected at forward dates.
  - Contract (a) arithmetic with OpenBLAS present. The decided contract is (b) (D8); a re-run
    under (b) is remaining work.
  - No performance target: the owner's answer to D13 is "No target, evaluate results". The
    figures are results to evaluate, not measured against a pass mark.

Marks: **[M]** measured; **[I]** inferred (arithmetic on measured figures); **[R]** read from
code.

Labels:
- **Valuation**: one best-estimate-liability solve, made of several funding trials.
- **Trial**: one 600-month projection at a given opening amount.
- **Fill**: computing the per-scenario value table of every instrument row.
- **Form K**: per-instrument state in kernel rows. **Form K+**: form K plus formula-backed detail
  Cells on request.
- **Contract (a)**: Milestone I's summation order. **Contract (b)**: a plain library order.
- **FT**: free-threaded CPython 3.14t. Paths are relative to this folder: `w15/RECORD.md` is the record, and
`w15/results/summary.json` holds the medians.

## 1. Measurement conditions and their weaknesses

| Item | Condition | Weakness |
|---|---|---|
| Timing lock | `quiet-run`, 5 fresh processes per configuration (3 for C and for the parallel runs), medians with [min, max] | — |
| Pinning | Serial runs on core 3; parallel runs unpinned | Parallel and serial are not strictly comparable |
| Load | At start: 0.7 to 1.8 for serial runs; 1.4 to 4.2 for parallel runs. Another agent's process held one core for most of the campaign [`w15` "Simplifications"] | W14's code was rerun at load 0.69 to 1.73, W15's at 1.33 to 1.83 (`summary.json` `loadavg_start`). For A (rerun 0.69 to 1.24, W15 1.57 to 1.74) and B (rerun 1.20 to 1.59, W15 1.70 to 1.83) the rerun had the lower load, so the gain there is if anything understated; for C the rerun's load was the same or higher (1.45 to 1.73 against 1.33 to 1.70) |
| Memory setting | `MALLOC_MMAP_THRESHOLD_=131072` for every run; W14's code also ran `gc.collect()` and `malloc_trim(0)` after each release, as W14 timed it | Without the threshold, A at 5,000 peaks at 1,151 MB and keeps 1,207 MB resident [M, `w15` §6] |
| Build | gcc -O3 for the kernels, the compiled model and the liability package (`w15` "Reproduce") | One machine, one CPU type |
| Arithmetic | Contract (a), Milestone I's order, OpenBLAS present | The owner has agreed to plain order (b) checked to a stated tolerance (D8); the workloads were not re-timed under (b), which is remaining work |
| Model | W14's model and workloads unchanged (`w14` items 1 to 7): simple policy; 14 liability policies; one-way link; stand-in generated scenarios; forward valuations on base liability flows; WL-C with captured liability flows and no liability projection | Every per-valuation figure is for this model only |
| Before and after | "Before" is W14's code rerun inside W15's campaign | W14's own record gives A at 5,000 5.86 s [5.30, 5.99]; the rerun's 5.64 s lies inside that range, so it is spread, not a conflict. W14's own 4-process throughput, 3.64/s, against the rerun's 2.61/s is also spread between runs of the same code and settings: W14's own 4-process runs span 2.24 to 3.64/s (§4). This document uses W15's rerun throughout, because it ran in the same campaign as the "after" figures |
| Equality | Every valuation in every batch has the same x, trial count, history and per-trial digests before and after (`w15`; `eq_*.json`). Parallel runs equal the serial record, 0 errors | — |

## 2. The three workloads, end to end, by level

Levels:
- **per process**: before the batch;
- **per book**: the scenario-independent `Book[k]` item;
- **per scenario or valuation**: the path item, the fill, the liability and the solve;
- **per trial**: one projection at a trial amount;
- **per month**: a trial's month loop divided by 600.

All are medians in seconds unless marked, W14 code → W15, from `w15/results/summary.json` [M].

### 2a. WL-A: capital at one date

Six valuations: base, ir_up, ir_down, spread, fx, lapse_up. The rate stresses rebuild their
scenario. The spread and FX stresses reuse the base table's unchanged rows. The lapse stress
shares the whole base scenario item.

| Level | 5,000 instruments | 100 instruments |
|---|---|---|
| **Batch total** | 5.64 → **3.50** | 2.37 → **1.01** |
| Valuations per second, batch | 1.06 → 1.72 | 2.53 → 5.91 |
| Valuations per second, with process start | 0.98 → 1.48 | 2.09 → 3.98 |
| Peak memory | 778 → 613 MB | 557 → 396 MB |
| Per process (before batch) | 0.49 → 0.54 | 0.53 → 0.50 |
| — of which imports (core, modelx, solver) | 0.24 → 0.28 | 0.26 → 0.25 |
| — of which liability package | 0.24 → 0.25 | 0.26 → 0.24 |
| Per book | 0.605 → 0.598, +264 MB | 0.581 → 0.544, +203 MB |
| — of which `attach` (Python) | 0.334 (W15) | — |
| Base valuation, wall incl. book | 1.258 (W15) | 0.631 (W15) |
| — path item | 0.093 → 0.007 | 0.086 → 0.0035 |
| — fill | 0.340 → 0.344 | 0.022 → 0.022 |
| — liability | 0.023 → 0.023 | 0.022 → 0.021 |
| — solve | 0.343 → 0.274 (8 trials) | 0.047 → 0.039 |
| Rate stress, wall | 1.028 → 0.680 | 0.444 → 0.115 |
| — path item | 0.345 → 0.041 | 0.372 → 0.049 |
| — fill | 0.332 → 0.343 | 0.023 (W15) |
| — solve | 0.354 → 0.287 | 0.040 (W15) |
| Asset stress (spread, FX), wall | 0.814 → 0.432 | 0.184 → 0.058 |
| — path item | 0.101 → 0.015 | 0.0095 (W15) |
| — fill (rows reused) | 0.335 → 0.078 | 0.007 (W15) |
| — solve | 0.376 → 0.307 (8.5 trials) | 0.040 (W15) |
| Lapse stress (shared path), wall | 0.150 → 0.135 | 0.044 → 0.035 (11 trials) |
| Per trial | 42.1 → **32.9 ms** | 3.62 → 3.11 ms |
| Per month | 68.1 → 53.4 µs | 4.39 → 4.04 µs |
| Book bytes copied per trial | 18.8 MB | 1.15 MB |

Notes:
- "Imports" at 5,000 are core 0.050, modelx 0.095 and solver 0.135 s (W15); kernel and compiled
  model loads are under 0.01 s.
- The base valuation's wall includes the book (0.60 s), because the first valuation builds it.

### 2b. WL-B: forward balance sheet

Nine valuations: outer path 0 run once, then base, spread and FX at v = 12, 60 and 120. The
forward base valuations read the outer's table. The forward stresses rebuild from v. The
liabilities are projected once, for the outer on path 0 (0.021 s at 14 policies); forward
valuations re-discount the base flows from month v, with no liability projection at v
[M, `summary.json` `outer.liab_s` and `by_kind`].

| Level | 5,000 | 100 |
|---|---|---|
| **Batch total** | 6.64 → **3.65** | 2.29 → **1.06** |
| Valuations per second, batch | 1.36 → 2.47 | 3.93 → 8.50 |
| Peak memory | 754 → 606 MB | 551 → 386 MB |
| Per process | 0.53 → 0.54 | 0.49 → 0.52 |
| Per book | 0.599 → 0.599 | 0.537 → 0.569 |
| Outer run, wall incl. book | 1.136 → 1.009 | 0.676 → 0.635 |
| — fill | 0.338 (W15) | 0.021 |
| — outer months | 0.040 (W15) | 0.017 |
| Forward start state | 3 ms, one kernel call [M, `w14` B] | — |
| Forward base valuation | 0.274 → 0.246 (9 trials) | 0.024 → 0.025 |
| Forward stress, wall | 0.659 → 0.345 | 0.151 → 0.053 |
| — fill | 0.215 → 0.048 | 0.0135 → 0.0045 |
| — solve | 0.337 → 0.276 | 0.042 → 0.041 |
| Per trial | 35.9 → 29.1 ms | 3.1 → 3.0 ms |
| Per month | 52.0 µs (W15) | 4.4 µs (W15) |

### 2c. WL-C: outer scenarios

Five outers: 3 captured paths, each with its own captured book and liability flows, and 2
generated paths on book 0. Each outer has B's forward valuations at v = 60 and 120, so 30
valuations.
- **No liability projection.** Captured outers use their own captured liability flows;
  generated outers use book 0's, that is path 0's, captured flows; forward valuations
  re-discount fixed base flows. The liability package is not loaded (6 µs)
  [R, `w15/batch_w15.py:91-98`; M, `summary.json` `process_parts`]. WL-C's figures are
  therefore assets plus re-discounting of fixed flows. A liability projection per scenario
  would add about 0.023 s at 14 policies and about 0.18 s at 1,050 [I, from WL-A and `w7` §5];
  section 5 gives the cost per outer.
- **Correction to the records.** The W14 and W15 records say the outers use the path-0
  liability; that is wrong for the captured outers (records unchanged; this note corrects them).

| Level | 5,000 | 100 |
|---|---|---|
| **Batch total** | 21.36 → **12.90** | 8.24 → **3.24** |
| Valuations per second, batch | 1.40 → 2.33 | 3.64 → 9.25 |
| Peak memory | 1,244 → 833 MB | 1,015 → 563 MB |
| Per process (no liability package load) | 0.26 → 0.29 | 0.29 → 0.25 |
| Per book (3 books) | 0.524 → 0.624 | 0.479 → 0.507 |
| Outer, wall (median of 5; 3 build a book) | 0.996 → 0.878 | 0.551 → 0.524 |
| — fill | 0.373 (W15) | 0.021 |
| Forward base valuation | 0.215 → 0.173 (6.5 trials) | 0.028 → 0.024 (7 trials) |
| Forward stress, wall | 0.577 → 0.291 | 0.146 → 0.050 |
| — fill | 0.052 (W15) | 0.004 (W15) |
| — solve | 0.214 (W15, 8 trials) | 0.036 (W15) |
| Per trial | 32.6 → 27.0 ms | 3.3 → 3.0 ms |
| Per month | 49.1 µs (W15) | 4.5 µs (W15) |

## 3. One valuation explained by parts

A rate stress in WL-A at 5,000, after W15 [M, `w15/results/summary.json`, `by_kind` "rate
stress" and `trial`]. Wall 0.680 s.

| Part | Seconds | Share | Notes |
|---|---|---|---|
| Scenario item (native set-up from arrays) | 0.041 | 6 % | Shock 0.018; scenario arrays 0.014; receipts 0.014; market 0.0002 (overlapping sub-timers) |
| Value-table fill | 0.343 | 50 % | Every row: under a parallel shift no discount factor is unchanged |
| Liability collect (rate stress, 14 policies) | 0.004 | 1 % | On the shock axis of the liability's own market |
| Funding solve: 8 trials | 0.287 | 42 % | 35.9 ms a trial including the solver's own Python |
| Release | 0.004 | 1 % | — |

One trial at 5,000, 32.9 ms [M, `w15` §3; `summary.json` `trial`]:

| Part of a trial | ms | Notes |
|---|---|---|
| Trial item creation | 0.1 | Zero-page caches (modelx-cython c941d7e) |
| Receipts and margin | 5.95 | Was 10.3 before W15 (sparse receipts) |
| Decisions and funding | 12.95 (3.4 to 27.8 over 245 trials) | Was 15.5. Simple policy: directions 5e and 5f want "no noticeable time"; not met. Explained below |
| Book update | 11.3 | Was 13.5. Book copy is 18.8 MB per trial |
| Rest of the month loop (month layer, closing) | about 2 | [I: 32.1 ms of months less the three parts. A difference of medians of wide distributions, so only an indication] |
| Read of results | 0.5 | — |
| Release | 0.2 | — |

At 100 instruments the trial is 3.1 ms: receipts 0.5, decisions 0.6 and book update 0.6 ms
[M, same file].

Cross-check with W6's form K run [M, `w6`]: a repeat run at 5,000 is 27.8 ms. Its counters are:
- pre-trade 6.99 ms;
- decision 1.71 + 0.50 ms;
- funding 1.97 + 1.60 ms;
- book update 10.44 ms;
- closing 3.51 ms;
- month layer 1.78 ms.

The two do not reconcile part by part, and the comparison is not like for like (below).

**Decisions and funding explained** [R, `m2/native/nkern/kreal.pyx`; M,
`w15/results/time_w15_A.jsonl`, first process]:
- The counter (`tm[1]`) accumulates `k_none` (the empty plan of every month without one),
  `k_plan`, `k_fund` and `k_decide`.
- The simple policy's funding (`_k_fund2`) walks every row of every held cohort, zero-unit rows
  included, and walks them a second time when the funding factor s > 0. Its cost scales with
  the rows scanned (54,294 book rows at 5,000) times the number of funding months.
- Per trial, WL-A at 5,000:
  - the first, over-funded trial of a solve (b0 = 583,978 on the base): 9.3 ms;
  - trials near the BEL, and infeasible trials: 12.4 to 20.3 ms;
  - the lapse stress's trials: 3.4 to 5.8 ms.

  The 12.95 ms is a median over these unlike trials. Funding months and rows scanned are not
  recorded per trial; the book bytes copied per trial (5.0 to 22.9 MB) move with them.
- **Against W6's 5.8 ms** (decision 1.71 + 0.50, funding 1.97 + 1.60 ms with trade cash). W6's
  figure is one repeat run at run 0's amount with 60 funding months, on the `kbookb` kernel.
  The state is not what separates the figures: a whole N2 trial on N1's state cost about 33 ms
  (0.229 s for 7 trials [M, `n2`]), as W15's does, and W1 on the 30.5k-row real state gives
  decisions and funding of about 5 ms per run with decisions replayed [M, `w1`]. What differs is
  the amount, the number of funding months, the kernel, and native decisions against replayed
  ones.
- **To cut it** (`../../decisions/M2-remaining-work.md`, R5): skip zero-unit rows and scan once.
  Expected about 5 to 8 ms a trial instead of 13, 0.04 to 0.06 s a valuation [I]; not measured.

## 4. Parallel scaling

Whole valuations on workers, 24 valuations of WL-A kinds at 5,000, medians of 3 [M,
`w15/results/par_summary.json`; `w15` §4]. Valuations per second, W14 code → W15:

| Workers | Processes (GIL) | Free-threaded threads | Free-threaded processes |
|---|---|---|---|
| 1 | 1.04 → 1.93 | 1.10 → 1.87 | 1.10 → 1.80 |
| 2 | 2.21 → 3.17 | 1.70 → 3.86 | 2.21 → 2.80 |
| 4 | 2.61 → 5.00 | 2.03 → **5.92** | 2.69 → 4.48 |
| Range at 4, W15 | [4.36, 5.56] | [5.82, 6.23] | [4.07, 5.49] |
| Efficiency at 4 | 0.63 → 0.65 | 0.46 → 0.79 | 0.61 → 0.62 |
| Efficiency at 4, W15, over the 4-worker range | 0.57 to 0.72 | 0.78 to 0.83 | 0.57 to 0.76 |

Notes:
- Efficiency is throughput at 4 workers / (4 × median throughput at 1) [I].
- The batch is 24 valuations of WL-A kinds; the book and liability set-up is done once before
  the workers start and is not in the rate. These rates are not comparable with the serial
  batch rates of section 2, which include the book.
- At 100 instruments, 1 → 4 workers, one run each:
  - processes 3.13 → 7.00 with W14's code, 10.18 → 19.48 with W15's;
  - threads 3.24 → 3.33 with W14's code, 12.06 → 18.4 with W15's.
- All results are bit-equal to the serial record [M].
- Memory, free-threaded process at 1, 2 and 4 threads: 1,389, 1,531 and 1,888 MB → 759, 957
  and 1,365 MB [M, `w15` §6].
- Processes, W15 code: about 401 MB shared plus about 194 MB per worker (worker peak above the
  shared set-up) at 4 workers [M, `par_summary.json`, `extrapolation.json`], so about 1,180 MB
  for 4 workers [I], against 1,365 MB for 4 free-threaded threads. W14's code used about 353 MB
  per worker; an earlier version of this note set that against W15's threads, which was not
  like for like.

Why threads now scale [M with inferred explanation, `w15` §4]:
- The `gc.collect()` after each release is gone. Putting it back gives 4.27 against 5.92/s.
- The Python-object set-up is gone.
- One glibc arena (`MALLOC_ARENA_MAX=1`) gives 4.70/s; the default does not limit.
- What remains is about +7 % on the fill and +10 % on the solve per valuation at 4 threads.

Inside one valuation, threads help less:
- fill threads 1/2/4: 0.328, 0.225 and 0.205 s, so 1.6x at 4 [M, `w15` §2,
  `fill_threads_5000.json`];
- the native month loop on 3.14t: 121.4 → 39.2 ms for 4 items on 4 threads, 3.1x [M, `w7` §4].

The default is one fill thread, with parallelism over whole valuations.

**Spread between runs, not a conflict.** W14's own campaign gave processes 1.16, 2.25 and
3.64/s and free-threaded threads 1.15, 1.78 and 2.40/s at 1, 2 and 4 workers (`w14`). W15's
rerun of W14's code gives 2.61 and 2.03/s at 4. Both used the same code and settings
(`W14_TRIM=1`, `par_w14.py`), and their loads overlap (W14 2.35 to 3.84, rerun 2.24 to 2.97).
W14's own 4-process runs span 2.24 to 3.64/s: the difference is spread between runs of the same
code. W15's figures are used.

## 5. Extrapolation to realistic batch sizes [I]

From `w15` "Extrapolation" (`w15/results/extrapolation.json`, `extrap_w15.py`). The inputs are
W15's medians at 5,000. A forward rate stress adds A's rate-minus-asset wall, scaled by the
remaining months. The script uses the 4-process efficiency 0.65 as a point value for every core
count; this table replaces it by a band, **0.57 to 0.79**, and carries the band into every
multi-core figure (the 1-core column does not depend on it):
- 0.57: the slowest 4-process run against the 1-process median (4.36 / (4 × 1.93));
- 0.79: the free-threaded median, which is also the fastest 4-process run against the slowest
  1-process run (5.56 / (4 × 1.77)).

The point figures at 0.65 are in brackets. **No liability projection** in the 9,000, 33,000 and
330,000 rows: their outers come from WL-C (captured flows) and their forward valuations from
WL-B (base flows re-discounted). The 11-valuation row comes from WL-A and includes its
liability collects at 14 policies.

| Case | Valuations | 1 core | 4 cores | 32 cores | 128 cores | Memory |
|---|---|---|---|---|---|---|
| 1 + 10 stresses at one date | 11 | 6.5 s | 2.8 to 3.5 s (3.2) | 1.8 to 2.0 s (1.9) | 1.8 to 2.0 s (1.9) | 0.4 GB + 0.2 per worker |
| 30 annual dates × (1 + 2) × 100 outers | 9,000 | 30 min | 9.5 to 13 min (12) | 72 to 99 s (87) | 18 to 25 s (22) | 1.2 / 6.5 / 25 GB |
| 30 annual dates × (1 + 10) × 100 outers | 33,000 | 2.5 h | 48 to 67 min (58) | 6.0 to 8.3 min (7.3) | 1.5 to 2.1 min (1.8) | same |
| same × 1,000 outers | 330,000 | 25 h | 8.0 to 11.1 h (9.7) | 60 to 83 min (73) | 15 to 21 min (18) | same |

W14's own extrapolation (efficiency 0.78 as a point value, W14's code): 11 valuations 10.1 /
4.0 / 2.2 s; 9,000: 53 min / 17 min / 128 s / 32 s; 33,000: 4.6 h / 88 min / 11 min / 2.8 min;
330,000: 46 h / 14.7 h / 1.8 h / 28 min.

Notes:
- **Cost per outer** at 1 + 10 stresses and 30 dates: 91 s (90.7 s), against 166 s for W14.
  Assets only.
- **Expected liability cost per outer** [I]. If each outer projected its liabilities once, and
  again at each of the 30 forward dates and for each of the 4 rate stresses there (31 base
  collects at 0.023 s and 120 shocked ones at 0.004 s, as in WL-A at 14 policies), it would add
  about 1.2 s per outer at 14 policies (+1.3 % of 90.7 s). At 1,050 policies, scaling by the
  lite collect (0.181 against 0.023 s, 7.9x [M, `w7` §5]), about 9.4 s per outer (+10 %): about
  20 min (14 policies) or 2.6 h (1,050) more on 1 core for 1,000 outers. An in-force
  re-projection at a forward date (D12) would cost more than a collect of base flows, and is not
  measured.
- **With free-threaded threads** the 4-core figures would be about 15 to 18 % lower: 15.5 % from
  the measured rates (5.00 against 5.92/s at 4), 18 % from the ratio of the efficiencies (0.65
  against 0.79) applied to the process serial cost.
- **Not measured beyond 4 workers.** 32 and 128 cores assume the 4-worker band holds. Memory
  bandwidth and the shared caches may not allow that, so the band may be optimistic there.
- **What these figures leave out** (each would add time):
  - rule or optimiser policies;
  - any liability projection in the outer-scenario rows (above), and 1,050 or more liability
    policies (the lite collect is 0.181 s at 1,050 against 0.023 s at 14 [M, `w7` §5]);
  - liabilities re-projected at forward dates;
  - liabilities on stochastic paths (the market layer, `../../decisions/M2-market-layer.md`).
- **The memory column** is per machine with processes: about 0.4 GB shared plus 194 MB per
  worker [I].

## 6. Each part: done, possible, not planned

Estimates of savings are [I] unless marked.

| Part (level) | Size now at 5,000 | Done | Remains possible (estimate) | Not planned |
|---|---|---|---|---|
| Imports and liability package (per process) | 0.54 s | Liability package built once and loaded (W0); kernels prebuilt as wheels (W7) | Import the solver only when a policy needs it: up to 0.135 s per process | Anything more: paid once per process |
| Book (per book) | 0.60 s, +264 MB | `Book[k]` split from the path, shared by every valuation on the book (W0, W14) | Native `attach` (0.33 s, Python today): perhaps 0.2 to 0.3 s per book. It matters for WL-C with many books | Persisting a book across processes (not sized) |
| Scenario item (per scenario) | 0.007 base; 0.041 rate; 0.015 asset | W15 native set-up from arrays: 0.093 → 0.007, 0.345 → 0.041, 0.101 → 0.015 [M] | Apply the shock and the receipts in place: perhaps 0.02 s per rate stress | — |
| Value-table fill (per scenario) | 0.34 s full; 0.078 reused; 0.048 forward | Reuse of unchanged rows for asset stresses: 0.335 → 0.078 [M]; forward fill from v−1: 0.215 → 0.048 [M] | Fill only the rows that can be held or bought: not measured. Fill threads in a serial job: 0.33 → 0.21 s [M, 1.6x at 4] | Exact reuse under a parallel shift: impossible, since every discount factor changes |
| Liability (per scenario) | 0.023 s base; 0.004 rate (WL-A); none in WL-C | One-way native collect, read as a typed array (N3, W0) | — at 14 policies | Coupled liabilities (#15) are a Milestone III question |
| Solve (per valuation) | 0.27 to 0.31 s, 8 to 9 trials | Trial cost 42.1 → 32.9 ms (W15) [M] | Warm start: 91 → 76 trials over 11 valuations [M, `w15` §3]. The batch-time gain is not established: A 3.50 s cold (5 runs, load 1.57 to 1.69) against 3.53 s warm (5 runs, load 1.24 to 1.30), no gain; B 3.65 s cold (5 runs, load 1.76 to 1.81) against 3.30 s warm (3 runs, load 1.18 to 1.22), not like for like. Admissible under the decided 1e-7 solve (D2). A 1e-7 secant needs 8 trials (`n2`) | — |
| Trial: decisions and funding | 12.95 ms median; 3.4 to 27.8 ms by trial | 15.5 → 12.95 ms (W15) | Skip zero-unit rows and scan once in `_k_fund2` (section 3): about 5 to 8 ms a trial saved, 0.04 to 0.06 s a valuation [I] | — |
| Trial: book update | 11.3 ms; 18.8 MB copied | 13.5 → 11.3 ms (W15) | Copy only the rows that change: not sized | — |
| Trial: receipts and margin | 5.95 ms | 10.3 → 5.95 ms, sparse receipts (W15) [M] | Small | — |
| Item creation and release | 0.1 ms; 0.004 s | Zero-page caches (W7, c941d7e) [M]; self-reference release (W15, 2ff4ea4) [M] | — | A clear operation (sized M, 150 to 250 lines; buys memory, not speed) |
| Parallelism | 5.92 / 5.00 valuations/s at 4 | Deterministic native collect (44a88f3); free-threaded build; no lock needed [M] | Test beyond 4 cores on an idle machine | The lock on locked-Space misses (c7): rejected, no effect in wall time [M, `w7` §5] |
| Build (not in batch time) | Lite liability 52.8 s, of which translation 31.7 s [M, `s0a`]; full DV01 192 s at clang -O0 [M, `w7`] | Incremental build fixed (6669a87) | Translation speed-ups (a) and (b), about 5 of 30 s (`w7` §6) | Split translation units (L, not recommended at -O0) |

## 7. Where the old six-part table went

The old table had one Milestone I projection at 13.93 s, with rule-based reinvestment
(`../../perf/REPORT.md`).

| Old part | Old figure | Now |
|---|---|---|
| 1. Decision-time analytics | 5.8 s | Simple policy: inside "decisions and funding", 12.95 ms per trial. Rule and optimiser: **not measured natively** (W3 not done) |
| 2. Detailed read-back | 3.6 s | Aggregates are month Cells; detail on request (K+): one month 26 ms, all months 1.73 s at 5,000 [M, `w6`]. Checkpoints not built natively |
| 3. Monthly loop | 2.7 s | One trial 32.9 ms at 5,000 [M, `w15`]; W6's form K repeat 27.8 ms [M] |
| 4. Liabilities | 0.85 s | 0.023 s per scenario at 14 policies; package load 0.25 s per process [M, `w15`] |
| 5. Scenario path and market | 0.7 s | 0.007 to 0.041 s per scenario [M, `w15`] |
| 6. Load | 0.4 s | 0.5 s per process plus 0.6 s per book [M, `w15`] |

The old reference and the batches are not the same thing:
- 13.93 s was one first run with a rule policy;
- a W15 valuation is a solve of 8 or 9 runs with the simple policy, after shared set-up.
