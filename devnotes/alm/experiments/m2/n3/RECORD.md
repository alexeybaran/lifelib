# N3 Stage 3: the native asset model linked one-way to the native DV01 SEC liability model

| | |
|---|---|
| Plan reference | NATIVE-EXECUTION-ANALYSIS.md stage 3, elements 7 and 11, Part C rules |
| Worker, dates | N3, 2026-12-09 |
| Branches and commits | lifelib `alm/m2-n3` (from `claude/lifelib-asset-alm-library-s3l80l` b4233510; this record's commit); modelx-cython `alm/m2-n3` = 703af87 (N1's c2 head, **unchanged**: own worktree `/home/user/alm_build/m2-n3-mxcy`); modelx `/home/user/alm_build/m2-modelx` 1b82902, unchanged |
| State | done: proofs (a), (b), (c) pass bit for bit; the link's reads are native (0 interpreter calls per month); liability + link 20-22 ms per path (optimised) |

Marks: **[measured]** read from a saved raw file (named); **[inferred]** derived, with the
derivation. Raw files are in `results/`; build outputs in `/root/alm_build/m2/n3/`.

## Question
Can N1's form K asset model (compiled modelx Cells calling a kernel-held book natively) read
the liability cash flows of the compiled DV01 SEC model (stage 0a's `dv01_sec_lite`) as Cell
values, with natively compiled reads and no Python in the monthly loop? The assembly uses
ordinary modelx only. Does the linked run equal a plain-Python reference fed the same
liabilities? Do liabilities stay a small part of run and build time?

## Pass condition (fixed before running)
- (a) Fed the captured liability arrays through the same link path, the asset run is bit-equal
  to N1's form K.
- (b) Fed the SEC cash flows, it is bit-equal to N1's plain reference (`m2/step.py` month loop,
  f8 table host, `n1/ref.py`) fed the same vector, or the difference is stated with its cause.
- (c) The liability cash flows equal the full `dv01_sec` model's for the same policies.
- Interpreter calls per month attributable to the link: 0, and not growing with N
  (callgrind; never used for equality).
- Liability + link under 0.05 s per run.

## What was built (all ordinary modelx)
**Liability side** (`lifelib/.../dv01_sec_lite/model.py`, keyword `cf_horizon`; default
unchanged, `dv01_sec` untouched):
- `build_model(cf_horizon=600)` gives `Valuation` a Reference `cf_horizon`.
- It then calls `set_collect` again with outputs `{'sum': {'pv': liability_pv(), 'cf':
  {k: cashflow_at_offset(k) for k in range(cf_horizon)}}}` (base curve only).
- `Valuation.collect(-1, scen_id, -1).sum.cf` is therefore the book's monthly net cash flow
  (company view: premiums +, benefits −) over the asset horizon. `.pv` is the book's liability PV.
- Spec: the curve offset `k` is raised to cover 0..599 (`n3/build_liab.py`).

**Asset side** (`m2/nliab.py`, `m2/nform_kl.py`, `m2/nlink.py`):
- `nlink.build_kl` calls N1's `nalm.build_k` without the References `pay_a` and `liab0`, then:
  - `new_space_from_module(nliab, 'Liab')`, with References `src`, `scen_id`, `T`, `np`;
  - `del Run.pay`;
  - `Run.Liab = Liab`;
  - `new_cells` `liab_pv`, `lpay`, `liab`;
  - new formulas for `cash_pre` and `target`.
- `Liab` holds one path's link Cells:
  - `res()` = `src.collect(-1, scen_id, -1).sum`;
  - `pv()`;
  - `cf(t)`;
  - `pay_vec()` = the array of `-cf(t)`, t = 0..599.
- `Run` (ItemSpace, one item per run):
  - `liab_pv()` = `Liab.pv()`;
  - `lpay()` = `Liab.pay_vec()`;
  - `liab(t)` = `lpay()[t]`.
- `cash_pre(k, t)` = `cash_prev(k, t) * acc()[t*C+k] + receipts(k, t) - (liab(t) if k == REP else 0.0)`.
  This is the same arithmetic as N1's `- pay()[t*C+k]`: `pay` held the payment at REP and 0.0
  elsewhere.
- `target()` reads `liab_pv()` where it read `liab0`.
- Two packages, one process, as in S0a step 5:
  - the liability package `model_cy` (lite with horizon) is built once;
  - the asset package `NKL_nomx_cy` is compiled against it;
  - `Liab.src` is set after import (`nlink.attach_kl`): the compiled liability model's
    `Valuation`, or `nlink.CapturedSource`, which returns the captured arrays in the same shape
    (`pv` = captured value, `cf[k]` = −payment[k]).

**Generated code** [read, `/root/alm_build/m2/n3/a/KL_O3/cy/NKL_nomx_cy/_mx_classes.py`]:
- `cash_pre` reads `liab(t)` from its inline dense cache (`self._v_liab[t] if self._has_liab[t]
  else _mx_cache_entry_40_inbounds(...)`).
- `liab(t)`'s formula is `_mx_held__c_Run_mx_ta_5(self, t)`: an element read of the item's held
  typed memoryview. `lpay()` is called once per item (compiler `held_arrays`, no change made).
- `Run.Liab` is typed `_c_Liab`, so `Liab.pv()` and `Liab.pay_vec()` are cpdef calls.

**Horizon.** The asset run covers 600 months. The liability projections end at
`book_projection_end` [measured, `results/sec_liab_*_liab_O3.json`]:
- 14 shipped policies: 495 months (k = 0..494);
- 7 twins: 480 months.

`cashflow_at_offset` is 0 past a policy's end. So `cf` holds +0.0 in months 495..599 (480..599),
and the payments the asset side reads hold −0.0 there. The captured payments also hold −0.0
there [measured, `results/proof_c.json`]. A book longer than the horizon would have its later
months outside `cf`; `pv` covers them all.

## Results
### Proofs (normal runs; `results/check_KL_O3.json`, `check_KL_O3_edit.json`, `check_KL_clangO0.json`, `check_KL_proto.json`, `proof_c.json`, `check_live_*.json`) [measured]
**(a) Pass.** The captured arrays through the link (`CapturedSource`) against N1's compiled
form K (`/root/alm_build/m2/n1/c2/K`, run here) and N1's reference `ref_N.pkl`:
- every month's `cash_rep`, `value`, `cash(k)`, `coll(n)` and `mv` are bit-equal;
- for runs 0 (first on the path) and 1 (repeat), at 100 and 5,000 instruments;
- on all four asset builds (optimised, edited, clang −O0, prototype).

The live (uncompiled) linked model is bit-equal too.

**(b) Pass.** The SEC liabilities, 7 and 14 policies, at 100 and 5,000 instruments, compared
with `ref3.py` (N1's reference with `path.payment` and `path.liab_value(-1)` replaced by the same
SEC vector before the month inputs are made):
- `cash_rep`, `value`, `cash(k)` and `coll(n)` are bit-equal for runs 0 and 1;
- `liab(t)` read after the run is bit-equal to the fed vector, and `liab_pv()` to its PV.

The simple policy reads no other liability figure (`step.py:572`).

How far the SEC-fed run is from the captured-fed run [measured, `results/sec14_vs_cap.json`]:
- value differs in 557 of 600 months at 100 instruments (556 at 5,000), max rel 2.0e-15
  (2.5e-15);
- `cash_rep` max rel 2.0e-14.
- The cause is the liability input itself, below.

**(c) Pass.** The link's vector against the full `dv01_sec` (`/root/alm_build/m2/native-analysis/dv01-9599`,
compiler 9599e52, full spec, Actual openings; `full_proof.py`):
- the PV and all 600 months are bit-equal to the full model's direct route
  (`Valuation[-1, i, 1, -1].cashflow_at_offset(k)` summed over the policies);
- they are bit-equal to its collect route within the book;
- this holds for 7 and 14 policies, and for both liability builds (−O3 and clang −O0 give
  identical vectors).

**For information** [measured, `proof_c.json`]:
- The captured payments (Milestone I: −`Actual.collect().sum.net_cf[t]` on its own market
  path 0) and the SEC vector:
  - PV bit-equal (583,978.17777187);
  - within the book, 145 of 495 months bit-equal, the rest within 4.4e-15 relative
    (max abs 2.2e-11);
  - after the book, all 105 months equal (−0.0).
- The full model's Actual projection along G2++ path 1 differs from the link's vector by up to
  16.5 % in a month (14 policies; 14.1 % for 7). The link carries the expected flows at the
  valuation date, not a path projection (element 11 below).

### Python calls per month from the link (callgrind; `results/pycalls.json`, `results/cg/*.json`) [measured]
Regions, each one compiled call between zero and dump (`cg3_run.py`); OpenBLAS `ddot` excluded
as in N1:

| region (14 policies) | Ir | calls into the interpreter | from link functions |
|---|---|---|---|
| liability: `Liab.res()`, the liability collect, once per path | 139.3 M (python share 47 %) | 235,963 (`rlock_acquire` 7,512 calls) | 1 (`res` → getattr) |
| link_path: `Liab.pv()`, `Liab.pay_vec()`, once per path | 2.02 M | 5,190 | 1,201 (600 `CollectedSeries[k]` reads + 600 array stores + 1) |
| first run `Run[0].value(599)`, 100 instr. | 267.5 M | 16,370 (27.3 / month) | **0** |
| repeat `Run[1].value(599)`, 100 instr. | 15.28 M | 1,345 (2.24 / month) | **0** |
| repeat, 5,000 instr. | 224.1 M | 1,473 | **0** |

Against N1's form K, same region, same N (the difference is what the link adds):
- **Repeat, same feed (captured):** +1 call per run (`PyErr_Occurred`, caller unnamed in the
  profile), +4,446 Ir per run (7.4 Ir per month).
- **Repeat, SEC feed:** +1 call per run, at both 100 and 5,000 instruments.
- **First run:** KL with the captured feed = K + 1 call. With the SEC feed, NumPy's context-variable
  lookups (`hamt_find`) are 601 fewer. That is process state (the liability package loaded), not
  link code.

The six per-item memoryview acquisitions are N1's six: `lpay` replaces `pay`.

**Python calls per month attributable to the link: 0, at 100 and at 5,000 instruments. Per run:
1. Per path: the liability collect, and 600 Python-level element reads to build the array.** No
compiler change was needed for the monthly read. What would remove the rest:
- **Per path.** A buffer view on a native collect's float sum series (`CollectedSeries` of a
  `NativeCollect` exposing `sums[offset:offset+width]`). `pay_vec` would become one typed
  negation, with no 600 Python reads. This is a runtime change in `_mx_collect.py` and
  `_mx_native_collect.pyx`, size S. Not made: 0.16 ms per path.
- **Per run.** The `PyErr_Occurred` is an exception check after a cross-Space cpdef call or the
  memoryview coercion. A typed `memoryview` result for `Liab.pay_vec` (spec only), or `noexcept`
  typed cross-Space calls (c5-like), would remove it. Not pursued: 1 call per run.

### Timings (`results/time.jsonl` → `summarize3.py` → `results/summary.json`) [measured]
Under `quiet-run`, `taskset -c 3`, 5 fresh processes per configuration, interleaved round by
round. A process's repeat figure is the median of its 4 repeats (new items). Load average at
start 0.9-1.35. The liability (collect) and the link path run once per path. The per-run link
(`lpay()` + `liab_pv()` on a new item) is timed apart before the months.

Liability = the liability package's collect, base curve. Optimised builds (`KL_O3` with
`liab_O3`); ms, median (min-max):

| policies, instr. | liability | link path | link per run first / repeat | asset first | **total first** | asset repeat | **total repeat** | liab + link, first |
|---|---|---|---|---|---|---|---|---|
| captured, 100 | 0.01 | 0.068 | 18.8 / 9.5 µs | 150.9 (139.2-162.4) | 151.0 | 3.51 (3.45-3.57) | 3.52 | 0.09 |
| 7, 100 | 20.4 (16.7-22.7) | 0.167 | 17.5 / 9.7 µs | 160.1 (155.8-168.6) | **180.7** (174.7-189.2) | 3.84 (3.73-4.09) | **3.85** | 20.6 (16.9-22.9) |
| 14, 100 | 20.0 (17.7-22.0) | 0.171 | 17.9 / 8.8 µs | 141.6 (130.7-160.2) | **162.1** (149.1-182.3) | 3.77 (3.24-3.78) | **3.77** | 20.2 (17.9-22.1) |
| captured, 5,000 | 0.01 | 0.097 | 18.7 / 14.8 µs | 611.3 (577.5-694.1) | 611.4 | 60.5 (52.7-62.8) | 60.5 | 0.12 |
| 7, 5,000 | 19.2 (16.9-23.1) | 0.159 | 11.9 / 12.4 µs | 618.8 (546.6-699.6) | **638.1** (563.6-716.8) | 50.7 (43.8-55.1) | **50.7** | 19.3 (17.0-23.3) |
| 14, 5,000 | 21.7 (17.9-22.9) | 0.162 | 15.3 / 14.1 µs | 588.3 (559.3-612.6) | **611.2** (577.6-634.5) | 55.4 (50.3-67.3) | **55.4** | 21.9 (18.1-23.1) |

Prototyping builds (`KL_clangO0` with `liab_clangO0`), same layout:

| policies, instr. | liability | link path | asset first | total first | total repeat | liab + link, first |
|---|---|---|---|---|---|---|
| 7, 100 | 24.7 (24.2-28.2) | 0.219 | 134.9 | 159.7 (158.8-181.0) | 4.10 | 25.0 (24.4-28.5) |
| 14, 100 | 37.8 (35.4-40.9) | 0.237 | 163.2 | 202.8 (185.1-220.6) | 4.83 | 38.0 (35.7-41.1) |
| 7, 5,000 | 28.7 (24.7-29.8) | 0.248 | 646.8 | 673.0 (634.4-702.4) | 57.9 | 29.0 (24.9-30.1) |
| 14, 5,000 | 40.2 (36.6-40.7) | 0.264 | 660.0 | 700.5 (670.2-716.0) | 60.6 | 40.5 (36.9-41.0) |

- **Link reads per month.** They are inside "asset". By callgrind they cost 7.4 Ir per month more
  than N1's captured-array reads. That is about 1 µs per run at the repeat region's 0.23 ns/Ir
  [inferred: 3.5 ms / 15.28 M Ir].
- **Liability + link, target under 0.05 s per run.**
  - Met. Optimised: 19-22 ms on the first run on a path; 9-15 µs on a repeat, where the path's
    liability results are cached (a compiled collect result is cached by its arguments: second
    call 8.7 µs, measured once outside quiet-run).
  - At clang −O0: 25-40 ms.
  - The liability time hardly depends on the policy count at −O3 (medians, 7 policies: 19.2 and
    20.4 ms; 14 policies: 20.0 and 21.7 ms). Fixed costs dominate, as S0a found.
- **The asset dominates.** First runs take 140-160 ms at 100 instruments (the path's value table
  is filled on the first run, as in N1) and 590-620 ms at 5,000. Repeats take 3.5-3.9 ms and
  51-60 ms. N1's form K: 3.9 and 63 ms repeat (`n1/results/summary.json`).
- Captured-fed and SEC-fed asset times agree within their ranges.
- 7 policies repeat faster at 5,000 instruments (50.7 ms): 30 funding months instead of 60
  (`results/refs.json`).
- **Memory.** Max RSS is 592 MB at 100 instruments and 797-805 MB at 5,000, against 566 / 774 MB
  for the captured feed: the liability package adds 23-31 MB [measured, `summary.json`]. The lite
  model has no Actual, so the plan's 0.96 MB per Market item per month does not arise: only
  `Market[0, 1, -1]` is used.
- **Load per process** [measured]:
  - liability package + tables: 0.21-0.24 s;
  - path arrays (N1's): 0.87-1.0 s;
  - asset package: 2 ms.

### Build times [measured; `results/build_liab_*.json`, `results/builds_liab.log`, `results/builds_asset.jsonl`]
All under quiet-run, one build each.

| build | total s | split |
|---|---|---|
| liability `liab_clangO0` (lite + horizon, clang −O0), once | **50.5** | trace 6.7, translate 29.5, cythonize 5.8, cc 3.6 (S0a lite: 52.8) |
| liability `liab_O3` (gcc −O3), once | **130.1** | trace 6.5, translate 30.3, cythonize 5.8, cc 82.6 (S0a: 132.1) |
| asset `KL_clangO0`, first / after an edit | **12.5 / 12.1** | export 0.8 / 0.7, trace+translate+compile 11.7 / 11.5 |
| asset `KL_O3`, first / after an edit | **26.0 / 25.4** | export 0.7 / 0.7, compile 25.3 / 24.7 |

- The edit rewrites `target` as `liab_pv() * ratio` in place of `ratio * liab_pv()`: the same
  product. The edited build is bit-equal, all proofs.
- The liability package's 52 files have identical sha256 before and after every asset build.
- The asset build's sample runs a 600-month run of the exported model (Python) against the
  compiled liability. Path arrays (0.8-1.0 s) are timed apart.
- The asset package is larger than S0a's toy asset (4 s). It is N1's form K, with 93,809 lines
  of C.

## Element 11: two market sources (analysis; nothing unified)
**What each side reads.**
- **Liability (DV01 SEC).**
  - `Market[as_of_month, scen_id, shock]` Cells on the lifelib G2++ ESG (`ESG.P_t_T_path`):
    `price(m)` (discounting) and `rate(tenor, forward)` (competitor rate, renewal quote, MVA
    yields, before the cut from the path's observed fixings).
  - One USD zero curve per (close, path, shock), plus DV01's own key-rate bumps (`shock_weight`
    over `shock_steps.csv`).
  - At valuation month −1 the curve is `Market[0, s, ·]`: the ESG's initial curve, the same for
    every path.
- **Asset (M2).**
  - `MarketContext` (cdef class, `core/almcore/marketlib/context.pxd`), one per month (601 per
    path), rebuilt from the Milestone I capture of path 0.
  - 8 curve roles (USD.OIS, USD.IDX3M, EUR.OIS, EUR.USDcsa, EUR.IDX3M, AA/A/BBB.CORP.USD), 2
    currencies, FX, fixings, day-level discounting, cash accrual (`results/market_cmp.json`).
  - Shocks are marketlib's list: 17 key-rate shocks (5 tenors per currency) and 2 stresses.
  - Path 0 is Milestone I's "deterministic forward path" (`core/model/cells_market.py`
    docstring). Its scenarios are generated from the same lifelib ESG Cells (`dom_factors`).

**How close they are on this path** [measured, `results/market_cmp.json`]:
- Liability `Market[0,1,-1].price(m)` against asset `ctx(-1).df_month(USD.OIS, m)`: 429 of 559
  months bit-equal, max rel 5.1e-16 (2 ulp).
- `rate(12|60, f)` against `annual_rate_months`: 81 of 82 bit-equal, max abs 2.2e-16.

This is the cause of the 4.4e-15 differences between the captured and SEC payments, and of the
2e-15 differences between the two linked runs.

**What the linked run means.** The run built here uses two market sources:
- The assets are valued, accrue cash and are decided on Milestone I's path-0 contexts.
- The liabilities are DV01's expected cash flows at the valuation date on the DV01 ESG's
  valuation-date curve.
- On path 0 these agree in meaning (a deterministic forward path: what happens is the forward)
  and in numbers to 2 ulp.
- On any stochastic path (s ≥ 1) they would not. The assets would follow path s while the
  liabilities stayed at their t0 expectation. Along G2++ path 1 the policies' own projection
  differs from that by up to 16.5 % a month (proof (c), Actual).
- The linked run's numbers are therefore valid as a path-0 (deterministic forward) run only.
- DV01-style liability sensitivities and the asset shocks are on different shock definitions.
  The link reads the base curve only.

**A single source, the two directions.**
1. **MarketContext as the source; DV01's Market Cells read it.** This is what Milestone I did.
   - Its liability adapter set `Market.price` = `context().df_month(liab_curve, m − v)` and
     `rate` = `context().annual_rate_months(liab_rate_curve, tenor, f)` (`core/model/cells_market.py:140-150`,
     `build.py:240-262`).
   - It needs: the lite model's `Market` formulas replaced that way (ordinary modelx, in the
     lite/ALM variant, `dv01_sec` unchanged), a context per Market item, and the DV01 shocks
     mapped to marketlib shocks.
   - Natively: `price`/`rate` would call MarketContext methods. These are Python calls from a
     compiled Cell unless exposed as top-level cpdef kernel functions through `native_kernels`
     (`df_month(ctx, k, m)`), with a type test per call (c5 to type the Reference). Size S-M.
   - Risks:
     - DV01's regression constant (1213.0078861005604) is pinned on the G2++ Cells, so a
       separate configuration is needed;
     - prices move by up to 2 ulp;
     - DV01/CS01 change meaning with marketlib's shocks;
     - Milestone I's per-month contexts cost memory per path.
2. **DV01's Market/ESG as the source; MarketContext built from Market Cells.**
   - MarketContext needs 8 curves in 2 currencies, credit spreads, FX and fixings that DV01's
     Market does not produce. All of them would have to be generated in Cells: a duplicate of
     almcore's scenariolib. Size L.
   - The asset kernels already take MarketContext natively. Not recommended.

**Recommendation for the owner.**
- Choose (1), MarketContext as the single source, when a stochastic path is first needed.
  - Milestone I already validated the liability adapter: the captured payments are its result.
  - The asset side already uses MarketContext natively.
  - The generator is already shared (both read the lifelib ESG factors).
- Until then, run the linked model on path 0 only, where the two sources agree to 2 ulp, and
  label its results "deterministic forward path".
- Moving to stochastic paths also needs the liabilities projected along the path, not valued at
  t0: Milestone I's `payment(t) = −Actual.collect().sum.net_cf[t]`. That means the lite model
  with Actual (`keep_actual=True`, S0a `liteA`: 397 Cells, 142.2 s at gcc −O0), with a
  600-month `net_cf` sum in Actual's collect. That is the same `set_collect` change as here,
  plus the plan's memory concern for Actual's per-month Market items.

## Limits
- **One-way only.** The liabilities are computed once per path, before the asset run, by a
  collect over policies. Nothing the assets do can change them. Liabilities reacting to assets
  (crediting from asset yield, lapses on company performance) are not covered.
- **What a month-by-month coupling would need:**
  1. The liability policies projected in month order together with the asset month: liability
     month t reads an asset Cell of month t−1, and the asset month t reads the policies' sum of
     month t. A collect, which runs each policy over the whole horizon and releases it, cannot
     do this.
  2. Either the liability Spaces in the asset's compiled package, with the policies' items kept
     alive (DV01 Valuation items are 1.5 MB each) and a per-month sum over items, or a native
     per-month gather over ItemSpaces. The plan's c3 (native calls into `Space[key].cell()`) is a
     compiler change, size M. Without it, cross-ItemSpace calls are Python (about 100 ns each:
     8,400 per run at 14 policies, 630,000 at 1,050).
  3. Keeping the separate liability package (no liability rebuild on an asset edit) would need
     typed calls into another package's compiled classes (a `.pxd` of the liability package
     cimported by the asset package, as `native_kernels` does for kernels). That is a compiler
     change, size M.
  4. A new item per run on both sides (a compiled model has no invalidation).
- **One path per process.**
  - `Liab` is a static Space holding path state. With no invalidation in a compiled model, a
    second path needs a new process, or `Liab` as an ItemSpace over the path. Not built.
  - The liability collect result is cached by its arguments.
- **Not covered:**
  - liability sensitivities (DV01) in the asset decisions (the simple policy reads none);
  - shocked runs;
  - other closes;
  - books traced on the 7 twins: the liability build is traced on the 14 shipped policies,
    which cover the twins' ranges.
- **The proofs rest on W1 run 0's settings.** Those are N1's coverage: one cohort per decision,
  no merges (N1 "Not done").

## Not done
- Free-threaded 3.14t gate (Part C): not built or run.
- A Stage 0b lock change: the liability collect's 7,512 `rlock_acquire` per path are still
  there. They are path-level.
- The per-path buffer view and the per-run exception check named above: not made.
- Callgrind: one process per configuration (6 profiles, core 2, not timed). Region counts at 7
  policies only at 100 instruments.
- The 8.7 µs cached-collect figure comes from one unpinned exploratory run (scratch, no saved
  file) [measured once, not under quiet-run].

## Failed or corrected attempts
- `market_cmp.py` at first read `Market.price` up to month 600. The small spec bounds it at 559
  (`IndexError`, fixed range). It was rerun on 0..558, rate forwards up to 480.
- `check3.py` at first compared `coll(n)` with the reference's `[netting set, currency]` array.
  It now selects each netting set's CSA currency.
- First count of the captured-versus-SEC payment equality: "250 of 495 months bit-equal". This
  included the 105 zero months after the book's end. Corrected: 145 of 495 within the book.
- The prototype asset build `KL_proto` (clang −O0) was built outside quiet-run. Its build time is
  not reported, only its proofs.

## Reproduce
From `devnotes/alm/experiments/m2/n3/`. Python `/root/.venv-alm/bin/python`. The native kernels
are copied to `/root/alm_build/m2/n3/native` from `m2/native` (`setup.py build_ext --inplace`).
1. `./builds_liab.sh liab_clangO0 liab_O3`, then `liab_vectors.py BUILD`.
2. `ref3.py N FEED` for N in {100, 5000} and FEED in {cap, sec7, sec14}.
3. `./builds_asset.sh`.
4. `run3.py dump KL FEED N` with `N3_ASSET`/`N3_LIAB`; `run3.py dump K cap N` with
   `ALM_NATIVE=/root/alm_build/m2/n1/native`; then `check3.py TAG`.
5. `full_proof.py P` with PYTHONPATH empty, then `proof_c.py`.
6. `check_live3.py FEED 100`.
7. `./time_all.sh`, then `summarize3.py`.
8. `./cg_all.sh`, then `pycalls3.py`.
9. `market_cmp.py`.
