# N2: the Bermuda simple-policy solve end to end on form K2 (trials as items), guards, no Python per month

Worktree `/home/user/alm_build/m2-n2`, branch `alm/m2-n2` (from `claude/lifelib-asset-alm-library-s3l80l`
at b4233510). Compiler: modelx-cython `/home/user/alm_build/m2-n1-mxcy`, branch `alm/m2-n1` at 703af87 (N1's c2),
**not changed**. Pythons: `/root/.venv-alm/bin/python` (3.13, GIL) and `/root/.venv-alm-ft/bin/python`
(3.14.6t, run with `-X gil=0`). Build outputs are under `/root/alm_build/m2/n2/`: `native` (kernel), `native_n1`
(N1's kernel kept frozen for "before"), `K2` (compiled K2), `native_ft`, `kern17_ft` and `K2ft` (3.14t),
`cg` (callgrind), and `tables` (lazy tables for the checks).

Marks: [measured] = read from the named file in `results/`; [inferred] = reasoning, not measured.

## What was built

- **Form K2** (`m2/nform_k2.py`). N1's form K Cells with these changes:
  - The ItemSpace parameter is the opening amount: `Run[b]`, so a Bermuda trial is one item. `b = 0` means ratio × liabilities.
  - Every kernel call passes the item's key: `nk.k_*(bk, b, ...)`.
  - `sweep` without `abs`.

  The model is assembled with plain modelx (`nalm2.build`: `new_space_from_module`, item formula
  `{'refs': {'bk': KB(tb, b)}}`, References).
- **Kernel** (`m2/native/nkern/kbook.pyx/.pxd`). N1's arithmetic, statement for statement. Changes:
  - C views of the books, contexts and table (`BookC`, `CtxC`, `TabC`).
  - Per-path lists, so the opening cohort only reads rows that matter:
    - nonzero receipts by month;
    - maturing rows by month;
    - rows with a netting set;
    - rows with a derivative leg.
  - Units rows are shared with the previous month when nothing changes.
  - `fill_open`: the opening book's per-unit values for every month a run can hold a row.
    - Done without the GIL, in N threads split by row count.
    - Each thread has its own scratch discount-factor memo and calls `MarketContext.df` directly (vtable slot checked at load).
    - The tables sit in huge-page memory.
  - The lazy path (runs) uses a table-level scratch memo. The contexts' own memos are never allocated.
  - Every cpdef entry checks the owner, `bk is None` and the month range.
- **Set-up** (`m2/nalm2.py`). N1's `path_arrays` for form K, except that pool receipts are made sparse natively
  (`kbook.sparse_rows`) and pool attributes are read once.
- **Drivers** in `experiments/m2/n2/`:
  - `solve.py`: end-to-end solve; `switch` mode does an offline bisection.
  - `fewsolve.py`: the fewer-trials variants.
  - `check2.py`: equality checks.
  - `test_guards.py`: guard tests.
  - `cg2_run.py` and `cgparts.py`: callgrind.
  - `campaign.sh` and `summ.py`: timing.

## 1 End-to-end solve (`results/solve.jsonl`, `results/summary_c1.json`, `results/campaign_c1.log`)

**"Path given"** means the process has already imported everything and loaded the compiled model, the capture's
`PathData` and its pools pickle. The opening book for N=100 is f6's sample. These steps are untimed but recorded in
each row (`given`): PathData about 0.15-0.18 s and pools load about 0.3 s.

**Timed**:
- path set-up: attach, contexts, receipts, PathTab, References;
- table fill;
- the solve: f10's `funding_solve` with xtol = max(1, 1e-9 b0), probe_min = 1e-9 b0, max_trials 8,
  verify (1e-3,).

A trial is `Run[float(b)]` followed by one compiled `value(599)` call, then a read of `cash`/`cash_rep` for
f3's `summarise`.

**Campaign c1**: all runs under `/home/user/alm_build/quiet-run`, 5 processes per configuration. Pinning:
- `taskset -c 3` (one core, as N1) for the one-thread runs;
- `taskset -c 0-3` for the 4-thread fill.

loadavg at start was 0.36-1.35 because another worker's jobs were not under the lock (recorded per row).

Median [min, max] in seconds [measured]:

| N | configuration | total | set-up | fill | solve | trials |
|---|---|---|---|---|---|---|
| 5000 | before: N1 form K (c2), N1 set-up, one core | 1.360 [1.345, 1.408] | 0.398 | 0 | 0.962 | 8 |
| 5000 | after: K2, fill 1 thread, one core | **0.861** [0.810, 0.973] | 0.229 | 0.367 | 0.263 | 8 |
| 5000 | after: K2, fill 4 threads, cores 0-3 | **0.646** [0.586, 0.720] | 0.277 | 0.109 | 0.271 | 8 |
| 5000 | after, no verify trial, one core | 0.812 [0.785, 0.914] | 0.247 | 0.348 | 0.229 | 7 |
| 5000 | after, no verify trial, 4 threads | 0.654 [0.595, 0.681] | 0.286 | 0.109 | 0.230 | 7 |
| 5000 | after, no fill (lazy), one core | 0.953 [0.879, 1.000] | 0.236 | 0 | 0.722 | 8 |
| 5000 | 3.14t GIL off, no verify, 1 thread, one core | 0.874 [0.792, 0.915] | 0.248 | 0.375 | 0.251 | 7 |
| 5000 | 3.14t GIL off, no verify, 4 threads | 0.647 [0.603, 0.649] | 0.264 | 0.114 | 0.231 | 7 |
| 100 | before | 0.546 [0.537, 0.643] | 0.372 | 0 | 0.175 | 8 |
| 100 | after, fill 1 thread, one core | **0.266** [0.235, 0.342] | 0.204 | 0.022 | 0.040 | 8 |
| 100 | after, fill 4 threads | 0.250 [0.241, 0.292] | 0.193 | 0.014 | 0.044 | 8 |

**Below 1 s at 5000: met** on one pinned core (0.861 s; worst of 5 runs 0.973) and with 4 threads (0.646 s)
[measured].

### Set-up parts

Medians, 5000, one core [measured]:
- Before: contexts 0.075, pools attach 0.015, `path_arrays` 0.307.
- After: attach 0.035, contexts 0.073, opening receipts 0.007, nbooks 0.007, attrs 0.016, pool receipts and
  candidates 0.069, arrays 0.004, PathTab 0.018.

### Trial walls

Medians, 5000 [measured]:
- Before: 0.587 (first trial, which values the opening rows lazily), then 0.047-0.063.
- After, with fill: 0.041, then 0.027-0.043.

### The solved amount

At 5000 every configuration that runs f10's solver (f10 or nov) gives **x = 545879.0668731803**, the same
double as f10 (difference 0.0). The trial history matches f10's in both b and digest for every trial: 8 of 8,
or 7 of 7 without verify [measured]. This holds for the 3.14t build too.

At 100 there is no f10 reference. The before run (N1) and every after run give x = 544070.2598714203 with
identical b and digest histories [measured]. N1's form K equals M2 at 100 (N1 record), and `check2` below shows
K2 equals N1's references for Run[0], Run[ratio·liab0] and the 8 amounts.

### Levers, seconds saved at 5000

Medians, from the table [measured]. The parts are not strictly additive.
- **Native set-up** (sparse pool receipts natively, PathTab with C lists, context memos not allocated, attrs
  read once): set-up 0.398 → 0.229 = **−0.17 s**.
  - The contexts themselves are unchanged: 0.075 → 0.073. They are 601 `make_context` calls in Python.
  - Making contexts natively was **not done**.
- **Table fill**:
  - *What is never read*: 0 row-months. The fill's 935,314 opening row-months are exactly the set that the
    lazy runs (Run[0], Run[ratio·liab0] and the 8 Bermuda amounts) value: `table_vs_lazy` shows
    lazy_only = this_only = 0 [measured, `check2_cy_5000_t4.json`]. Nothing could be dropped.
  - *Only what is needed*: the fill takes exactly those rows, the rows with a weight and not matured.
  - *One thread instead of lazy*: 0.953 → 0.861 = **−0.09 s**. Valuing month by month in order is cheaper, and
    trials then skip the ensure loop.
  - *4 threads, GIL released*: fill 0.367 → 0.109, total 0.861 → 0.646 = **−0.215 s**.
  - *Free-threaded 3.14t*: works with the GIL off and is bit-equal. It saves nothing more (0.647 vs 0.654
    with 4 threads), because the fill already runs without the GIL and the set-up is serial [measured; reason
    inferred].
- **Fewer trials**:
  - `nov`: f10 without the verification trial at x(1+1e-3). 7 trials, same x bit for bit. Solve 0.263 → 0.229
    = **−0.034 s** with 1 thread, and 0.271 → 0.230 = −0.041 s with 4 threads. The total with 4 threads did
    not move (0.646 vs 0.654): set-up noise [measured].
  - `sec`: residual secant to 1e-7. It needs 8 trials, so it saves nothing (0.685 s with 4 threads).
- **Trials sharing what does not depend on b**:
  - Per-unit values (table), receipts and pool candidates are built once per path and read by every item.
    N1 also shared the table.
  - What N2 adds per trial is the kernel work: the 7 later trials took 0.371 s before and 0.229 s after =
    **−0.14 s** [measured]. The first trial went from 0.587 s to 0.041 s once the fill is counted separately.
  - Nothing else is independent of b: the opening units scale with b from month 0, and funding depends on b
    [inferred].

### The tolerance

Offline bisection of the predicate inside f10's final bracket (`results/switch_5000.json`, 16 trials,
tol 1e-4) [measured]:
- The least feasible amount is **545878.55175** (bracket 545878.55169 to 545878.55175).
- f10's x = 545879.0668731803 lies **0.515 above it (9.4e-7 relative)**. f10 stops at xtol = 1 currency unit
  (1.8e-6 relative), so its answer is accurate to 1 unit, not to 1e-7.

`sec` solves to a predicate bracket of 1e-7·b:
- x = 545878.6035780703: 0.052 above the switch (9.5e-8, inside 1e-7), but −0.463 from f10's x.
- At 100: x = 544069.917908832, −0.342 from N1/f10's x.

So any solver that is tighter than f10, or uses different points, moves x by up to f10's own xtol. Only
`nov` (dropping verify) keeps the reference digits.

## 2 Guards (`test_guards.py`; `results/test_guards.txt`: 5 passed [measured])

- **Sharing one kernel book must raise.**
  - The book records its owner (the item key b), and every kernel entry point checks it (`_chk`).
  - Setting `Run[2.0].bk = Run[1.0].bk` and evaluating raises `RuntimeError ... two items cannot share one
    book`, in both the compiled and exported models. The first item is unharmed.
  - Kernel level: `k_open`/`k_pre` with another key raises RuntimeError. Pickle or copy of a KBook or PathTab
    raises TypeError.
- **Model read before the path table is attached must raise.** Compiled and exported models:
  - `Run[1.0]` raises `ValueError` naming `nalm2.attach`.
  - Every Cell of the base `Run` either returns (array References, `target`) or raises ValueError. No crash.
  - Before the fix, `Run.buy_x(0, 5)` **segfaulted**: `trades(5)` is 0 on a non-decision month and `k_x` read
    a None book. The fix: all 21 accessors take the key, are `except? -1` / `except -1`, and check the book
    and the month.
  - Compiled calls stay native (19 `__pyx_f_5nkern_5kbook_k_*` direct calls in `_mx_classes.c`).
- **Not guarded**: out-of-range n, g or i passed by a direct Python call to a kernel function. Cells bound
  them by `cells_param_size`.

## 3 No Python per month (`results/pycalls_k2b.json`, `results/cg_k2b_*.json`; `cg2_run.py`)

The 3 runs are B[0], B[1] and B[6] of f10's sequence, after the fill with 1 thread. Each run has two callgrind
regions:
- `value(0)`: opening and month 0;
- `value(599)`: months 1-599.

Watched calls [measured]:

| region | N=100 | N=5000 |
|---|---|---|
| months 1-599, each run | `PyFloat_FromDouble` 1 (+ `PyNumber_Add` 1 in the first run, `_PyEval_EvalFrameDefault` 1 in the repeat) | identical |
| month 0, each run | `PyLong_FromLong` 6, `PyFloat_FromDouble` 1 (+ the same driver calls) | identical |

- These counts are per region, not per month: 1 per 599-month region, and the same counts at N=100 and
  N=5000.
  - The `PyFloat_FromDouble` is the boxing of `value()`'s result back to the caller.
  - `PyNumber_Add` and the eval frame come from the driver line `cgctl.dump(name + '_m1_599')` (their callers
    are `_PyEval_EvalFrameDefault`).
  - The 6 `PyLong_FromLong` are the item's memoryview set-up on its first Cell call.
- **Per month**:
  - 0 `PyObject_Call*`, `PyNumber_*`, `PyFloat_FromDouble`, `PyLong_From*`, eval frames or lock calls.
    Constant in N.
  - Python self share in months 1-599 is 0.0000-0.0002.
  - N1's 1.1-1.2 boxings per month are gone (`sweep`).
  - N1's first-run `_alloc_memo` NumPy calls per context are gone: memos are not allocated.
- **Ir, months 1-599** [measured]:
  - 5000: first 181.3 M, repeat 113.8 M, third 136.9 M. Kernel self Ir in the repeat: `_trade_cash` 31.3 M,
    `k_fund` 27.4 M, `k_close` 25.9 M, `k_pre` 10.9 M, `k_decide` 7.5 M. Compiled Cells about 2.7 M.
  - 100: 82.3 M first (lazy pool rows: `MarketContext` df), 7.8 M repeat.

Bit-equality is checked in normal runs only, never under valgrind.

## Equality (`results/check2_*.json`, `results/checks_final.log`)

`check2.py KIND N T` compares K2 with N1's references `/root/alm_build/m2/n1/ref_N.pkl` and
`bermuda_ref_N.npz`:
- Run[0.0] and Run[ratio·liab0]: value and cash for all 600 months, on the first run and a repeat;
- the 8 Bermuda amounts' cash_rep, by digest;
- the filled table against the lazy table, row-month by row-month.

The final code was checked for KIND in {live, cy}, N in {100, 5000} and fill threads T in {0, 1, 4}. Every
check is all_equal, with 0 differing months and max abs difference 0.0 [measured; `checks_final.log`]. The 3.14t
build (`*_ft.json`, cy 100/5000, 4 threads) is also all_equal.

## Not done, open

- Contexts in native code (0.073 s) and pool receipts in native code (part of 0.069 s): not done. They are
  the largest set-up parts left.
- Prefilling predicted new-issue pool rows in the fill: not done. The first trial is now 0.041 s, of which
  about 0.015 s is lazy pool rows [inferred from first vs repeat walls].
- Per-trial kernel speed-ups (`_trade_cash`, `k_fund`, `k_close` passes over all opening rows): not done.
  - Rows that are held at zero are still iterated.
  - Compacting the dot products' inputs would change OpenBLAS ddot's blocking and so the bits [inferred].
- A fewer-trials method that keeps f10's digits other than dropping verify does not exist. f10's x is
  defined by its own trial points.
- Task 4 (cohort merges, growing registry in the kernel book): **not done**. The kernel raises
  NotImplementedError for `spec.merge.on`, haircuts, other operating bases and buffer uses (as N1).
- The 3.14t build needed `ALM_KERN17` (kern17 build destination from the environment; default unchanged).

## Reproduce

```
cd devnotes/alm/experiments/m2/n2
python -c "import nenv, nhost; nhost.build()"                    # kernel -> $ALM_NATIVE
python build2.py /root/alm_build/m2/n2/K2 100                     # export + compile K2
python check2.py cy 5000 4 ; python -m pytest -q test_guards.py
/home/user/alm_build/quiet-run sh campaign.sh c1 ; python summ.py c1
python solve.py switch 5000 545878.1168731804 545879.0668731803 0.0001
OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=OUT python cg2_run.py N
```
