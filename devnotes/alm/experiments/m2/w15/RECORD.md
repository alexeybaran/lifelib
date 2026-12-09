# W15: cost per valuation and scaling (native scenario set-up, table reuse, trial cost, threads, reproducibility, memory)

| | |
|---|---|
| Plan reference | PLAN-M2 section 0a and section 7; follows W14 (`experiments/m2/w14/RECORD.md`) |
| Worker, dates | W15, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-w15` (worktree `/home/user/alm_build/m2-w15`) from `claude/lifelib-asset-alm-library-s3l80l` (4ae62d70): d9ef9183, 5646e7b0, fe8ac038, 9aa24b94, 2d9237f0, ff1b3810, 2d51fdb7, 50842680, 3a4ff69b, then the campaign and this record. modelx-cython `alm/m2-w15` (worktree `/home/user/alm_build/m2-w15-mxcy`) from the remote `claude/lifelib-asset-alm-library-s3l80l` (0fb47b4, W7's three changes): 2ff4ea4, 44a88f3, 74bf872. modelx `/home/user/alm_build/m2-modelx` read only |
| State | done: every result bit-equal to W14 in the same numerical mode; timings complete (machine shared, see Limits) |

Marks: [measured] = read from the named file under `results/`; [inferred] = arithmetic or reasoning
on measured figures, not run. Medians with [min, max] over 5 processes (3 for C and for the parallel
runs). "Before" is W14's code and builds run again in this campaign, next to "after", under the same
conditions; they are not copied from W14's record. Python 3.13.18 (`/root/.venv-alm`), free-threaded
3.14.6t (`/root/.venv-alm-ft`), OpenBLAS on one thread, `-O3` builds under `/root/alm_build/m2/w15/`.

## Simplifications and settings (read first)

- W14's model, workloads, stresses and simplifications are unchanged (W14 record, items 1 to 7).
- **Memory setting**: `MALLOC_MMAP_THRESHOLD_=131072` for every timed run, before and after.
  Before (W14), each release is followed by `gc.collect()` and `malloc_trim(0)` (`W14_TRIM=1`), as W14
  timed it. After (W15), neither is used.
- **The serial timings** were pinned to core 3, and the parallel timings were not pinned. Both
  ran under `quiet-run`. Another agent's process held one core for most of the campaign: the load at
  start was 0.7 to 1.8 for the serial runs and 1.5 to 4.2 for the parallel runs, as recorded per
  process. So the 4-worker figures are lower bounds, for before and after alike.
- `A5000_nth4` (fill in 4 threads) ran pinned to one core, so it says nothing about fill threads.
  Use `fill_threads_5000.json` instead.

## Results per lever

### 1. Native scenario set-up [measured, `summary.json` by_kind `path_item_s`; checks `check_scen_*.json`]

**What changed.** `w15path` builds the kernel's market directly from the scenario arrays. The
`nkern.kreal.NMarket` class holds the zero, FX and fixing arrays and reproduces MarketContext.df in C
(the same libm arithmetic). The market is built without any Python object per month.

| Part | Computed natively | Applied in NumPy |
|---|---|---|
| Fixings | `fixing_logdiff` | `expm1`, over the whole array |
| FX quotes | `quote_logdiff` | `exp` |
| Receipts | `sparse_receipts`, giving the sparse rows of `leg_receipts` without the dense table | — |
| Stressed arrays | vectorised per role | — |

The `exp` and `expm1` are left to NumPy because NumPy's AVX-512 versions are not libm's, so doing
them natively would change bits.

**Checks.** `check_scen.py` compares the W15 build against W14's bit for bit, at 100 and 5,000
instruments:

- arrays, fixings, accrual, FX by month, fxq;
- DF on 12 nodes × every curve × many tenors;
- receipts;
- the digest of the whole value table, for every case: captured, ir_up, ir_down, spread and FX at
  v = 0, 12, 60, and a generated scenario with its stresses.

Result: all_ok.

**Scenario item at 5,000** (W14 → W15):

| Path | W14 (s) | W15 (s) | Saved per valuation |
|---|---|---|---|
| Base | 0.093 | 0.007 | 0.09 s |
| Rate stress | 0.345 | 0.041 | **0.30 s** |
| Asset stress | 0.101 | 0.015 | 0.09 s |
| Forward stress | 0.101 | 0.016 | 0.09 s |
| Outer path | 0.090 | 0.007 | 0.08 s |

Every scenario item is under the 0.05 s target.

### 2. Value-table fill

**Nothing is filled that a valuation never reads** [measured, `fill_read_A_5000.json`,
`fill_read_B_5000.json`]. Each valuation was run with the fill and without it (lazy valuation only):

- **Workload A:** lazy valuation reads exactly the filled row-months plus the pool rows the solve
  values anyway. Unread row-months: 0 for base, ir_up and spread (935,314 filled).
- **Forward start (B):** 9 and 10 of 416,212 and 647,891 filled row-months are unread.

**Reuse of the base table for a stress** (lifelib `kreal.fill_open(..., base)`, `_reuse_classes`).
Opening rows are classified by comparing the stress market with its base market bitwise, at the
nodes from t_from + 1 on:

| Class | Which rows | What is done | Exactness |
|---|---|---|---|
| Copy | Rows no changed curve, FX or fixing reaches | Values copied from the base table | Exact |
| Convert | Rows reached only through FX or the reporting curve | Converted from the base's leg values, with the conversion loop of the valuation itself | Same arithmetic |
| Value | Every other row | Valued | — |

Saving per stress at 5,000 [measured, `summary.json`]:

| Stress | Fill before (s) | Fill after (s) | Notes |
|---|---|---|---|
| Asset stress (spread, FX) | 0.335 | 0.078 | Without reuse 0.333 (`A5000_noreuse`) |
| Forward asset stress (B) | 0.215 | 0.048 | |
| Parallel rate shift | — | — | Every discount factor changes, so nothing is exact to reuse |

The reused tables equal fresh fills bit for bit, at both sizes (`check_scen_*.json`, `table_reuse`).

**Fill in threads** [measured, `fill_threads_5000.json`, unpinned, one other busy process]. The GIL
is released and months are split between threads. Tables are identical for 1, 2 and 4 threads.

| Threads | Base table (s) | Spread stress (s) |
|---|---|---|
| 1 | 0.328 | 0.096 |
| 2 | 0.225 | 0.088 |
| 4 | 0.205 | 0.082 |

That is 1.6× at 4 threads. Running whole valuations in parallel scales better (section 4), so the
default stays at 1 fill thread.

### 3. The solve

**Warm start**, an option (`--warm`) [measured, `warm_vs_cold.json`]:

- Trials: 91 → 76 over the 11 stress valuations of A and B at 5,000.
- Change of x: at most 0.61 in absolute terms and 1.9e-6 relative, inside the solve's tolerance of 1
  unit. None of the results is bit-equal.
- Batch time: A 3.53 against 3.50 s; B 3.30 [3.30, 3.43] against 3.65 s.

It is not the default.

**Work per trial that does not depend on the opening amount.** It was found with callgrind and
moved out of the trial (lifelib 2d9237f0). The arithmetic is unchanged.

- `_k_pre` counted the rows held and checked the table's flags row by row every month. Now:
  - `k_close` keeps the count of rows held; it already computes it.
  - A flag per source and month records that every row a run can hold at that month is valued. The
    rows not yet matured come from the path's lists, and the flag is computed once per table.
- `_trade_cash` scanned every row's legs for derivatives. It now visits a list of the rows that have
  a derivative leg, built once per table.

The rest of a trial depends on the units held, which depend on the opening amount; nothing more is
exact to share.

Trial cost at 5,000 [measured, `summary.json` trial]: 42.1 → 32.9 ms.

| Part | W14 (ms) | W15 (ms) |
|---|---|---|
| Receipts | 10.3 | 5.95 |
| Decision and funding | 15.5 | 12.95 |
| Book update | 13.5 | 11.3 |

Solve time per valuation: base 0.343 → 0.274 s, rate stress 0.354 → 0.287 s, asset stress 0.375 →
0.307 s, which is **about 0.07 s per valuation**.

### 4. Threads [measured, `par_summary.json`; explanation inferred]

**Throughput, valuations per second at 5,000** (24 whole valuations, medians of 3, W14 → W15):

| Workers | Processes, GIL | Threads, free-threaded | Processes, free-threaded |
|---|---|---|---|
| 1 | 1.04 → 1.93 | 1.10 → 1.87 | 1.10 → 1.80 |
| 2 | 2.21 → 3.17 | 1.70 → 3.86 | 2.21 → 2.80 |
| 4 | 2.61 → 5.00 | 2.03 → **5.92** | 2.69 → 4.48 |

At 100 instruments (1 → 4 workers, one run each):

| | W14 | W15 |
|---|---|---|
| Processes | 3.13 → 7.00 | 10.18 → 19.48 |
| Threads | 3.24 → 3.33 | 12.06 → 18.4 |

All runs were bit-equal to the serial record, with 0 errors.

Free-threaded threads now scale at least as well as processes: 3.2× at 4 workers, against 2.6× for
processes on this machine.

**Why W14's threads lagged.** Time per valuation, 1 thread → 4 threads:

| Part | W14 (s) | W15 (s) |
|---|---|---|
| Path item | 0.176 → 0.338 | 0.025 → 0.033 |
| Fill | 0.341 → 0.603 | 0.339 → 0.361 |
| Solve | 0.326 → 0.583 | 0.278 → 0.307 |

1. **The `gc.collect()` after each release stops every thread.** It was needed only because a
   compiled path item held a Reference to itself (`PathS`; see section 6). Putting it back at 4
   threads (`w15_ft_thread_4_gc`) gives 4.27 against 5.92/s.
2. **The Python-object work of W14's set-up:** 601 contexts, fixings and receipts per path. This is
   the part that doubled in threads (0.176 → 0.338 s) through allocation and reference counts on
   shared objects. Section 1 removed it.
3. **The allocator** matters only when forced: one glibc arena (`MALLOC_ARENA_MAX=1`) gives 4.70/s.
   The default per-thread arenas do not limit throughput.
4. **What remains:** about +7 % on the fill and +10 % on the solve at 4 threads. This bounds
   everything left together, which includes memory bandwidth, the item-creation lock and shared
   reference counts. Processes slow more at 4 (fill 0.476, solve 0.405 s), probably because each has
   its own copies of the scenario and table data competing for the shared cache [inferred].

No lock had to be added. The fixes were the item release (section 6) and the set-up (section 1).

### 5. Reproducibility

**Deterministic collect** (modelx-cython 44a88f3, `_mx_native_collect.pyx`).

- With more than one worker, each row's float sum values are kept by row and added in coordinate
  order in `finish`. These are exactly the one-worker operations. Integer sums were already exact.
- New test `test_native_collect_order.py`: 600 rows, with values chosen so that order matters; sums
  for 1, 2, 4 and 8 workers equal the left fold. It fails on the old code and passes on the new
  (`results/suite_w15_ft_subset.log`, on 3.14t).
- Liability built with the W15 compiler (`builds_liab15.sh`) [measured, `liab_det.json`, raw files
  in `results/liab_det/`]:
  - W15, free-threaded: pv and cf[0..599] of base and the 3 stresses are equal to the one-worker GIL
    build for 1, 2 and 4 workers.
  - W14, free-threaded, 4 workers: 245 to 279 of the base's 601 values differed in each of 3 runs.

**Plain-order fallback** (lifelib 9aa24b94, `kbook.pyx`).

- `_ddot_address` returns 0 when NumPy has no bundled OpenBLAS.
- `_dot` and `dot2` then add the products left to right, and `has_blas()` reports which order is in
  use.
- `check_noblas.json` [measured], with OpenBLAS hidden:
  - kbook, kbookb (W6 build) and kreal import;
  - kreal reports plain order;
  - workload A at 100 converges. Its x differs from W14's in 4 of 6 valuations, which is expected:
    plain order is a stated change of arithmetic.
- With OpenBLAS present, A at 100 is equal to W14.

**Import check** (modelx-cython 74bf872, `abi_stamp.py`).

- The build writes `_mx_abi.json`: the Python version, `EXT_SUFFIX`, whether the GIL is disabled,
  and the sha256 of each native kernel's `.pxd`.
- A check at the top of the package `__init__.py` raises a clear `ImportError` when any of these
  differs.
- On the W15 builds (`check_abi.json`) [measured]:
  - the free-threaded build imported by 3.13 is refused, naming both interpreters;
  - the GIL build imported with W14's kernel (another `kreal.pxd`) is refused, naming the `.pxd`;
  - the GIL build with its own kernel imports.
- Test: `test_native_kernels.py`, with the `.pxd` changed and the stamp changed.

**Compiler checks.**

- The suite gives **555 passed, 9 skipped** (`suite_w15.log`), against W7's 554 and 8. The new
  release test passes; the order test is skipped on a GIL interpreter.
- The full DV01 was rebuilt with the W15 compiler (`full_build_w15.sh`): DV01 =
  **1213.0078861005604**, both collect and pooled, and CS01 = 1532.7233241098002
  (`report_full_w15.json`).

### 6. Memory

**Cause.** In an item, modelx binds a Reference to the item's own Space to the item itself:
`self.PathS = self`. The compiler's release on `del` cleared `_space` and `_mx_roots`, but not this
Reference. A deleted path item therefore stayed in a reference cycle, together with its value table
(about 130 MB at 5,000), until a `gc.collect()`.

**Fix** (modelx-cython 2ff4ea4, `item_roots.py`). The release now also sets to None each Reference
that `_mx_copy_refs` binds to the item, when it holds the item. New test
`test_self_reference_release.py`: with GC off, a deleted item is held only by the probe; the test
fails on the old code. After the fix, only small cycles remain in the garbage after a valuation:
solver classes and closures.

**The one documented setting left is `MALLOC_MMAP_THRESHOLD_=131072`.** Without it, glibc's dynamic
threshold leaves freed table memory in the heap. A at 5,000 without it: peak 1,151 MB and 1,207 MB still
resident at the end, in 3 of 3 runs (time 3.68 to 4.71 s) [measured, `mem_nothreshold.jsonl`]. Peak RSS with the threshold and no gc [measured, `summary.json`],
W14 (gc and trim) → W15:

| Workload | 5,000 (MB) | 100 (MB) |
|---|---|---|
| A | 778 → 613 | 557 → 396 |
| B | 754 → 606 | 551 → 386 |
| C | 1,244 → 833 | 1,015 → 563 |

Free-threaded process at 1, 2 and 4 threads: 1,389, 1,531 and 1,888 MB → 759, 957 and 1,365 MB.

## The three workloads, before and after [measured, `summary.json`; per-valuation equality `eq_time_*.json`, `eq_*_5000.json`]

| Batch (one process) | W14 (s) | W15 (s) | Valuations/s, W14 → W15 |
|---|---|---|---|
| A at 5,000 (6 valuations) | 5.64 [5.53, 6.08] | **3.50** [3.32, 4.26] | 1.06 → 1.72 |
| A at 100 | 2.37 [2.33, 2.85] | 1.01 [1.01, 1.26] | 2.53 → 5.91 |
| B at 5,000 (9 valuations) | 6.64 [6.35, 7.12] | **3.65** [3.56, 3.77] | 1.36 → 2.47 |
| B at 100 | 2.29 [2.23, 2.50] | 1.06 [0.99, 1.07] | 3.93 → 8.50 |
| C at 5,000 (5 outers, 30 valuations) | 21.36 [19.75, 21.83] | **12.90** [11.42, 13.25] | 1.40 → 2.33 |
| C at 100 | 8.24 [8.16, 8.27] | 3.24 [3.04, 3.26] | 3.64 → 9.25 |

Every valuation in every batch has the same x (as hex), trial count, history and per-trial digests as
W14's.

Process start (imports and liability package), about 0.5 s, is unchanged. Splitting A at 5,000
(`A5000_w14scen` and `A5000_noreuse` isolate levers 1 and 2) [inferred]:

| Lever | Share of the 2.14 s saved |
|---|---|
| 1, set-up | About 1.1 s (2 rate × 0.30 + 3 × 0.09, plus contexts) |
| 2, table reuse | 0.5 s (2 asset stresses × 0.26) |
| 3, trial cost | About 0.4 s (6 valuations × 0.07) |

## Extrapolation [inferred, `extrapolation.json`; W14's model, `extrap_w15.py`; W14 in brackets from `../w14/results/extrapolation.json`]

Inputs: W15's medians at 5,000; the 4-process efficiency measured here, 0.65 (5.00 / 1.93 / 4); 0.79
for free-threaded threads. A forward rate stress adds A's rate-minus-asset wall, because a rate
stress cannot reuse its base's table, scaled by the remaining months.

| Case | Valuations | 1 core | 4 cores | 32 cores | 128 cores | Memory |
|---|---|---|---|---|---|---|
| 1 + 10 stresses at one date | 11 | 6.5 s (W14 10.1) | 3.2 s (4.0) | 1.9 s, one rate valuation plus start (2.2) | 1.9 s | 0.4 GB + 0.2 per worker |
| 30 annual dates × (1 + 2) × 100 outers | 9,000 | 30 min (53) | 12 min (17) | 87 s (128) | 22 s (32) | 1.2 / 6.5 / 25 GB |
| 30 annual dates × (1 + 10) × 100 outers | 33,000 | 2.5 h (4.6 h) | 58 min (88) | 7.3 min (11) | 1.8 min (2.8) | same |
| same × 1,000 outers | 330,000 | 25 h (46) | 9.7 h (14.7) | 73 min (1.8 h) | 18 min (28) | same |

- **Cost per outer** at 1 + 10 stresses and 30 dates: 91 s, against 166 s for W14.
- **Processes versus threads:** with free-threaded threads at their measured 0.79 efficiency
  instead of processes, the 4-core figures would be about 18 % lower.
- **Measured basis:** the 32- and 128-core columns assume the 4-worker efficiency. W14's columns used
  its own efficiency of 0.78, measured under other load; this campaign measured W14 processes at
  0.63, under the same load as W15.

## Not reached, limits

- **Rate stresses still fill the whole table** (0.34 s at 5,000). Nothing of the base table is
  exact under a parallel shift, so this is now the largest part of a rate stress, together with its
  solve (0.29 s).
- **Fill threads scale only 1.6× at 4.** The default stays at one fill thread, and parallelism goes
  over whole valuations.
- **The warm start is not bit-equal**, so it is not the default.
- **The machine was shared:** one core was busy outside the lock during the parallel runs, so the
  4-worker figures are lower bounds. 32 and 128 cores are not measured.
- **The thread diagnosis is partly inferred.** Shared reference counts, the item lock and memory
  bandwidth were not separated (no `perf` on this machine); together they bound the remaining
  +7 to 10 % per valuation at 4 threads.
- **Not carried over:** W14's liability and model coupling limits are unchanged (one-way flows, no
  liability stress forward, the path-0 liability on other outers).

## Reproduce

1. **Builds.**
   - `buildnative.sh O3`;
   - free-threaded native build: `ALM_NATIVE=/root/alm_build/m2/w15/native_ft
     ALMCORE_PKG=/root/alm_build/core1/pkg314t PY=/root/.venv-alm-ft/bin/python buildnative.sh O3`;
   - `builds_liab15.sh liab_O3`, then the same with `PY` for the free-threaded interpreter, for
     `liab_O3_ft`;
   - `build_w15.py /root/alm_build/m2/w15/b_O3`, and `b_O3_ft` with the free-threaded environment
     (`par_campaign_w15.sh` FT15).
2. **Checks:**
   - `check_scen.py N --fill`;
   - `compare_w14.py`;
   - `fill_read.py A|B 5000`;
   - `liab_det.py`;
   - `check_noblas.py`;
   - `check_abi.py`;
   - `full_build_w15.sh`;
   - the compiler suite.
3. **Timings:** `campaign_w15.sh` (which includes `par_campaign_w15.sh`), then `fill_threads.py 5000
   3` under quiet-run.
4. **Summaries:** `summ_w15.py`, `par_summ_w15.py`, `warm_summ.py`, `extrap_w15.py`.
