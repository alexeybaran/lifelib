# W0: one base asset model on the real-state kernel

| | |
|---|---|
| Plan reference | PLAN-M2 v11, work package W0 (#14, base of #24): merge N1's form K, N2's K2 and N3's link into one model on W1's kernel |
| Worker, dates | W0, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-w0` (worktree `/home/user/alm_build/m2-w0`) from `claude/lifelib-asset-alm-library-s3l80l` at 91e76c72; commits caea4f70, 1fc23672, 12800edb, c507fd40, bbcb2880, 04869551, a3d0099e (`Book`, scenarios from arrays), 708465b5 (batch), 15e5a677 and the record's commit. modelx `/home/user/alm_build/m2-modelx` (`alm/m2-platform`, 1b82902), read only. modelx-cython `/home/user/alm_build/m2-n1-mxcy` (`alm/m2-n1`, 703af87), read only: **the compiler was not changed** |
| State | done: every check bit-equal; N3's bands met; N2's solve band missed at 5,000 on one thread (0.988 s against 0.861 [0.810, 0.973]; cause below); the owner's batch measurement added |

Python `/root/.venv-alm/bin/python` 3.13.18, NumPy 2.5.5, Cython 3.3.2, OpenBLAS on one thread
(`OPENBLAS_NUM_THREADS=1`). Build outputs under `/root/alm_build/m2/w0/`:
- `native_O0` (kernel, clang −O0) and `native` (kernel, −O3);
- `b_O0` (model exported and compiled with clang −O0: export 0.9 s, compile 27.0 s) and `b_O3`
  (−O3: compile 46.7 s, while the check suites ran) [measured, `b_O*/build.json`]; both built at
  12:58–13:00 from a3d0099e;
- `ref_1000.pkl` (the 1,000 sample's reference), `cg/` and `cg_pre/` (callgrind), `final2/` (the
  final check logs; `final/` the same suite before the `Book` split), `campaign_c1.log`.

Marks: [measured] = read from the named file under `results/` (or the build folder named);
[inferred] = reasoning, not measurement.

## Question and pass condition

The plan's W0 row: every N1, N2 and N3 check passes on the merged model (runs, 8 Bermuda trials,
linked run); check that N2's and N3's figures hold within their bands. The brief adds: W1's
checks on the 8 captures and the Milestone I rule run, two paths in one process, N2's guards, zero
Python calls per month by callgrind (section 7 list), both numerical modes, and a 1,000-instrument
stratified sample. The owner's direction (relayed mid-task) dropped the fresh-process targets and
added: scenario-independent data shared across path items, scenario input from plain arrays, and a
first batch measurement (N = 1, 4, 16 valuation paths in one process).

## What was built

### The model (`m2/w0alm.py`, ordinary modelx)

`build(inputs)` makes model `W0` with three ItemSpaces:

- **`Book[k]`** (no Cells): one item per book, the scenario-independent data, shared read only by
  every path item on that book. Formula `_book_item(k)`: Reference `shared` =
  `w0path.BookData` made from the book registry `books[k]` (a captured book: capture folder, run,
  instruments). It holds the strategy's settings, the opening book and the decisions' struck pools
  (attached: instrument data and cash-flow schedules), their native books, per-row attributes,
  candidates, decision months, opening weights, and the sparse receipts on the book's own fixing
  table. Every array in it is set read only (`writeable = False`); the kernel's attribute
  memoryviews are `const` so it can take them.
- **`Path[p]`**: one item per path (valuation scenario). Formula `_path_item(p)`:
  `setup.make(inputs, p, Book)` (`m2/w0path.py`). A simple-policy entry names its book and its
  scenario: the book's captured path (`scen` None), plain arrays (`scen={'zero': [601, 8, 601],
  'fx': [601, 2], 'cash': [601, 2], 'months', 'fixings', 'acc', 'fxv'}`, each optional: a
  `ScenarioArrays`, contexts rebuilt from the arrays by `marketlib.make_context`), or a stand-in
  parallel shift (`{'shift_bp': x}`). The item adds only the scenario-dependent part: contexts,
  receipts when the fixings differ from the book's, accrual and FX by month, the value table, the
  lists, the liability source. A tape entry is built whole, as before.
  - `tb`: the kernel's path table `kreal.WTab`. It holds the contexts, the value table, the
    cursors, and (by reference to the book's read-only arrays) the source books, per-row
    attributes, the simple policy's pools and candidates, or W1's tape and opening.
  - `src`: the liability source, either the captured payments or the compiled SEC model (7 or
    14 policies) through N3's collect.
  - `T`, `scen_id`, `ratio`, `tape_target`, `has_tape_target`, 11 run scalars, and 10 read-only
    arrays (`acc_a`, `fxf_a`, `isdec_a`, `tpk_a`, `lastdec_a`, `hb_a`, `hbd_a`, `csa_ccy_a`,
    `csa_rate_a`, `coll0_a`).
  - 5 Cells (`m2/w0pathf.py`), the liability link held per path item: `liab_res` (the collect,
    once per path), `liab_pv`, `liab_cf(t)`, `pay_vec` (the 600 payments as an array), and
    `target0` (the opening amount ratio × liability PV).
  - Static References: `setup` (the module `w0path`), `inputs` (the path registry; None in an
    export, set by `attach`), `Book` (the Space), `np`, and typed placeholders.
- **`Run[p, b]`**: one item per run, path and Bermuda trial (b = 0.0: the path's own amount;
  b > 0: a trial amount). Formula `_run_item(p, b)`: `P = Path[p]`, then
  - `bk = WB(P.tb, p, b)`: the run's own kernel book (`kreal.WBook`), owned by (p, b) and checked
    at every kernel entry;
  - the path item's scalars and read-only arrays, `target0`, `liab_pv0` and `lpay_a`
    (`P.pay_vec()`), copied as References.
  - 68 Cells (`m2/w0form.py`): W1's month on the real state (`nform_w1`). They gain the path key
    in every kernel call, the target b, `liab(t)` read from the link in `cash_pre`, the simple
    policy's decision `k_decide` in `plan` (`pol == 1`), and the Cells `fund_s`, `buy_x(g, t)`,
    `lpay`, `liab_pv`, `liab(t)`.
  - Static References: `nk` (the kernel module), `WB` (the book type), `C`, `NS`, `REP`, and
    `Path` (the Space).
- **Nothing mutable is shared between items except the path table.** The book's arrays are read
  only. The path table's value table is a cache of per-unit values that do not depend on the run;
  its cursors and scratch memo belong to the path. See "Not done, limits".
- A run item can be released after it is read: `del m.Run[p, b]` frees its kernel book in the
  compiled model (the batch does this; a recreated item gives the same results, checked by the
  batch's kept-items configuration).
- **Kernel calls are native**: spec `native_kernels: ['nkern.kreal']`. Every kernel entry is a
  module cpdef function taking the book, the path key, the run key and C numbers (35 entries).
- `spec()`: `Run` parameter sizes t 600, k 2, n 3, g 9, j 64, r 32768; memoryview results for
  the array Cells. `attach(m, inputs, books=None)` sets the registries of an exported or compiled
  model (`books` defaults to one book per captured book the entries name, `w0path.books_of`).

### The kernel (`m2/native/nkern/kreal.pyx`, `.pxd`; W0 owns it now)

Changes from W1's 91e76c72 (`kreal.pyx` and `.pxd`: 1,109 lines added, 212 removed by
`git diff --shortstat`):
- keyed by (path, key): `WBook(tb, path, key)`; every entry checks the owner;
- **N2's simple policy deciding natively**: `k_decide` ports `kbook.k_decide` statement for
  statement onto the real-state registry (new cohort id t + 1; trades are the held cohorts in
  order, then the new issue with its derivative legs in trade cash). Fund mode 2 is kbook's
  pro-rata funding (`_k_fund2`). The pools are row-major tables, so only bought rows are touched;
- **N2's table fill** `fill_open(tb, nthreads)`: months split by row count across threads, the GIL
  released, each thread with its own cursors and scratch memo (`_val_core`, nogil);
- `fast_hold`: f8's semantics (no trade and no maturity keeps the cohort order). The simple
  policy needs it to match N1's references; W1's tapes keep it off;
- **N2's per-path lists for the opening cohort** (`build_lists`, set-up): receipts of each month
  in row and entry order, the rows with a netting set, the rows maturing at each month. A whole
  opening cohort reads the table's rows in place: no gather, no per-row `_val` call, no per-row
  maturity scan. When nothing moved, `k_close` takes the post-trade MTM from `k_pre` and the
  closing value term from `k_vpre`. These are the same terms in the same order, so the results
  are bit-equal (checked below). A maturity with no trade zeroes the list's rows in place; a
  whole opening cohort's trade cash is read in place; blocks the kernel writes in full are not
  zeroed first (`_allocw`);
- the per-row attribute memoryviews are `const`, so the book's read-only arrays can be shared;
- set-up trims: pool receipts only from the pool's month (`assetlib.receipts(att, fix, m, T - m)`,
  checked equal to the full table's columns for all 49 pools); the simple path table leaves out
  Milestone I's funding inputs (trade FX, derivative type, half-spread). These are read only by
  fund modes 0 and 1; the WTab refuses those modes without them (`ms_inputs`).

## Proof (normal runs, never under valgrind)

Every check below is a separate process on the final kernel and builds (the kernel of a3d0099e,
the model with `Book`; rebuilt at 12:58–13:00 and checked after). "Bit-equal" means every compared
double has the same bits [measured, `results/check_*.json`; logs in
`/root/alm_build/m2/w0/final2/`; the logs of the same suite on the kernel before the `Book` split
(04869551), all bit-equal as well, are in `/root/alm_build/m2/w0/final/`]:

| check | live | exported | compiled −O0 | compiled −O3 |
|---|---|---|---|---|
| simple 100, 5,000 (first, repeat, 8 Bermuda amounts) | bit-equal | bit-equal | bit-equal | bit-equal |
| tape: the 8 captures at 5,000 (W1's compare and holdings) | bit-equal | bit-equal | bit-equal | bit-equal |
| tape: Milestone I rule run 0_rule 5,000 and 100; 0_fixed, 0_fixedm 5,000 and 100 | bit-equal | bit-equal | bit-equal | bit-equal |
| link cap, sec7, sec14 at 100 and 5,000 (first, repeat, liab, liab_pv, the vector fed) | bit-equal | bit-equal | bit-equal | bit-equal |
| alone 0, 1 and twopaths at 100 and 5,000 | bit-equal | bit-equal | bit-equal | bit-equal |
| sharebook 100 and 5,000 (one book item: captured path, plain arrays, plain arrays with own fixings) | bit-equal | bit-equal | bit-equal | bit-equal |
| simple 1000 (the sample, against `ref_1000.pkl`) | bit-equal | bit-equal | bit-equal | bit-equal |
| opening fill first in 1 and 4 threads: simple 100, 5,000; link sec14 5,000 | | | | bit-equal |

26 of 26 checks per kind in `checks_all.sh` (simple 2, tape 14, link 6, two-path group 4 with
sharebook) [measured, `final2/live.log`, `nomx.log`, `cy_O0.log`, `cy_O3.log`]; the 1,000
sample [measured, `final2/s1000_live.log`, `s1000.log`]; the thread variants, 6 of 6 [measured,
`final2/extra.log`, `check_*_cy_t1_O3.json`, `check_*_cy_t4_O3.json`]. The sharebook check was
extended to its third path after the suite and run again in every kind, 8 of 8 bit-equal
[measured, `final2/sharebook3.log`, `check_sharebook_*.json`]. In the batch (below), each path's
solved amount, status, simple-run end value and every trial digest are identical across all 50
batch processes (N = 1, 4, 16; 1 and 4 threads; path by path or pipelined; items released or
kept) [measured, `results/summary_c1.json`, `batch_results_identical_across_configs`].

What each check compares (`check_w0.py`):
- **simple N**: first run `Run[0, 0.0]` and repeat `Run[0, b0]` against N1's references
  (`/root/alm_build/m2/n1/ref_N.pkl`). Every month's cash_rep, value, cash by currency,
  collateral by netting set, value before trades, liquidity, floor, need, receipts, MTM before and
  after, trade cash and the cohort order are compared. The 8 Bermuda amounts of f10
  (`n1/results/b_sequence.json`) are compared as items `Run[0, b]` against `bermuda_ref_N.npz`.
- **tape T**: W1's `check_w1.compare` and `holdings` on the recorded tape. The 8 captures are
  `0_replay` to `rungm_replay`, the Milestone I rule run is `0_rule` (5,000 and 100), plus `fixed`
  and `fixedm`.
- **link FEED N**: N3's linked run against N1's references (cap) or ref3's (sec7, sec14), and
  against N3's month dumps. `liab(t)` and `liab_pv` are compared against the vector fed.
- **twopaths N**: path 0 and path 1 (capture_p1) in one process, months interleaved, against each
  path alone.
- **sharebook N**: three path items on one book item. `Path[0]` is the captured path; `Path[1]`
  is the same market given as plain arrays (zero curves, FX, cash rates and time nodes copied from
  a separately opened PathData, contexts rebuilt from the arrays); `Path[2]` is `Path[1]` with a
  deep copy of the fixing table (another object, so it computes its own receipts). Checked: one
  `BookData` object shared, three value tables, distinct contexts, own receipts on `Path[2]` only,
  and each path's first run, repeat and 8 Bermuda amounts against N1's references, as `simple`.
- **simple 1000**: the 1,000 sample against its reference `ref_1000.pkl` (below).
- With the opening fill first, in 1 and in 4 threads (`W0_THREADS`): simple 100 and 5,000, and
  link sec14 5,000, compiled −O3 [measured, `check_*_cy_t1_O3.json`, `check_*_cy_t4_O3.json`].

**Guards** (`test_guards_w0.py`, each case in its own process, compiled and exported)
[measured, `results/guards.json`, `final2/guards.log`]: 7 passed:
- not attached (exported and compiled): a path item, or any Cell of an item made without the
  registry, raises a ValueError naming `w0alm.attach`; Cells that read a kernel book raise "no
  kernel book";
- one kernel book shared by two items (kernel level, and through the model, exported and
  compiled): every entry raises "this kernel book belongs to the item (0, 1.0), not to (0, 2.0)";
- month order: a month entered before the previous one closed, closed before its plan, or
  skipped raises;
- read-only arrays: the run's and the path's arrays refuse assignment.

**The solved amount.** Every solve process at 5,000 instruments gives x = 545879.0668731803, the
same double as f10 (difference 0.0), and 8 of 8 trial digests equal f10's. At 100 instruments
x = 544070.2598714203, N2's value at 100 [measured, `results/solve.jsonl`].

## Both numerical modes

`kreal.set_plain(1)` switches every kernel sum to plain left-to-right order: no BLAS dot, no
pairwise sum, a plain sum in place of `fma3`, and the library cohort order (held cohorts, then the
new ones).
- **The simple policy, plain**: live, exported and compiled are bit-equal to each other at 100 and
  5,000, first run and repeat, for every field compared [measured, `results/plain_cmp_N.json`].
  Plain against Milestone I's order (the same runs): largest relative difference, value 5.1e-15,
  MTM 5.0e-15, cash and cash_rep 5.5e-16, need 5.6e-16, trade cash 6.8e-16, collateral 1.0e-17
  (5,000; at 100 the same or smaller). Plain mode is not bit-equal to Milestone order and is not
  meant to be: the summation order differs.
- **W1's 14 tapes, plain (live) against their Milestone-order references**: every tape runs to
  month 599 in plain mode; the largest relative differences over the 14 tapes are value 2.3e-14
  (`0_fixedm`), value before trades 1.8e-14, class value 1.2e-14, cash 2.2e-15, receipts 8.2e-16,
  collateral and MTM 3.0e-17 [measured, `check_tape_*_live_plain.json`]. W1's holdings check
  finds 0 (`runenc`) to 475 (`rungm`) differing holdings per tape (on `0_rule` 5,000, the first
  differs by 4.3e-14): units bought at plain-sum prices differ in the last bits, as the values do.
- **The Bermuda solve, plain** [measured, `results/solve_plain.jsonl`, one process each, not
  timed]: at 100, x = 544070.2598714203 (equal to the Milestone-order x); at 5,000,
  x = 545879.0668731795, which is 8.1e-10 (1.5e-15 relative) below f10's x. 8 trials; the trial
  digests differ from f10's because cash_rep differs in the last bits.

## Python calls per month (callgrind, section 7)

Callgrind on the compiled −O3 model (`b_O3`, kernel `native`), regions marked with
`CALLGRIND_TOGGLE_COLLECT` around each step of `cg_run.py` [measured, `results/cg/*.json`,
summary `results/cg_summary.json` by `cgsum.py`; not timed]. "Watched" is the section 7 list: the
Python C-API calls that mean Python work (object calls, number protocol, float and int boxing,
tuple and dict operations, attribute lookups, frame evaluation, `PyErr_Occurred`).

| run | region | Ir | watched calls |
|---|---|---|---|
| simple 100 | months 1–599, first run | 237.9M | 10 |
| simple 100 | months 1–599, repeat | 14.9M | 12 |
| simple 5,000 | months 1–599, first run | 3,525M | 10 |
| simple 5,000 | months 1–599, repeat | 116.1M | 12 |
| sec14 100 | months 1–599, first / repeat | 237.9M / 14.8M | 10 / 12 |
| rule 100 | months 1–599, first / repeat | 6,424M / 332.7M | 10 / 12 |
| rule 5,000 | months 1–599, first / repeat | 9,250M / 385.8M | 10 / 12 |

**Per month: zero.** The 10 to 12 watched calls in months 1–599 are the same at 100 and 5,000
instruments and for every run kind: they are the one compiled `value(599)` call's boundary (2
`PyErr_Occurred`, 1 `PyFloat_FromDouble` for the result, the toggle's own frames). The only other
calls out of compiled code in those regions are OpenBLAS's `ddot` (7,960 at 100, 6,196 at 5,000,
12,064 to 12,406 for the rule tapes), which is C, not Python.

Listed apart:
- **per run** (making the item `Run[p, b]`): 265 (repeat) to 308 (first) watched calls — the
  item's References copied from the path item, the book made (`WBook`), modelx's item set-up
  (dict and attribute operations, 169 `PyUnicode_Compare`). Month 0 adds 25 to 26 (the
  memoryview results of the array Cells).
- **per path** (making `Path[p]`, with its book when first): 3.3M (tapes) to 9.7M (simple)
  watched calls — Python set-up (contexts, attach, receipts, attributes); the liability link adds
  2,430 (captured) or 255,240 (the SEC model's collect, once per path).

## Timings

Campaign `c1` (`campaign.sh` under `/home/user/alm_build/quiet-run`, 13:12–13:19), compiled −O3
(`b_O3`, kernel `native`), OpenBLAS one thread; 5 processes per configuration; median [min, max]
in seconds [measured, `results/time.jsonl`, `solve.jsonl`, `batch.jsonl`; summary
`results/summary_c1.json` by `summ_w0.py c1`]. **The load was not low**: the 1-minute load at the
start of the processes was 1.2 to 3.7 (another worker's compiler tests ran outside the lock).
Single-core runs are pinned to core 3; 4-thread runs to cores 0–3.

**Runs** (`time_w0.py`; first run `Run[0, 0.0]` values the opening rows lazily unless filled first;
repeat `Run[0, b0]` is a new item on the same path):

| N | liabilities | path item | liability collect | first | repeat |
|---|---|---|---|---|---|
| 100 | captured | 0.600 | — | 0.0404 [0.0396, 0.0414] | 0.0036 [0.0031, 0.0039] |
| 1,000 | captured | 0.601 | — | 0.124 [0.117, 0.142] | 0.0079 [0.0074, 0.0106] |
| 5,000 | captured | 0.625 | — | 0.424 [0.413, 0.476] | 0.0333 [0.0320, 0.0347] |
| 5,000 | captured, fill first, 1 thread (fill 0.335) | 0.640 | — | 0.0454 [0.0438, 0.0502] | 0.0330 [0.0318, 0.0389] |
| 5,000 | captured, fill first, 4 threads (fill 0.124) | 0.655 | — | 0.0459 [0.0454, 0.0478] | 0.0335 [0.0326, 0.0371] |
| 100 | SEC 7 | 0.807 | 0.0173 | 0.0408 [0.0393, 0.0417] | 0.0034 [0.0030, 0.0035] |
| 100 | SEC 14 | 0.814 | 0.0188 | 0.0401 [0.0396, 0.0411] | 0.0035 [0.0031, 0.0037] |
| 5,000 | SEC 7 | 0.907 | 0.0186 | 0.429 [0.420, 0.514] | 0.0308 [0.0306, 0.0328] |
| 5,000 | SEC 14 | 0.869 | 0.0183 | 0.418 [0.413, 0.495] | 0.0339 [0.0318, 0.0357] |

The path item here includes its book item (0.51–0.57: opening the capture, the pools, `BookData`),
contexts 0.078–0.083, WTab 0.014, lists 0.004 (5,000), and for SEC the liability model's load
0.20–0.23. Making a run item takes 0.0002–0.0004. The first run at 5,000 is mostly valuation
(the table's valuation seconds 0.351); the repeat's 0.033 splits into receipts and margin 0.010,
decisions and funding 0.010, book update 0.011.

**The Bermuda solve** (`solve_w0.py`; 8 trials each; x and digests as stated under Proof):

| N | configuration | total | set-up | fill | solve | trial walls |
|---|---|---|---|---|---|---|
| 100 | path given, 1 thread | 0.249 [0.230, 0.363] | 0.177 | 0.021 | 0.048 | 0.0025–0.0243 |
| 100 | path given, 4 threads | 0.238 [0.220, 0.268] | 0.178 | 0.012 | 0.048 | 0.0024–0.0195 |
| 5,000 | path given, 1 thread | 0.988 [0.983, 1.002] | 0.243 | 0.380 | 0.367 | 0.036–0.057 |
| 5,000 | path given, 4 threads | 0.712 [0.681, 0.814] | 0.235 | 0.119 | 0.361 | 0.033–0.059 |

A trial at 5,000: item 0.0004, months (`value(599)`) 0.043, reading cash and cash_rep 0.0009.

**From a fresh process, once, as it falls out** (1 thread; the owner dropped this target, so
nothing was spent on it): 5,000 instruments, 1.702 [1.568, 1.741] from the launcher's clock to
the solved amount: interpreter start 0.022, NumPy and the Milestone I core 0.054, modelx 0.092,
the solver 0.115, the kernel 0.005, the compiled model 0.003, the capture (PathData) 0.143, the
pools pickle 0.277 (0.712 before set-up), then set-up 0.245 (the book from the loaded path 0.142,
contexts 0.081, WTab 0.016, lists 0.004), fill 0.378, solve 0.365. At 100: 0.986 [0.947, 1.034]
(sample 0.015).

## Shared and per item

What one valuation path costs, and what it shares, at 5,000 instruments [measured, batch `c1`
seq_t1, N = 16 (3 book paths, 13 stand-in paths): `results/summary_c1.json`, per-part medians;
resident memory is the process's current RSS before and after each part (`/proc/self/statm`)]:

| level | what | seconds | memory |
|---|---|---|---|
| per process | interpreter, imports (core 0.05, modelx 0.09, solver 0.12), kernel, compiled model | 0.28 (+0.02 start) | 115 MB |
| **per book, shared** (`Book[k]`) | open the capture 0.05–0.15; attach the opening book and 49 pools 0.33; their receipts 0.05; attributes, native books, candidates 0.03 | 0.50–0.58 | +250 MB RSS; arrays: instrument data and cash-flow schedules 117.3 MB, attributes 6.4 MB, receipts 15.3 MB |
| **per path** (`Path[p]`) | contexts (601 MarketContexts) | 0.078 | 75 MB (96 MB with its own zero-curve array: +23 MB) |
| per path | month arrays (accrual, FX) | 0.001 | — |
| per path | WTab (kernel contexts, cursors, scratch) | 0.014 | 33 MB |
| per path | lists | 0.004 | 4 MB |
| per path | own receipts, only when the fixings differ from the book's | 0.040 [sharebook 5,000] | 15.3 MB [inferred: the book's receipts' size] |
| per path | opening fill (value table) | 0.33 (1 thread), 0.11 (4 threads) | +63 MB resident (574 MB allocated with calloc; untouched pages stay unmapped) |
| per run (`Run[p, b]`) | item 0.0003; months (repeat) 0.033 | 0.033 | kernel book 18–19 MB, freed on `del m.Run[p, b]` |
| per Bermuda trial | item, months, read | 0.040 | 19 MB, freed the same way |

**Shared**: instrument data and cash-flow schedules (the opening book and the decisions' pools),
per-row attributes, candidates, decision months, opening weights, receipts on the book's fixings,
the strategy's settings. **Per path item**: contexts, accrual and FX by month, receipts if its
fixings differ, the value table, cursors and lists. **Per run item**: the kernel book (state).
Without the `Book` split, every path on the same book would repeat the book's 0.50–0.58 s and
~250 MB [inferred from the parts above].

## The batch: N valuation paths in one process (for W14)

`batch_w0.py N NTH` (campaign `c1`, 5 processes each): N valuation paths in one process on the
compiled model, each with a simple-policy run and a Bermuda BEL solve (f10's solver, up to 8
trials). Path 0 is run 0's captured path, paths 1 and 2 the captured paths `capture_p1` and
`capture_p2` (each its own book, pools and liabilities), paths 3–15 are **stand-ins**: path 0's
book and liabilities with its zero curves shifted in parallel (+100, −100, +50, −50, +25, −25,
+200, −200, +10, −10, +150, −150, +75 bp). Run items are released after reading. `seq`: path by
path (item, fill in NTH threads, runs); `pipe`: every path item first, each fill (one thread) to a
pool of NTH threads as soon as its item exists, then each path's runs once its fill is done.

| configuration | N = 1 | N = 4 | N = 16 | marginal per stand-in path (16 vs 4) |
|---|---|---|---|---|
| seq, 1 thread (core 3) | 1.462 [1.357, 1.923] | 4.653 [4.540, 8.147] | 14.20 [13.44, 15.02] | 0.796 s |
| seq, 4 threads (cores 0–3) | 1.145 [1.098, 1.599] | 3.843 [3.771, 4.564] | 10.38 [10.18, 11.08] | 0.545 s |
| pipe, 4 threads (cores 0–3) | 1.394 [1.332, 1.939] | 3.490 [3.389, 3.774] | 8.424 [8.312, 8.679] | 0.411 s |
| resident memory at the end | 542 MB | 1,593 MB | 4,020 MB (pipe 3,987) | 202 MB |

Seconds are from the first path item to the last solve (per-process part, 0.26–0.28 s and 115 MB,
excluded). Split [measured, medians of the per-path parts]:
- **per process**: 0.26–0.28 s before the first path, 115 MB.
- **per book** (the first path on a captured book): 0.50–0.58 s and about 250 MB, then that path's
  own costs.
- **per stand-in path** (seq, 1 thread): item 0.106 (contexts 0.078), fill 0.329, simple run
  0.043, solve 0.302 = 0.784 s; 202 MB, of which contexts and their zero-curve array 96 MB, WTab
  33 MB, lists 4 MB, filled table 63 MB.
- **per trial**: 0.040 s; 19 MB while its item lives (kept items, N = 4: 2,229 MB against 1,593 MB
  released).

With 4 threads the fill drops to 0.11 s; `pipe` hides most of it behind the runs of earlier
paths, leaving about 0.41 s per added valuation: the item (0.10–0.13 s, Python) and the runs
(0.30–0.35 s, GIL held, serial). Only the fill releases the GIL; runs of different paths cannot run
at once in one process. Solve status: the captured paths converge (x on path 0 equal to f10's,
8 of 8 digests); 9 of the 13 stand-ins (every upward shift, and −150 and −200 bp) stop at the
8-trial cap (`max_iter`) before the 1-unit tolerance and the verification trial: their last
feasible and infeasible trials are 1 to 3,645 units apart, against a starting
amount (the unshifted liability PV, 583,978) that is 44,000 to 146,000 away [measured,
`batch.jsonl` histories]. The cap is f10's setting, kept so that every trial costs the same work.

## The 1,000-instrument sample

`sample1000.py` made the sample as f6 made the 100 sample (`p1/f6/booksample.py`): strata family ×
currency × term bucket, proportional allocation by largest remainder, at least one row per family,
systematic rows within a stratum by last payment, weights scaled by N_k / n_k. 30 strata, all
sampled; families (book rows → sample rows): BOND 3,227 → 645, FRN 524 → 106, IRS 493 → 98,
ASSET_SWAP 397 → 79, HEDGED_FX_BOND 359 → 72 [measured, `results/sample_1000.json`]. The reference
is the simple policy on f8's table host (N1's `ref.py`), first run equal to repeat, end value
384814.965010717 (`/root/alm_build/m2/w0/ref_1000.pkl`).

On the base model, the simple policy is bit-equal to it live, exported and compiled (−O0 and −O3).
Timed (campaign `c1`, compiled −O3, one core): first run 0.124 [0.117, 0.142], repeat 0.0079
[0.0074, 0.0106]; path item 0.601. The reference host took 0.479 (first) and 0.132 (repeat), one
process, not in the campaign [measured, `sample_1000.json`].

## Against N2's and N3's bands

| figure | band (record) | W0 (`c1`) | |
|---|---|---|---|
| N3: captured liabilities, 100, first / repeat | 151 / 3.51 ms | 40.4 / 3.6 ms | first met; repeat 3% above N3's median, inside W0's own range [3.1, 3.9] |
| N3: captured, 5,000, first / repeat | 611 / 60.5 ms | 424 / 33.3 ms | met |
| N3: SEC 14, 5,000, repeat | 55.4 ms | 33.9 ms | met |
| N3: liability collect | about 20 ms | 17–19 ms | met |
| N2: solve, path given, 100 | 0.266 s | 0.249 [0.230, 0.363] | met |
| N2: solve, path given, 5,000, 1 thread | 0.861 [0.810, 0.973] | 0.988 [0.983, 1.002] | **missed by 0.13 s** |
| N2: solve, 5,000, 4 threads | 0.646 | 0.712 [0.681, 0.814] | missed by 0.07 s |

The miss is in the trials only: set-up 0.243 (N2 0.229) and fill 0.380 (0.367) match, the 8
trials take 0.367 against N2's 0.263 (each 0.036–0.057 against 0.027–0.043). A trial's months
(`value(599)`) take 0.043 of its 0.044 [measured]. Cause [inferred]: W0 runs each trial on W1's
real-state book (`WBook`: per-cohort units, encumbrance, trade and month records that W1's tape
checks read), where N2's form K2 ran on `kbook`, which keeps only what the simple policy needs.
The load during the campaign (1.2–3.7) may add to it; the repeat on the same book (0.033) is well
under N3's. Not pursued further: the owner's direction put the batch and sharing first.

## Not done, limits

- **The path table is mutable per path.** The value table is filled lazily (or by
  `fill_open`), and the legs' flow cursors and scratch memo live in it. Runs on one path share it.
  That is safe only because the run Cells hold the GIL and the months of a run do not interleave
  with a fill of the same table; two threads must not run items of the same path at once. Items
  of different paths share only the book's read-only arrays.
- **Runs hold the GIL.** Only `fill_open` releases it. In one process, runs and Bermuda trials are
  serial; the batch overlaps fills of later paths with runs of earlier ones (`pipe`), nothing more.
- **Stand-in scenarios are not stress scenarios.** Paths 3 to 15 of the batch shift path 0's zero
  curves in parallel. FX, cash rates, fixings, pools and the captured liabilities stay path 0's.
  The liabilities do not move with the curves, so the BEL solved on a stand-in is not an SCR
  figure; the stand-ins measure cost, not risk. 9 of the 13 stand-in solves end at the 8-trial cap
  (status `max_iter`) [measured, `results/batch.jsonl`].
- **One date grid per book.** A scenario must share its book's time nodes and dates; `scen_tab`
  refuses others. A forward valuation at a later date needs a book item for that date (its
  opening, pools and candidates differ).
- **Contexts are the largest per-path cost.** About 0.08 s and 75 MB per path: 601
  `MarketContext` objects built in Python by `make_context`, then converted to the kernel's form.
  Building the kernel's contexts straight from the arrays was not tried.
- **The simple policy covers W1 run 0's settings only** (current operating base, cash buffer, no
  haircuts, no merges, funding between decisions); other settings raise NotImplementedError. W1's
  other runs are covered by tape replay.
- **`coll0`** (an opening collateral balance) is a Reference, not computed natively; every run here
  has none.
- **`nform_w1.py` and `nalm_w1.py`** run only at 91e76c72 with W1's native build: the kernel's
  entries now take the path key.
- **The compiler was not changed.** Nothing needed it.

## Failed or abandoned attempts

- **Read-only shared arrays and the kernel's memoryviews.** The first `Book` version set the
  book's arrays read only; `kreal.WTab` failed on them, because a typed Cython memoryview needs a
  writable buffer. The attribute memoryviews in `kreal.pxd` are now `const` (the cursors, which
  the kernel writes, are not), and one FX pointer became `const double *`.
- **Receipts on another fixing table.** The first `scen_tab` took the opening receipts from the
  book's path for every scenario. With other fixings that is wrong: the opening's receipts depend
  on the fixings. It now computes them from the scenario's fixings; the sharebook check's third
  path (a copied fixing table, another object) runs that branch and is bit-equal.
- **Earlier kernel speeds.** The repeat at 5,000 took 483M Ir per months 1–599 before N2's
  per-path lists (gathered rows, a `_val` call per row, a maturity scan per month), 167M with the
  lists, 116M after the no-trade maturity path and in-place trade cash [measured:
  `/root/alm_build/m2/w0/cg_pre/s5000.out.8` (12:22, before the lists) and `s5000b.out.8` (12:37,
  with the lists), read by `cgparts.py`; the last `results/cg/simple_5000.repeat_m1.json`].

## Reproduce

```sh
cd /home/user/alm_build/m2-w0/devnotes/alm/experiments/m2/w0
sh buildnative.sh O3; sh buildnative.sh O0                       # kernels
ALM_NATIVE=/root/alm_build/m2/w0/native_O0 python build_w0.py /root/alm_build/m2/w0/b_O0 --cc clangO0
ALM_NATIVE=/root/alm_build/m2/w0/native python build_w0.py /root/alm_build/m2/w0/b_O3
OUT=/root/alm_build/m2/w0/final2 sh final_all.sh A &                 # live, 1,000 live, plain
OUT=/root/alm_build/m2/w0/final2 sh final_all.sh B                   # exported, compiled, threads, guards
sh cg_all.sh a 2; sh cg_all.sh b 1; python cgsum.py simple_100 simple_5000 sec14_100 rule_100 rule_5000
python sample1000.py 1000                                            # the sample and its reference
/home/user/alm_build/quiet-run sh campaign.sh c1; python summ_w0.py c1   # timings, the batch
for n in 100 5000; do W0_PLAIN=1 W0_THREADS=1 SOLVE_OUT=results/solve_plain.jsonl python solve_w0.py given $n --tag plain --save; done
```
(`python` is `/root/.venv-alm/bin/python`; OpenBLAS on one thread is set by the scripts.)
