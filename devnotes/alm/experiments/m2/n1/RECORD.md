# N1 The simple policy's book on the real kernel as compiled modelx Cells: form K and form C

| | |
|---|---|
| Plan reference | NATIVE-EXECUTION-ANALYSIS.md stages 1 and 2; coordinator corrections 1-7 and the owner's rule ("kernels for assets if clearly faster than modelx calcs; calls to kernels native") |
| Worker, dates | N1, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-n1` (this record's commit); modelx-cython `alm/m2-n1` 703af87 (c2, from `alm/m2-platform` 52ed2a8); modelx `/home/user/alm_build/m2-modelx` unchanged |
| State | done: K bit-equal and native; C rounding-level only, not native at 5,000 (Python C-API calls grow with N) |

## Question
Can the simple policy (W1 run 0, 600 months, fixedprop2 fixed proportions at 49 decisions,
pro-rata funding) run as ordinary compiled modelx Cells on the real kernel, with (K) the book
held by a kernel and read by Cells, or (C) every instrument's units as Cells? Which is faster,
part by part, and is every kernel call native?

## Pass condition (fixed before running)
- Same results as `ref.py` (f8 table host): bit-equal, or the exact difference and why.
- Timings: quiet-run, core 3, 5 processes per configuration in turn; min, median, CPU.
- "No Python": per month in the monthly region at N = 100, C-API calls by name, constant in N.

## Setup
- Kernel `m2/native/nkern/kbook.pyx/.pxd` (new; top-level cpdef only). `PathTab`: the path's
  instruments, contexts and per-unit value table (valued on first use, shared by every run on the
  path). `KBook`: one run's cohorts and units (form K). Exactness: NumPy's own OpenBLAS `ddot`,
  pairwise sums as NumPy, CPython 3.13 set order of cohorts (emulated, tested).
- Formula modules `m2/nform_k.py` (174 lines), `m2/nform_c.py` (413 lines) as Space `Run`
  (`new_space_from_module`), ItemSpace over integer `r` (`Run[r]`; r < 5 the reference run, 5..12
  the Bermuda trials); `m2/nalm.py` builds path arrays, the models, specs, `attach`.
- Book: 5,000 opening instruments, and the 100-instrument f6 stratified sample (`booksample`).
- Arrays are read through zero-argument Cells (`acc()[i]`), with `"return_type": "memoryview"`
  forced in the spec: an array Reference subscripted in a formula is a Python subscript (numpy
  scalar) in the compiled model; without the force, usage analysis left 4 array Cells `object`
  where an index held another array read (`fxf()[csa_ccy()[n]]`). Repeat time: C 0.155 -> 0.032 s
  at 100, 2.96 -> 0.94 s at 5,000; K 7.2 -> 3.9 ms.
- Form C index: i < nopen the opening rows; nopen + j*9 + g the new issue decision j buys in
  class g (0 units before, and always if none bought): NU = 541 (100) / 5,441 (5,000). C is built
  twice (index sized per N, `/root/alm_build/m2/n1/C100`, `C5000`); `max_dense_entries` raised
  to NU*601 (3.27 M) for the (i, t) Cells, so they are dense, not hash.
- Builds: stock `/root/alm_build/m2/n1/{K,C100,C5000}`; with c2 `/root/alm_build/m2/n1/c2/...`.
  Scripts in this directory; raw results in `results/`; callgrind in `/root/alm_build/m2/n1/cg`.
- During the timing campaign my modelx-cython test suite ran pinned to cores 0-1 and callgrind on
  core 2 (load average 3.4-4.1 at start); timed processes on core 3 under quiet-run.

## Results
### 1 Equality (`results/check_*.json`, `check_c_units_*.json`, `bermuda.jsonl`)
- **K**: 0 differences in cash, value, collateral, receipts, MTM, trade cash, cohort order and
  units, every month; live, exported, compiled; 100 and 5,000; first run and repeat; all 8
  Bermuda trials.
- **C**: same 60 funding months, same 125 (100) / 102 (5,000) new issues, same held set every
  month. Differences: value max rel 3.4e-15 (100), 3.1e-14 (5,000); units max rel 1.4e-13 /
  5.9e-14; Bermuda trials max rel 1.4e-12. Why: C sums instruments in index order, sequentially;
  the reference sums per cohort with OpenBLAS `ddot` (FMA, 16-lane blocks) and NumPy pairwise
  sums, in cohort set order. C has no cohorts, so it cannot reproduce that order without
  becoming form K.

### 2 Time (`results/summary.json`; median of 5 processes, repeat = median of 4 per process)
| | K 100 | C 100 | K 5,000 | C 5,000 |
|---|---|---|---|---|
| first run, s (min / med) | 0.144 / 0.160 | 0.192 / 0.217 | 0.638 / 0.684 | 1.568 / 1.722 |
| repeat, s (min / med; CPU) | 0.0038 / 0.0039; 0.0039 | 0.029 / 0.032; 0.032 | 0.050 / 0.063; 0.062 | 0.871 / 0.939; 0.932 |
| repeat µs per month | 6.5 | 53 | 105 | 1,564 |
| repeat ns per held instrument-month (35,476 / 939,912) | 110 | 902 | 67 | 999 |
| Cell evaluations per run (`cells_*.json`) | 29,964 | 498,706 | 29,964 | 6,020,012 |
| repeat ns per Cell evaluation | 130 | 64 | 2,100 | 156 |
| exported (Python) first / repeat, s | 0.194 / 0.019 | 1.38 / 1.08 | 0.794 / 0.091 | 21.3 / 18.7 |
| live modelx first / repeat, s | 0.43 / 0.25 | 20.4 / 21.3 (RSS 3.9 GB) | 1.00 / 0.39 | not run |

f8 reference: 0.218 s repeat, 270 µs of Python per month. K at 5,000 repeats in 0.063 s
(105 µs/month, all native). DV01's ~5 ns/Cell: C's Cells are 64-156 ns per evaluation, because
each evaluation of an aggregate loops over NU instruments reading 2-4 Cells each.
Fixed index cost (C): `units` is evaluated for NU x 601 slots = 3.27 M (5,000) against 0.94 M
held instrument-months (325 k vs 35 k at 100).

### 3 Per asset part (`results/parts.json`; ms = part's share of Ir x median wall)
K parts are exact (inclusive Ir of the kernel entries the Cells call; the value table's roots
counted as valuation wherever called). C parts are by compiled symbol and approximate (the C
compiler inlines precedents' instrument loops into callers; `coll`, `cash_call`, `value_pre`
are counted as receipts/margin).

| part | 100 first K / C | 100 repeat K / C | 5,000 first K / C | 5,000 repeat K / C |
|---|---|---|---|---|
| valuation (table) | 153.7 / 155.9 (1.0x) | 0.28 / 1.65 (5.8x) | 649 / 915 (1.4x) | 7.9 / 91 (11.5x) |
| receipts, margin | 0.99 / 14.5 (15x) | 1.08 / 7.8 (7.2x) | 12.9 / 196 (15x) | 21.8 / 207 (9.5x) |
| book update, trade cash | 0.83 / 28.4 (34x) | 0.90 / 15.2 (17x) | 9.1 / 313 (34x) | 15.5 / 331 (21x) |
| decision, funding | 0.88 / 3.9 (4.4x) | 0.96 / 2.1 (2.2x) | 10.0 / 29.1 (2.9x) | 17.0 / 30.7 (1.8x) |
| month layer (same Cells) | 0.45 / 4.2 | 0.48 / 2.2 | 0.33 / 98 | 0.56 / 103 |
| runtime, unattributed | 3.4 / 9.7 | 0.19 / 3.0 | 2.6 / 171 | 0.22 / 177 |

C's month layer and runtime at 5,000 hold its array reads of instrument data (463 M Ir) and the
Python C-API calls below. By the owner's rule, the kernel form is faster in every part, by 1.8x
(decisions) to 34x (book update).

### 4 Native calls and Python in the monthly region (`results/pycalls.json`)
Region: one compiled call `Run[r].value(599)` between callgrind zero/dump client requests
(`cg_run.py`, `cgctl.pyx`); item creation outside. All 21 kernel call sites of K and 7 of C are
top-level cpdef functions through the module Reference (`_mx_kc_0.f(...) if self.nk is _mx_km_0
else ...`); no kernel methods are called by Cells (`KB(tb)` in the item formula is one Python
call per item, outside the region).

Calls into the interpreter per month (repeat; `scipy_cblas_ddot64_` excluded, it is OpenBLAS):
| build | K 100 | K 5,000 | C 100 | C 5,000 |
|---|---|---|---|---|
| stock | `_Py_dict_lookup` 14.2, `PyFloat_FromDouble` 1.1 | 14.2, 1.2 | `PyErr_Occurred` 310, `_Py_dict_lookup` 163, `PyLong_FromLong` 22, `PyFloat_FromDouble` 19, `PyTuple_New` 8, dict get/set 8 | 7,184, 5,190, 22, 875, 8, 8 |
| c2 | `PyFloat_FromDouble` 1.1 (+dealloc) | 1.2 | 310, 0, 22, 19, 8, 8 | 7,184, 0, 22, 875, 8, 8 |

`_PyEval_EvalFrameDefault`, `PyObject_Call*`, `PyNumber_*` (except the inline float add below),
lock calls: 0 in every repeat region. Per item once: 6 (K) / 23 (C) memoryview creations of the
held arrays. Call sites and remedies:
- `_Py_dict_lookup` (stock): the guard reads `_mx_km_0` from the module dict per kernel call.
  Remedy c2 (below): 0.
- `PyFloat_FromDouble` + `float_dealloc` + `__Pyx_PyNumber_Add_object_float`: Cython inferred
  the accumulator `s` of `sweep` (both forms) and of `cost` (C) as a Python object (the loop
  adds `abs(...)`). Remedy: `x if x > 0 else -x` in the formula, or typed inference of `abs` of a
  C double in the compiler. K: 1.1-1.2 per month, data-dependent, not N-dependent.
- `PyErr_Occurred` (C): Cython's exception check after a Cell returns the sentinel -1: `grow(i)`
  is -1 for every slot whose decision bought nothing (316 of 441 at 100). Grows with N through
  the loops. Remedy: another "none" value, or `noexcept` Cell bodies.
- `PyLong_FromLong`, `PyTuple_New`, `PyDict_Contains/SetItem` (C): `buy` and `buyit` (bool
  results, (g, t) / (g, it, t)) are dict-cached. Remedy: declare them `int`.
- First run only: `MarketContext._alloc_memo` calls NumPy once per context (601 per path:
  `PyGILState_*` 4/month, `_Py_module_getattro`, a kwargs vectorcall), constant in N; remedy in
  almcore (malloc the memo), not changed here.

K is native by the test (counts constant in N, no eval frames or locks; with c2 the only
interpreter calls are the 1.1 float boxings). C is not: its counts grow with N.

**c2** (modelx-cython `alm/m2-n1` 703af87, 20 lines in `transformer.py`, doc in
`native_kernels.py`, test asserts no module-dict lookup of the kernel names in the C; suite 552
passed, 8 skipped): Ir of the repeat region K 100 16.12 M -> 15.28 M (-5.2%), Python self share
3.3% -> 0.21%; K 5,000 -0.4%; C 100 -3.1%; C 5,000 -9.5%. Wall (median repeat): K unchanged
within noise (3.9 / 3.8 ms; 63.0 / 62.7 ms); C 5,000 0.939 -> 0.871 s; Bermuda K 5,000 1.259 ->
1.138 s.

### 5 Transparency (`results/transparency_*.json`)
After a compiled run, read as Cell values: month 137 cash by currency [2568.93, 0.0] (= ref),
value by class, the first funding month's (30) sale 30,082.01 (100) / 24,288.76 (5,000), the last
decision's (587) purchases by class and trades by instrument, instrument 0's and the first new
issue's units and value over 600 months. K and C agree to 6e-14 relative. 0.2-0.4 µs per read.
What each read is: in K the detail Cells (`units`, `value_i`, `trade_i`, `class_value`, `sold`,
`buy_x`, `cohorts`) are one native call reading the kernel book, with `closed(t)` as their only
precedent; per-instrument units are not Cells with precedents. In C they are Cells with
precedents (`units` <- `trade` <- `fct` / `fs` <- class sums <- `units(t - 1)`); per-unit values
(`pv_u` ...) are Cells that read the kernel's value table.
Clear-and-recompute: the compiled model has no clear (see 7).

### 6 Memory (`results/mem_*.json`)
| | K 100 | C 100 | K 5,000 | C 5,000 |
|---|---|---|---|---|
| path table (shared per path) MB | 5.0 | 5.0 | 106.2 | 106.2 |
| kernel book per run MB | 2.9 | - | 28.5 | - |
| item object (in-object dense caches) MB | 0.40 | 16.9 | 0.40 | 157.6 |
| RSS loaded -> after 2 runs MB | 403 -> 588 | 406 -> 617 | 449 -> 749 | 481 -> 1,019 |

C's item: five (i, t) Cells (`units`, `trade`, `pv_u`, `pvc_u`, `pvd_u`) of 5,441 x 601 x (8 + 2)
bytes = 31.2 MB each. RSS grows only as pages are written. c4 (heap caches allocated on first
use) saves nothing here: all five are used in every run (units for every slot every month). It
would save K's unused detail caches only (0.1 MB). Bermuda C 5,000 holds 8 items: RSS 1.82 GB.

### 7 Hazards of kernel-owned state (`results/hazards.json`, compiled K at 100 unless live)
- Out-of-order reads on a fresh item (`units(i, 300)` for every i, then `value(599)`): equal to
  the reference; precedents (`pre(t)` -> `closed(t - 1)`, detail Cells -> `closed(t)`) order the
  kernel entries.
- Two items alternated month by month (shared PathTab: value table, per-leg cursors, contexts):
  bit-equal to the items run one after the other in another process.
- One book shared by two items (`Run[11].bk = Run[10].bk`, as a copied Reference would): Run[11]
  correct, Run[10]'s later months wrong (300 of 300 months differ, max rel 5.2e-4), silently.
- Reference changed after a run (compiled; `min_cash` 0 -> 1e6): the existing item keeps the old
  value for months not yet computed too (items copy References at creation): consistent but
  stale; only a new item sees the change. Live modelx: the change deletes the items (0 left).
- Live `Run[0].floor.clear()` then recompute: bit-equal (each kernel entry overwrites month t).
- Kernel month entries re-entered (k_decide / k_fund then k_close, with and without k_pre):
  rows unchanged; idempotent per month.
- Export: the PathTab Reference is None in the exported model; reading without `nalm.attach`
  **segfaults** (`KBook(None)`, noexcept kernel without None checks). Pickle: KBook and PathTab
  refuse (TypeError); the book must be rebuilt from the path.

### 8 Bermuda (`results/bermuda.jsonl`; items Run[5..12], amounts from f10's sequence)
| | K 100 | C 100 | K 5,000 | C 5,000 |
|---|---|---|---|---|
| total 8 trials, s (min / med) | 0.187 / 0.205 | 0.406 / 0.442 | 1.245 / 1.259 | 7.82 / 8.15 |
| first trial / later trials, s (med) | 0.168 / 0.002-0.008 | 0.210 / 0.028-0.037 | 0.730 / 0.061-0.089 | 1.62 / 0.83-1.01 |
| with c2, total med s | 0.216 | 0.431 | 1.138 | 8.16 |
f10: 3.01 s (first trial 0.98 s). K's trials are bit-equal to `ref.run(b)`; the solver's choice
of b is not modelled (amounts read from the table).

## Result against the pass condition
K passes all three. C passes equality at rounding level only (reason above) and fails "no
Python": per-month C-API calls grow with N.

## What this means
Facts for K vs C: K is faster in every asset part (1.8x-34x repeat; 15x overall at 5,000), uses
0.4 MB per item against 158 MB, is bit-equal, and its kernel calls are native. C exposes every
instrument's units as Cells with precedents and is 4.3x slower than f8's Python repeat at 5,000.

## Not done, limits
- Stage-1 coverage of real state: one cohort per decision (49 per run, up to ~15 live), no
  merges, no growing registry of ~9 cohorts/month, no `bind(NBook, double[::1])`, accumulators
  for C = 2 currencies (two-term `dot2` hard-coded) and 3 netting sets, books of 5,000 + pool rows
  (not 24-30k rows), W1 run-0 settings only (`path_arrays` raises otherwise).
- C live at 5,000 not run (live C 100 took 3.9 GB). C's part split is approximate (inlining).
- Callgrind counts are from one process per configuration; bit-equality checked in normal runs.
- The `abs`, sentinel and bool-Cell remedies for C were not built.

## Reproduce
Native: copy `m2/native` to `/root/alm_build/m2/n1/native`, `python setup.py build_ext
--inplace`. Reference: `ref.py 100`, `ref.py 5000`, `bermuda.py ref N`. Builds:
`build_all.sh`. Checks: `run_model.py check FORM cy N`, `check_c.py cy N`, `check_live.py FORM
N`, `hazards.py seq` then `hazards.py`. Timing: `time_all.sh`, `bermuda_time.sh`,
`summarize.py`. Profiles: `cg_all.sh FORM N TAG`, `pycalls.py`, `parts_table.py`. Others:
`transparency.py`, `mem.py`, `count_cells.py`.

## Appendix: formula modules
`m2/nform_k.py` and `m2/nform_c.py` as committed with this record.

### `m2/nform_k.py`
```python
"""N1 form K: the simple policy's month as modelx Cells; the book is kernel-owned state.

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[r]``: one item per run
(trial r), whose formula gives it its own kernel book ``bk = KB(tb)`` and its opening amount.
Every scalar of the month (cash and collateral by currency and netting set, liquidity, floor,
funding need, values) is a Cell here; each Cell that needs the book makes one native call into
``nkern.kbook`` (``nk``), which holds the instruments' units by month and loops over rows.
Per-instrument figures are read from the kernel through detail Cells (``units``, ``value_i``,
``trade_i``, ``class_value``).

References (set by ``nalm.build_k``): nk, tb, C, NS, REP, fx_cost, min_cash, operating_cash,
sweep_on, ratio, liab0, cash0, amounts, acc()[t * C + k], pay()[t * C + k], fxf()[(t + 1) * C + k]
(t = -1 .. T - 1), isdec()[t], csa_ccy()[n], csa_rate()[n]; per item: bk, r.
C = 2 currencies (``dot2``: NumPy's ``a @ b`` of 2-vectors).
"""


def target():
    return amounts[r] if amounts[r] > 0 else ratio * liab0


def opened():
    return nk.k_open(bk, target(), cash0)


def coll_open(n):
    opened()
    return nk.k_mtm_open(bk, n) / fxf()[csa_ccy()[n]]


def cash_open(k):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + coll_open(n)
    return (cash0 if k == REP else 0.0) + s


def pre(t):
    if t > 0:
        closed(t - 1)
    else:
        opened()
    return nk.k_pre(bk, t)


def receipts(k, t):
    pre(t)
    return nk.k_rec(bk, t, k)


def mtm_pre(n, t):
    pre(t)
    return nk.k_mtm_pre(bk, t, n)


def cash_prev(k, t):
    return cash(k, t - 1) if t > 0 else cash_open(k)


def coll_prev(n, t):
    return coll(n, t - 1) if t > 0 else coll_open(n)


def cash_pre(k, t):
    return cash_prev(k, t) * acc()[t * C + k] + receipts(k, t) - pay()[t * C + k]


def coll_pre(n, t):
    return coll_prev(n, t) * acc()[t * C + csa_rate()[n]]


def vm_pre(n, t):
    return mtm_pre(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]] - coll_pre(n, t)


def cash_call(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm_pre(n, t)
    return cash_pre(k, t) + s


def liq_pre(t):
    tot = cash_call(REP, t)
    for k in range(C):
        if k != REP:
            x = cash_call(k, t) * fxf()[(t + 1) * C + k]
            if x > 0:
                tot += x * (1.0 - fx_cost)
            else:
                tot += x * (1.0 + fx_cost)
    return tot


def collf_pre(t):
    s = 0.0
    for n in range(NS):
        s += coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value_pre(t):
    pre(t)
    return nk.k_vpre(bk, t, nk.dot2(cash_pre(0, t), cash_pre(1, t), fxf()[(t + 1) * C],
                                    fxf()[(t + 1) * C + 1]) - collf_pre(t))


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


def trades(t):
    if isdec()[t]:
        return nk.k_decide(bk, t, liq_pre(t), floor(t), fx_cost)
    return 0.0


def fund(t):
    if isdec()[t]:
        return 0.0
    if need(t) > 0:
        return nk.k_fund(bk, t, need(t), fx_cost)
    return 0.0


def closed(t):
    trades(t)
    fund(t)
    return nk.k_close(bk, t)


def tcash(k, t):
    trades(t)
    fund(t)
    return nk.k_tc(bk, t, k)


def mtm_post(n, t):
    closed(t)
    return nk.k_mtm_post(bk, t, n)


def coll(n, t):
    return mtm_post(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]]


def vm(n, t):
    return coll(n, t) - coll_pre(n, t)


def pre_sweep(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm(n, t)
    return cash_pre(k, t) + (tcash(k, t) + 0.0) + s


def sweep(k, t):
    if not sweep_on:
        return 0.0
    if k == REP:
        s = 0.0
        for j in range(C):
            if j != REP and pre_sweep(j, t) != 0.0:
                usd = pre_sweep(j, t) * fxf()[(t + 1) * C + j]
                s = s + (usd - abs(usd) * fx_cost)
        return s
    if pre_sweep(k, t) != 0.0:
        return 0.0 + (-pre_sweep(k, t))
    return 0.0


def cash(k, t):
    return pre_sweep(k, t) + sweep(k, t)


def mv(t):
    closed(t)
    return nk.k_mv(bk, t)


def collf(t):
    s = 0.0
    for n in range(NS):
        s += coll(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def cash_rep(t):
    return nk.dot2(cash(0, t), cash(1, t), fxf()[(t + 1) * C], fxf()[(t + 1) * C + 1])


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- detail on request: reads of kernel rows through Cells

def units(i, t):
    closed(t)
    return nk.k_units(bk, i, t)


def value_i(i, t):
    closed(t)
    return nk.k_value_i(bk, i, t)


def trade_i(i, t):
    trades(t)
    fund(t)
    return nk.k_trade_i(bk, i, t)


def class_value(g, t):
    closed(t)
    return nk.k_class_value(bk, g, t)


def sold(t):
    fund(t)
    return nk.k_sold(bk, t)


def buy_x(g, t):
    trades(t)
    return nk.k_x(bk, t, g)


def cohorts(t):
    closed(t)
    return nk.k_ncoh(bk, t)

# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``).  The compiled model
# holds the array per item as a typed memoryview and reads elements natively; a subscripted
# array Reference would be a Python subscript returning a numpy scalar.

def acc():
    return acc_a


def pay():
    return pay_a


def fxf():
    return fxf_a


def isdec():
    return isdec_a


def csa_ccy():
    return csa_ccy_a


def csa_rate():
    return csa_rate_a
```

### `m2/nform_c.py`
```python
"""N1 form C: the simple policy's month as modelx Cells with per-instrument state as Cells (the
DV01 SEC pattern applied to instruments).

Imported as a Space (``new_space_from_module``) of an ItemSpace ``Run[r]`` (one item per run).
Instruments have a fixed index i over the path's universe: the opening book's rows
0 .. nopen - 1, then one slot per decision j and rating class g at nopen + j * G + g, the new
issue that decision buys in that class (zero units before the decision, and always if it buys
none).  Per instrument and month: ``units(i, t)`` (after month t), ``trade(i, t)``,
``pv_u / pvc_u / pvd_u(i, t)`` (per-unit values: one native call into ``nkern.kbook``, which
values the instrument's cash flows once per path and month and keeps the result in the path's
table).  Receipts per unit of a leg and leg values are read from the kernel (``t_R``,
``t_lv``).  Everything else -- receipts, margin, values, the decision's class sums and factors,
the new-issue choice, the funding factor, trade cash -- is in these formulas, as loops over i.

References (``nalm.build_c``): those of form K's month layer, and nopen, NU, G, wopen, dmon,
cand_lo, cand, roff, gcls, ghs, glp, gcash, gnet, gdc (by global row = roff[book] + row),
gpk_lo (global row -> first global leg), ge_ratio, ge_ccy, ge_der (by global leg), date
[(t + 1)], tol, DPM; per item: r.  Each array is the Reference ``<name>_a``, read through
the zero-argument Cell ``<name>()`` (end of the module).
"""


def target():
    return amounts[r] if amounts[r] > 0 else ratio * liab0


# ---- instruments

def book(i):
    return 0 if i < nopen else 1 + (i - nopen) // G


def birth(i):
    return -1 if i < nopen else dmon()[(i - nopen) // G]


def grow(i):
    """Global row of instrument i (-1: a slot whose decision bought nothing in its class)."""
    if i < nopen:
        return i
    j = (i - nopen) // G
    c = newsel((i - nopen) % G, dmon()[j])
    if c < 0:
        return -1
    return roff()[1 + j] + cand()[cand_lo()[j] + c]


def prow(i):
    return grow(i) - roff()[book(i)]


def pv_u(i, t):
    return nk.t_pv(tb, book(i), prow(i), t)


def pvc_u(i, t):
    return nk.t_pvc(tb, book(i), prow(i), t)


def pvd_u(i, t):
    return nk.t_pvd(tb, book(i), prow(i), t)


def wpv():
    s = 0.0
    for i in range(nopen):
        s += wopen()[i] * pv_u(i, -1)
    return s


def scale():
    return (target() - cash0) / wpv()


def units0(i):
    return wopen()[i] * scale() if i < nopen else 0.0


def units(i, t):
    """Units after month t: before + trade; a sale of the whole holding within 1e-9 is 0;
    matured rows 0."""
    if t < 0:
        return units0(i)
    if i >= nopen:
        if t < birth(i):
            return 0.0
        if grow(i) < 0:
            return 0.0
    if glp()[grow(i)] <= date()[t + 1]:
        return 0.0
    p0 = units(i, t - 1)
    x = trade(i, t)
    u = p0 + x
    if p0 != 0.0 and ((x < 0 and p0 > 0) or (x > 0 and p0 < 0)):
        if abs(u) <= 1e-9 * (abs(p0) if abs(p0) > 1.0 else 1.0):
            return 0.0
    return u


def trade(i, t):
    if isdec()[t]:
        if i >= nopen and birth(i) == t:
            if grow(i) < 0:
                return 0.0
            g = (i - nopen) % G
            return xf(g, t) / pvc_u(i, t)
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1]:
            return units(i, t - 1) * (fct(gcls()[grow(i)], t) - 1.0)
        return 0.0
    s = fs(t)
    if s > 0:
        u = units(i, t - 1)
        if u > 0 and glp()[grow(i)] > date()[t + 1] and pvc_u(i, t) > 0:
            return -(s if s <= 1.0 else 1.0) * u
    return 0.0


# ---- the month before trades (loops over instruments)

def receipts(k, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0:
            g = grow(i)
            for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
                if ge_ccy()[e] == k:
                    s += (ge_ratio()[e] * u) * nk.t_R(tb, book(i), prow(i), e - gpk_lo()[g], t)
    return s


def mtm_pre(n, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0 and gnet()[grow(i)] == n:
            s += u * pvd_u(i, t)
    return s


def vsum_pre(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


def coll_open(n):
    s = 0.0
    for i in range(nopen):
        if gnet()[i] == n:
            s += units0(i) * nk.t_pvd(tb, 0, i, -1)
    return s / fxf()[csa_ccy()[n]]


def cash_open(k):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + coll_open(n)
    return (cash0 if k == REP else 0.0) + s


def cash_prev(k, t):
    return cash(k, t - 1) if t > 0 else cash_open(k)


def coll_prev(n, t):
    return coll(n, t - 1) if t > 0 else coll_open(n)


def cash_pre(k, t):
    return cash_prev(k, t) * acc()[t * C + k] + receipts(k, t) - pay()[t * C + k]


def coll_pre(n, t):
    return coll_prev(n, t) * acc()[t * C + csa_rate()[n]]


def vm_pre(n, t):
    return mtm_pre(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]] - coll_pre(n, t)


def cash_call(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm_pre(n, t)
    return cash_pre(k, t) + s


def liq_pre(t):
    tot = cash_call(REP, t)
    for k in range(C):
        if k != REP:
            x = cash_call(k, t) * fxf()[(t + 1) * C + k]
            if x > 0:
                tot += x * (1.0 - fx_cost)
            else:
                tot += x * (1.0 + fx_cost)
    return tot


def value_pre(t):
    s = 0.0
    for k in range(C):
        s += cash_pre(k, t) * fxf()[(t + 1) * C + k]
    for n in range(NS):
        s -= coll_pre(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s + vsum_pre(t)


def floor(t):
    x = operating_cash * value_pre(t)
    return x if x > min_cash else min_cash


def need(t):
    return floor(t) - liq_pre(t)


# ---- the decision (fixed proportions; fixedprop2.rebalance)

def hcls(g, t):
    """Value held of class g that can trade (cash instruments held long, not matured)."""
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t)
    return s


def hsv(g, t):
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t) * ghs()[grow(i)]
    return s


def lvs(g, t):
    s = 0.0
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            s += units(i, t - 1) * pvc_u(i, t) * ((glp()[grow(i)] - date()[t + 1]) / DPM)
    return s


def at(g, t):
    for i in range(NU):
        if units(i, t - 1) > 0 and gcash()[grow(i)] and glp()[grow(i)] > date()[t + 1] \
                and gcls()[grow(i)] == g:
            v = units(i, t - 1) * pvc_u(i, t)
            if abs((glp()[grow(i)] - date()[t + 1]) / DPM - tau(g)) <= tol and v > 0:
                return 1
    return 0


def hsum(t):
    return ((hcls(0, t) + hcls(1, t)) + (hcls(2, t) + hcls(3, t))) + \
        ((hcls(4, t) + hcls(5, t)) + (hcls(6, t) + hcls(7, t))) + hcls(8, t)


def w(g):
    return hcls(g, dmon()[0]) / hsum(dmon()[0])


def tau(g):
    h = hcls(g, dmon()[0])
    return lvs(g, dmon()[0]) / h if h > 0 else 0.0


def hsbar(g, t):
    h = hcls(g, t)
    return hsv(g, t) / h if h > 0 else 0.0


def newc(g, t):
    """The eligible candidate of class g whose life is nearest the class's wanted tenor."""
    j = dec()[t]
    best = -1
    dmin = 0.0
    for kk in range(cand_lo()[j], cand_lo()[j + 1]):
        gr = roff()[1 + j] + cand()[kk]
        if gcls()[gr] == g:
            d = abs((glp()[gr] - date()[t + 1]) / DPM - tau(g))
            if best < 0 or d < dmin:
                best = kk - cand_lo()[j]
                dmin = d
    return best


def xit(g, it, t):
    return w(g) * (hsum(t) + xx(it, t)) - hcls(g, t)


def buyit(g, it, t):
    return xit(g, it, t) > 0 and not at(g, t) and newc(g, t) >= 0


def hsk(g, it, t):
    if buyit(g, it, t):
        j = dec()[t]
        return ghs()[roff()[1 + j] + cand()[cand_lo()[j] + newc(g, t)]]
    return hsbar(g, t)


def xx(it, t):
    """The net purchase after costs, iterated (it = 0 .. 4)."""
    if it == 0:
        return liq_pre(t) - floor(t)
    s = 0.0
    for g in range(G):
        s += hsk(g, it - 1, t) * abs(xit(g, it - 1, t))
    return liq_pre(t) - floor(t) - s - fx_cost * abs(xx(it - 1, t))


def xf(g, t):
    x = xit(g, 4, t)
    cap = -hcls(g, t)
    return cap if x < cap else x


def buy(g, t):
    return xf(g, t) > 0 and not at(g, t) and newc(g, t) >= 0


def newsel(g, t):
    return newc(g, t) if buy(g, t) else -1


def fct(g, t):
    h = hcls(g, t)
    if h > 0 and not buy(g, t):
        return 1.0 + xf(g, t) / h
    return 1.0


# ---- funding (pro rata)

def fnet(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t - 1)
        if u > 0 and glp()[grow(i)] > date()[t + 1] and pvc_u(i, t) > 0:
            s += u * pvc_u(i, t) * (1.0 - ghs()[grow(i)])
    return s


def fs(t):
    if isdec()[t]:
        return 0.0
    nd = need(t)
    if nd > 0:
        nt = fnet(t)
        return nd * (1.0 + fx_cost) / nt if nt > 0 else 0.0
    return 0.0


# ---- trade cash and closing

def cost(t):
    if not isdec()[t] and fs(t) <= 0:
        return 0.0
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x != 0.0:
            s += abs(x * pvc_u(i, t)) * ghs()[grow(i)]
    return s


def tcash(k, t):
    if not isdec()[t] and fs(t) <= 0:
        return 0.0
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x != 0.0:
            g = grow(i)
            for e in range(gpk_lo()[g], gpk_lo()[g + 1]):
                if ge_der()[e]:
                    lc = ge_ccy()[e]
                    d = gdc()[g] if gdc()[g] >= 0 else lc
                    if d == k:
                        s -= x * ge_ratio()[e] * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[g], t) \
                            * fxf()[(t + 1) * C + lc] / fxf()[(t + 1) * C + d]
                elif ge_ccy()[e] == k:
                    s -= (ge_ratio()[e] * x) * nk.t_lv(tb, book(i), prow(i), e - gpk_lo()[g], t)
    if k == REP:
        s -= cost(t)
    return s


def mtm_post(n, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0 and gnet()[grow(i)] == n:
            s += u * pvd_u(i, t)
    return s


def mv(t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0:
            s += u * pv_u(i, t)
    return s


def coll(n, t):
    return mtm_post(n, t) / fxf()[(t + 1) * C + csa_ccy()[n]]


def vm(n, t):
    return coll(n, t) - coll_pre(n, t)


def pre_sweep(k, t):
    s = 0.0
    for n in range(NS):
        if csa_ccy()[n] == k:
            s = s + vm(n, t)
    return cash_pre(k, t) + tcash(k, t) + s


def sweep(k, t):
    if not sweep_on:
        return 0.0
    if k == REP:
        s = 0.0
        for j in range(C):
            if j != REP and pre_sweep(j, t) != 0.0:
                usd = pre_sweep(j, t) * fxf()[(t + 1) * C + j]
                s = s + (usd - abs(usd) * fx_cost)
        return s
    if pre_sweep(k, t) != 0.0:
        return -pre_sweep(k, t)
    return 0.0


def cash(k, t):
    return pre_sweep(k, t) + sweep(k, t)


def cash_rep(t):
    s = 0.0
    for k in range(C):
        s += cash(k, t) * fxf()[(t + 1) * C + k]
    return s


def collf(t):
    s = 0.0
    for n in range(NS):
        s += coll(n, t) * fxf()[(t + 1) * C + csa_ccy()[n]]
    return s


def value(t):
    return cash_rep(t) + mv(t) - collf(t)


# ---- outputs read after a run (same names as form K's detail Cells)

def value_i(i, t):
    return units(i, t) * pv_u(i, t) if units(i, t) != 0.0 else 0.0


def trade_i(i, t):
    return trade(i, t)


def class_value(g, t):
    s = 0.0
    for i in range(NU):
        u = units(i, t)
        if u != 0.0 and gcls()[grow(i)] == g:
            s += u * pv_u(i, t)
    return s


def sold(t):
    s = 0.0
    for i in range(NU):
        x = trade(i, t)
        if x < 0:
            s -= x * pvc_u(i, t)
    return s


def buy_x(g, t):
    return xf(g, t)

# ---- data arrays: a zero-argument Cell per array Reference (``<name>_a``).  The compiled model
# holds the array per item as a typed memoryview and reads elements natively; a subscripted
# array Reference would be a Python subscript returning a numpy scalar.

def acc():
    return acc_a


def pay():
    return pay_a


def fxf():
    return fxf_a


def isdec():
    return isdec_a


def csa_ccy():
    return csa_ccy_a


def csa_rate():
    return csa_rate_a


def wopen():
    return wopen_a


def dmon():
    return dmon_a


def dec():
    return dec_a


def cand_lo():
    return cand_lo_a


def cand():
    return cand_a


def roff():
    return roff_a


def gcls():
    return gcls_a


def ghs():
    return ghs_a


def glp():
    return glp_a


def gcash():
    return gcash_a


def gdc():
    return gdc_a


def gnet():
    return gnet_a


def gpk_lo():
    return gpk_lo_a


def ge_ratio():
    return ge_ratio_a


def ge_ccy():
    return ge_ccy_a


def ge_der():
    return ge_der_a


def date():
    return date_a
```
