# X1 The step contract and loop placement

| | |
|---|---|
| Plan reference | hypothesis H1, experiment X1, axis A (A2s, A2c, A2w); PLAN-M2 §9 speed rule (a); spec `p0/X1-SPEC.md`; owner question on native kernel calls (coordinator, 2026-12-08) |
| Worker, dates | A2, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a2`; Milestone I build `/root/alm_build/core1` (kernels compiled from `integ/devnotes/alm/core`); modelx fork `alm/m2-platform` at 3ceb3a6 (`/home/user/alm_build/m2-modelx`, read only), modelx-cython fork at 2bcf366 (`/home/user/alm_build/m2-mxcy`, read only; contains aa2867b `native_kernels`) |
| State | done: pass (identity; speed rule (a) for A2s, A2c, A2w; memory as hypothesised); addendum section 8: A2w with decisions in their own Cell and checkpoints every 12 exact on re-read, same time as A2s |

## Question
1. Does the step `step(carry, month_inputs, policies, strategy) -> (carry, emitted)` reproduce
   Milestone I's granular results (gate)?
2. Is its monthly loop, outside the kernels, at least 3x cheaper than Milestone I's (PLAN §9
   (a): ≤ 0.45 s rule run, ≤ 0.48 s optimiser run), with kernel time per package-month no
   worse and no more rows valued? Memory at 120 / 300 / 600 months, rows over time, scaling.
3. (Owner) How far are batched kernel calls needed if compiled models call kernels natively?

## Pass condition (fixed before running)
- Identity: T-1 (1e-12 relative), zero different decisions, 600 months, W1 runs 0 and 2 in
  replay and strategy mode (run 2 strategy compared with 'fast' as captured, and 'exact').
- Speed (a): outside-kernel time of the monthly loop ≤ 0.45 s (run 0), ≤ 0.48 s (run 2);
  kernel time per package-month ≤ Milestone I's in-run figure (1.484 s / 3,648,536 = 0.41 µs,
  run 0, from `p0/results/monthly_loop_components.json` and `monthly_floor_run0.json`); rows
  valued ≤ Milestone I's.
- Memory: A2s flat in months apart from the held book (H1 as hypothesised).
- Native calls: no pass condition (a measurement for the owner).

## Setup
- Harness `devnotes/alm/m2/` (A2s: months in a loop in one function, plain Python, Milestone I
  compiled kernels), `/root/.venv-alm/bin/python` (CPython 3.13), one core (`taskset -c 3`),
  under `/home/user/alm_build/quiet-run`, a fresh process per measurement; minimum of 3 with
  the median beside it. Load average at start 1.3-2.1 (other workers' unlocked jobs; recorded
  per line).
- Timing protocol X1-SPEC §6: replay mode (captured plans applied, not solved); contexts,
  pools and liability arrays built before the clock; emit nothing.
- Kernel = `assetlib.values`, `portfoliolib.receipts_ccy`, `portfoliolib.mtm_by_netting`
  (the three calls of the P0 floor). Decision-time book building (the new cohort at a
  decision: rows taken from the pool, valued for the price paid, attached, receipts table;
  merges) is timed separately: it is decision-only in X1-SPEC §5's classes.

## Results

### 1. Identity (gate)
Bit-equal: every compared figure 0 in every month (cash, units, collateral, value, value
before trades, floor, need, receipts, plan units, encumbrance; zero plan and cohort mismatches):
- replay mode: runs 0, 2, run2x, run3, run4, runberm, runenc, rungm
  (`results/identity_<run>_replay.json`);
- strategy mode: runs 0, 2 (LP 'fast', warm basis chained), run2x ('exact'), run3, run4,
  runberm (`results/identity_<run>_strategy.json`); runenc and rungm in `../x02/results/`.
Runs 2 / 3 / 4 / 2x / berm / enc / gm are X2's captures (`../x02/RECORD.md`).

### 2. A2s monthly loop (`results/timing_a2s.jsonl`)
Seconds, min (median) of 3 processes:

| | Run 0 (rule) | Run 2 (LP) | Threshold / reference |
|---|---|---|---|
| Monthly loop, timers on | 2.074 (2.316) | 1.751 (1.868) | Milestone I 2.72 / 2.39 |
| Monthly loop, timers off | 2.106 (2.205) | 1.604 (1.779) | |
| Kernel (values, receipts, margin) | 1.607 (1.791) | 1.317 (1.392) | P0 hot-loop floor 1.36 / 0.95 |
| **Outside the kernels** | **0.321 (0.365)** | **0.271 (0.305)** | **≤ 0.45 / ≤ 0.48** |
| Decision-time book building (49 new cohorts) | 0.147 (0.159) | 0.163 (0.171) | decision-only |
| Outside + book building | 0.467 (0.525) | 0.434 (0.476) | (0.45 / 0.48 if counted) |
| `assetlib.values` µs per row valued | 0.358 (0.397) | 0.251 (0.263) | Milestone I in-run 0.41 (run 0) |
| Rows valued | 3,656,045 | 4,004,030 | Milestone I: 3,648,536 held at t−1 + new cohorts |

Rows valued = rows of cohorts held at t−1 (3,648,536 for run 0, the P0 count) plus the 49
new cohorts' rows in their purchase month (7,509): Milestone I's `val(d, t)` covers the same
set (inferred from `cells_run.py` `val`, `value`, `mtm(t, True)`; not counted inside a
Milestone I run). The timer overhead is within the noise (on − off: −0.03 / +0.15 s).

### 3. Memory and rows over time (`results/memory_a2s.jsonl`, `results/rows_over_time_{0,2}.json`)
Functional runs (memory is not a timing). Month inputs streamed (built as the loop reaches
them, dropped after); tracemalloc covers numpy.

| | Run 0: 120 | 300 | 600 months | Run 2: 120 | 300 | 600 |
|---|---|---|---|---|---|---|
| Loop peak, traced (MB) | 13.3 | 33.0 | 54.3 | 10.6 | 29.8 | 43.4 |
| Retained at end = carry's new cohorts (MB) | 6.2 | 31.7 | 52.1 | 9.3 | 28.4 | 40.6 |
| Cohorts held at end | 11 | 24 | 30 | 9 | 24 | 30 |
| Carry: receipts tables (MB, all cohorts) | 35.1 | 48.8 | 23.7 | 39.1 | 54.2 | 30.6 |
| Process peak RSS (MB) | 340 | 360 | 383 | 331 | 349 | 367 |

- Nothing indexed by month is kept: everything the loop retains is the carry (the cohorts held,
  their cash-flow arrays and full-horizon receipts tables), checked by a tracemalloc snapshot
  diff. Peak RSS 600 vs 120 months: +13 % (run 0), +11 % (run 2), driven by the held book
  (11 → 30 cohorts), not by months. Each cohort's receipts table is (legs × 600 months) for the
  whole horizon; trimming it to the remaining months would halve it on average [inferred].
- With all contexts built up front (as in the timing runs) the process grows about 0.7 MB a
  month: a context caches per-curve tables on first valuation. That is path-level input
  (`--prebuilt`), not the loop's state.
- Rows over time (run 0 / run 2): 5,000 at month 0; 5,637 / 6,473 at 120; 8,597 / 9,661 at 300
  (peak 9,345 / 10,088); 5,106 / 6,463 at 599 after the opening cohort leaves. Rows with nonzero
  units: 69 % of rows valued in run 0, 17 % in run 2 (the LP sells most of the opening book;
  sold-out rows stay in their cohort and are valued until the cohort leaves).

### 4. Native kernel calls: is batching needed? (`results/native_calls.jsonl`, `results/native_model.jsonl`)
Same valuation (pv, pvc, pvd per unit of every package held: `assetlib.values`' result) on the
cohorts run 0 holds at every 10th month (1,186 cohort-months, 367,320 package-months), all
variants **bit-equal** to `assetlib.values`. The kernel re-stated for native calls is
`m2/native/nkern/nlegkern.pyx` (+ `.pxd`): `cohort_values` (one call per cohort-month) and
`pkg_value` (scalar: one call per package-month, no array argument; same arithmetic in the same
order). `caller.pyx` is a hand-written compiled caller (cimport, C calls). Warm contexts; min of
5 passes per process, min over 3 processes under the lock (v3 lines).

ns per package-month:

| Variant | Granularity | Caller | ns | over the native floor |
|---|---|---|---|---|
| e1 `assetlib.values` (today) | cohort-month | Python | 271 | +62 (≈ 19 µs per call) |
| c1 `assetlib.values` | cohort-month | compiled (Python-level entry) | 290 | +80 |
| k1 Milestone I `legkern` functions, arrays pre-allocated | cohort-month | Python | 240 | +31 |
| p2 `cohort_values` | cohort-month | Python | 207 | ≈ 0 |
| **c2 `cohort_values`** | cohort-month | compiled, native | **210** | floor |
| p3 `pkg_value` | package-month | Python | 372 | **+163 per call** |
| **c3 `pkg_value`** | package-month | compiled, native | **209** | **≈ 0** |

Inside a modelx model (`native_model.py`, run 0 every 50th month: 227 cohort-months, 74,543
package-months; ns per package-month, min of 3 processes; modelx-cython compiled without and
with `native_kernels`):

| Cell shape | live | exported | compiled | compiled + native_kernels |
|---|---|---|---|---|
| `cv1(k)`: `assetlib.values` per cohort-month | 301 | 273 | 273 | 269 |
| `cv2(k)`: `cohort_values` per cohort-month | 228 | 213 | 215 | 213 |
| `cv3(k)`: loop over packages calling `pkg_value`, one Cell per cohort-month | 299 | 238 | 247 | **225** |
| `ci(k, p)`: one Cell per package-month | 3,819 | 937 | 542 | 500 |

Shared work: fresh contexts add 22-36 ns per package-month (the per-day discount memo filled by
the month's first valuations, c2_cold / c3_cold), the same at either granularity.

Findings:
- **Compiled code calling the kernel natively needs no batching for call overhead**: one native
  call per package-month (c3, 209 ns) costs the same as one per cohort-month (c2, 210 ns). The
  same holds inside a compiled model with `native_kernels` when the loop over packages is in a
  Cell (cv3: 225 vs 213).
- **Batching is needed only where the interpreter or a Cell sits between calls**: a Python
  call per package-month adds 163 ns (+78 %); one Cell per package-month adds about 290 ns
  compiled, 720 ns exported, 3.6 µs live. On W1's 3.65 M package-months a run that is 0.6 s
  (Python call), 1.1 s (compiled Cells), 2.6 s (exported Cells), 13 s (live Cells).
- **Today's Python-level entry costs about 20 % of the kernel time**: `assetlib.values`
  (271) against the native floor (210): about half is the entry's own work per call (binding
  check, output and scratch allocation, the `UnitValues`: e1 − k1, ≈ 9 µs per cohort call)
  and half the kernel's structure (three package passes, four Python calls: k1 − c2). Worth
  0.2 s of run 0's 1.6 s in-loop kernel time, without any change to the arithmetic. Reported to
  X17 as a cheap option.
- **Two reasons for batching, kept apart**: (1) call overhead, which native calls remove
  (above); (2) shared work -- the discount factors and schedules that a block of months or a
  month table reuse (X17 (i), (ii)). This kernel shares nothing across packages within a call
  except through the context's per-day memo, which lives in the context and is shared at any
  granularity (22-36 ns per package-month). Native calls do not give (2); X17 measures it.
- **What is missing for native calls into the Milestone I kernel from a compiled model**:
  modelx-cython already compiles a call through a Reference to a module with a `.pxd` into a
  guarded C call (`native_kernels`, aa2867b; verified here: the generated `_mx_classes.py`
  calls `_mx_kc_0.pkg_value(...)` when the Reference is the sampled module). Missing are:
  (a) a `.pxd` for `almcore/assetlib/legkern.py` (it has none; `marketlib/context.pxd` exists);
  (b) a kernel entry that takes no per-call arrays: `leg_value_risk` / `pkg_value_risk` take 4
  and 11 buffer arguments, each acquisition about 95 ns (aa2867b's own reproducer), so a
  per-package native call through them would cost about 1 µs; the scalar `pkg_value` here
  carries its arrays inside the book object (`PBook`); (c) the books and contexts reach the
  Cell as Python objects through a Reference list (`self.B[k]`: a Python indexing per call,
  included in the figures above). Worker B's PC2/PC3 ("compiled package as a component",
  modelx-cython 2bcf366) binds a compiled model's References from a mapping and steps it from
  a host through `Component.step(t, **values)` (0.8 µs per call over the block's own call, per
  its commit message); it does not change how a Cell inside a model calls a kernel.

### 5. Budget lines P0 estimated (`results/timing_a2s.jsonl`, tag a2s-breakdown)
Outside-kernel time split by outermost-only timers (min of 3, s):

| Line (X1-SPEC §7 "Component budget for R1") | P0 estimate | Run 0 | Run 2 |
|---|---|---|---|
| Trades, policies, plan checks (trade application 0.127 / 0.105; funding rule 0.047 / 0; policies 0.021 / 0.020) | 0.15 | **0.195** | **0.125** |
| Step overhead outside kernels (Python per month: bookkeeping, sums, records) | 0.10 (600 × 150 µs) | **0.135** (225 µs a month) | **0.134** |
| Fixed-proportions decisions (49) | 0.05 | measured in X6 | |
| Outside the kernels, total | 0.25 | 0.330 | 0.258 |

Both estimated lines are exceeded on run 0 (by 30 % and 35 %), and the total stays under rule
(a). Trade application runs `pf.apply` every month (to drop matured packages); the step's
`fast_hold` option skips it when nothing trades or matures (not used for the identity runs).

### 6. Scaling in instruments (`results/scale_a2s.jsonl`)
Synthetic book: W1's opening book taken (1,000) or repeated (20,000), units scaled to run 0's
opening value; run 0's path and policies; the strategy holds at decisions (no pool for a
synthetic book), so the funding rule sells pro rata in 34-35 months; the cohort leaves after
361 months (rows valued = N × 361). Min of 3 (s):

| N packages | Loop | Kernel | Outside | of which funding rule | trade application | policies | step overhead | values µs/row |
|---|---|---|---|---|---|---|---|---|
| 1,000 | 0.48 | 0.21 | 0.27 | 0.20 | 0.031 | 0.010 | 0.028 | 0.52 |
| 5,000 | 1.77 | 0.60 | 1.18 | 0.99 | 0.143 | 0.011 | 0.033 | 0.29 |
| 20,000 | 9.15 | 2.01 | 7.14 | 5.62 | 1.468 | 0.014 | 0.042 | 0.25 |

- The step's own work does not grow with instruments (policies 0.01, step overhead 0.03-0.04 s
  for 1k to 20k), and the kernel is linear (0.25-0.3 µs per row above 1k).
- **Milestone I's funding rule and trade application do**: `portfoliolib.funding_sale` builds
  a Python row list over every package held (about 6 µs per package per funding month, slightly
  more than linear: 5.9 / 5.8 / 8.3 µs at 1k / 5k / 20k), and the trade application of a
  20,000-row pro-rata sale costs 43 ms (10x for 4x the rows: superlinear; `mh.plan_trades`,
  `core_sale_cost`, `decision.deriv_annuity_cost` in the profile). At 20,000 packages and a
  funding sale a month this is about 6 s a run. Library code, not loop placement; recorded for
  the portfolio library (vectorise the sale's row ordering and the trade cash by package).

### 7. Loop placements A2s / A2c / A2w in live, exported and compiled form (`results/a2c.jsonl`)
A2c: one Cell `Run.state(t) -> (carry, emitted)` whose formula calls the same `step`
(`m2/a2c.py`); A2w: the same Cell with worker B's retention declaration
`state.set_retention(window=1)` (modelx fork `alm/m2-platform`, exporter change of PC1;
compiled by modelx-cython 2bcf366 with `cells_param_size {'t': 601}`, build 7-9 s; the
compiled body drops month t−1 after storing t, checked in the generated `_mx_classes.py`).
Month inputs built in the loop and the context dropped after; pools attached before the clock;
months run forward. Every configuration's month-599 carry equals the capture bit for bit.

Loop seconds, min (median) of 3 processes under the lock, 600 months:

| | A2s (plain) | A2c live | A2c exported | A2c compiled | A2w live | A2w exported | A2w compiled |
|---|---|---|---|---|---|---|---|
| Run 0 | 1.85 (2.11) | 1.95 (2.15) | 1.91 (2.29) | 2.06 (2.28) | 1.89 (2.23) | 1.89 (2.32) | 1.86 (2.26) |
| Run 2 | 1.52 (1.80) | 1.67 (1.88) | 1.59 (1.79) | 1.56 (1.73) | 1.53 (1.68) | 1.50 (1.67) | 1.49 (1.86) |

Process RSS growth over the loop (MB; run 0; one process at 120 and 300, min of 3 at 600):

| Months | A2s | A2c live | A2c exported | A2c compiled | A2w live | A2w exported | A2w compiled |
|---|---|---|---|---|---|---|---|
| 120 | 65.7 | 84.1 | 70.9 | 71.2 | 79.0 | 65.8 | 66.1 |
| 300 | 90.9 | 119.8 | 106.4 | 106.7 | 104.5 | 91.1 | 91.5 |
| 600 | 103.3 | 168.0 | 154.2 | 154.6 | 116.9 | 103.3 | 103.7 |
| 600 vs 120 | +37.6 | +83.9 | +83.3 | +83.4 | +37.9 | +37.5 | +37.6 |

Months cached at the end: A2c 601 (every month's carry), A2w 1 (exported and live; not
visible compiled).
- **Time: placement makes no measurable difference** with one Cell per month (600 Cell calls a
  run; the spread between configurations, 0.1-0.2 s, is inside the repeat-to-repeat spread
  under a load average of about 2).
- **Memory: A2c grows with months** by about 0.1 MB a month on W1 (every month's carry kept:
  the units arrays of every cohort, cash, collateral); **A2w is identical to A2s** (+37.5 MB
  from 120 to 600 months in all three, which is the held book, section 3). Live modelx adds
  about 13 MB for the same model.

### 8. Addendum: A2w on the platform spike's terms (`results/a2w.jsonl`, `results/a2w_carry.json`)
Added after the platform spike (PC1, PC2) was reviewed. Its conditions, and how they are met:

| PC1 / PC2 condition | Here |
|---|---|
| The carry is an object value (a window on a scalar dense-cached Cell is silently ignored compiled) | `state(t)` returns `(Carry, emitted)`, a Python object; `kept_states` confirms the window acts (exported: 2 kept with W1, 52 with every=12, 12 with every=60) |
| Decisions and solves in their own Cell, never in the windowed formula | `decision(t)` (no window, 49 entries) solves; `state(t)` (windowed) never calls the strategy (`m2/a2w.py`) |
| Checkpoint interval chosen from the real carry size; memory with and without checkpoints | below |
| Measured exported and compiled; live only a prototype | exported and compiled (modelx-cython, `cells_param_size {'t': 601}`); **live not available, not measured** |
| PC2 `Component` for the compiled leg | E12 compiled package stepped from a plain loop (`runtime component`) |

Design (`m2/a2w.py`). `decision(t)` runs the step from `state(t-1)` with the strategy behind a
capture slot and returns `Decided(plan, new cohorts, decision state, result)`. `state(t)` takes
`result` on the first pass and releases it (so the kept record holds only plan, new cohorts and
decision state); on a re-read of a dropped decision month it steps again with `FromCell(rec)`,
which returns the recorded plan: nothing is solved. Between decisions the step is called with
the strategy slot never reached. `INLINE` is the hazard PC1 measured: one windowed Cell that
solves inside its formula.

Workload: run 2, strategy mode (49 solves in 600 months, HiGHS), contexts and month inputs
built on demand inside the step (MIS = None); forward digests of every month's carry, then 52
re-reads (12 fixed months incl. 1, 12, 13, 59, 299, 587, 598, plus 40 random) compared with the
forward digests; month 599 compared with the capture. Fresh process each, `taskset -c 3`, under
the lock; min (median) of 3 where 3 were run.

| Variant | Runtime | Forward s (600 m) | 52 re-reads s | Re-read mismatches | Solves fwd / after re-reads | RSS after forward, MB (before 318) |
|---|---|---|---|---|---|---|
| A2S plain loop (reference) | plain | 8.44 (9.04) | - | - | 49 / - | 499 |
| W1: window 1, no checkpoints | exported | 7.74 (7.77) | 24.4-26.6 | 0 | 49 / 49 | 501 |
| W1 | compiled | 8.28 (8.96) | 26.3-27.8 | 0 | 49 / 49 | 501 |
| E12: window 1, checkpoint every 12 | exported | 8.49 (8.56) | 0.71-0.79 | 0 | 49 / 49 | 519-522 |
| E12 | compiled | 8.32 (8.51) | 0.63-0.79 | 0 | 49 / 49 | 519 |
| E12 | component (PC2) | 8.71 (9.12) | not run | - | 49 / - | maxrss 522-545 |
| E60: checkpoint every 60 (1 run) | exported / compiled | 8.79 / 7.88 | 3.56 / 4.00 | 0 | 49 / 49 | 519 |
| INL: solve inside the windowed Cell (1 run) | exported | 9.42 | 1.88 | **2 (month 59)** | 49 / **57** | 521 |

Every variant's month-599 carry equals the capture bit for bit (`equal_to_capture`).

- **Forward time: no difference** between A2S and any A2w variant (7.7-9.4 s, the spread of
  repeats of one variant is as large; the run is solve-dominated). PC2: `Component.step(t)` costs
  0.63-0.69 µs a call over a cached read of 0.05 µs (3 processes), against about 14 ms of step
  per month: the compiled leg of A2s stepped through PC2 is the plain loop's time.
- **Re-reads are exact and solve nothing** with the decision Cell (0 mismatches in 14 runs of 52
  re-reads; solves stay 49). With the solve inline (INL) a re-read re-solves (8 extra solves) and
  month 59 came back **different** from the forward month: the re-solve did not reproduce the
  forward decision (most likely because the strategy object's state has moved on since the
  forward solve; not traced further). This confirms PC1's condition on the real step.
- **Checkpoint interval from the carry's size.** In memory a carry costs 0.017 MB beyond the
  next month's (traced; all 600 kept 151.7 MB vs none 141.6 MB, `a2w_carry.json`): the carry's
  arrays are replaced, not copied, from month to month, so a kept carry shares most of them
  with its successors. Pickled, the same carry is 36 MB (month 599) to 81 MB (mid-run): the
  on-disk size is the books', not the carry's own, and is X15's (PLAN X6's) concern, not
  retention's. Process RSS: W1 +2 MB over A2S, E12 and E60 both +18-21 MB over W1 (the same
  for 52 and 12 kept carries, so not their size; allocator retention of early-month arrays is
  the likely reason, not traced). Re-read cost: W1 replays from month 0 (mean 0.5 s a re-read,
  about 2 frames per replayed month, up to about 1,200 deep; the recursion limit is raised to
  20,000 in the script); E60 70 ms; **E12 14 ms** (at most 11 months, no solves). Chosen:
  **every 12 months** (memory cost under 4 % of peak RSS, re-read cost bounded by a year of
  steps); every 60 is the choice if RSS matters more than inspection latency.

Where the real step differs from PC1's / PC2's toys:
- Solves: the toy had none. Here a decision month must be computed once, in its own kept Cell,
  and its result handed to `state(t)` (otherwise the step runs twice on the forward pass). The
  hand-over keeps the forward pass at A2S's cost; the kept records hold no carry.
- Carry: the toy's carry was small and self-contained; this carry references arrays shared
  with later months, so retention is cheap in memory but a pickled checkpoint is large.
- Re-reads rebuild month inputs and contexts (built on demand), so a replayed month costs a
  step without its solve; a re-read of an early month with W1 recurses about 1,200 frames.
- Compiled: the carry is a Python object, so modelx-cython keeps the exported body (dictionary
  cache); compiled and exported cost the same (as in section 7). The window still acts compiled
  (re-reads replay and stay exact; `kept_states` is not visible compiled).

## Result against the pass condition
- Identity: pass (bit-equal; zero different decisions; eight captures).
- Speed (a): **pass** on both runs for the outside-kernel time (0.32 ≤ 0.45; 0.27 ≤ 0.48),
  kernel per row no worse (0.36 vs 0.41 µs), rows valued the same set. If decision-time book
  building is counted as monthly, run 0 is 0.47 against 0.45 (fail by 0.02) and run 2 0.43
  (pass). Whole monthly loop 2.07 / 1.60-1.75 s against 2.72 / 2.39: 1.3x / 1.4x.
- Memory: A2s and A2w flat in months apart from the held book (+13 % / +11 % peak RSS, 600 vs
  120; A2w = A2s to 0.5 MB); A2c grows by every month's carry (+46 MB more than A2s at 600),
  as hypothesised in H1.
- Scaling: the step's own work is flat from 1k to 20k packages; Milestone I's funding sale and
  trade application are per-row Python and dominate at 20k (section 6).

## What this means
- A2s meets rule (a) with Milestone I's kernels unchanged; most of the remaining loop time is
  the kernels (78 % of the loop for run 0).
- Loop placement (axis A): with the month as the unit of a Cell, A2s, A2c and A2w cost the same
  time in every runtime; A2c's memory grows with months and A2w removes that, matching A2s.
  So the choice between A2s and A2w rests on the platform change (PC1's adoption) and what the
  user sees (A2w keeps months as Cells for inspection; a dropped month is recomputed on read),
  not on speed. A2c is ruled out for long horizons only by memory (about 0.1 MB a month here,
  more with detailed output).
- The step's arithmetic order is part of the identity: the rule amplifies 1e-16 input
  differences (below). Any change that reorders sums (stacking cohorts, block valuation) is
  checked against T-1, not bit-equality, in strategy mode.
- Native calls: once kernels are called natively from compiled code, the case for batching is
  shared work only (X17), not call overhead; with live or exported Cells, batching per
  cohort-month (at least) stays necessary.

## Not done, limits
- A2c / A2w timings are within the noise of each other under a load average of about 2 (other
  workers' unlocked jobs); a difference below about 0.1 s would not show.
- The compiled A2c / A2w Cell holds Python objects (the carry), so modelx-cython keeps the
  exported body (dictionary cache); nothing in the step is compiled by it.
- Re-reads of dropped months under A2w: section 8 (run 2 strategy only; run 0 not re-run with
  the decision Cell). Live modelx with retention is a prototype and was not measured. The INL
  mismatch's cause was not traced. PC2's component was timed forward only (no re-reads).
- The fixed-proportions decision line is X6's.
- Native-call figures are on warm contexts in a hot loop, not inside the step; the scalar
  kernel assumes a leg belongs to one package (true for these books: legs are valued once
  per package either way).
- Milestone I's rows valued are inferred from its code, not counted in a Milestone I run.

## Failed or abandoned attempts
- The first step version summed in another order than Milestone I: run 0 replay 2.8e-16,
  run 2 replay 8.7e-15, but run 0 strategy units off by 8.3e-11 relative at month 527 and
  decisions from 83 on differed (the rule amplifies 1e-16 input rounding into residual trade
  sizes). Matching Milestone I's association (value_pre, value, mtm_post over the post-merge
  closing cohorts with merged books; `pf.apply` always called) made everything bit-equal.
- Memory with all contexts prebuilt grew 0.8 MB a month (92 / 246 / 480 MB traced); traced to
  the contexts' caches (path-level), hence streamed month inputs for the memory runs.
- modelx-cython: a sample file must leave `sys.path` unchanged (assertion in its CLI), and
  ranges sampled on a small workload are compiled in as guards (`cells_param_size` needed).

## Reproduce
    cd devnotes/alm/experiments/m2/p1/x01
    /root/.venv-alm/bin/python identity.py 0 replay        # and strategy; other runs by name
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python time_a2s.py 0 [--notime]
    /root/.venv-alm/bin/python memory_a2s.py 0 600
    # native calls: build the kernels in a scratch copy of m2/native, then
    (cp -r ../../../../m2/native /root/alm_build/m2/a2/native && cd /root/alm_build/m2/a2/native \
       && /root/.venv-alm/bin/python setup.py build_ext --inplace -q)
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python native_calls.py --stride 10
    export PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:/root/alm_build/m2/a2/native:/root/alm_build/core1/pkg
    /root/.venv-alm/bin/python native_model.py build /root/alm_build/m2/a2/natmodel
    # compile plain/ and native/ copies with spec.py {'cells_param_size': {'k': 240, 'p': 5000}}
    # (+ 'native_kernels': ['nkern.nlegkern']) and sample.py (x01/native_sample.py), then
    /root/.venv-alm/bin/python native_model.py run /root/alm_build/m2/a2/natmodel {live|exported|compiled|native}
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python time_a2s.py 0 --breakdown
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python scale_a2s.py 20000
    # A2c / A2w (same PYTHONPATH as native_model.py):
    /root/.venv-alm/bin/python a2c_run.py build /root/alm_build/m2/a2/a2c
    # compile DIR/cy copies with spec.py {'cells_param_size': {'t': 601}} and sample.py = a2c_sample.py
    #   (A2C_NAME=A2c_nomx python -m modelx_cython A2c_nomx; the same for A2w), then
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python a2c_run.py run /root/alm_build/m2/a2/a2c 0 a2w compiled
    # A2w addendum (section 8): PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:/root/alm_build/core1/pkg
    /root/.venv-alm/bin/python a2w_run.py build /root/alm_build/m2/a2/a2w      # exports W1, E12, E60, INL
    # compile DIR/cy/<V>_nomx with spec.py {'cells_param_size': {'t': 601}}, sample.py = a2w_sample.py:
    #   A2W_NAME=<V>_nomx python -m modelx_cython <V>_nomx --jobs 2
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python a2w_run.py run /root/alm_build/m2/a2/a2w 2 {A2S|W1|E12|E60|INL} {plain|exported|compiled|component}
    /root/.venv-alm/bin/python a2w_run.py carry 2                                # results/a2w_carry.json
