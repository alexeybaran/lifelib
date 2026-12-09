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
  - WL-C, outer scenarios (30 valuations): **12.90 s**, 2.33 a second. It was 21.36 s.
  - Before every batch, about 0.5 s per process: imports and the liability package.
- **One valuation** is about 0.4 to 0.7 s at 5,000. Two parts dominate:
  - the value-table fill: 0.34 s when a rate shift touches every row, 0.05 to 0.08 s when rows
    are reused;
  - the funding solve: 8 or 9 trials at 33 ms, 0.27 to 0.31 s.
  - The scenario set-up is now 0.007 to 0.04 s, and the liability collect at 14 policies
    0.023 s.
- **Parallel**: whole valuations on 4 workers give 5.92 valuations a second with free-threaded
  threads and 5.00 with processes, against 1.9 on one [M, `w15` §4]. Both are lower bounds,
  because the machine was shared.
- **Realistic batches** [I, `w15` "Extrapolation"]:
  - 33,000 valuations: 2.5 h on 1 core, 58 min on 4, 7.3 min on 32;
  - 330,000 valuations: 25 h, 9.7 h and 73 min.
- **What would move the figures next**, in seconds at stake:
  1. the rate-stress fill (0.34 s per rate valuation);
  2. trials per solve (warm start: 91 to 76 trials over 11 valuations, now admissible under the
     owner's tolerance standard);
  3. decision and funding time inside a trial (12.95 of 32.9 ms), which the owner's direction
     says should be negligible for the simple policy.
- **The limits that bound every figure.**
  - Simple policy only; rule and optimiser policies are not in the native model.
  - 14 liability policies.
  - Stresses unverified against the regulation.
  - Liabilities not re-projected at forward dates.
  - Contract (a) arithmetic with OpenBLAS present.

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
| Load | At start: 0.7 to 1.8 for serial runs; 1.5 to 4.2 for parallel runs. Another agent's process held one core for most of the campaign [`w15` "Simplifications"] | 4-worker figures are lower bounds. W14's code was rerun at load 0.7 to 1.2, W15's at 1.6 to 1.7 (`summary.json` `loadavg_start`), so the gain is if anything understated |
| Memory setting | `MALLOC_MMAP_THRESHOLD_=131072` for every run; W14's code also ran `gc.collect()` and `malloc_trim(0)` after each release, as W14 timed it | Without the threshold, A at 5,000 peaks at 1,151 MB and keeps 1,207 MB resident [M, `w15` §6] |
| Build | gcc -O3 for the kernels, the compiled model and the liability package (`w15` "Reproduce") | One machine, one CPU type |
| Arithmetic | Contract (a), Milestone I's order, OpenBLAS present | The owner has now chosen plain order (b) checked to tolerance; the workloads were not re-timed under (b) |
| Model | W14's model and workloads unchanged (`w14` items 1 to 7): simple policy; 14 liability policies; one-way link; stand-in generated scenarios; forward valuations on base liability flows | Every per-valuation figure is for this model only |
| Before and after | "Before" is W14's code rerun inside W15's campaign | **Conflict**: W14's own record gives other figures for the same code, for example A at 5,000 5.86 s (1.02 valuations/s, 771 MB) against 5.64 s here, and 4-process throughput 3.64 against 2.61/s. This document uses W15's rerun throughout, because it ran under the same load as the "after" figures |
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
forward base valuations read the outer's table. The forward stresses rebuild from v.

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

Five outers: 3 captured paths, each with its own captured book and liabilities, and 2 generated
paths on book 0. Each outer has B's forward valuations at v = 60 and 120, so 30 valuations.
- **Conflict.** W14's record says the outers use the path-0 liability. The code gives captured
  outers their own captured liabilities, and generated outers book 0's
  [R, `w15/batch_w15.py:91-98`].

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
| Decisions and funding | 12.95 | Was 15.5. Simple policy: direction 5f wants this negligible; not explained by the record |
| Book update | 11.3 | Was 13.5. Book copy is 18.8 MB per trial |
| Rest of the month loop (month layer, closing) | about 2 | [I: 32.1 ms of months less the three parts] |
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

W6 ran on N1's simpler state, so the two do not reconcile part by part. In particular, decisions
and funding are 5.8 ms in W6 against 12.95 ms in W15's trial.

## 4. Parallel scaling

Whole valuations on workers, 24 valuations of WL-A kinds at 5,000, medians of 3 [M,
`w15/results/par_summary.json`; `w15` §4]. Valuations per second, W14 code → W15:

| Workers | Processes (GIL) | Free-threaded threads | Free-threaded processes |
|---|---|---|---|
| 1 | 1.04 → 1.93 | 1.10 → 1.87 | 1.10 → 1.80 |
| 2 | 2.21 → 3.17 | 1.70 → 3.86 | 2.21 → 2.80 |
| 4 | 2.61 → 5.00 | 2.03 → **5.92** | 2.69 → 4.48 |
| Efficiency at 4 | 0.63 → 0.65 | 0.46 → 0.79 | 0.61 → 0.62 |

Notes:
- Efficiency is throughput at 4 workers / (4 × throughput at 1) [I].
- At 100 instruments, 1 → 4 workers, one run each:
  - processes 3.13 → 7.00 with W14's code, 10.18 → 19.48 with W15's;
  - threads 3.24 → 3.33 with W14's code, 12.06 → 18.4 with W15's.
- All results are bit-equal to the serial record [M].
- Memory, free-threaded process at 1, 2 and 4 threads: 1,389, 1,531 and 1,888 MB → 759, 957
  and 1,365 MB [M, `w15` §6].
- Processes: about 402 MB shared plus about 353 MB per worker [M, `w14`, W14 code].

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

**Conflict.** W14's own campaign gave processes 1.16, 2.25 and 3.64/s and free-threaded threads
1.15, 1.78 and 2.40/s at 1, 2 and 4 workers (`w14`). W15's rerun of W14's code gives 2.61 and
2.03/s at 4. The load differed. W15's figures are used.

## 5. Extrapolation to realistic batch sizes [I]

From `w15` "Extrapolation" (`w15/results/extrapolation.json`, `extrap_w15.py`). The inputs are
W15's medians at 5,000 and the 4-process efficiency of 0.65 for every core count. A forward rate
stress adds A's rate-minus-asset wall, scaled by the remaining months. W14's own extrapolation
is in brackets (efficiency 0.78, measured under other load).

| Case | Valuations | 1 core | 4 cores | 32 cores | 128 cores | Memory |
|---|---|---|---|---|---|---|
| 1 + 10 stresses at one date | 11 | 6.5 s (10.1) | 3.2 s (4.0) | 1.9 s (2.2) | 1.9 s | 0.4 GB + 0.2 per worker |
| 30 annual dates × (1 + 2) × 100 outers | 9,000 | 30 min (53) | 12 min (17) | 87 s (128) | 22 s (32) | 1.2 / 6.5 / 25 GB |
| 30 annual dates × (1 + 10) × 100 outers | 33,000 | 2.5 h (4.6 h) | 58 min (88) | 7.3 min (11) | 1.8 min (2.8) | same |
| same × 1,000 outers | 330,000 | 25 h (46) | 9.7 h (14.7) | 73 min (1.8 h) | 18 min (28) | same |

Notes:
- **Cost per outer** at 1 + 10 stresses and 30 dates: 91 s, against 166 s for W14.
- **With free-threaded threads** at 0.79 efficiency, the 4-core figures would be about 18 %
  lower.
- **Not measured beyond 4 workers.** 32 and 128 cores assume the 4-worker efficiency holds.
  Memory bandwidth and the shared caches may not allow that.
- **What these figures leave out** (each would add time):
  - rule or optimiser policies;
  - 1,050 or more liability policies (the lite collect is 0.181 s at 1,050 against 0.023 s at
    14 [M, `w7` §5]);
  - liabilities re-projected at forward dates;
  - liabilities on stochastic paths (the market layer, `../../decisions/M2-market-layer.md`).
- **The memory column** is per machine with processes [I].

## 6. Each part: done, possible, not planned

Estimates of savings are [I] unless marked.

| Part (level) | Size now at 5,000 | Done | Remains possible (estimate) | Not planned |
|---|---|---|---|---|
| Imports and liability package (per process) | 0.54 s | Liability package built once and loaded (W0); kernels prebuilt as wheels (W7) | Import the solver only when a policy needs it: up to 0.135 s per process | Anything more: paid once per process |
| Book (per book) | 0.60 s, +264 MB | `Book[k]` split from the path, shared by every valuation on the book (W0, W14) | Native `attach` (0.33 s, Python today): perhaps 0.2 to 0.3 s per book. It matters for WL-C with many books | Persisting a book across processes (not sized) |
| Scenario item (per scenario) | 0.007 base; 0.041 rate; 0.015 asset | W15 native set-up from arrays: 0.093 → 0.007, 0.345 → 0.041, 0.101 → 0.015 [M] | Apply the shock and the receipts in place: perhaps 0.02 s per rate stress | — |
| Value-table fill (per scenario) | 0.34 s full; 0.078 reused; 0.048 forward | Reuse of unchanged rows for asset stresses: 0.335 → 0.078 [M]; forward fill from v−1: 0.215 → 0.048 [M] | Fill only the rows that can be held or bought: not measured. Fill threads in a serial job: 0.33 → 0.21 s [M, 1.6x at 4] | Exact reuse under a parallel shift: impossible, since every discount factor changes |
| Liability (per scenario) | 0.023 s base; 0.004 rate | One-way native collect, read as a typed array (N3, W0) | — at 14 policies | Coupled liabilities (#15) are a Milestone III question |
| Solve (per valuation) | 0.27 to 0.31 s, 8 to 9 trials | Trial cost 42.1 → 32.9 ms (W15) [M] | Warm start: 91 → 76 trials over 11 valuations, B 3.65 → 3.30 s [M, `w15` §3]. Admissible now that the solve runs to its stated tolerance (D2). A 1e-7 secant needs 8 trials (`n2`) | — |
| Trial: decisions and funding | 12.95 ms | 15.5 → 12.95 ms (W15) | To explain first: W6 measured 5.8 ms on N1's state. If it reaches W6's level, about 7 ms a trial, 0.06 s a valuation | — |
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
