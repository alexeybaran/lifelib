# W1: the kernel-held book on the real state of the step

Worktree `/home/user/alm_build/m2-w1`, branch `alm/m2-w1`, from `claude/lifelib-asset-alm-library-s3l80l` at
2d7fbe5a. Compiler: modelx-cython `/home/user/alm_build/m2-n1-mxcy`, branch `alm/m2-n1` at 703af87 (N1's c2).
**The compiler was not changed.** Python `/root/.venv-alm/bin/python` 3.13.18, NumPy 2.5.5, Cython 3.3.2.
Build outputs are under `/root/alm_build/m2/w1/`:
- `native`: the kernel;
- `cybuild`: the exported model `NW1_nomx` and the compiled `cy/NW1_nomx_cy`;
- `tapes`: the reference runs;
- `cg`: callgrind output;
- `logs`.

Marks: [measured] means read from the named file in `results/`. [inferred] means reasoning, not measurement.

The record has two parts so that each can be reviewed on its own:
- **W1a**: the growing registry, merges, and books of 24–30k rows.
- **W1b**: currencies and FX, haircut clocks, encumbrance, and the priority sale.

Proof, timing, Python calls, lines of code and the order-emulation question are shared and come after the
two parts.

## What was built

- **Kernel** `m2/native/nkern/kreal.pyx` / `.pxd` (`nkern.kreal`). This is form K on the real carry.
  - `WTab` holds one path and one tape:
    - the source books: the opening book or a Position's cohorts, plus every cohort bought, each attached;
    - each source's lazily filled value table, windowed from its purchase month (pv, pvc, pvd, leg values);
    - sparse receipts;
    - per-row attributes (last payment, liquidity rank, derivative type, package currency, netting set, CSA
      currency of the derivative legs, haircut pattern, origin, rating class, bond half-spread);
    - FX by month, the haircut rate tables, the flattened tape and the opening.
  - `WBook` is one run: the cohort registry, the units and encumbered units after every month, the cohort
    order, and the month's trades and results.
  - It has 31 cpdef entries (`k_open`, `k_pre`, `k_vpre`, `k_plan`, `k_fund`, `k_none`, `k_close`, readers
    of aggregates and detail). Each takes the book, the item's key and C numbers.
- **Cells** `m2/nform_w1.py`. They hold the month in its general form:
  - any C below 16 and NS below 8;
  - Scaled and Position openings, with or without opening collateral;
  - operating base 'current' or the value at the last decision;
  - buffer use 'cash' or 'margin';
  - the plan branch: decision, then need > 0 (funding), then reinvestment from the tape, else none;
  - sweep;
  - aggregates as Cells: value by rating class [9], by currency, encumbered value, units sold, cohorts, rows,
    rows held;
  - detail Cells: `coh_id`, `coh_n`, `units(j, r, t)`, `value_i(j, r, t)`.
- **Assembly** `m2/nalm_w1.py`, plain modelx. `path_tab(path, tape)` builds the References and the `WTab`;
  `build`, `attach` and `spec` follow N2.
- **Reference recorder** `m2/wtape.py`. It runs `step.run_loop` (Milestone I funding sale `funding='m1'`,
  `fast_hold` off) and records the tape and the month-by-month reference. Modes:
  - `replay`: the capture's plans;
  - `rule`: the run's own strategy;
  - `fixed`: X6 fixed proportions;
  - `fixedm`: fixed proportions with the merge policy on, folding above 12 live cohorts.
- **Drivers** in `experiments/m2/w1/`:
  - `check_w1.py`, `checks_all.sh`: equality checks;
  - `test_guards_w1.py`: guards;
  - `build_w1.py`: export and compile;
  - `time_w1.py`, `time_step.py`, `campaign.sh`: timing;
  - `cg_run.py`, `cg.sh`, `cgparts.py`: callgrind;
  - `count_lines.py`, `tape_stats.py`, `summ_w1.py`: summaries;
  - `buildnative.sh`: builds the kernel.

**Taken from the tape, not computed by the kernel:**
- the trades of decision months and of monthly reinvestment (sales by (cohort, row), new cohorts with their
  units, the plan's cost, FX conversions);
- under buffer use 'margin', the buffer held after each decision.

**Computed by kernel and Cells:**
- everything else, including the funding sale.

**Not reproduced:** the step's plan checks (`check_applied`, `check_fund`).

## W1a: growing registry, merges, 24–30k rows

**Coverage.**
- **Registry.** It is append-only within a month. A new cohort gets id t + 1 (decisions and reinvestment);
  its rows are its own source book's rows.
- **Merges.** They follow `step.merge_ids`:
  - at decisions, or above a threshold;
  - the merged cohort has id 1,000,000 + t + 1 and the nonzero rows of the parts in id order;
  - encumbrance is carried as min(enc, max(u, 0));
  - after a merge, the order is the kept cohorts then the merged one.

  Merged rows point at source rows: values and receipts are row-independent, which is `assetlib.merge`'s
  contract.
- **Cohort order.** It is CPython's `set(prev) | set(dq)` order (emulated).
- **Unit update.**
  - snap of a whole sale within 1e-9;
  - maturity zeroing;
  - empty cohorts dropped;
  - unit arrays shared across months when nothing changes.
- **Row count.** It is dynamic: there is no declared maximum or fixed universe.

**Tapes** (`results/tape_stats.json`) [measured]:

| tape | merges | reinvest months | cohorts bought (rows) | rows max | rows held max | cohorts max | rows at t = 0, 120, 240, 360, 480, 599 |
|---|---|---|---|---|---|---|---|
| 0_replay_5000 (rule, replayed) | 0 | 0 | 49 (7,509) | 9,345 | 5,068 | 31 | 5000, 5637, 7602, 4342, 5278, 5106 |
| run3 replay | 49 (at decisions) | 0 | 49 (7,509) | 5,068 | 5,068 | 1 | 5000, 3957, 4272, 4033, 4419, 4118 |
| run4 replay | 10 (threshold 12) | 96 | 145 (10,818) | 5,928 | 5,000 | 12 | 5000, 1002, 1586, 1642, 1864, 1904 |
| 0_fixed_5000 | 0 | 0 | 44 (43,284) | 30,504 | 13,772 | 31 | 5000, 9908, 19748, 24588, 29520, 29520 |
| 0_fixedm_5000 | 3 (threshold 12) | 0 | 44 (43,284) | 23,427 | 13,772 | 12 | 5000, 9908, 13506, 13587, 23427, 21644 |
| 0_fixed_100 | 0 | 0 | 44 (41,316) | 30,504 | 13,772 | 31 | 100, 3700, 12880, 22620, 28860, 29520 |
| 0_fixedm_100 | 3 (threshold 12) | 0 | 44 (41,316) | 22,740 | 13,772 | 12 | 100, 3700, 10097, 12900, 22740, 21534 |
| 0_rule_100 | 0 | 0 | 49 (7,871) | 5,645 | 4,616 | 31 | 100, 1246, 3066, 4718, 5131, 5104 |

Rows are the rows of the cohorts held, including rows sold out or matured. Rows held are rows with units.

- Merging folds only rows with units, so the merged fixed-proportion book peaks at 23.4k rows, not 24k.
- The 30.5k-row book is reached without merges.

**Proof.** All of these are bit-equal (next section).

**What is not covered in W1a:**
- Merges are covered at most at 23.4k rows (no merged tape above 24k).
- A merged cohort can pass 10,000 rows (0_fixedm: one cohort of up to 23k rows). NumPy's OpenBLAS `ddot`
  splits a sum of more than 10,000 terms across threads, and the result then depends on the thread count.
  The reference (`u @ pv` in the step) and the kernel (O1, the same `ddot`) are therefore bit-equal only
  with the same OpenBLAS thread count. The references were recorded on one core and the checks set
  `OPENBLAS_NUM_THREADS=1` (`checks_all.sh`).
  - With 4 threads, 0_fixedm_100 differs by 1 ulp from month 347 on in value (101 months), and runs in
    4.0 s instead of 1.6 s [measured, this check run; the 4-thread result was not kept: the file was
    rewritten by the one-thread run].
  - Unmerged cohorts stay below 10,000 rows in every tape, so this did not show before merges.
- The set-order emulation holds a table of 4,096 slots, which limits a month's union to about 2,700 cohorts
  [inferred]. The largest seen is 31.

## W1b: currencies and FX, haircut clocks, encumbrance, priority sale

**Coverage.**
- **Currencies and netting sets in any number** (C < 16, NS < 16 in the kernel; NS < 8 in the Cells):
  - receipts and trade cash by currency;
  - MTM per netting set;
  - FX in valuation (the leg kernel's conversion);
  - a derivative leg's trade cash booked in its CSA currency at the month's FX (`trade_cash`'s
    `deriv_ccy` branch);
  - new derivatives booking no cash at entry;
  - the plans' FX conversions;
  - liquidity at the sweep rate;
  - a sweep over every foreign currency.
- **Haircuts.**
  - The step's rate table is built per rule pattern for 'receipts' and for 'sales'.
  - Months held come from each row's stable origin. The pre-run clock is 'purchase' (10^6) or 'run'
    (t − v0 + 1).
  - Receipt haircuts apply on cash legs. Sale-proceeds haircuts apply only to cohorts held before the month.
- **Encumbrance.**
  - It is held per row and month.
  - After trades it is min(enc, max(u, 0)), and dropped when none is left.
  - It follows merges and is never sold.
- **Funding sale (Milestone I), sized natively.**
  - The base is free long units with pvc > 0.
  - Each unit's liquidity is pvc (1 − cost − haircut), less pvc × fx_cost outside the reporting currency.
  - The cost is the bond half-spread plus `deriv_annuity_cost` (IRS, XCCY and FX forward, statement for
    statement) divided by |pvc|.
  - Rows are ordered by liquidity rank, then origin.
  - Two modes: **pro rata**, and **priority over lots** (whole rows in order, the last split).

**Exercised** (`results/tape_stats.json`) [measured]:

| what | tape | months |
|---|---|---|
| receipt haircuts | runberm (clock 'run') | 200 |
| sale haircuts | runberm | 46 |
| priority sale | runberm | 59 funding months |
| encumbrance | runenc (Position opening) | 360 |
| buffer use 'margin' | rungm | 71 funding months |
| plan FX conversions | 0_replay / run2 / run4 / runberm | 33 / 48 / 54 / 29 |
| operating base 'decision' | runberm | 600 |

**What is not covered in W1b:**
- Every capture has C = 2 and NS = 3. The general code is **proved only at C = 2, NS = 3**.
- These are not implemented:
  - CSA threshold and minimum transfer amount (new in M2; not in any capture);
  - valuation 'selective';
  - F8's default funding `prorata` (`fixedprop2.prorata_funding`). Only Milestone I's sale is implemented.
- A row whose months held fall outside the rate table (−1..1300, or 10^6) raises. The step falls back to
  `Haircuts.apply` in that case.

## Proof: bit-equal on every tape, three forms

`check_w1.py` compares every month against the reference:
- **Bitwise:** cash [C], collateral [NS], value, value before trades, value by rating class [9], receipts,
  receipt haircut, MTM before and after, trade cash, FX conversions, sale haircut, sweep, floor, need,
  liquidity, operating base.
- **Exact:** the plan kind, the cohort order, rows and rows held.
- **Holdings:** the units of every cohort at the 72 sampled months (every 25th month, decisions, last).

Results:
- **All 14 tapes are bit-equal in all three forms** [measured], with OpenBLAS on one thread (see W1a): live
  modelx, exported (`nomx`), and compiled (`cy`). Files: `results/check_TAPE_{live,nomx,cy}.json`, `"bit_equal": true`, `bad` empty.
- **Tapes:**
  - the 8 captures with trades replayed: 0, run2, run2x, run3, run4, runberm, runenc, rungm;
  - the Milestone I rule run (`0_rule_5000`, decisions by the strategy);
  - fixed proportions at 5000 and at 100 instruments, without and with merges;
  - the rule run at 100 instruments.
- **One difference was found and fixed on the way.** The funding sale's total liquidity `A` in
  `funding_sale` is Python's built-in `sum`, which in CPython 3.12+ is Neumaier-compensated. Summing
  sequentially gave trade cash 1 ulp off at month 41 of run 0. It is now emulated (O4 below).

**Guards** (`results/guards.json`, `test_guards_w1.py`: 5 passed) [measured]:
- An item made before the path table is attached raises ValueError naming `nalm_w1.attach`, both exported
  and compiled.
- A book reassigned to another item raises RuntimeError ("two items cannot share one book").
- Pickling a book or a table raises TypeError.
- Months out of order, a plan before `k_pre`, a close before the plan, a wrong key or a month out of range
  each raise.

## Timing (campaign c1)

Setup of the campaign:
- runs under `quiet-run`, pinned with `taskset -c 3`;
- 5 processes per configuration; median (range) shown;
- source `results/timing.jsonl`, summary `results/summary_c1.json` [measured];
- another worker may have shared the machine (loadavg 1.6 at start).

Run definitions:
- **first** = `Run[0.0].value(599)` on a fresh table;
- **repeat** = `Run[1.0].value(599)` on the same path.

How the parts are measured:
- The kernel's clocks give valuation, receipts with margin (`k_pre`, `k_vpre`), decisions and funding
  (`k_plan`, `k_fund`, `k_none`), and book update (`k_close`: units, maturities, order, encumbrance, merges,
  post-trade MTM, closing value).
- The month layer is the rest: compiled Cells and calls.

Equality: in every process, the repeat run and two month-by-month runs were equal to the first run
(`runs_equal_first`) [measured].

| tape (rows max) | first s | repeat s | valuation | rec+margin first/rep | dec+fund | update | month layer | ns/held-month first / repeat |
|---|---|---|---|---|---|---|---|---|
| 0_replay_5000 (9.3k) | 1.032 (1.008–1.224) | 0.114 (0.110–0.139) | 0.770 | 0.211/0.066 | 0.004 | 0.044/0.041 | 0.0035/0.0015 | 408 / 44.9 |
| run2 (10.1k) | 0.395 (0.325–0.399) | 0.054 (0.049–0.059) | 0.286 | 0.073/0.030 | 0.002 | 0.025/0.021 | 0.0036/0.0012 | 581 / 79.0 |
| run3 merges (5.1k) | 1.200 (1.004–1.271) | 0.104 (0.086–0.109) | 0.892 | 0.266/0.068 | 0.005 | 0.034/0.030 | 0.0047/0.0018 | 474 / 41.2 |
| run4 reinvest (5.9k) | 0.399 (0.348–0.524) | 0.049 (0.045–0.051) | 0.296 | 0.070/0.024 | 0.014/0.012 | 0.015/0.013 | 0.0035/0.0014 | 516 / 64.0 |
| runberm (7.4k) | 1.158 (1.006–1.165) | 0.170 (0.148–0.179) | 0.822 | 0.208/0.054 | 0.082 | 0.039/0.033 | 0.0047/0.0021 | 474 / 69.9 |
| runenc (6.4k) | 1.114 (1.039–1.229) | 0.121 (0.116–0.142) | 0.819 | 0.242/0.069 | 0.004 | 0.046/0.047 | 0.0040/0.0018 | 430 / 46.5 |
| rungm (9.6k) | 0.910 (0.848–0.984) | 0.120 (0.114–0.130) | 0.662 | 0.173/0.051 | 0.044 | 0.027/0.023 | 0.0040/0.0015 | 442 / 58.1 |
| 0_fixed_5000 (30.5k) | 2.359 (2.019–2.441) | 0.323 (0.243–0.332) | 1.656 | 0.587/0.221 | 0.005 | 0.101/0.092 | 0.0055/0.0037 | 377 / 51.7 |
| 0_fixedm_5000 (23.4k) | 2.207 (2.003–2.353) | 0.268 (0.223–0.302) | 1.603 | 0.511/0.180 | 0.005 | 0.083/0.081 | 0.0047/0.0029 | 353 / 42.9 |
| 0_rule_100 (5.6k) | 0.646 (0.631–0.681) | 0.045 (0.042–0.052) | 0.510 | 0.125/0.030 | 0.001 | 0.015/0.013 | 0.0031/0.0010 | 370 / 25.8 |
| 0_fixed_100 (30.5k) | 1.649 (1.541–1.921) | 0.180 (0.151–0.228) | 1.192 | 0.392/0.127 | 0.003 | 0.059/0.049 | 0.0039/0.0021 | 327 / 35.8 |
| 0_fixedm_100 (22.7k) | 1.578 (1.478–1.746) | 0.192 (0.141–0.197) | 1.164 | 0.358/0.138 | 0.004 | 0.048/0.048 | 0.0039/0.0026 | 313 / 38.1 |

Notes on the table:
- run2x matches run2.
- "Held-month" means a row with units before the month's trades, summed over months:
  - 0_replay: 2.53 M;
  - 0_fixed: 6.26 M.
- Valuation is 70–75% of a first run. The month layer is 0.1–1.5% of a run.

**Plain step for comparison** (`time_step.py`, `results/timing_step.jsonl`, the same 5 processes) [measured]:

| run | `step.run_loop`, decisions replayed |
|---|---|
| run 0 | 2.628 s (2.381–2.761) |
| runberm | 3.757 s (3.621–3.803) |

**Scaling with the book: 0_fixed_5000, 5k → 30k rows.** Medians of the per-month times by rows band
(`summary_c1.json` → `scaling`) [measured]:

| rows | months | rows held | repeat µs/month | ns/held | first µs/month | ns/held |
|---|---|---|---|---|---|---|
| 5,000–7,500 | 47 | 5,779 | 263 | 46.3 | 2,954 | 508 |
| 7,500–10,000 | 84 | 6,842 | 363 | 53.0 | 3,077 | 452 |
| 10,000–15,000 | 60 | 8,538 | 460 | 55.2 | 3,446 | 404 |
| 15,000–20,000 | 60 | 10,346 | 533 | 51.8 | 3,780 | 366 |
| 20,000–25,000 | 82 | 11,378 | 550 | 48.7 | 3,799 | 334 |
| 25,000–31,000 | 267 | 12,679 | 511 | 40.2 | 3,786 | 300 |

- Time follows rows held (2.2×) more than rows (5×).
- Matured rows stay in their cohort until the cohort empties, so 30.5k rows hold 12.7k units.
- At 100 instruments, 0_fixed_100's repeat rises from 36 µs/month (1.8k held) to 432 µs/month (12.8k held),
  at 20–34 ns per held row.

**Memory** [measured]:
- The value table is allocated per source from purchase month to T (virtual; filled lazily):
  - 177 MB for 0_replay;
  - 502 MB for 0_fixed;
  - 77 MB for 0_rule_100.
- Process RSS grows during the first run:
  - 0_replay: 469 → 589 MB;
  - 0_fixed: 761 → 1,153 MB;
  - 0_rule_100: 421 → 468 MB.
- RSS after setup includes the loaded tape and its references.
- The book: 16.6 MB (0_replay), 19.1 MB (0_fixed), 30.0 MB (runenc, with encumbrance).

**Setup** (path and tape table) takes 0.33–0.49 s.

## Python calls per month (callgrind, compiled, rule run 0 at 100 and 5000 instruments)

Sources: `results/cg_{100,5000}_{first,repeat}_{m0,m1}.json` from `cg_run.py` and `cgparts.py`; raw files in
`/root/alm_build/m2/w1/cg` [measured].

**Months 1–599, each run, at both sizes:**
- `PyFloat_FromDouble` 1: boxing `value()`'s result back to the driver.
- `PyNumber_Add` and `PyNumber_Subtract` 1 each, plus eval frames: the driver lines (`T - 1`,
  `cgctl.dump(name + ...)`).
- **Per month: 0** Python object calls, number operations, boxings, eval frames or locks. Constant in book
  size.
- Python self share: 0.00000.

**Month 0:** 7 `PyLong_FromLong` (the item's memoryview set-up on its first Cell call).

**Ir, months 1–599:**

| size | first | repeat |
|---|---|---|
| 100 | 6,437 M | 481 M |
| 5000 | 9,490 M | 803 M |

- Compiled Cells (`_mx_classes`): 2.7 M in every region, about 4.5 k Ir per month, the same at both sizes.
- The kernel dominates: `_k_pre`, `_val` table hits, `_gather`, `k_close`.

## Lines of kernel code (`results/lines.json`, `count_lines.py`) [measured]

`kreal.pyx` has 2,105 lines, of which 1,754 are code (no docstrings, comments or blanks):

| part | code lines |
|---|---|
| real-state logic | 1,386 (of which 30 are inline order emulation) |
| order emulation (O1–O3 functions) | 163 |
| valuation copied from N2 (C views, leg kernel, table fill) | 183 |
| part timers | 22 |

`kreal.pxd` has 170 code lines. The Cells `nform_w1.py` are 403 lines, including docstrings.

## Order emulation (the coordinator's questions)

**(1) Code that exists only to reproduce Milestone I's arithmetic order** (`kreal.pyx`):
- **O1. NumPy's bundled OpenBLAS `ddot`**, found by file path under `numpy.libs` and called through a
  pointer (lines 69–98, `_dot` 115–126). It is used for every `u @ pv` (value before and after trades).
- **O2. CPython 3.13 set iteration order** (`PSet`, `_union_order`, lines 140–288; used at 1793). It gives
  the cohort order after `portfoliolib.apply`.
- **O3. FMA chain `fma3`** (128–137). The Cells use it for C-vector dot products (`cash @ fx`): OpenBLAS
  `ddot` below 16 terms is a chain of fused multiply-adds.
- **O4 (new in W1). CPython 3.12+'s compensated float `sum`** (1630–1646, in `k_fund`). It gives the funding
  sale's total liquidity.

Two more Milestone I idioms are reproduced by ordinary code, not emulation:
- `0.0 + x` and sequential `bincount` sums;
- NumPy's `sum` is exact sequential only below 8 terms, so the Cells require NS < 8 rather than emulate
  NumPy's pairwise sum (N1's `_pw`).

**Does the real state need more?**
- The growing registry and merges need O2 in every month with trades, over a growing cohort list.
- Merged cohorts above 10,000 rows make O1 depend on OpenBLAS's thread count (W1a). This is the one platform
  dependence the real state added. A plain C sum has no such dependence.
- Merge order (sorted ids) and funding order (stable by rank, origin, index) are library-defined and need no
  emulation.
- The only new mechanism was O4. Every Python-level reduction in the reference is a hazard of this kind
  [inferred].

**(2) Platform-specific mechanisms, flagged:**
- **Inherited from N1/N2:**
  - O1 (NumPy's wheel layout and symbol names);
  - the MarketContext vtable slots (DFDAY = 16, DF = 5), checked at load (`_check_df`).
- **New in W1:**
  - O1 above 10,000 terms depends on OpenBLAS's thread count (merged cohorts). The checks pin it to one
    thread.
  - O4 depends on the CPython version (3.12+).
  - DF is now also called by `_cd` (derivative annuity cost); this is the same slot.
  - POSIX `clock_gettime` part timers; these are measurement only.
- **Changed:** if NumPy's OpenBLAS is not found, the kernel now falls back to plain order instead of failing
  to import.

**(3) The switch.** `kreal.set_plain(1)` is set at assembly, not in the monthly loop. It replaces O1–O4 with
plain sequential C:
- dot products and the funding total summed left to right;
- cohorts in registry order (held ones, then the month's new ones);
- `fma3` = s + x·y.

Differences from the reference (`results/check_TAPE_live_plain.json`, `rel_by_month`; each figure relative to
max(|figure|, |value of the month|)) [measured]:
- **Value:** max 2.3e-14 (0_fixedm), 1.1e-14 (run3), ≤ 1e-14 on the other tapes; median per month
  2e-16 to 1.7e-15.
- **Cash** ≤ 2.2e-15, **collateral** ≤ 3e-17, **class values** ≤ 1.2e-14.
- **Plan branch:** the same in every month of all 14 tapes.
- **Cohort order:** differs in 450–577 months (0 in run3, which has one cohort).
- **Sampled holdings:** differ by ulps in 0–475 cohort samples.

Speed: there is no measurable gain [measured]:

| tape | emulated, repeat | plain, repeat |
|---|---|---|
| 0_replay | 0.114 s (0.110–0.139) | 0.126 s (0.104–0.267) |
| 0_fixed | 0.323 s | 0.314 s (0.246–0.332) |

The first runs are also within each other's ranges. The emulation costs lines (193) and platform ties, not
time.

## What remains open

- **Decisions are not in the kernel.** Decision and reinvestment trades and the margin buffer after
  decisions come from tapes recorded in Python, so a run on a new path needs the Python decision first. The
  rule, LP and fixed-proportion decisions were not ported.
- **Plan checks** (`check_applied`, `check_fund`) are not run.
- **Proof covers only C = 2, NS = 3**, and merges only up to 23.4k rows.
- **Bit-equality holds only with OpenBLAS on one thread** once a cohort passes 10,000 rows.
- **Not implemented:** CSA threshold and MTA, valuation 'selective', F8 `prorata` funding.
- **Value-table memory:** up to 502 MB virtual and about 390 MB resident at 30k rows. It is not reduced; for
  example, leg values could be dropped or the table stored month-major.
- **Limits:** packages of more than 32 legs, more than one entry per leg, and haircut months held outside the
  table each raise.
- **Recompute:** months run once, in order, per item. A recompute raises.
- **Not tried:** the free-threaded build.

## Findings bearing on the kernel-vs-Cells choice

- **The month layer as Cells is negligible.** It costs about 4.5 k Ir and a few µs per month, the same at 100
  and 5000 instruments, with 0 Python calls. That is under 1.5% of a repeat run and under 0.5% of a first run.
  Keeping every monthly figure and aggregate as a Cell costs nothing measurable.
- **The cost is row work in the kernel.**
  - Repeat runs cost 26–79 ns per held instrument-month.
  - First runs cost 313–581 ns, of which valuation is 70–75%.
  - Against the plain step's loop on the same runs: 0.114 s (repeat) and 1.03 s (first) against 2.63 s for
    run 0; 0.17 s and 1.16 s against 3.76 s for runberm.
- **Bit-equality with Milestone I is cheap in time but not in code.** It costs 4 emulations and 2 platform
  ties. The real state added two hazards, each found only by a 1-ulp miss: Python's compensated `sum`, and
  OpenBLAS threading once a merged cohort passes 10,000 rows. Plain order changes value by at most 2.3e-14
  relative and never changed a plan branch here.
- **Exactness forced decisions onto tapes.** A kernel that also decides would have to reproduce the
  strategies' Python arithmetic, or accept a tolerance.
