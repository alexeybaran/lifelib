# Native execution of the ALM model: analysis and staged plan

> **Revision 2 (2026-12-09), after independent review.** The review
> (`reviews/CRITIQUE-native-plan.md`, 16 findings, dispositions there) found two errors of fact
> that the first version depended on; I checked both against the generated code and the
> callgrind tree before changing the plan.
> 1. The largest Python cost left in DV01 is a Python lock taken on every cache miss in a locked
>    Space (317 sites), not the arithmetic in `market.py`. The fix is in the compiler, not the model.
> 2. A compiled model has no invalidation: nothing clears a cache when a Reference changes. The
>    only reset is a new ItemSpace item. Every stateful Space therefore gets a new item per run.
>
> **Rule for kernels (owner direction).** Kernels are used for asset parts where they are
> clearly faster than modelx calculations, measured side by side; calls to them are native.
> Parts where they are not clearly faster stay as modelx Cells in the DV01 pattern. Stage 1
> measures both forms on the real kernel (section B3a).
>
> Every stage 1 to 8 time is still inferred, not measured.

| | |
|---|---|
| Question | DV01 SEC already runs as compiled modelx Cells with no Python in its projection. How do the other ALM elements join it, as compiled modelx Cells that call kernels natively? |
| Date | 2026-12-09 |
| Status | Analysis and plan. Nothing committed. All code read-only. Test samples live in `/root/alm_build/m2/native-analysis/` (called `NA/` below). |
| Machine | Linux container, 4 cores. Python `/root/.venv-alm/bin/python` (3.13, GIL). Timings under `/home/user/alm_build/quiet-run`, pinned to core 3 (`taskset -c 3`). |
| Compiler | modelx-cython `claude/lifelib-asset-alm-library-s3l80l` = `9599e52`, the editable install in the venv, for DV01. Toy samples use `alm/m2-platform` = `52ed2a8` (worktree `/home/user/alm_build/m2-mxcy`) with modelx `/home/user/alm_build/m2-modelx`. |

Labels used:
- **[measured]**: a command and its output, or a cited record.
- **[read]**: read from source or generated code at the cited line.
- **[inferred]**: derived from measured parts, not built.
- **[unverified]**: not established here.

---

## Part A. How DV01 SEC executes natively

### A1. Model structure

Source: `lifelib/lifelib/libraries/uslib/products/fixed_deferred_annuity/dv01_sec/` (lifelib branch `claude/lifelib-asset-alm-library-s3l80l`, HEAD `3e07d4fd`). `build_model` is at `model.py:186`. All of it is ordinary modelx: `new_space_from_module`, copied Spaces, ItemSpace formulas, `set_collect`.

| Space | Parameters | Role | Source |
|---|---|---|---|
| Data | — | Copied from MYGA_US_SEC, plus `shock_key_months` and `book_projection_end` | `model.py:197` |
| ESG | — | G2++ copy, plus `P_t_T_path` | `model.py` |
| Market | `[as_of_month, scen_id, shock]` | Curve context: `price`, `rate`, `shock_weight` | `model.py:203`, `market.py` |
| Actual | `[idx, scen_id]` | Per-policy history projection to the valuation months | `model.py:207` |
| Valuation | `[valuation_month, idx, scen_id, shock]` | Per-policy projection from a valuation month, under a shock. Dynamic Reference `act` | `model.py:209-211` |
| Outer | — | dv01/cs01 by month, sums over Valuation | `model.py:222` |

The dynamic Reference is set in the ItemSpace formula `_valuation_point` (`model.py:110-119`):
- direct route: `{'refs': {'act': Actual[idx, scen_id]}}`;
- collect route (`collect_history` true): `Actual.collect(scen_id).individual[idx]`.

`set_collect` is declared on both Spaces (`model.py:217-220`):
- Valuation outputs the sums of `pv` and `cf`;
- Actual outputs the individual openings.

### A2. How it is compiled

`compiled.py`:
- `spec()` (`compiled.py:39-72`) sets `cells_param_size` for each Space:
  - Actual and Valuation take their sizes from the SEC spec; `t` goes to 1322.
  - ESG: 1801 (`compiled.py:55-59`).
  - Market `rate`: `max_dense_entries = tenor_count * policy_months` (`compiled.py:65`; 73,322 for 61 × 1202).
  - Outer: `key` up to 2147483647 (`compiled.py:72`).
- `build()` (`compiled.py:85-94`) exports with `locked_spaces=['ESG', 'Market', 'Data', 'Actual']`. It then runs `modelx_cython.cli.entry_point_main` as `model --sample sample.py --spec spec.py`, with `sys.setrecursionlimit(20_000)` and `threading.stack_size(268_435_455)` (`compiled.py:31-35`).
- `sample.py` runs Outer dv01/cs01 for months −1, 11 and 23, with deletes, and then the collect route.

Build command [measured]:
```
NA/build_dv01.py  ->  compiled.build('NA/dv01-9599')
build seconds 757.9066168929994        (NA/build_dv01-9599.log)
```

What modelx-cython generates [read, `NA/dv01-9599/model_cy/_mx_classes.py`]:
- One `cdef class` per Space, with typed `cpdef` Cells, `_f_` formula functions, and `_mx_dense_formula_N` inline functions behind an `_mx_exact_receiver` fast path.
- Dense caches inline in the object: for example `_has_cashflow_at_offset: short[1323]` and `_v_cashflow_at_offset: double[1323]` (lines 10693 and 11021).
- Typed References to locked Spaces: `cdef public _c_Data data`, `_c_ESG`, `_c_Market Market`. `act` stays `object`.
- Typed held arrays `_mx_ta_0.._mx_ta_7`: Data arrays bound once per item as const memoryviews.
- Pinned held items for locked Market results (`_mx_pin_held_item_0`, `_mx_pinned_hit__c_Market_rate`).
- Openings read through `read_individual(self.act, k, 'name', month, True, False)`.
- A native collect plan. Valuation's `_mx_collect_hook` (line 14364; line 10388 is Actual's hook with 11 individual outputs) builds `NativeCollect(..., (('pv', None, 0), ('cf', keys, 0)), workers, _native_result)` and gathers through `_mx_gather__c_Valuation`. Items are reused from a spare and released after gathering.

Compiler line [read, `git log` in `/home/user/modelx-cython`]:
- Upstream main `d22426f`.
- Then 37 "fast-sec" commits: typed entries and dense caches; `e33041d` adds a CI SEC lane; Collect `ee64499`; native collect storage `49f4292`.
- Then fixes up to `9599e52`.
- The PLAT-1 line (`8ce5e4c` … `af2cbe3`, report `13f065a`), plus `2bcf366` Component and `52ed2a8`, sits on `alm/m2-platform` only.
- The toolkit's "native frame" commits (`30be1d4`, `c6746e0`, `0c061d7`, `9f79bf9`, `3c87c9b`, `fff5558`) are on no branch. They worked on the toolkit's own DV01 (ScenarioInputs), not on this model.

**The "fully native DV01 SEC" is this lifelib model compiled with the `9599e52` line.**

Correctness [measured]:
```
run_dv01_sec.py --run NA/dv01-9599 --workers 1
  dv01_total 1213.0078861005604   cs01_total 1532.7233241098002   (NA/dv01_runner_w1.json)
```
- DV01 is bit-equal to the test constant (`lifelib/libraries/uslib/tests/test_fixed_deferred_annuity_us_sec_dv01.py`: 1213.0078861005604).
- CS01 differs by 2.3e-10 absolute (test tolerance rtol 1e-10).
- The collect route gives the same totals (`NA/dv01_runner_collect_w1.json`).

Time per run [measured, `quiet-run sh NA/time_dv01.sh`, fresh process each round, 1 worker, core 3]:

| Book | Direct (`pooled_report`) | Collect (`collect_report`) | File |
|---|---|---|---|
| 14 shipped policies, 5 rounds | 0.44–0.54 s, median 0.49 | 0.21–0.23 s | `NA/dv01_time14.txt` |
| 7 twin policies | 0.25–0.27 s | 0.12–0.16 s | `NA/dv01_time7.txt` |
| 1,050 policies, 3 rounds | 22.0 / 22.35 / 22.63 s | 8.53 / 8.39 / 9.08 s | `NA/dv01_time1050.txt` |

The Ryzen figures in `dv01-sec.md` (direct 11.1 s, collect 9.85 s for 1,050) come from another machine and another interpreter (free-threaded 3.14t, GIL off; 3.12 s with 4 workers). That free-threaded configuration is the one documented as DV01's native run; it has not been rebuilt here (stage 0). The ratio of direct to collect is not reproduced here: direct is 2.6x slower on this machine.

Evaluation counts [measured, exported model, `NA/dv01_run.py py count`]:

| Book | Cell evaluations | Valuation | Market | Actual | ESG |
|---|---|---|---|---|---|
| 14 policies | 20.51 M | 20.24 M | 245 k | 16 k | 7.7 k |
| 7 twins | 11.35 M | 11.21 M | 123 k | 9 k | 7.1 k |

Top Cells: `claims` 1.15 M; `claim_pp`, `pols_decr` and `pols_if_at` about 0.92 M each; about 230 k for every other per-month Cell.

Time per Cell evaluation [inferred from the two rows above]:

| Route | ns per evaluation | How it is computed |
|---|---|---|
| collect, 1,050 policies | about 5.0 (marginal) | (8.53 − 0.15 s) / (1,050/7) blocks / 11.22 M evaluations per block |
| collect, 14 policies | about 11 | 0.22 s / 20.5 M, fixed costs included |
| direct, 1,050 policies | about 13 | Cause not established. The Python loop over `cashflow_at_offset` (`report.py:81`, about 3.8 M calls) explains about 0.4 s of the 13.5 s gap; a fresh 1.5 MB item per Valuation, against spare-item reuse on the collect route, is the untested alternative |

### A3. What is native and what touches Python

Admission [measured, `NA/admission.py` on `_mx_admission.json`]:
- 495 Cells, all `cython-cfunction`.
- In Valuation, 137 Cells are reached by the sample. Only 4 have object results: `market`, `projection_months` (dict), `point_indices` and `collect_outputs`.
- Actual's `market(t)` is an object with a dict cache, and its `.rate()` goes through Python once per month.
- Outer and ESG use hash and dict caches. They are outside the inner loop.

Callgrind [measured]:
- Region: `Valuation.liability_pv`; 7 twins, collect route; 273 items (`NA/cg_dv01_liability_pv.out`, summarised by `NA/cgsum.py`).
- Total: 818 M Ir.

| Shared object | Self Ir |
|---|---|
| model `.so` | 69.7 % |
| python3.13 | 18.5 % |
| libm | 5.3 % |
| libc | 2.3 % |
| numpy | 2.0 % |

About 2.2 M C-API calls go from the extension into python3.13. Where the Python share comes from [read: generated code and `NA/cg_dv01_tree.txt`; corrected in revision 2]:

| Source | Mechanism | Cost |
|---|---|---|
| Lock on every cache miss in a locked Space | `with self._mx_lock:` is a Python RLock (`_mx_classes.py:4663-4670` for `Market.rate`); 317 such sites (Actual 177, ESG 56, the rest Market) | `rlock_acquire` 82 k calls, 27.4 M Ir inclusive; with `method_get` 15.8 M, `meth_dealloc` 12.0 M and argument parsing, about 7 % of the region, roughly 40 % of the Python share |
| `isinstance(maturity_month, (int, np.integer))` (`market.py:5,56,59`) | `self.np.integer` attribute lookup kept in C | `_Py_module_getattro` 122 k calls; 103,594 from `Market_rate` |
| `unshocked().rate()` / `.base_price()` (`market.py:9,71`) | Python method call on another Market item | `PyObject_VectorcallMethod` 75 k calls, 51 M Ir |
| numpy scalar arithmetic in `ESG.P_t_T_path` (`float(x(i)[scen_id-1])`) | ufunc call and numpy scalar per element | numpy 2.0 % |
| Object powers and divisions in `market.py` | `PyNumber_Power` 4,176 calls; `PyNumber_TrueDivide` 27 k calls | 1.2 M Ir; small. (The first version misread an 83.8 M inclusive figure as this.) |

- Inclusive costs: `Market_rate` 16.4 %, `Market_price` 13.4 %, `ESG.P_t_T_path` 6.7 %.
- The Valuation projection itself is native. The pv loop is `_mx_dense_formula_16`. Pinned Market hits and typed held arrays read without Python.
- Actual is locked too, so it pays the lock on every miss; callgrind has not been run on Actual. Any Space shared by parallel workers must be locked, so it pays as well.

**The Python that remains in DV01 is the lock on locked-Space misses and the curve context (Market, ESG), not the projection.** The lock is a compiler matter (change c7 below).

### A4. Features DV01 relies on, and the constraints they impose

| Feature | What it gives | Constraint on the model |
|---|---|---|
| `cells_param_size` + dense caches | `double[N]` + `short[N]` per Cell inline; no hashing | Integer parameters with ranges declared in the spec. An undeclared range becomes the sampled max + 1 (seen in toy `Outer.solve`). Above `max_dense_entries` (default 65,536) a native hash store is used |
| `locked_spaces` | Typed References (`_c_Market Market`), pinned held items | Locked Spaces must not change after build. Every miss takes a Python lock (A3). A compiled model has **no invalidation**: setting a Reference is a plain attribute store (`_mx_sys.pxd:39-40`), no cache is cleared, and there is no clear method. The only reset is deleting or recreating an item |
| Typed held arrays | Data arrays as const memoryviews, bound once per item | Data must be numpy arrays of fixed dtype |
| Sample tracing | Result types for every Cell | Every Cell on the hot path must be called by the sample with representative types. An unsampled Cell stays `object`; the toy Trial Cells did |
| ItemSpace formula with `refs` | Dynamic Reference `act` per item | `act` is `object`; its reads go through `read_individual` |
| `set_collect` + native collect | Items computed, gathered natively and released; sums with no Python per value | Outputs are fixed names and keys; detail is `individual` |
| Pure formula bodies | Native code | No `isinstance` checks, object powers, or Python method calls on other items in hot Cells (the Market residue shows the cost) |

### A5. Transparency kept

- **Reading after a run.** On the direct route the Valuation items stay in the model. `v.net_cf(20)`, `v.av_pp(20)` and so on can be read after the run, from the compiled cache [measured, `NA/dv01_mem.py`]. On the collect route items are released after gathering (`_mx_release_root__c_Valuation`, `_mx_classes.py:16686`). Only the collected outputs remain.
- **Memory per item** [measured, `sys.getsizeof` on compiled items]:

  | Item | Bytes |
  |---|---|
  | Valuation | 1,525,440 |
  | Actual | 2,023,024 |
  | Market | 959,312 |

  These are fixed: inline caches sized by the declared ranges (Valuation has 85 dense, 68 scalar and 18 dict caches per `_mx_admission.json`; a dense cache is 1323 entries × 10 bytes, whether used or not). At 1,050 policies on the direct route that is about 1.6 GB of Valuation items per (month, shock) [inferred]. This is why the collect route exists.
- **Clearing.** A compiled model cannot be cleared (A4). Caches go only with their item. A Reference changed after a run leaves stale values silently, so the rule is a new item per run for every Space that holds run state. The PC1 retention window (`devnotes/alm/experiments/m2/pc1`, L11) works only on dict-cached Cells of the live and exported models.

---

## Part B. Each ALM element

Common measured facts. Toy kernel `NA/t1/kpkg/nak/bk.pyx` + `bk.pxd` (a `cdef class Book` with cpdef entries), compiled with `native_kernels: ['nak.bk']` (`aa2867b`). Timings in µs per month, min of 7 fresh imports, core 3.

| Toy case | N=100 compiled | N=100 exported | N=5000 dense | N=5000 hash |
|---|---|---|---|---|
| A: array Cells `units(t)` (object, dict cache) | 1.175 | 2.145 | 13.08 | 12.715 |
| B: Cells return kernel-owned row views | 0.82 | 1.816 | 12.772 | 12.467 |
| S: scalar Cells only, state owned by the kernel | **0.291** | 1.17 | **11.592** | 11.351 |
| `val_by_i(i, t)`: a Cell per instrument-month | 1.554 (15.5 ns per Cell) | 26.7 | 98.17 (19.6 ns per Cell) | 1509.8 (302 ns per Cell) |

- At N=5000 the kernel loops cost about 0.77 ns per element-operation. The model adds about 0.3 µs per month on top.
- Callgrind, S loop [measured, `NA/cg_S.out`]: 1.77 M Ir; kernel 76.7 %, model 15.2 %, python 6.6 %. Nearly all the Python is `_Py_dict_lookup` (2,231 calls) from `__Pyx_GetModuleGlobalName(_mx_km_0)` in the native_kernels identity guard, about 3 per month, plus a type test and INCREF/DECREF on `self.bk`.
- Callgrind, A loop [`NA/cg_A.out`]: 8.09 M Ir; python 31.8 %, numpy 15.8 %. Per month: about 4 `PyObject_GetBuffer`, 10 `PyLong_FromLong`, and dict operations.
- Smaller samples [measured]:

  | Sample | Compiled | Exported | Source |
  |---|---|---|---|
  | Memoryview element read `M.w(t)[i]` | 77.5 ns | 122 ns | `NA/t1/t45` |
  | Element through a kernel call | 8.8 ns | 39.6 ns | `NA/t1/t45` |
  | Cross-ItemSpace `Pol[i].cf(t)` | 101.9 ns | 228.4 ns | `NA/t1/t45` |
  | Collect of 50 policies × 600 months | 2.99 ms | 18.7 ms | `NA/t1/t6`, not under quiet-run |
  | `Asset.liab(t) = Pol.collect().sum.cf[t]` per month, compiled as `read_sum(...)` | 538 ns | 1,505 ns | `NA/t1/t6`, not under quiet-run |

- ItemSpace creation: about 87 µs compiled and 102 µs exported at N=100, mostly Book construction in Python. At N=5000 it is 2.7–3.5 ms (Book allocation).
- Retained blocks after a 600-month run: S 3; A 2,150.

Reference figures for the current M2 code. Records are in `devnotes/alm/experiments/m2/p1/`; L-numbers refer to `LEARNINGS.md`.
- f8 simple repeat on a path: 0.218 s, of which per month the rest is 128 µs and the kernels 142 µs, nearly all Python per cohort. The arithmetic is estimated at 15–25 µs per month [`f8/RECORD.md:163-182`].
- f10 Bermuda solve: 3.01 s; first trial 0.98 s [`f10/RECORD.md:8`].
- f2 compiled host: loop 1.41 / 0.80 s. Its Cell `S.kern(t)` calls the kernel through a Python Holder `H.B[k]` [`f2/RECORD.md:8,41`].
- x01: a native call per package 209 ns against 210 per cohort; a Cell per instrument-month about 290 ns compiled [L17].

Options are lettered as in the brief:
- (a) restructure the model;
- (b) a kernel with a `.pxd`, called from Cells;
- (c) a compiler or runtime change.

Size: S under 50 lines, M 50–400, L over 400.

### 1. Market and curve contexts

- **Today.** Two forms.
  - DV01: Market Cells `price(m)`, `rate(tenor, fwd)` on a locked ItemSpace; scalar float results; dense caches of 1202 and 73,322 entries.
  - ALM M2: `MarketContext` cdef class in `core/almcore/marketlib/context.pxd`, one per month (600), holding curve arrays and a per-day discount memo; built in Python (path-level work 0.50–0.65 s, f8).
- **Needed.**
  - Contexts reachable from Cells without Python.
  - For the ALM: the kernel takes a `MarketContext` held by a Market item, or Market Cells that return scalars.
- **Gaps.**
  - DV01 Market residue: 30 % inclusive of the region; Python per call (A3).
  - `MarketContext` objects as Cell results would be `object` with dict caches. Passing them to a native kernel needs a type test per call, which is cheap.
- **Options.**
  - (a) Remove `isinstance` and `np.integer` checks from `market.py`, or guard them by spec; write powers as `exp(log(x)*y)` or typed float powers; replace `unshocked().rate()` with a held reference to the unshocked item. Size S. Risk: bit-equality must be rechecked, because `**` and `exp(log)` can differ in the last bit. Keep `**` on typed doubles, which Cython compiles to `pow()`.
  - (b) Keep `MarketContext` as the kernel-side curve; the Market item holds it as a Reference built at item creation. Size S (it exists).
  - (c) Typed object results: let a Cell declare a cdef-class result type so its cache is a typed slot and calls need no type test. Size M, risk low. Not needed for stage 1.

### 2. Instrument valuation

- **Today.** `nlegkern` (`PBook`, `cohort_values`, `pkg_value`; `.pxd` exists) values held legs per day. The cost is 11.4 ns per live cash flow, with 32.6 live flows per held instrument-month [L33]. The simple policy repeat uses a per-path value table (f6/f8): 0.085 s of kernels against 0.78 s for the first fill.
- **Needed.** The valuation call per month from a compiled Cell into the kernel, with no Python. Values stay in kernel storage. Per-instrument values are not Cells unless asked for.
- **Gaps.**
  - No entry without arrays: the current entries take numpy arrays per call [L17].
  - The Holder indexing `self.B[k]` is Python.
- **Options.**
  - (b) A top-level cpdef function taking the book, `value_month(Book b, t)` (`native_kernels` lowers only top-level cpdef functions reached through a module Reference; a method call `self.bk.value_month(t)` would be a Python call), that writes into kernel-owned rows and returns the total as a double. This is the toy S pattern: 0.291 µs per month at N=100, 11.6 µs at N=5000, of which about 0.77 ns per element-op is kernel. Size M (wrap the existing `nstep` loops). Risk low, because the arithmetic is unchanged and can be bit-equal.
  - (a) A Cell per instrument-month (`val_by_i`): 15–20 ns per Cell dense but 30 MB per Cell at 5,000 × 600; 302 ns with a hash cache (the default `max_dense_entries` of 65,536 must be raised in the spec for a 5,000 × 600 Cell). Compared fairly in B3a.

### 3. Book state

- **Today.** Carry `qty {cohort: float64[n_d]}`, books, `cash[C]`, `coll[NS, C]`, decision state and strategy state (X1-SPEC §1–2). In M2, Python dicts per cohort (`m2/step.py`). In f2, `NBook`/`NAcc` cdef classes (`nstep.pxd`).
- **Needed.** State updated in month order by compiled Cells, with values readable after the run.
- **Gaps.**
  - Array-valued Cells (toy A) are `object` with dict caches. They pay buffer acquisition and boxing per call: 31.8 % Python. They retain 600 arrays per Cell (2,150 blocks), about 24 MB per Cell at 5,000 instruments.
  - Ordering: a kernel-owned state needs month t−1 written before month t is read. In the toy this is a statement call `traded(t-1)` in the Cell body.
- **Options.**
  - (b) Kernel-owned state (the `NBook` rows, `(T, n)`), with scalar Cells per month that call it (toy S). Ordering comes through the Cell precedents. Row views (toy B) are available on request. Size M. Risk: the kernel state is outside modelx's cache. Clearing a Cell does not undo a kernel write, so a recompute of month t must overwrite row t. Since a compiled model cannot be cleared (A4), the contract is a new item, and so a new kernel book, per run; the hazards are listed in B3a.
  - (c1) A dense array-valued Cell cache: a 2-D C buffer per Cell, `(T, n)`, returning a memoryview row. It gives modelx-visible arrays with no dict and no retention of objects. Size M–L, risk medium (new cache kind, sizes from spec, memory 24 MB per Cell at 5,000 × 600).

### 3a. Where per-instrument state lives: the two forms compared (revision 2)

Form C is the DV01 pattern: a handful of scalar Cells per instrument-month (`units(i,t)`, `value(i,t)`, `receipt(i,t)` ...), logic in formulas, the kernel called only for the arithmetic over an instrument's cash flows. Form K holds per-instrument rows inside the kernel and exposes monthly aggregates as Cells.

| | Form C (Cells per instrument-month) | Form K (kernel-owned rows) |
|---|---|---|
| What is a formula | Every per-instrument quantity, with precedents | Monthly aggregates only; per-instrument figures are reads of kernel memory with no formula behind them |
| First run, cost added to 372 ns of valuation arithmetic per instrument-month | 5 Cells × 15–20 ns = 75–100 ns, +20–30 % [inferred from toy] | about 0 |
| 100 instruments, 600 months | about 5 ms per run [inferred] | about 0.2 ms [toy] |
| 5,000 instruments, repeat on a path (valuation is a table look-up) | about 0.26 s [inferred: 5,000 × 600 × 5 × 17 ns] | 0.01–0.02 s [inferred] |
| Memory at 5,000 × 600 | 30 MB per Cell, inline in each item | 24 MB per array, once |
| Books that grow (24–30 k rows, L21) | Ranges declared at build time must cover the maximum | Kernel container must grow; new code |
| Reset between runs | New item | New item and new book; hazards below |

Hazards specific to form K, each needing a test before it is adopted:
- a copied Space or copied Reference shares one mutable book (copying Spaces is the owner's assembly method);
- export and pickle rebuild the book empty;
- rows of months not recomputed stay readable and stale; a detail Cell that reads rows without calling the writer returns them silently;
- appends (new cohorts, lots) are not idempotent after an exception or a recompute inside a month;
- mutable state hidden in the kernels: the `NBook.cur` cursor (`nstep.pyx:145-156`) and the `MarketContext` memo (`context.pxd:34-35,48-49`) race when shared across Trial items or collect workers, and out-of-order month reads reset the cursor;
- kernel reads of market data are invisible to modelx dependencies.

The toy behind the form K numbers is one book of fixed size with one double per element. The real kernel has a cohort registry that grows at decisions and reinvestment months (about 9 cohorts per month, merges), `bind(NBook, double[::1])` taking an array per call, and accumulators by currency and netting set. A dense `(T, n)` store assumes fixed n; a container with a dynamic row count is new kernel code, probably size L, not a wrapper.

**Decision rule (owner direction, 2026-12-09).** "Kernels for assets should be used, if they are clearly faster than modelx calcs. Calls to kernels should be native." So each asset part (valuation, book update, receipts and margin, funding, simple decisions) is measured in both forms in stage 1 and 2, and the kernel form is adopted for a part where it is clearly faster in the side-by-side measurement; otherwise the part stays as modelx Cells. Every kernel call is a native call from a compiled Cell (top-level cpdef function through `native_kernels`), verified by the call counts. A kernel that holds state must still pass the hazard tests above; where one fails, the fix or the limit is stated with the measurement.

### 4. Receipts, margin and netting

- **Today.** Computed in `nstep` / `nlegkern` per cohort with a Python entry (f8 kernels 142 µs per month).
- **Needed and options.** Same as element 2: (b) cpdef entries `receipts_month(t)` and `margin_month(t)` returning doubles, with netting per counterparty inside the kernel (`coll[NS, C]`). Size M, risk low.

### 5. Funding

- **Today.** Fixed-proportions funding (f4/f8): 0.023 s per repeat for 60 funding months; 0.2–0.25 ms per funding month in Bermuda trials near the edge (f8 §4).
- **Needed.** A month Cell `fund(t)` that decides the funding amount from `cash(t)` and the proportions, then calls a kernel sell or buy.
- **Gap.** None in principle. It is scalar logic plus a kernel call.
- **Options.**
  - (a) Scalar Cells for the amount.
  - (b) A cpdef `rebalance(t, amount)` (toy: `rebalance` writes row t = row t−1 + amount·w/p). Size S–M.

### 6. Decisions: simple, rule, optimiser

- **Today.** 49 decision months.
  - Simple and rule policies are Python (decisions 0.030 s per repeat, f8).
  - The optimiser uses HiGHS through `m2opt`; its basis cannot be pickled (X1-SPEC).
- **Needed.** A decision Cell `trades(t)` at decision months. It reads state from kernel-owned rows and writes trades into the kernel.
- **Gaps.**
  - The optimiser is a Python library. It cannot be native and need not be: 49 calls.
  - Rule logic with candidate sets is object-heavy.
- **Options.**
  - (a) Keep decisions in their own Cell [L11, L20]. Inside, Python is allowed at 49 months. The month Cells around it stay native. The boundary is one Python call per decision month (about 100 ns of call cost plus the policy's own time).
  - (b) The simple policy's arithmetic (fixed proportions with top-up) can be a cpdef entry. Size S.
  - Optimiser and rule policies stay Python by design; their cost is reported as the policy's own [PLAN-M2 T-2 part 1].

### 7. Liabilities (DV01 SEC as the liability side)

- **Today.**
  - DV01 SEC runs natively (Part A).
  - The ALM link in M2 uses liability cash flows as arrays passed to the step.
- **Needed.** Asset-side month Cells read the liability cash flow of month t natively.
- **What exists.**
  - The collect route gives sums with no Python per value.
  - The toy t6 `Asset.liab(t) = Pol.collect().sum.cf[t]` compiles to `read_sum(self.Pol.collect(), 0, 'cf', t, True, True)`: 538 ns per month compiled [measured, `NA/t1/t6`].
  - The collect itself: 2.99 ms for 50 policies × 600 months.
- **Gaps.**
  - `read_sum` goes through a Python-level collect object per call (538 ns). That is acceptable at 600 months (0.3 ms per run). A native typed read of the collected array would be about 10 ns [inferred].
  - Cross-ItemSpace calls `Pol[i].cf(t)` are Python: 101.9 ns.
- **Further gaps found in review.**
  - Actual's collect outputs only openings at months 0, 12 and 24 (`model.py:54-69,208`); a 600-month cash-flow output means changing DV01's `set_collect`.
  - Actual's `market(t)` is one Market item per month, 0.96 MB each: about 575 MB per path at 600 months.
  - Two market sources: DV01 uses a G2++ ESG, the ALM uses `MarketContext` from Milestone I captures. One source for both sides has to be chosen (element 11).
  - M2's liabilities are captured one-way arrays (`m2/pathdata.py:143`), so there is no existing reference for a linked run.
  - A pre-collected sum cannot express liabilities that react to the assets (crediting from asset yield); that needs month-by-month coupling.
- **Options.**
  - (a) Liability sums through `set_collect` on Actual (or on a Projection Space), read by the asset side. Size S. One-way only.
  - (c3) Native calls into `Space[key].cell()`, extending pinned held items to non-locked ItemSpaces. Size M, risk medium (item lifetime, invalidation).

### 8. Outputs and detail on request

- **Today.** Aggregated reducer, 0.001 s (f8). Detail through M2 output functions.
- **Needed.**
  - Aggregates by default: scalar month Cells `total_value(t)`, `cash(t)`, `receipts(t)`.
  - Detail on request: per-instrument values for months asked for.
- **Options.**
  - (a) Aggregate scalar Cells with dense caches cost 4.8 KB per Cell over 600 months.
  - (b) Detail Cells `value_of(i, t)` read kernel storage. A Cell evaluated only when asked costs 15–20 ns dense and 302 ns hash per value. It allocates only if declared dense; hash grows with use.
  - (c4) Heap-sized dense caches per ItemSpace, sized from bound sizes, so that a detail Cell's 5,000 × 600 cache is allocated only when first used. Size M, risk medium.

### 9. Paths and trials (Bermuda) as ItemSpaces

- **Today.** The f10 solve driver runs trials in Python over the table host: 3.01 s, of which the first trial is 0.98 s.
- **Needed.** `Trial[b]` ItemSpaces, each owning its kernel book (formula creates `nk.Book(n, 600)`, Reference `cash0 = b`). An `Outer.terminal(b)` reads `Trial[b].cash(599)`. The solver drives `b`.
- **Measured.**
  - Trial[b] run in order: 0.439 µs per month at N=100, item creation included.
  - Item creation: 87 µs (N=100) and 2.7–3.5 ms (N=5000).
  - `Trial[b].cash(599)` is a Python call (about 100 ns per trial, negligible).
- **Gaps.**
  - Trial Cells not called by the sample stay `object`. The sample must run every Trial Cell.
  - The `b` values are floats and cannot be dense keys. Use an integer trial index with `b` in a table, or a hash.
  - Each trial is a new item, so no clearing is needed between trials. This answers the L28 problem of silent reuse.
- **Option.** (a) as above. The solver stays Python (8 calls).

### 10. Memory over 600 months

| Holder | Size | Source |
|---|---|---|
| Scalar dense month Cell | 601 × 10 B = 6 KB | [inferred from the cache layout] |
| Kernel-owned `(T, n)` float64 at 600 × 5,000 | 24 MB per array | [inferred] |
| Array Cell with dict cache | 600 arrays + dict, 24 MB at n = 5,000, 2,150 retained blocks | [measured at N=100] |
| Dense `val_by_i` at 5,000 × 600 | 30 MB per Cell, inline in the item | [arithmetic: 5,000 × 600 × 10 B] |
| f8 process RSS | 662 MB, of which table 53 MB | [f8/RECORD.md] |
| DV01 Valuation item | 1.5 MB fixed | [measured] |

- PC1 windows work on dict caches only.
- For kernel-owned rows, a window is a kernel option: keep K rows and recompute from the nearest kept row. It is not needed at 24 MB.
- (c4) matters for DV01-sized items: fixed 1.5 MB each, whether used or not.

### 11–18. Elements missing from the first version (revision 2)

| # | Element | Today | Gap | Option |
|---|---|---|---|---|
| 11 | Single market source for assets and liabilities | G2++ ESG in DV01; `MarketContext` from captures in the ALM | Two curve sources | Decide in stage 1: Market Space Cells feed both, with `MarketContext` built from them, or the reverse |
| 12 | Haircuts with holding-period clocks | f2 compiled host falls back to Python (`f2/RECORD.md:46`); used in Bermuda trials | Python in the monthly loop | Scalar Cells per position (form C) or a kernel function |
| 13 | Encumbrance | In the step | Not placed | As 12 |
| 14 | FX: valuation, sweep, trade FX (X1-SPEC:174-177) | In the step | Not placed | Scalar Cells per currency per month |
| 15 | Priority funding sale over lots | Element 5 covers pro rata only | Ordered sale | Kernel function over lots; scalar result Cells |
| 16 | Decision tables (`dectab`, 166–181 MB per path) | Python object per path | Where it lives; sharing across trials needs a locked Space, which pays the lock | Path-level item held by Reference; built once per path |
| 17 | Variable book size | Ranges declared at build time | A book that outgrows the range | `require_declared_ranges` with a stated maximum; `bind` to compile small and run large |
| 18 | Derivatives margin; liabilities reacting to assets | One line; absent | Not designed | Margin as element 4; reacting liabilities out of scope until the one-way link works, and stated as such |

### Compiler changes, summary

| Id | Change | Mechanism | Size | Risk | Needed by stage |
|---|---|---|---|---|---|
| c2 | Cache the `native_kernels` guard module in a C global | Replace `__Pyx_GetModuleGlobalName(_mx_km_0)` per call with a module-level `cdef object` set at import; or compare a C pointer | about 20 lines | low | 1 (removes the 6.6 % Python of the S loop) |
| c5 | Typed kernel Reference | Spec key giving a Reference's cdef type (for example `bk: nak.bk.Book`), so calls skip the type test and INCREF/DECREF | S–M | low | 1 (optional) |
| c4 | Heap-sized dense caches | Size from bound sizes; allocate on first use. Adds an indirection on every read, so opt-in per Cell | M | medium | 6 for detail; DV01 memory |
| c6 | Native calls to cpdef methods on a typed Reference | Only if kernels are to be written as methods; needs c5 | M | medium | not planned; kernels are top-level functions |
| c7 | Lock on locked-Space misses | A C-level lock, or none when the model is built single-threaded | S–M | medium (thread safety) | 0b |
| c8 | Sample coverage of decision and optimiser Cells; recursion limit and thread stack for 600-month chains | Checks at build | S | low | 2, 4 |

- c2 removes only part of the toy's 6.6 % Python: `cg_S.out` also shows 2,406 `PyErr_Occurred` and 639 eval-frame calls.
- Dropped from the list: c1 (array-valued Cell cache) and c3 (native cross-ItemSpace calls). Neither is required, and c1 cannot be inline (the toy's item is already 60 MB).
- To verify before adding `(i, t)` caches beside DV01's `(t, 8)`: `spec_sec.py` records a one-inner-width rule for 2-D caches.

---

## Part C. Staged plan

Rules for every stage:
- Each stage adds one element to the stage before it.
- Proving tests:
  - bit-equal to the M2 reference (`m2/step.py` plain-Python step, or the f2/f8 hosts) on the same path, instruments and trades;
  - ns or µs per unit, under quiet-run on core 3, 5 processes;
  - no Python in the hot path, verified by callgrind on the monthly loop region at 100 instruments. Pass: zero calls per month to `PyObject_Call*`, `PyNumber_*`, `PyFloat_FromDouble`, `PyLong_From*`, `_PyEval_EvalFrameDefault` and lock functions, and the count does not grow with the number of instruments. (A percentage passes at 5,000 instruments with Python in every month and fails at 100 for one fixed call.) Bit-equality is checked in ordinary runs, never under valgrind, which changes floating-point results;
  - free-threaded gate: the stage also builds and runs on 3.14t with 1 and 4 workers; every kernel carries the `freethreading_compatible` directive;
  - a new item per run for every Space holding run state (A4);
  - transparency: after the run, the month Cells and the kernel rows are read and match the reference.
- Build practice: DV01 is built once and reused (stage 0a); parallel builds (626 → 260 s measured in PLAT-1); `bind` to compile small and run large; ranges declared with `require_declared_ranges`. `--incremental` has an open reuse defect and is not relied on. Prebuilt binaries are not possible as things stand: compiled sizes depend on the book, `native_kernels` ties the model to the kernel's `.pxd`, and the build stamp includes the interpreter; kernel wheels with a versioned `.pxd` are the part that can ship prebuilt.

### Stage 0: DV01 SEC native baseline (exists)

| | |
|---|---|
| Added | Nothing. Build with `compiled.build` on `9599e52` |
| Native | Valuation and Actual projection; collect |
| Not native | Lock on locked-Space misses and Market/ESG residue (A3), Python driver of the direct route |
| Still to do | Rebuild and time on free-threaded 3.14t with 1 and 4 workers (the documented native configuration); callgrind on Actual |
| Proof | `NA/dv01_runner_w1.json` bit-equal DV01; 5 ns per Cell evaluation marginal on collect at 1,050 policies |

### Stage 0a: a stripped-down DV01 SEC for asset prototyping (owner direction, 2026-12-09)

| | |
|---|---|
| Added | A small configuration of the same model: few policies (the 7 twin policies or the 14 shipped ones), one scenario, and only the shocks and valuation months the asset side reads (base only where no sensitivity is asked for). Same Spaces and formulas; only the book, the shock list, the valuation months and the declared ranges in the spec change |
| Purpose | Liabilities must not dominate run time or build time while the asset elements are prototyped. Measured today: 14 policies 0.21 to 0.23 s (collect), 7 policies 0.12 to 0.16 s, against 8.4 to 9.1 s for 1,050; build 758 s |
| To measure | Run time and build time of the small configuration; how far smaller declared ranges and fewer sampled routes cut the build; whether the compiled liability package can be built once and reused unchanged while the asset Spaces are rebuilt (separate packages), so that an asset edit does not pay the liability build |
| Simplify the model itself (owner direction, 2026-12-09) | Beyond a smaller book, cut the model to shorten compilation. Observed in the existing build (`NA/dv01-9599`): 757.9 s total; the generated `_mx_classes.c` is one translation unit of 547,249 lines compiled with `-O3 -g`, and annotation HTML is produced on every build. The split between tracing/sampling, Cython and the C compiler was not recorded and is the first thing to measure. Levers, in the order to try: (a) build settings only, no model change: annotation off, no `-g`, `-O1` for prototyping builds (results must stay bit-equal or the difference be stated); (b) drop Spaces and Cells the asset work never reads (report Cells, unused shock Spaces, the second product variant if any), which shrinks the generated C in proportion; (c) fewer sampled routes and smaller declared ranges; (d) split the generated classes across translation units so they compile in parallel and an edit recompiles one unit (compiler change, only if a to c are not enough). Each lever is reported as seconds saved and what was given up |
| Proof | The small configuration's results equal the full model's for the same policies, months and shocks, for every Cell that is kept |
| Target | Liability side under 0.05 s per run and not rebuilt on an asset edit; prototyping build of the liability side under 60 s [both to be confirmed] |

**Stage 0a result (2026-12-09, record `experiments/m2/s0a/RECORD.md`).** Prototyping build 52.8 s (from 757.9 s): newer compiler defaults 401.9 s, valuation month −1 only and small spec 330.0 s, one parallel shock 267.5 s, gcc `-O0` 162.1 s, clang `-O0` 85.1 s, the cut-down model `dv01_sec_lite` (495 → 243 Cells, no Actual, no report) 52.8 s. Run 0.041 s on 7 policies and 0.055 s on 14 at clang `-O0`; 0.022–0.032 s with optimised code. An asset package builds against the compiled liability in about 4 s and the liability files are unchanged. All builds bit-equal on the outputs kept. The lock costs 1–3 % of instructions in the small run (6 % with the `with` overhead); wall time within noise, so stage 0b is low priority. Next lever on build time is the translation step (31.7 s of the 52.8 s).

### Stage 0b: the lock on locked-Space misses (compiler change c7)

| | |
|---|---|
| Added | Nothing in the model. Stage 0a first measures what the lock costs (run with and without locked Spaces, single-threaded). If material, c7: a C-level lock, or none in a single-threaded build |
| Proof | DV01/CS01 bit-equal; zero `rlock_acquire` in the region; results equal with 4 workers on 3.14t |
| Dropped | The model-side rewrite of `market.py` powers proposed in the first version: it targeted 1.2 M Ir, not 83.8 M. Removing the `np.integer` lookups and the `unshocked()` method calls stays as an optional model-side clean-up |

### Stage 1: book and valuation as compiled Cells, in both forms (assets only, no decisions)

| | |
|---|---|
| Added | A Space with Reference `nk` (the kernel module), a new item per run. Form C: per-instrument-month scalar Cells calling the kernel for cash-flow arithmetic. Form K: month Cells `value(t)`, `receipts(t)`, `margin(t)`, `cash(t)`, each one call of a top-level cpdef function taking the book |
| Also decided here | The single market source (element 11); captured liability arrays stay as the liability input until stage 3 |
| Kernel | Top-level cpdef functions with a `.pxd`. Form K needs a row store for cohorts and new rows; if the real cohort registry is not covered, the stage says so. Size M for form C, L for form K |
| Compiler | c2; c5 optional |
| Not native | Item creation |
| Proof | Bit-equal against `m2/step.py` and the f2 host with fixed trades, at 5,000 instruments and on a new 100-instrument reference capture. The B3a table filled with measurements: both forms, 100 and 5,000 instruments, first run and repeat. The form K hazard tests. Python call counts per month |
| Expected | As B3a [all inferred] |
| Risk | Form K: state outside modelx. Form C: time on repeats at 5,000 rows and above |

### Stage 2: funding and the simple policy

| | |
|---|---|
| Added | `fund(t)` (scalar Cells plus kernel `rebalance`), `trades(t)` for the simple policy at the 49 decision months, in their own Cell |
| Compiler | none |
| Native | Funding and simple decisions, including the assembly of decision inputs; no Python at decision months for the simple policy |
| Proof | Bit-equal to f8 table host, simple policy, run 0 (0.218 s today) |
| Expected | Repeat on a path 0.02–0.04 s once the 0.03 s of Python decisions is native [f8 floor estimate, inferred]; first run about 1.6–1.8 s (path work 0.5–0.65 s, table 0.78 s, load 0.3 s) [inferred]. 100 instruments: repeat under 0.02 s [inferred] |
| Risk | Funding search loops in Python. Fallback: funding as a kernel entry |

### Stage 3: liability link (one-way)

| | |
|---|---|
| Added | The stage 0a liability model with a monthly cash-flow output added to its collect; asset `liab(t)` reads the collected sum. One market source (decided in stage 1) |
| Compiler | none (`read_sum` exists) |
| Proof | A new plain-Python reference fed with the SEC cash flows (no M2 reference exists for a linked run); liability cash flows bit-equal to the SEC projection; 538 ns per month read (toy) |
| Limits stated | Liabilities that react to assets are not covered by collect and need month-by-month coupling; Market items per month cost 0.96 MB each unless shared |
| Risk | Lock cost on Actual (stage 0b); memory of per-month Market items |

**Stage 3 result (2026-12-09, record `experiments/m2/n3/RECORD.md`).**
- **Built.** `dv01_sec_lite` with `cf_horizon=600`: Valuation's `set_collect` is declared again,
  so `sum.cf` covers months 0..599 (the book ends at 495, the twins at 480; the months after the
  book are 0). N1's form K gets a `Liab` Space and `Run.liab(t)`, all ordinary modelx. `liab(t)`
  compiles to a held typed-memoryview element read: 0 interpreter calls per month, 1 per run (an
  exception check), at 100 and 5,000 instruments. No compiler change.
- **Proofs.** Bit-equal to N1's form K through the link (captured arrays). Bit-equal to the
  plain reference fed the SEC vector (7 and 14 policies, 100 and 5,000 instruments). The
  liability vector is bit-equal to the full `dv01_sec`.
- **Time.** Liability + link is 19-22 ms per path optimised (25-40 ms at clang −O0), 9-15 µs per
  repeat run. Asset: 140-160 / 590-620 ms first, 3.5-3.9 / 51-60 ms repeat. Builds: liability
  50.5 s once (clang −O0) or 130.1 s (−O3); asset after an edit 12.1 s (clang −O0) or 25.4 s
  (−O3), with the liability files unchanged.
- **Market sources.** The run uses two market sources, which agree to 2 ulp on path 0 (the
  deterministic forward path) only. Recommendation: MarketContext as the single source, with
  the lite Market Cells reading it as Milestone I's adapter did, and Actual kept for stochastic
  paths.
- **Limit.** One-way only.

### Stage 4: rule and optimiser policies

| | |
|---|---|
| Added | `trades(t)` for the rule and optimiser policies, Python inside the Cell, using `m2opt` |
| Native | Everything outside the solver call. Gathering decision inputs and tables (about 0.6 s of Python per run today: 0.26 + 0.34, f6) moves into compiled Cells; only the rule logic over candidate sets and the solver call stay Python |
| Proof | Bit-equal to Milestone I rule and optimiser runs; the decision Cell's own time reported |
| Expected | Rule/optimiser first run: today's decision cost plus stage-2 loop [inferred] |
| Risk | Strategy state (HiGHS basis) held across Cells. Fallback: the basis held in the decision Cell's object cache |

### Stage 5: outputs and detail on request

| | |
|---|---|
| Added | Aggregate month Cells (default); detail Cells `value_of(i, t)` reading kernel rows |
| Compiler | c4 for lazily allocated dense detail caches, or a hash cache (302 ns per value) without it |
| Proof | Aggregates equal to the f8 reducer; detail values equal to kernel rows |
| Risk | Memory if detail is declared dense: 30 MB per Cell. Fallback: hash cache |

### Stage 6: trials and paths as ItemSpaces (Bermuda)

| | |
|---|---|
| Added | `Trial[k]` with `b` from a table; `Outer.terminal(k)`; solver in Python over k |
| Proof | Same solved b (545,879.07) and trial digests as f10 |
| Expected | Table fill 0.71 s (`f10/RECORD.md:61`), then 8 trials at 0.03–0.1 s each: about 0.95–1.5 s [inferred]. Below 1 s reliably needs stage 6a |
| Risk | Item creation at 5,000 instruments: 2.7–3.5 ms each (negligible). No reuse of a Trial item with reset: a compiled model cannot be cleared (A4) |

### Stage 6a: what the Bermuda target still needs

| | |
|---|---|
| Added | Parallel fill of the value table across threads (needs the free-threaded gate); fewer trials (early stop, better bracket); path contexts built natively (0.5–0.65 s of Python per path today, f8) |
| Proof | Same solved b; solve under 1 s on the reference book and at 100 instruments |

### Stage 7: memory over 600 months

| | |
|---|---|
| Added | Measured RSS and retained blocks for the full reference run; kernel row windows only if RSS exceeds target |
| Compiler | c4 if DV01-sized fixed items dominate |

### Reuse of the M2 experiments

| Item | Status |
|---|---|
| `m2/native/nkern` (`nstep.pyx/.pxd`, `nlegkern.pxd`) and `core/almcore/marketlib/context.pxd` | Reused as is; wrapped with no-array entries |
| `fixedprop2` arithmetic, f6/f8 per-path tables | Reused as is |
| `m2/step.py` plain step | Reference only (bit-equal target) |
| f10 solve driver, `m2opt` | Reused as is (Python by design) |
| f2 `CompiledHost` with Holder `H.B[k]` | Reference only; dropped as product |
| "Step in one function" placement | Dropped as a detour |
| Builder functions outside modelx | Dropped (owner direction: assembly through ordinary modelx) |
| Toolkit native frame line | Dropped; on no branch, unfinished |
| PLAT-1 `native_kernels`, `final_spaces`, bind, Component | Reused (`native_kernels` is required for stage 1) |

### What could not be established

- Free-threaded Python (3.14t): not run here [unverified]; now a gate on every stage.
- No raw file behind: the N=100 toy figures (only `n5000/{dense,hash}/bench.json` were saved), the t45 and t6 numbers, memory per item (`dv01_mem.py` has no saved output), and "load 0.3 s". Stage 1 re-measures the toy figures it relies on.
- Not checked by the reviewer: whether collect with spare-item reuse re-runs an ItemSpace formula that creates a per-item book; whether the one-inner-width rule for 2-D caches still applies on `52ed2a8`.
- Live (unexported) runtime numbers for the toy: not measured beyond exported/compiled.
- Callgrind on Actual: not run [unverified].
- A real ALM kernel inside compiled Cells: not built. Every stage 1–6 time is [inferred] from the toy and f8/f10.
- Whether `9599e52` and `52ed2a8` give the same DV01 times: DV01 was built only on `9599e52`.
- t6 timings were not taken under quiet-run.
