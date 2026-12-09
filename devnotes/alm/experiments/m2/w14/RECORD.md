# W14: three valuation workloads end to end (capital at one date, forward balance sheet, outer scenarios)

| | |
|---|---|
| Plan reference | PLAN-M2 section 0a (owner direction 5q), work package W14; register rows #2, #5, #14, #15, #16, #18, #20, #31 |
| Worker, dates | W14, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-w14` (worktree `/home/user/alm_build/m2-w14`) from `claude/lifelib-asset-alm-library-s3l80l` (W0's f7c8edd6): d42e3e6b, 049e2d90, 00ed3c79, 48f72a48, dd586753, 4bb7fb20 (timings), 3eb1a6f1 (record). modelx `/home/user/alm_build/m2-modelx` (`alm/m2-platform`, 1b82902) and modelx-cython `/home/user/alm_build/m2-n1-mxcy` (`alm/m2-n1`, 703af87), both read only: **the compiler was not changed** |
| State | done for A, B and C: every check bit-equal; timings complete; parallel scaling measured on a loaded machine (see Limits) |

Marks: [measured] = read from the named file under `results/`; [inferred] = arithmetic or
reasoning on measured figures, not run. Medians with [min, max] over 5 processes (3 for C and
for the parallel runs). Python 3.13.18 (`/root/.venv-alm`), free-threaded 3.14.6t
(`/root/.venv-alm-ft`), OpenBLAS on one thread, `-O3` builds under `/root/alm_build/m2/w14/`.

## Simplifications (read first)

1. **Policy**: the simple fixed-proportions policy only, at 5,000 and 100 instruments, book of
   capture 0 (C adds the books of captures 1 and 2).
2. **Liabilities**: `dv01_sec_lite`, 14 policies, cash-flow horizon 600, built once (the `small`
   spec). The capital stresses reuse the model's DV01 shock axis (`build_liab14.py`, formulas
   added with ordinary modelx operations on the built model, library files unchanged):
   shock 0 = rates +100 bp, 1 = −100 bp (annually compounded parallel shift), 2 = lapse × 1.5
   capped at 1. The link is one way (N3): liability cash flows are computed once per liability
   scenario at t0 and read by the asset run; they do not react to the asset path.
3. **Stresses** (all **unverified against the regulation**; no tenor-dependent IR shocks, no
   floors, no rating or duration dependence; capital aggregation out of scope):
   - `ir_up` / `ir_down`: ±100 bp annually compounded parallel shift (marketlib `Shock('parallel')`,
     DV01's convention) on every discount and projection curve of the asset scenario at every
     node, cash rates shifted the same way; the liability stressed with the same size and
     convention (shocks 0, 1);
   - `spread`: +100 bp on the AA, A and BBB corporate USD spread curves; liabilities unchanged;
   - `fx`: EUR spot −25 % at every node; liabilities unchanged (they are USD);
   - `lapse_up`: liability only (shock 2), on the base asset scenario.
4. **What is and is not consistent with two market sources** (E25): the IR shift is the same
   size, convention and date on both sides, and both base curves agree on path 0. Not consistent:
   the liability model shifts its own input curve, not the asset scenario's, so on any other path
   (C's outers) the liability side is the path-0 liability; liability flows under a stress are
   not re-projected under the stressed asset path after t0 (one-way link); forward valuations
   (B, C) use the base liability flows from month v (no liability stress forward, no
   in-force re-projection at v).
5. **Forward start** (B, C): the inner valuation at month v starts from the outer run's state at
   the end of month v−1: cohorts (units, encumbrance), order, registry, cash and collateral
   (kernel `k_open_from`). An inner trial with amount b scales the whole outer asset state by
   b / v_start, where v_start is the outer state's value on the inner market at v−1
   (`state_mv`). BEL at v = the least b that funds the remaining liability flows, solved by f10's
   funding solve (same rule, cold start at v_start). The inner horizon is v..599.
6. **Scenarios as arrays**: stressed and generated scenarios are plain arrays (`w14path`):
   zero curves [601, 8, 601], FX [601, 2], cash [601, 2]; fixings, accrual and FX by month are
   derived from them (bit-equal to the capture for the base). The generated outers are a
   stand-in annual random walk (60 bp rates, 8 % FX a year), **not a calibrated ESG**.
7. **Solve budget**: `max_trials = 16` (f10: 8); no stress needed more than 11.
8. **Memory settings for the timings**: `MALLOC_MMAP_THRESHOLD_=131072` and, after each released
   item, `gc.collect()` plus `malloc_trim(0)` (`W14_TRIM=1`); the default glibc setting is timed
   once for comparison.

## What was built

- **Kernel** (`m2/native/nkern/kreal.pyx`, W14 owns it): `k_open_from(bk, path, key, src, v, lam)`
  opens a run at month v from another run's book (guards: not the same book, month range, same
  books, simple policy); `state_mv(tb, src, v)` values a run's state on another table;
  `fill_open(tb, nthreads, t_from)` fills the value table from a month.
- **Model** (`m2/w14alm.py`, ordinary modelx, compiled with modelx-cython, kernels called
  natively): `Book[k]` (shared, scenario independent), `Path[p]` (market, contexts, value table,
  liability link, optional start state), `Run[p, b]` (one per run or trial, its own kernel book).
  `w14form.py`: `opened()` calls `k_open_from` when v0 > 0; `cash_prev` and `coll_prev` read the
  start state × lam at v0. No new item per date: inner runs use absolute months v..599 on the
  same date grid, so the book item is shared by every date.
- **Scenarios** (`m2/w14path.py`): `DerivedScenario` (shares the base's contexts before v,
  rebuilds them from v), `stressed`, `generated`; path entries `share` (another path item's
  market and table) and `start` (outer run, its amount, v).
- **Drivers** (`experiments/m2/w14/`): `batch_w14.py` (A, B, C, F; `--only` for the alone check;
  `--warm`), `compare_alone.py`, `check_fwd.py`, `par_w14.py` (threads or forked processes),
  `time_w14.sh`, `campaign.sh`, `par_campaign.sh`, `summ_w14.py`, `sharing_w14.py`,
  `par_summ.py`, `extrap_w14.py`.

## Correctness [measured]

| Check | Result | File |
|---|---|---|
| A: each of 6 valuations (base, ir_up, ir_down, spread, fx, lapse_up) in the batch vs alone in a fresh process: x (hex), status, solve history, every trial's digest | 6/6 equal at 5,000 and at 100 | `alone_A_5000.json`, `alone_A_100.json` |
| F: the base on the captured liability feed (f10's set-up) | x = 545879.0668731803 = f10 (diff 0.0); the 8 trial amounts equal N1's sequence; at 100 x = 544070.2598714203 (N2's) | `f10_check.json` |
| A base with the SEC liabilities | 545879.0668731802, 1 ulp from f10 (two market sources, E25) | `alone_raw_A_5000.jsonl` |
| B: 9 forward valuations, batch vs alone | 9/9 equal at 5,000 and 100 | `alone_B_*.json` |
| Forward start reproduces the outer run: inner run at b = v_start (lam = 1) vs the outer, months v..599, cash_rep, value, cash by currency, collateral by netting set | 0 differing months at v = 12, 60, 120, for the shared inner (outer's table) and for a rebuilt inner (market regenerated as arrays, contexts and table rebuilt from v); also on a generated outer; v_start = outer value exactly | `check_fwd_5000.json`, `check_fwd_100.json` |
| C: 30 valuations at 100 batch vs alone; 6 at 5,000 (one or more per outer, captured and generated) | 30/30, 6/6 equal | `alone_C_100.json`, `alone_C_5000.json` |
| Parallel: every valuation run by 1, 2, 4 workers (threads, processes; GIL and free-threaded builds) vs the serial batch record | all equal, 0 errors (21 configurations) | `par_summary.json` |
| Liability variant: base PV and flows bit-equal to N3 and to live; stressed PVs and flows equal to live | equal | `liab_check.json`, `liab_live.json` |

## Workload A: capital at one date (6 valuations) [measured, `summary.json` tag `A5000_trim`]

Batch 5.86 s [5.30, 5.99] at 5,000, **1.02 valuations/s** (0.95 including the 0.54 s before the
batch), peak RSS 771 MB; at 100: 2.17 s [2.00, 2.38], 2.77/s, 558 MB. Load at start 1.5 to 1.8.

| Level | 5,000 | 100 |
|---|---|---|
| Once per process: imports (core 0.053, modelx 0.093, solver 0.118), liability package 0.259 | 0.54 s | 0.46 s |
| Per book: `Book[0]` (open path 0.129, attach 0.325, receipts 0.098, candidates 0.018); +264 MB | 0.598 s | 0.516 s |
| Base valuation without the book: path item 0.092 (contexts 0.083), fill 0.385, liability 0.023, solve 0.352 (8 trials) | 0.86 s | 0.16 s |
| Rate stress: path item 0.343 (curve shock with fixings 0.137, of which fixings 0.103; contexts 0.098; scenario arrays with receipts 0.102, of which receipts 0.093), fill 0.362, liability 0.004, solve 0.348, release 0.068 | 1.06 s | 0.38 s |
| Asset stress (spread, fx): path item 0.108 (contexts 0.075, curve or FX shock 0.015), fill 0.380, liability 0.0002, solve 0.376 (8.5 trials), release 0.077 | 0.87 s | 0.17 s |
| Liability stress on the base path item (lapse_up): solve only | 0.160 s | 0.036 s |
| Per trial: item 0.2 ms, months 40.6 ms, read 0.9 ms, release 0.2 ms; peak book 18.8 MB | 41.9 ms | 3.3 ms |
| Within a trial's months: receipts and margin 10.4 ms, decisions and funding 15.5, book update 13.2, lazy table valuation 11 ms in the first trial and 0 to 1 ms after | | |
| Per month of a trial | 67.6 µs | 4.0 µs |

Memory: default glibc peak 1,734 MB [1,724, 1,736] against 771 MB with the mmap threshold and
gc + trim after each release; wall 5.63 s [5.06, 6.43] against 5.86 [5.30, 5.99] (within noise).

## Workload B: forward balance sheet (outer path 0; v = 12, 60, 120; base, spread, fx) [measured, `B5000_trim`]

Batch 6.54 s [6.04, 7.91] at 5,000, **1.38 valuations/s** (9), peak 755 MB; at 100 2.24 s,
4.02/s. Outer run 1.15 s (book 0.60, path item 0.091, fill 0.393, liability 0.023, 600 months
0.050). Per forward valuation:

| v | base (outer's table) | spread | fx |
|---|---|---|---|
| 12 | 0.353 s, 9 trials | 0.852 | 0.843 |
| 60 | 0.280, 9 | 0.635 | 0.660 |
| 120 | 0.142, 6 | 0.510 | 0.408 |

A forward stress: path item 0.10 (contexts 0.076 at v = 12, 0.061 at v = 120; start state 3 ms),
fill from v−1 0.35 / 0.22 / 0.16 s, solve 0.39 / 0.33 / 0.21 s.
**Rebuilt per stressed date**: scenario arrays and contexts from v, value table from v−1, start
state (copy of cohorts, cash, collateral; v_start). **Shared**: book item (instrument data,
schedules, base receipts), the liability package and flows, the outer path item for base
valuations (contexts, table), contexts before v, the date grid (no item per date).

## Workload C: outer scenarios (5 outers: captured 0, 1, 2 and 2 generated on book 0; B at v = 60, 120) [measured, `C5000_trim`]

Batch 21.3 s [19.8, 22.1] at 5,000, **1.41 valuations/s** (30 valuations plus 5 outer runs),
peak 1,123 MB [1,107, 1,304]; at 100 8.8 s, 3.41/s. A captured outer costs a book (0.53 to
0.62 s; captures bundle the book with the market) plus path item 0.09, fill 0.30 to 0.53 and
months 0.05; a generated outer on a held book 0.64 to 0.72 s (path item 0.29 to 0.35: scenario
arrays 0.12, fixings 0.10, contexts 0.075) [`time_C.jsonl`]. A book item is released after its
last outer (RSS back from 857 to about 460 MB).

## Sharing [measured unless marked; `sharing.json`, `warm_vs_cold.json`]

- **Trials share path item and table**: 0.48 s per valuation paid once instead of per trial,
  about 3.3 s saved per 8-trial valuation [inferred from measured parts].
- **Liability stress on the base asset table**: 0.16 s against 0.87 s for a valuation with its
  own path item.
- **Fixings and receipts** shared under spread and FX: path item 0.108 s against 0.343 s for a
  rate stress (fixings 0.103 and receipts 0.093 rebuilt).
- **Liability flows** under asset-only stresses: 0.2 ms against 23 ms (base) and 4 ms (rate);
  package load 0.26 s once per process.
- **Forward base on the outer table**: 0.14 to 0.35 s against 0.41 to 0.85 s.
- **Contexts before v and fill from v−1**: contexts 0.076 → 0.061 s and fill 0.35 → 0.16 s
  from v = 12 to 120.
- **Warm start of the bracket** (base BEL scaled by the cold starting values): 0 to 3 fewer
  trials (ir_up 8 → 6, fx 8 → 6, B fx 9 → 6), solve up to 0.11 s less; x within the 1-unit
  tolerance of the cold x (up to 1.9e-6 relative), **not bit-equal**.
- **Value table under a parallel shift** [inferred]: not shareable exactly; a duration-based
  shifted table is a proxy and would save about 0.36 s fill + 0.34 s path item per rate stress.
- **Opening-amount trials** [inferred]: not linear in b (funding, collateral switch), so not
  scalable from one run.

## Parallel scaling (24 whole valuations: 4 copies × A's 5 stresses + lapse) [measured, `par_summary.json`]

Valuations per second at 5,000, 1 / 2 / 4 workers (3 runs each, unpinned, load 1.4 to 4.5 from
other workers' processes outside the lock):

| | 1 | 2 | 4 | Peak memory |
|---|---|---|---|---|
| Processes, GIL build (fork after book and liability package) | 1.16 | 2.25 | 3.64 | shared 402 MB + per worker peak 755 MB RSS (≈ 353 above shared) at 4 workers; end PSS 200 to 300 MB |
| Processes, free-threaded | 1.16 | 2.39 | 3.81 | shared 444 MB; worker peak 849 MB |
| Threads, free-threaded (GIL off, whole valuations) | 1.15 | 1.78 | 2.40 | process 1,387 / 1,571 / 2,002 MB |
| Threads, GIL build | 1.22 | 1.21 | 1.02 | 1,336 / 1,555 / 1,758 MB |

At 100: processes 3.31 → 9.37/s (1 → 4), free-threaded threads 3.53 → 4.27/s.
In free-threaded threads at 4 a valuation's parts slow to item 0.295, fill 0.469, solve 0.485 s
(processes at 4: 0.248, 0.387, 0.364), and gc.collect after each release stops all threads:
without it 2.06 against 1.78/s at 2 busy threads, but peak 2,250 against 1,258 MB.
**What whole valuations in threads needed**: the free-threaded build of almcore, of the
liability package (131.6 s) and of the model (38.5 s), and the `freethreading_compatible`
directive added to the kernel builds (`m2/native/setup.py`, `m2/kern17/build.py`); with it the
GIL stays off without `-X gil=0` (`ft_thread_4_nogilflag`). Distinct path and run items per
thread, the book read only; no lock needed; all results bit-equal.

## Extrapolation [inferred, `extrapolation.json`]

Cost model from the medians above (5,000 instruments, one core); 4-worker process efficiency
0.78 assumed for 32 and 128 cores; forward costs interpolated between v = 12, 60, 120 and scaled
by remaining months beyond.

| Case | Valuations | 1 core | 4 cores | 32 cores | 128 cores | Memory (one machine) |
|---|---|---|---|---|---|---|
| 1 + 10 stresses at one date (4 rate, 4 asset, 2 liability) | 11 | 10 s | 4 s | 2.2 s (bound by one valuation) | 2.2 s | 0.4 GB + 0.35 per worker |
| 30 annual dates × (1 + 2) × 100 outers | 9,000 | 53 min | 17 min | 2.1 min | 32 s | 1.8 / 11 / 45 GB |
| 30 annual dates × (1 + 10) × 100 outers | 33,000 | 4.6 h | 88 min | 11 min | 2.8 min | same |
| same × 1,000 outers | 330,000 | 46 h | 14.7 h | 1.8 h | 28 min | same |

At 1 + 10 stresses and 30 annual dates an outer costs 166 s on one core, so an 8-hour window
holds about 540 outers on 4 cores, 4,400 on 32 and 17,000 on 128; a one-hour window about 70,
550 and 2,200. A proxy (for the inner BEL, or a duration-based table for rate stresses) is
needed beyond those counts, at more stresses or instruments, or for monthly dates.

## Architecture implications

- **#2 state in the kernel**: the forward start is one kernel call copying the state (3 ms at
  5,000) and is bit-exact; state as Cells per instrument-month would have to be copied or
  recomputed per date. Supports K.
- **#20 scenario axis**: the largest per-valuation costs are the value-table fill (0.16 to
  0.38 s) and the solve (0.15 to 0.38 s), both native; the Python per path is contexts
  (0.06 to 0.10 s), fixings and receipts (0.2 s, rate stresses only). Native contexts (#18)
  would remove up to 30 % of a rate stress. A scenario axis in the kernel is not needed for
  throughput: processes give 3.6×/4 cores with items as they are.
- **#14, #15 liability coupling**: one-way flows cost 0.2 to 23 ms per path; asset-only
  stresses share them. Re-projecting liabilities in force at v (B) is not built and is the
  main missing realism.
- **#5, #31 item lifecycle**: deleting compiled items works; memory returns only with
  `gc.collect()` (items form cycles) and, on glibc, an mmap threshold and `malloc_trim`
  (peak 1,734 → 771 MB). Releasing a book after its last outer is needed for C.
- **#20 parallelism**: processes forked after the shared set-up are the best option now
  (3.6 to 3.8×, 0.35 GB per worker above 0.4 GB shared). Free-threaded threads work bit-equal
  with no lock but reach 2.1× (allocator, gc pauses); GIL threads do not scale.
- **#16 single market source**: any outer path other than 0 uses the path-0 liability; WL-C
  with liabilities is not valid until one source feeds both sides.

## Not done, limits

- The machine was loaded by other workers' processes outside the timing lock (load 1.3 to 4.5);
  the parallel figures are lower bounds; 32 and 128 cores are not measured.
- Liability stresses forward (B) and liability re-projection at v not built; IR shocks are
  parallel only.
- The `copy` forward inner (`check_fwd`) was timed only in development, not under quiet-run.
- At 4 threads with 2 copies only 2 threads were busy (`*_c2_*` tags): these compare gc on and
  off, not 4-thread scaling.

## Failed or abandoned attempts

- The first parallel campaign failed on a shell quoting error (empty worker count); no data
  written; rerun as `par_campaign.sh`.
- The first timing campaign was stopped while it waited for the lock (no data) and rerun.
- Before `gc.collect()` was added to the release, RSS grew about 90 to 190 MB per valuation;
  on the free-threaded build without it the peak is about twice as high (`*_trim0`).

## Reproduce

`buildnative.sh O3`; `builds_liab14.sh liab_O3`; `build_w14.py /root/alm_build/m2/w14/b_O3`;
the free-threaded builds with `PY`, `ALMCORE_PATH=/root/alm_build/core1/pkg314t`,
`ALM_KERN17`, `ALM_NATIVE`, `W14_LIAB` set (commands in `par_campaign.sh`). Checks:
`compare_alone.py A|B|C N`, `check_fwd.py N`, `batch_w14.py F N --save` (`OUT`). Timings:
`campaign.sh` (includes `par_campaign.sh`); then `summ_w14.py`, `sharing_w14.py`,
`par_summ.py`, `extrap_w14.py`.
