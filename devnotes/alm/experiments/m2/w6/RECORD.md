# W6: forms K, C and K+ for per-instrument state in a compiled modelx asset model

Worktree `/home/user/alm_build/m2-w6`, branch `alm/m2-w6` (from `claude/lifelib-asset-alm-library-s3l80l` at
0a2f560e). Compiler: modelx-cython `/home/user/alm_build/m2-n1-mxcy` (`alm/m2-n1` at 703af87, N1's c2),
**not changed**. Python `/root/.venv-alm/bin/python` (3.13). Build outputs: `/root/alm_build/m2/w6/`
(`native`, `native_t` timing kernel, `K`, `C`, `KP`, `CT`, `C541`, `cg`). Raw results: `results/` here.

Marks: [measured] = read from the named file in `results/`; [inferred] = reasoning, not measured.

## What was built

- **Contract (b) reference** `m2/w6ref.py`. A plain Python run of the simple policy.
  - Instrument index: the opening rows in row order, then new issues in purchase order (decision
    ascending, class ascending).
  - Every sum is one accumulator from 0.0, in index order. No BLAS and no set-order emulation.
  - Per-element arithmetic is Milestone I's. `|x|` is written `x if x >= 0 else -x`.
  - `refb.py N` writes `/root/alm_build/m2/w6/refb_N.pkl`.
- **Form K** (`m2/nform_kb.py`, kernel `m2/native/nkern/kbookb.pyx/.pxd`; new files, `kbook.pyx` not touched).
  - The book of one run is a `KBookB` owned by the item `Run[b]`.
  - Cells call `nk.k_*(bk, b, ...)` natively. Sums are in the stated order.
  - The path table (`PathTab`, `fill_open`) is N2's.
- **Form C** (`m2/nform_cb.py`). Every per-instrument number is a Cell.
  - Sparse index: the sums loop only over the path's list of opening rows that can be held after month
    t (`oal`), then over the new issues bought so far. Matured issues are skipped before `units` is
    evaluated.
  - N1's remedies:
    - `abs` is rewritten.
    - `newc` returns NONE instead of -1.
    - Yes/no Cells return int.
    - Arrays are read through typed Cells (`memoryview`).
    - Table reads are native `nk.t_*`, guarded.
    - Callgrind then showed a further remedy: `gnet` uses NONE, not -1 (see below).
- **Form K+** (`m2/nform_kpb.py`). Form K plus formula Cells with precedents, evaluated only when asked:
  - `units(i,t)` and `trade(i,t)` from the kernel's decision results (class factor, funding factor,
    purchases);
  - `value_d(i,t)` and `receipt(i,k,t)`;
  - `units_k` reads the kernel row, for checking.
- **CT** (`m2/nform_cbt.py`) is form C plus `tstage(t)` for part counters. **`native_t`** is the
  kernel with `W6_TIMING=1` counters.
- The month layer (22 Cells, `target` .. `value`) is **the same text** in all forms.

## 1. Contract (b): equality, and the difference from Milestone I's order

- Every form is **bit-equal** to the contract (b) reference in every month, on both the first run and the
  repeat. Compared quantities: cash, collateral, value, value before trades, receipts, MTM before and after, need,
  liquidity, floor, trade cash, cash before trades, holdings value, and units of every held instrument every
  10th month. [measured, `results/check_{K,C,KP}_{cy,ex,live}_{100,5000}.json`, `check_CT_cy_*`]
  - Exception: live C at 5,000 could not be run (section 6).
- K+ formula units equal the kernel rows: 3,609 and 96,276 checks. [measured, `check_KP_*`]
- **Against Milestone I's order** (N1's contract-(a) reference) [measured, `results/cmp_a_{100,5000}.json`]:
  - The decisions are the same: the same 60 funding months, the same new issues (125 and 102), and the same held
    sets in every month.
  - Max relative difference by quantity, 100 / 5,000:

    | Quantity | 100 | 5,000 |
    |---|---|---|
    | value | 4.7e-15 | 2.8e-14 |
    | cash | 1.7e-14 | 6.7e-14 |
    | receipts | 8.0e-15 | 3.1e-14 |
    | MTM | 4.5e-14 | 2.3e-14 |
    | trade cash | 1.2e-13 | 2.9e-13 |
    | liquidity | 1.3e-13 | 4.0e-12 |
    | need | 4.5e-13 | 1.7e-11 |
    | units | 1.4e-13 | 6.2e-14 |

  - Accounting identities (fsum residual, relative):

    | Identity | Order | 100 | 5,000 |
    |---|---|---|---|
    | value | (a) | 4.3e-16 | 5.4e-16 |
    | value | (b) | 8.4e-16 | 4.8e-15 |
    | funding | (b) | 6.3e-16 | 5.3e-15 |

## 2. Form C fully native: Python calls per month

Method:
- `cg_run.py` and `cg_all.sh` run callgrind on the compiled model.
- Regions are set with client requests: month 0, and months 1–599 (`value(599)` on an item that has run month 0).
- Each form has a first run and a repeat.
- `pycalls.py` counts the watched names of the plan from any caller. [measured, `results/pycalls.json`]

Calls in months 1–599 (the whole region, not per month):

| Form, book | Watched calls in the region | Instructions per month (repeat) |
|---|---|---|
| K, 100 / 5,000 | 9 (first), 12 (repeat) / the same | 15.8k / 242k |
| K+, 100 / 5,000 | 9 / 12, the same | 15.8k / 242k |
| C, 100 / 5,000 | 29 / 32, the same | 222k / 4.89M |

- **Zero per month in every form, constant in book size.**
  - The residual calls are fixed per region: the region's own Python entry and exit (`PyFloat_FromDouble` of
    the result, dictionary lookups for the item, the frame).
  - In C there are also the first reads of 10 array Cells after month 0 (`PyObject_GetBuffer`, `PyLong_FromLong`).
    These happen once per item.
- Month 0 holds 6 array first-reads (K, K+) and 15 (C), once per item.
- **Before the `gnet` fix**, C called `PyErr_Occurred` **307 / 7,137 times per month** at 100 / 5,000.
  - Source: mtm_pre and mtm_post. Rows with no netting set had `gnet = -1`. Every typed-array read
    that returns -1 asks `PyErr_Occurred` (Cython `except? -1`).
  - Fixed in the data: NONE for "no netting set". No compiler change was needed.
  - A compiler change would make -1 data safe: generate the typed-array accessors `noexcept` when bounds
    and None checks are off. Not made.
- **One remaining per-item cost, outside the regions**: item creation.
  - Measured times [`results/itemcost.json`]:

    | Build | Item creation |
    |---|---|
    | K | 1.1 ms |
    | K+ (declared i < 5,441) | 19.4 ms |
    | C (declared i < 5,441) | 16.5 ms |
    | C (declared i < 541) | 1.8 ms |

  - Cause [inferred from the generated code]: the compiler's `__mx_values_alloc` does not zero values, but
    memsets every dense flag array in the object (2 bytes × 5,441 × 601 per (i, t) Cell).
  - Compiler change that would remove it: allocate large dense caches outside the object lazily, on a Cell's
    first call, or from calloc'd (untouched) pages. Not made.

## 3. Declared maximum ranges; rebuild limits

- One build declared `t ∈ [-1, 600), k < 2, n < 3, g < 9, it < 5, j < 49, q < 441, i < 5,441` and serves
  both the 100 and 5,000 books (section 1).
- Form C built with `i < 541` [measured, `results/ranges_C541_{100,5000}.log`, `check_C_cy_100_numax541.json`]:
  - The 100 book runs bit-equal.
  - The 5,000 book stops with `IndexError: Run.pv_u: argument index out of range. Expected i in [0, 541)...`.
    It does not crash.
- **The price of a wide declaration** (C at 100, campaign medians) [measured, `summary_c1.json`,
  `summary_c1_numax541.json`]:

  | Quantity | Declared i < 5,441 | Declared i < 541 |
  |---|---|---|
  | repeat run | 30.1 ms | 15.5 ms |
  | model load | 0.111 s | 0.015 s |
  | high-water RSS | 611 MB | 418 MB |

- **Rebuild limits**:
  - All forms rebuild for more months, currencies, netting sets, classes, decisions or new issues.
  - C and K+ also rebuild for more instruments than the declared `i`.
  - K's run Cells have no instrument parameter: only its detail reads (`units(i,t)` ...) are bounded by `i`
    [inferred from the spec; not run].
- Build times:

  | Build | Time |
  |---|---|
  | K | 20.8 s |
  | K+ | 31.5 s |
  | C | 41.9 s |
  | C at `i` < 541 | 43.8 s |

  Exported and compiled together, 2 jobs [measured, `/root/alm_build/m2/w6/*/build.log` lines in
  `rebuild*.log`].

## 4. Form K+: cost of detail

[measured, `results/kpcost.jsonl`]

**Not asked:**
- Callgrind instruction counts of K+ equal those of K in both regions (above).
- The extra time is item creation: about 18 ms per item, constant in book size. It is the dense flag
  memset described in section 2. Campaign repeat medians:

  | Form | 100 | 5,000 |
  |---|---|---|
  | K+ | 22.2 ms | 48.2 ms |
  | K | 2.3 ms | 27.8 ms |

- Model load is +0.13 s and +51 MB.

**Asked**, compiled, at 5,000. "All instruments" are the instruments held in that month; each instrument gets
units, trade, value and receipts by currency:
- One month (month 300, 4,370 reads): 26 ms and +39 MB.
- All months (4.70M reads): 1.73 s and +279 MB. Most of this is the Python loop of the reader.
- For comparison, the same reads through K's kernel detail Cells (2.82M reads) take 1.26 s. C's cached
  Cells take 0.26 s.

**Asked**, live:

| Book | Month 300 | All months |
|---|---|---|
| 100 | 0.24 s | 4.2 s, +300 MB |
| 5,000 | 10.3 s, +766 MB | 124 s, +8.7 GB |

## 5. Timing campaign

Set-up:
- The campaign runs under `/home/user/alm_build/quiet-run`. Drivers: `campaign.py` (driver), `wrun.py`
  (one process), and `summ.py`, `parts.py`, `d3.py`, `mem.py`.
- Every process is pinned to core 3 and started fresh. There are 5 processes per configuration.
- Raw files: `results/campaign.jsonl`, `time.jsonl`, `campaign_load.jsonl`, `startup.json`.

Load control:
- Before each configuration, the driver waited for load1 < 1.2 and sampled the CPU for 5 s.
- The idle machine shows load1 ≈ 1.0 with about 1% CPU busy. The load average does not reflect CPU use here.
- Configurations where another process held about one core (busy share 0.13–0.51) at the sample:
  - K live 100
  - K cy 5000
  - KP ex 5000
  - KP live 5000 (two cores)
  - K timing 100
  - CT 100 (both)
  - CT cy 5000 (a `callgrind-amd64` process, not this worker's)

  Other workers share the machine; their timing runs hold the lock, other work does not.
- **Lock lapses by this worker**:
  - The equality checks of K, C and K+ at 5,000 (cy, ex, live) ran outside the lock at 11:34–11:38 while
    W1's campaign c1 held it, and may have disturbed W1's timings.
  - The callgrind parser ran outside the lock until 12:03:07, just before this campaign's first process.

Definitions:
- **Whole run, first** = interpreter start-up (19 ms, `startup.json`) + imports + path (N1's
  `ref.setup`: PathData, book, strategy, contexts, pools; plus `w6alm.path_arrays`) + model load + fill +
  first run.
- **Whole run, repeat** = the same with the repeat run (path and load included).
- **Run** = item and `value(599)` for cy. For ex and live, months are run in order.
- Process exit is not included. It is reported in `summary_c1.json`: live C at 100 tears down in 9.4 s.

**Whole-run table** (median of 5; ranges in `summary_c1.json`):

| Config | Whole, first (s) | Whole, repeat (s) | Run, first | Run, repeat | Path | Load | Fill | HWM (MB) |
|---|---|---|---|---|---|---|---|---|
| K cy 100 | 0.862 | 0.850 | 14.1 ms | 2.3 ms | 0.612 | 0.002 | 0.021 | 394 |
| K+ cy 100 | 1.007 | 0.995 | 34.6 ms | 22.2 ms | 0.632 | 0.132 | 0.021 | 641 |
| C cy 100 | 0.949 | 0.937 | 41.6 ms | 30.1 ms | 0.594 | 0.111 | 0.021 | 611 |
| K cy 5000 | 1.202 | 1.190 | 39.2 ms | 27.8 ms | 0.653 | 0.002 | 0.325 | 549 |
| K+ cy 5000 | 1.394 | 1.384 | 58.9 ms | 48.2 ms | 0.670 | 0.130 | 0.341 | 708 |
| C cy 5000 | 1.848 | 1.848 | 500 ms | 487 ms | 0.698 | 0.117 | 0.338 | 852 |
| K ex 100 / 5000 | 0.908 / 1.309 | 0.893 / 1.292 | 32 / 59 ms | 16 / 45 ms | | | | 396 / 551 |
| K+ ex 100 / 5000 | 0.880 / 1.562 | 0.865 / 1.537 | 31 / 65 ms | 15 / 49 ms | | | | 396 / 551 |
| C ex 100 / 5000 | 1.575 / 16.17 | 1.480 / 15.58 | 0.62 / 14.85 s | 0.53 / 14.28 s | | | | 428 / 1540 |
| K live 100 / 5000 | 1.274 / 1.663 | 1.300 / 1.678 | 0.24 / 0.28 s | 0.27 / 0.30 s | | 0.13 / 0.12 | | 461 / 615 |
| K+ live 100 / 5000 | 1.217 / 1.561 | 1.242 / 1.569 | 0.23 / 0.25 s | 0.26 / 0.27 s | | 0.14 / 0.14 | | 462 / 615 |
| C live 100 | 9.444 | 10.269 | 8.33 s | 9.16 s | | 0.20 | | 1408 |

**Part times** [measured, `results/parts_c1.json`]. Counters are in separate timing builds. Repeat medians in
ms at 5,000 (100 in brackets).

- **K** (`native_t`: the kernel's counters):

  | Part | ms |
  |---|---|
  | valuation, receipts and margin before trades | 6.99 (0.70) |
  | decision | 1.71 + trade cash 0.50 (0.44 + 0.08) |
  | funding | 1.97 + trade cash 1.60 (0.07 + 0.04) |
  | book update (units) | 10.44 (0.14) |
  | closing sums | 3.51 (0.13) |
  | month layer and Cell calls (run − counters) | 1.78 (1.59) |

  - The first run's pre-trade part is 16.8 ms: new-issue rows are valued on first use.
  - Overhead: 29.0 ms against 27.8 ms in the plain build (+4%). At 100: 3.2 ms against 2.3 ms.
  - K's counters cannot separate valuation from receipts and margin: they share one loop over instruments.
- **C** (CT, `tstage(t)` per month, clock between parts evaluated in precedent order):

  | Part | ms |
  |---|---|
  | valuation before trades | 71.7 (2.3) |
  | receipts, margin and holdings sums | 156.9 (4.8) |
  | month layer before trades | 1.0 (0.4) |
  | decision and funding | 49.5 (2.6) |
  | book update, trade cash, cost | 124.4 (3.4) |
  | closing sums | 61.6 (2.3) |
  | month layer after trades | 0.5 (0.2) |
  | item, driver loop and clocks | 18.4 (19.2) |

  - Overhead: 483 ms against 487 ms for plain C (within the process range 437–529). At 100: 35.1 ms against
    30.1 ms.

## 6. Scorecard

- **Formulas and Cell values** [measured, `results/lines.json`, `cells_live_100.json`]:

  | Form | Cells | Cell values per run at 100 (live) | Notes |
  |---|---|---|---|
  | K | 49 | 31,164 | |
  | K+ | 82 | 31,164 | when detail is not asked |
  | C | 96 | 158,887 | `pv_u`, `units` and `trade` about 35.5k each |

  - The kernel `kbookb.pyx` has 954 code lines (365 of them guards, book object and detail reads).
- **Memory** (medians, `results/mem_c1.json`):
  - Per path: +295 / +361 MB at 100 / 5,000. This includes the PathTab table of 5 / 106 MB.
  - Per run, compiled:

    | Form | 100 | 5,000 |
    |---|---|---|
    | K | 2 MB | 15 MB (kernel book 2.9 / 28.7 MB) |
    | K+ | 52 MB | 66 MB |
    | C | 50 MB | 144 MB |

  - Per run, exported C: 17 / 505 MB.
  - Per run, live: K 29 / 41 MB, C 497 MB at 100.
- **Live usability**:
  - K and K+: 0.25–0.30 s per run at both sizes.
  - C: 8.3 s per run at 100, HWM 1.4 GB, 9.4 s teardown at exit.
  - **Live C at 5,000 is infeasible on this 15 GB machine.** It raised `MemoryError` at month 275, after
    275 s, with a 12 GB address cap [measured, `results/live_c5000.log`]. A full run would need more than
    20 GB [inferred].
- **Lines to read or write to change one part** (code lines, docstrings included; `lines.json`):

  | Part | K: kernel (Cython) + Cells | C: formulas |
  |---|---|---|
  | valuation, receipts, margin | 128 + 18 | 52 |
  | decision and funding | 281 + 14 | 194 |
  | book update (with K's closing sums) | 134 + 4 | 44 |
  | closing sums | 6 + 6 | 25 |
  | month layer | 88, the same text in all forms | 88 |
  | C's instrument index Cells | | 46 |

- **Debugging a wrong number**:
  - In **C**, every number has a formula and precedents down to `units(i,t)`, `trade(i,t)`, the class
    factor and the per-unit value. The trace is open in live modelx at 100. At 5,000 only compiled values
    can be read, because live C does not fit in memory.
  - In **K**, the month layer is traceable. Below it, `pre`, `trades`, `fund` and `closed` are opaque
    kernel calls, and the per-instrument values are readable only as kernel rows (`units`, `value_i`,
    `trade_i`, `class_value`, `buy_x`). Finding why a row is wrong means reading `kbookb.pyx` or running a
    debugger.
  - **K+** adds per-instrument formulas that can be traced down to the kernel's class and funding factors.
    The decision itself (four iterations) and the sums stay in the kernel.
- **Export, copy, pickle** (N2 guards) [measured, `results/hazards.json`, each case in its own process]:
  - **No crash in any form.**
  - Compiled or exported, with the PathTab not attached:
    - K and K+ refuse to make an item (`ValueError` naming `w6alm.attach`).
    - C makes the item; its Cells raise `ValueError` or `IndexError`.
  - A shared kernel book raises `RuntimeError` (K, K+, cy and ex). The first item is unharmed.
  - Pickle or copy of `KBookB` or `PathTab` raises `TypeError`.
  - Reads out of order (month 300's detail first) are bit-equal in all forms.
  - `write_model`/`zip_model` of a live model with the path attached raise `TypeError` (PathTab) in all
    forms. Builds export with the PathTab Reference set to None.

## 7. D3, applied mechanically

[measured, `results/d3_c1.json`: compiled, 5,000, medians; brackets are worst/best pairings of the ranges]

- **Whole-run repeat ratio** C/K = **1.55** [1.44, 1.76]. This is **< 2: the condition is not met.**
- **First-run saving** (C − K)/C = **35%** [31%, 43%]. **≥ 5%: met.**
- **Outcome: the kernel form does not win under D3 as written** (whole run, path and load included).
  - Read on the run alone, the repeat ratio is 17.5 [15.2, 22.3], and the rule would be met.
- Other ratios (whole repeat / run repeat / first saving):

  | Comparison | Whole repeat | Run repeat | First saving |
  |---|---|---|---|
  | K vs C cy 100 | 1.10 | 13.1 | 9% |
  | K+ vs C cy 5000 | 1.34 | 10.1 | 25% |
  | K vs C ex 5000 | 12.1 | 321 | 92% |
  | K vs C live 100 | 7.9 | 34 | 87% |

- **Which parts can be chosen separately**:
  - The month layer can: it is the same text over either book.
  - Valuation, receipts and margin sums, decision, funding and book update cannot. They all read and write
    one units state (the kernel book in K, the `units` Cells in C).
  - A kernel cannot call back into Cells. So a kernel part over formula units would need the units copied
    into the kernel, and a formula part over kernel units reads only the kernel's rows.
  - K+ is the only mixed form: formula detail over the kernel's decision results, with nothing fed back.

## Not done / open

- No compiler change was made.
  - The per-item dense-flag memset (16–19 ms and about 45–50 MB per item at i < 5,441) remains in C and K+.
  - The `except? -1` checks on typed-array reads remain. They cost nothing unless a read returns -1.
- The live C 5,000 timing was not possible (memory).
- Part times for K+ were not measured separately. Its run is K's (equal instruction counts).
- Eight of 24 configurations had another process on about one core during the sample (listed above). The parts
  configurations K 100 and CT 100 were among them.
