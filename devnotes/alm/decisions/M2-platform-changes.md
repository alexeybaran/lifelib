# Milestone II: changes to modelx and modelx-cython

Written 2026-12-09. It lists every change to the two platform forks that Milestone II made,
sized, rejected or relied on. For each it gives:
- what it does;
- its size;
- its measured effect;
- its status;
- the fallback without it.

Register rows #19, #21 and #23 in `M2-architecture.md` point here. Adoption of each change is
owner decision D6 (`M2-owner-decisions.md`).

## Summary

- **Made and pushed: 9 changes in modelx-cython, 2 in modelx.** All are on the forks' branch
  `claude/lifelib-asset-alm-library-s3l80l` (origin), as six commits in modelx-cython and six in
  modelx [R, `git log`]. None is upstream.
  - Seven are used by the Milestone II workloads and should be adopted:
    - c2: native-kernel guard objects in C globals;
    - zero-page caches;
    - the incremental-build fix;
    - the indexed-array warning;
    - the self-reference release;
    - the deterministic native collect;
    - the ABI and interpreter check.
  - Their measured effects include:
    - item creation 19.7 → 0.02 ms (form C);
    - free-threaded throughput 4.27 → 5.92 valuations a second at 4 threads;
    - liability results equal at 1, 2 and 4 workers.
  - Four are experimental and not used by the workloads:
    - PC1, a retention window;
    - PC2, a compiled package as a component;
    - PC3, an exported model clearing values when a Reference is set, with its fixes;
    - a test of the exported contract.
- **Sized only: 10.** The largest are:
  - a clear operation (M, 150 to 250 lines);
  - native cross-item calls and a cross-package `.pxd` for reacting liabilities (M each);
  - translation speed-ups (M, about 5 of 30 s);
  - typed array References (M, 80 to 150 lines).
- **Rejected or not needed: 5.**
  - The lock on locked-Space misses (c7): no effect in wall time.
  - c4: superseded by zero pages.
  - c6: kernels are top-level functions.
  - Typed `abs`: formulas were rewritten instead.
  - PC4, finer locking: the lock is not a bottleneck.
- **Not sized: 4 assembly proposals** from worker S1, and two smaller items: `noexcept`
  typed-array accessors and the exporter's `top` bug.
- **What runs on released versions** (section 8). Nothing has been run on released modelx and
  modelx-cython.
  - Compiled models need the fork. Even without any Milestone II change, they rest on PLAT-1's
    `native_kernels` (aa2867b) and the fork's compiler (section 5), which are themselves fork
    changes, not upstream.
  - The nearest case to released versions is live or exported modelx with kernel wheels, at
    46.6 and 302 ms per run at 5,000 against 32.0 ms compiled [M, `w7` §1c]. That ran on the
    fork's modelx 0.33.0 wheel; whether released modelx runs it is untested.
  - Without the Milestone II changes alone (keeping PLAT-1), what is lost is mainly
    item-creation speed, free-threaded scaling and multi-worker reproducibility.

Marks: **[M]** measured, **[R]** read from code or git, **[I]** inferred. Sizes as in W7: **S**
up to about 60 lines, **M** about 60 to 300, **L** more. Record names such as `w7` mean
`../experiments/m2/w7/RECORD.md`. Line counts are insertions from `git show --stat` [R].

## 1. Made and pushed: modelx-cython

Branch `claude/lifelib-asset-alm-library-s3l80l` on origin. W7's three changes are squashed as
0fb47b4 and W15's as 3d1d955.

| Change | Commit (squash) | What it does | Size | Measured effect | Status | Fallback without it |
|---|---|---|---|---|---|---|
| **c2** guard objects in C globals | 55fb389 | The `native_kernels` guard module is held in a C global, instead of a module-dict lookup per kernel call | 21 insertions, 3 files | Python self share 3.3 % → 0.21 % (form K at 100) [M, `n1`; plan E12] | Made, pushed, used | A module-dict lookup per call: 3.3 % of instructions |
| **Zero-page item allocation** | c941d7e (0fb47b4) | On Linux, ranges of 256 KiB or more of a compiled item's dense caches and flag arrays are replaced by zero-fill-on-demand pages (`madvise(MADV_DONTNEED)`) instead of `memset`; other systems keep `memset`. Pages never written are never touched | 26 lines, 1 file | Item creation: C 19.7 → 0.02 ms, K+ 22.6 → 1.07 ms, DV01 `Valuation` item 0.41 → 0.042 ms. RSS per item: C 44.1 → 0.04 MB. Repeat run at 100: C 33.0 → 16.2 ms, K+ 24.0 → 2.6 ms. At 5,000: C 566 → 467 ms, K+ 53.2 → 29.5 ms [M, `w7` §2] | Made, pushed, used | Each item zero-fills its caches: tens of ms and MB per item |
| **Incremental-build fix** | 6669a87 (0fb47b4) | `--incremental` rebuilds every module when any generated `.pxd` changes; the fingerprint includes the compiler's own sources | 53 insertions, 5 deletions (`incremental.py` 28 lines changed, test 30) | Reproduced defect (SIGSEGV after adding a Cell) is gone; both reproducers pass [M, `w7` §7c] | Made, pushed | Full builds only. PC5: full 323 s against incremental 197 s on W1 [M, `pc5`] |
| **Warning for indexed array References** | 7fd7f33 (0fb47b4) | One warning per Reference that holds a NumPy array that formulas index, whose elements are then read as Python objects | 50 lines with test | Names the Reference. L42: using a zero-argument Cell instead takes form C from 2.96 to 0.94 s [M, `w7` §7b; L42] | Made, pushed | Silent slow reads |
| **Release clears self-reference** | 2ff4ea4 (3d1d955) | On `del` of an item, References that `_mx_copy_refs` bound to the item itself (`self.PathS = self`) are set to None, so the item is freed without `gc.collect()` | 87 insertions with test | `gc.collect()` after each release no longer needed. At 4 free-threaded threads, putting it back costs 5.92 → 4.27 valuations/s. Peak memory A at 5,000 778 → 613 MB (with other W15 levers) [M, `w15` §4, §6] | Made, pushed, used | A `gc.collect()` after each release, which stops every thread; about 130 MB of table held per path until then |
| **Deterministic native collect** | 44a88f3 (3d1d955) | With more than one worker, float sums are kept by row and added in coordinate order in `finish`, so results equal the one-worker left fold | 94 insertions with test | Liability pv and cash flows of base and 3 stresses equal across 1, 2 and 4 workers on 3.14t. Before: 245 to 279 of the base's 601 values differed at 4 workers in each of 3 runs [M, `w15` §5] | Made, pushed, used | Liability collect at one worker, or results that differ by up to 1.8e-14 between runs [M, `w7` §4] |
| **ABI and interpreter check at import** | 74bf872 (3d1d955) | A compiled model records the interpreter and the kernels' declarations, and refuses to import against others | 111 insertions | A changed kernel type layout, which Cython only warns about, is now an import error; a wrong interpreter gives a clear message [M, `w15`; `check_abi.json`] | Made, pushed, used | Cython's signature check only: a layout change imports with a warning and runs on wrong offsets if the model reads the fields [M, `w7` §1b] |
| **PC2** compiled package as a component | 2bcf366 | `Component`, `bind_mapping`: step a compiled block from a host model, month by month | 246 insertions | Plain loop, live host and exported host equal to the whole compiled model over 601 months; `step()` 0.83 to 0.85 µs per call against about 900 µs of work per month [M, `pc2`] | Made, pushed, experimental; toy model only | Not needed for one-way links. It is one route for reacting liabilities (#15) |
| Exported contract test | 52ed2a8 | Two tests stating what the ALM fork's modelx exports | 15 insertions | — | Made, pushed | — |

Proof for the W7 set: suite 554 passed, 8 skipped; full DV01 build gives DV01
1213.0078861005604 and CS01 1532.7233241098002 [M, `w7`]. W15 set: suite 555 passed, 9 skipped
[M, `w15`].

## 2. Made and pushed: modelx

Branch `claude/lifelib-asset-alm-library-s3l80l` on origin, ending at 1b82902.

| Change | Commits | What it does | Size | Measured effect | Status | Fallback |
|---|---|---|---|---|---|---|
| **PC1** retention window | 4c1e6ff | `Cells.set_retention(window, every, offset, axis)`: a recursive Cell keeps only the last months, with optional checkpoints | 265 insertions | Peak memory at 600 against 120 months: +0.8 % exported, +0.3 % compiled; +312 % without a window. Re-reads of dropped months bit-equal [M, `p0/platform/REPORT.md`] | Made, pushed, experimental; not used (state lives in kernel rows, #2) | All months kept: memory grows with months for Cell-held state |
| **PC3** exported model clears values when a Reference is set | c9b11dd, with fixes 1a8e836, 0df12a3, 3ceb3a6, 1b82902 | Setting a Reference on an exported model clears the values that depend on it, as live modelx does | 184 + 8 + 40 + 6 + 56 insertions | Stale value reproduced and removed; +3 to +5 % per ItemSpace [M, `p0/platform/REPORT.md`] | Made, pushed, experimental. A compiled model still does not clear | Build a new model, or new items, after changing an input. The S1 review rates PC3 "needed for changing inputs on an exported model" (`../experiments/m2/REVIEWS.md`) |

## 3. Sized, not made

| Change | What it does | Size | Expected effect | Source | Fallback |
|---|---|---|---|---|---|
| Clear operation (#5) | Reset a compiled model or item in place | M, 150 to 250 lines | With zero pages a new item costs tens of µs, so clear buys memory return, not speed | `w7` §3 | Delete items and make new ones |
| Translation speed-ups (a) and (b) | (a) a direct visitor of binding targets in place of libcst's `ExpressionContextProvider`; (b) the builtin-shadowing check from module statements | M each, about 100 lines for (a) | About 5 of 30 s of lite translation, 17 % [I] | `w7` §6 | Current build times: lite 52.8 s, of which translation 31.7 s [M, `s0a`] |
| Split translation units | One C file per sibling Space, compiled in parallel | L | Pays only at gcc -O3 on the full model (one C file 192 to 263 s) | `w7` §6 | One C file per package |
| Transitive incremental rule | Reuse a module whose cimported `.pxd` closure is unchanged | M | Pays only when a declaration change touches a few Spaces of a large package | `w7` §7c | Rebuild all modules when any `.pxd` changes (6669a87) |
| Collect buffer view | A read-only buffer over a native collect's float sums | S to M, two repositories (about 40 + 15 lines, test 30) | 0.16 ms per path | `w7` §7a | 600 dictionary reads per path |
| Typed array References | A subscripted array Reference becomes a typed held field | M, 80 to 150 lines | L42's 2.96 → 0.94 s, which a zero-argument Cell already gives | `w7` §7b | Read arrays through zero-argument Cells (what every built model does) |
| **c3** native cross-ItemSpace calls | Call a Cell of another item natively | M | Needed only for reacting liabilities; cross-item calls in Python cost about 100 ns each, 630,000 a run at 1,050 policies | Plan row #15; `n3` | One-way liability link |
| Cross-package `.pxd` | Let one compiled package cimport another's declarations | M | As c3, for #15 | Plan row #15 | As c3 |
| **c5** typed kernel Reference | A spec key giving a Reference's C type, so calls skip the type test and reference counts | S to M | Not measured; c2 already removed most of the Python share | `../NATIVE-EXECUTION-ANALYSIS.md` (table of changes) | Guarded calls through the Reference (current) |
| **c8** sample coverage of decision Cells; recursion limit for 600-month chains | Checks at build | S | Needed when rule and optimiser policies are compiled (W3) | Same | Manual coverage in the sample |

## 4. Rejected or not needed

| Change | Why | Evidence |
|---|---|---|
| **c7** lock on locked-Space misses | Removing every lock changes nothing in wall time: full DV01 at 1,050 policies 6.725 against 6.717 s; lite 0.181 against 0.186 s. Size would have been M (60 to 100 lines) | [M, `w7` §5] |
| **PC4** finer locking of shared Spaces | Planned only if the lock limited threads; it does not. W15's threads reach 5.92/s with no lock change | [M, `w15` §4] |
| **c4** heap-sized dense caches allocated on first use | Zero pages give the memory effect without an indirection on every read: RSS per item 44.1 → 0.04 MB | [M, `w7` §2]; [I] superseded |
| **c6** native calls to cpdef methods | Kernels are top-level functions (row #3) | `../NATIVE-EXECUTION-ANALYSIS.md` |
| Typed `abs` inference | W6 rewrote `abs` in formulas instead; it was needed only if that failed | Plan W6 entry; `w6` |

## 5. Earlier fork changes Milestone II relies on (PLAT-1, 2026-12-03)

Made before Milestone II, reported in modelx-cython `devnotes/plat1/REPORT.md` (13f065a) [R].
Milestone I pins modelx-cython dbca747. None of these is upstream; they are fork changes like
those of sections 1 and 2, and the reference model depends on them.

| Commit | What | Size (insertions) | Effect reported there | Reference model (W0/W15) |
|---|---|---|---|---|
| aa2867b | `native_kernels`: guarded C calls of declared Cython kernels through a Reference | 511 | Two doubles per call 44 → 10 ns; ndarray Reference and index 139 → 110 ns | **Depends on it**: every compiled call to a kernel (`m2/w15alm.py` spec, `native_kernels`) |
| 8386340 | `bind(compiled, source)`: a model compiled on a small sample runs a large book; `require_declared_ranges` | 463 | W1 results bit-identical to the core's own bind; 212 References set | In the compiler used; the W15 model's own `attach` does not call it [R] |
| eb7a971 | Spec key `final_spaces` | 74 | −10 % C lines, −12 % gcc time on the liability module | In the compiler used; not set by the W14/W15 build scripts [R] |
| 25392e7, 8ce5e4c | Parallel build, no debug information or warnings; tracer on `sys.monitoring` | 491, 353 | W1-size build 626 → 259.5 s; trace 229 → 96 s | Build: `build_w15.py` uses `--jobs 2` |
| 4b79c6b | `--incremental` | 260 | Defective until 6669a87 (section 1) | Build only, when used |
| dbca747, e10f164, af2cbe3 | Clearer out-of-range error; spec error for a misplaced Space; export's stale-ItemSpace check left out of compiled runtime | 75, 133, 274 | — | In the compiled runtime used; not tested one by one |

Open from PLAT-1 and still open:
- the exporter rewrites the parameters of a Cell named `top` into a SyntaxError;
- review items m1 to m8 (`devnotes/plat1/REPORT.md`, "Open items").

## 6. Proposed, not sized

| Proposal | Source | Why |
|---|---|---|
| `import_module` taking References from the module's own imports and constants | `../experiments/m2/REVIEWS.md` (worker S1); L31 | Each block module now carries a `REFS` dict |
| A way to mark helper functions as not Cells | Same | `import_module` turns every function, helpers included, into a Cell |
| `copy` keeping inheritance | Same | A copied derived Space has no inherited Cells |
| An error at import, not at first call, when a Reference is missing | Same | Late failures |
| `noexcept` typed-array accessors when bounds and None checks are off | `../experiments/m2/w6/RECORD.md` (gnet note) | A −1 value in data costs a `PyErr_Occurred` per read; W6 fixed the data instead |

## 7. Related changes outside the platform

These are library-side (lifelib), listed because they decide whether the platform changes are
enough.

| Change | Where | Effect |
|---|---|---|
| Plain-order fallback in `kbook` | lifelib 9aa24b94 | Kernels import and run when NumPy has no bundled OpenBLAS; `has_blas()` says which order is used [M, `w15` §5]. Needed for prebuilt wheels on conda, macOS or Windows (`w7` §1b) |
| `freethreading_compatible` directive in every kernel build | Kernel build scripts (W7, W15) | Without it the GIL is turned on at import on 3.14t [M, `w7` §4] |
| Kernel wheels with shipped `.pxd` | W7 staging scripts, about 250 lines | Clean environment without a compiler runs K live, exported and compiled, bit-equal [M, `w7` §1] |

## 8. What runs on released versions

The plan's risk row asks this document to state what works on released modelx and
modelx-cython. Every fork dependency of the reference model (W0/W15), from the record:

| Dependency | Where | Needed for |
|---|---|---|
| The fork's modelx-cython compiler, with PLAT-1's `native_kernels` (aa2867b) and c2 (55fb389) | modelx-cython, before and during Milestone II | Building and running any compiled model that calls kernels natively |
| PLAT-1's build changes (25392e7, 8ce5e4c, 4b79c6b with 6669a87) | modelx-cython | Build time only |
| PLAT-1's runtime fixes (dbca747, e10f164, af2cbe3) | modelx-cython | In the compiled runtime used; not tested one by one |
| Zero pages (c941d7e), self-reference release (2ff4ea4), deterministic collect (44a88f3), ABI check (74bf872) | modelx-cython, Milestone II | The measured item-creation speed, memory release without `gc.collect()`, equal results across workers, the import check |
| The fork's modelx 0.33.0 wheel | modelx | Every environment measured, including W7's clean environment |

So:
- **Compiled models need the fork.** None of the changes above is upstream.
- **Live or exported modelx with kernel wheels** is the only route that might run on released
  versions: the exported model is plain Python and the kernels are ordinary Cython modules. It
  was measured (46.6 and 302 ms per run at 5,000 [M, `w7` §1c]) only on the fork's modelx
  wheel, so it is untested on released modelx.
- Smallest check: W7's `nocc` run of form K live and exported, with released modelx from PyPI
  in place of the fork's wheel.
