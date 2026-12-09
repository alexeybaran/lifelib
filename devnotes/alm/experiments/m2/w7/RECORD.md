# W7: platform changes, measured and sized

| | |
|---|---|
| Worktrees and branches | lifelib `/home/user/alm_build/m2-w7`, branch `alm/m2-w7` (from `claude/lifelib-asset-alm-library-s3l80l`): scripts and results, this folder. modelx-cython `/home/user/alm_build/m2-w7-mxcy`, branch `alm/m2-w7` from `alm/m2-n1` (703af87). modelx: not changed (`/home/user/alm_build/m2-modelx`, used read-only, and as the wheel `modelx-0.33.0`). |
| Compiler commits | c941d7e zero pages (candidate 2); 6669a87 incremental-build fix (candidate 7c); 7fd7f33 warning for indexed array References (candidate 7b) |
| Outputs | `/root/alm_build/m2/w7/` (venvs, wheels, builds, copies) |
| Timing | `quiet-run`, `taskset -c 3`, 5 fresh processes per configuration, configurations interleaved round by round, and every timed process started by `waitq.py` (core 3 less than 10 % busy over 1 s). Load average at the start of the timed processes: 0.6 to 1.0 unless stated. |

Marks: [measured] = read from the named file in `results/`; [inferred] = reasoning or reading of
code, not measured. Medians and ranges are over the 5 processes (`summarize.py` → `results/summary.json`).

## Summary

| # | Candidate | Done | Effect | Size | Recommendation |
|---|---|---|---|---|---|
| 1 | Prebuilt binaries (kernel wheels, model wheels, no compiler) | Built and run | Clean venv without a compiler runs K live, exported and compiled, bit-equal; speeds in §1c | wheel staging ~250 lines of scripts, no source change | **Adopt** the wheels; **adopt** kbook's plain-order fallback (≈10 lines, owner W1) |
| 2 | Zero-page allocation of dense caches | **Implemented** (c941d7e) | Item creation C 19.7 → 0.02 ms, K+ 22.6 → 1.07 ms, DV01 Valuation 0.41 → 0.042 ms; repeat run C at 100 33.0 → 16.2 ms, K+ 24.0 → 2.6 ms | 26 lines, 1 file | **Adopt** |
| 3 | Clear operation | Sized | With candidate 2 a new item costs tens of µs; clear buys memory return, not speed | M, 150–250 lines | **Defer** |
| 4 | Free-threaded compiled model | Built and run (K asset model, lite liability) | GIL stays off; K bit-equal at 1 and 4 threads, 3.1× on 4 threads at 5,000; liability collect bit-equal at 1 worker, **not at 4** (rounding order, ≤1.8e-14) | directive only; deterministic reduction S–M | Adopt directive; fix collect reduction |
| 5 | Lock on locked-Space misses | Upper bound measured | Removing every lock: full DV01 1,050 collect 6.725 → 6.717 s; lite 0.181 → 0.186 s: no effect | M (60–100 lines) | **Reject** |
| 6 | Translation time | Profiled | top costs named (libcst metadata and walks about half); three small changes tried, no gain | M–L | **Defer** (sized) |
| 7a | Collect buffer view | Sized | 0.16 ms per path (N3) | S–M, two repos | **Defer** |
| 7b | Typed array References / warning | Warning **implemented** (7fd7f33) | names the Reference (L42) | 50 lines with test; typed refs M | Adopt warning; defer typed refs |
| 7c | Incremental-build defect | **Implemented** (6669a87) | defect reproduced (segfault) and fixed | 53 lines with test | **Adopt** |

Proof for the three implemented compiler changes (all three in one tree, 7fd7f33):
- modelx-cython suite: 552 passed, 8 skipped with c941d7e (`results/suite_zp_tail.log`), and **554 passed, 8 skipped with all three (7fd7f33)** (`results/suite_final.log`; the two added tests are the new ones).
- DV01 SEC: S0a's full build (`full_build.sh`, clang -O0, 192 s) with 7fd7f33: collect and pooled reports both
  give DV01 1213.0078861005604 and CS01 1532.7233241098002 [measured, `results/report_full_w7.json`].
- N1/N2/N3 checks touched:
  - **W6 forms C and K+.** Rebuilt with the zero-page change, they are bit-equal to W6's (b) reference in
    the first and repeat runs of all 40 processes (with and without the change) (`zpcost.jsonl`, `equal_first_repeat`).
  - **Form K.** Compiled with the W7 compiler (`build_model.py`; for 3.14t, with all three commits), it is
    bit-equal at 100 and 5,000 (`time_nocc.jsonl`, `ft.jsonl`).
  - **N3's lite liability.** Rebuilt with 7fd7f33 (for 3.14t, `ft_lite.sh`), with one collect worker, it
    gives N3's digests on its own book and on 1,050 policies (5872350f…, f008cca4…, `ft.jsonl`).
  - **The full DV01 copy with the zero-page alloc** (`lock/full_zp`) gives `full_lock`'s digest on 1,050
    policies and DV01 1213.0078861005604 on its own book (`results/lock_proof.jsonl`).

## 1. Prebuilt binaries

### 1a. Kernel wheels, `.pxd` shipped and versioned

**Built** (`wheels/stage.py`, `wheels/build_wheels.sh`; no source edited, copies staged)
[measured, `results/wheel_build_times_cp313.txt`, `..._cp314t.txt`]:

| Wheel | Contents | Build time (cp313 / cp314t) |
|---|---|---|
| `almcore` | the core package; `marketlib/context` and `assetlib/legkern` compiled; `.pxd` shipped | 21.4 / 16.8 s |
| `k17` | `m2/kern17/vkern.py` | 10.2 / 7.7 s |
| `nkern` | nlegkern, nstep, kbook, kbookb, kreal, caller; `.pxd` shipped | 59.5 / 53.4 s |

- Every module is compiled with the `freethreading_compatible` directive.
- The wheels are tagged `cp313-cp313-linux_x86_64` and `cp314-cp314t-linux_x86_64`. There is no
  manylinux repair (auditwheel), so they are for this machine's glibc.
- `nkern` writes `nkern/_abi.py`, holding `VERSION`, the sha256 of each shipped `.pxd` and of almcore's
  `context.pxd`, and `ABI`, a hash over all of them.
- `nkern` requires `almcore==` the same version, because its `.pxd` cimport `MarketContext`.

**k17 and dependencies.**
- The M2 path set-up (`m2/valuers.py`) imports a third compiled kernel, `k17`. Before it was wheeled it
  compiled itself on first use.
- `almcore.mandate` needs scipy and highspy. They are not yet in almcore's `install_requires`; the next
  wheel build should add them.

**Clean venv `venv-nocc`** (`venvs.sh`; 3.13.18; numpy 2.5.5, pandas 3.1.2, scipy, highspy, Cython, modelx
0.33.0 fork wheel, the three kernel wheels, the model wheels):
- Run with `nocc.sh`: an empty environment, PATH = the venv's bin only, `CC`/`CXX` pointing at nothing.
- `w7info.where()` records that cc, gcc, clang and c++ are all absent, and that every kernel module loads
  from site-packages (`results/time_nocc.jsonl`, `where`).
- W6's form K runs bit-equal to W6's (b) reference live (modelx), exported (pure Python) and compiled, at
  100 and 5,000 instruments: 30 processes, digests 79d80deb… (100) and d860f168… (5,000), the same as
  in W6's own environment [measured].

### 1b. A compiled model built in one environment, loaded in another: what ties it to the build

- **Model wheel.** `wheels/model_wheel.py` wheels the compiled package `W6K_nomx_cy` (built by
  `build_model.py` in `venv-build` against the installed kernel wheels, 21.9 s) as
  `w6k_model-0.1.0-cp313-cp313-linux_x86_64.whl`. It requires `nkern==0.2.0.dev0` and records the ABI it was
  compiled against in `_w7_kernels.json`.
- **Exported twin.** The exported twin is `w6k_export-0.1.0-py3-none-any.whl`.
- **Cross-environment load.** W6's model built in W6's environment (against W6's kernel build directory)
  also loads and runs bit-equal against the wheel kernels [measured, `ties.jsonl` case `run`, tie `w6build`].

Each tie was tested in its own process of `venv-tie` (no compiler), with kernel wheels swapped by `uv`
(`ties.sh`, `ties.py`) [measured, `results/ties.jsonl`]:

| Tie | What was changed | Result |
|---|---|---|
| none | wheels as built | imports, runs, bit-equal; `same_abi` True |
| kernel C signature | `nkern` rebuilt with `kbookb.k_mv(..., long t)` (was `int`), same version number | **import fails**: `TypeError: C function nkern.kbookb.k_mv has wrong signature` (Cython checks cimported functions at import) |
| kernel type layout | `nkern` rebuilt with a member added first to `cdef class KBookB` | **imports with only a RuntimeWarning** ("KBookB size changed … Expected 1016 … got 1528"); runs bit-equal here, because the model does not read KBookB's fields directly. The ABI stamp differs (`same_abi` False); nothing else would catch it |
| NumPy's OpenBLAS location | `numpy.libs` moved (the loader still finds it via `LD_LIBRARY_PATH`), as with NumPy from conda, macOS, Windows | **import fails** in `kbook`: `ImportError: NumPy's bundled OpenBLAS not found`. It blocks contract (b) too: `kbookb` cimports `kbook` (PathTab), although DDOT is used only by form K contract (a)'s `KBook` |
| same, `nkern` variant `plainblas` | `kbook._ddot_address` returns 0, as `kreal` does; the two DDOT call sites use a plain sequential dot when DDOT is NULL | imports and runs bit-equal (contract (b) never calls DDOT); also bit-equal with BLAS present |
| declared ranges | W6's form C compiled for `i < 541`, run on the 5,000-instrument book | `IndexError: Run.pv_u: argument index out of range. Expected i in [0, 541)` (no crash) |
| data type | one array Reference given as float32 / int64 instead of float64 | `ValueError: Buffer dtype mismatch, expected 'const double' but got 'float'` / `'long'` |
| NumPy version | numpy 2.2.6 instead of 2.5.5 (`venv-np`) | runs bit-equal (the kernels and models use no NumPy C API: only `import numpy` and the buffer protocol) |
| sampled book | the model compiled from a 100-instrument sample, run on 5,000 | runs bit-equal. The pickled sample arrays in `_mx_pickled` are replaced by `attach`; the ranges, not the sample, bound the book |
| interpreter | the cp313 package put on the path of 3.14t | the `.so` files are not loadable there, so Python imports `_mx_classes.py` in Cython's pure-Python mode and fails with `AttributeError: __spec__` (§4); pip refuses the cp313 wheel |

Not ties [inferred, code read]:
- the C compiler and flags (S0a: bit-equal at every level and compiler);
- the build machine, other than glibc and the CPU baseline: `-march` is not set, so x86-64 baseline.

Builds are not byte-reproducible [measured]: pickle ids in `_mx_classes.py` differ between two builds of
the same model. A hash of the package therefore cannot identify a build; `_w7_kernels.json` and `_abi.py`
can.

**What a model wheel must record (proposed):**
- interpreter tag (the wheel tag does it);
- `nkern` version and ABI stamp (`_w7_kernels.json`, checked at import against `nkern._abi`; the layout case
  shows Cython's own check is only a warning);
- the declared ranges and sampled dtypes (`_mx_refs.json` and `_mx_admission.json` exist; `bind` already
  enforces dtype and ndim).

### 1c. A user without a C compiler

Medians [min, max] of 5 processes, W6 form K, core 3 [measured, `results/time_nocc.jsonl`, `summary.json`].
`nocc` is the clean venv from wheels; `dev` is W6's environment.

| Runtime | n | nocc first | nocc repeat | dev first | dev repeat |
|---|---|---|---|---|---|
| compiled (model wheel) | 100 | 14.9 ms [14.5, 15.3] | 2.66 ms [2.50, 3.21] | 14.2 ms | 2.53 ms |
| compiled | 5,000 | 43.6 ms [40.2, 51.7] | 32.0 ms [30.3, 35.2] | 40.9 ms | 29.9 ms [27.9, 30.2] |
| exported Python + kernel wheels | 100 | 32.5 ms [30.2, 46.1] | 16.3 ms [15.8, 21.3] | 29.8 ms | 15.9 ms |
| exported | 5,000 | 64.8 ms [58.0, 67.9] | 46.6 ms [43.0, 50.5] | 60.2 ms | 45.2 ms |
| live modelx + kernel wheels | 100 | 261 ms [229, 466] | 283 ms [242, 485] | 235 ms | 252 ms |
| live | 5,000 | 268 ms [258, 275] | 302 ms [265, 307] | 290 ms | 318 ms |

- **Set-up before the first run** (imports, path, arrays, model load, fill): 0.82 s at 100 and 1.22 s at
  5,000 compiled, the same in both environments. Live adds a 0.12 s model load.
- The clean venv runs at the development environment's speed:
  - At 100 the medians differ by less than 5 %, within the ranges.
  - At 5,000 the compiled first and repeat runs are 6–7 % slower in the median, and their ranges just
    touch (repeat 30.3–35.2 against 27.9–30.2 ms).
  - The two compiled packages are separate builds of the same source (the wheel's by `build_model.py`,
    W6's by W6), with the same kernels' source.
- Exported Python on kernel wheels is about 6× (100) and 1.5× (5,000) the compiled repeat. In form K the
  per-instrument work is in the kernel, so the exported model only pays for its month-level Cells.

**What such a user can do:**
- run the exported model (pure Python) and the live model on the kernel wheels, at the speeds above;
- run a prebuilt compiled model wheel for the same interpreter, `nkern` ABI, declared ranges and dtypes;
- change inputs and books within the declared ranges (`attach`/`bind`).

**What they cannot do:**
- compile a model, or rebuild for wider ranges, new Cells or changed formulas;
- run a compiled model on another interpreter (§4);
- run anything that imports `kbook` (both contracts today) when NumPy's OpenBLAS is not in the Linux pip
  wheel's `numpy.libs`.
  - `kreal` returns DDOT = NULL and sets `PLAIN = 1` instead; `set_plain(1)` then runs everything in plain
    sequential order, with no OpenBLAS tie.
  - kbook has no such fallback. The `plainblas` variant shows that about 10 lines give it one, with
    contract (b) still bit-equal.

**Recommendation:**
- Adopt the three kernel wheels with the ABI stamp, plus a check at import of a compiled model (compare
  `_w7_kernels.json` with `nkern._abi.ABI`; about 10 lines in the model's `__init__`, or in the runtime).
- Adopt kbook's plain-order fallback. This is an edit to `kbook.pyx`, which belongs to W1/W2, so it is
  recommended to them, not made.
- Add scipy and highspy to almcore's requirements.
- **Size:** the staging scripts are about 250 lines. No kernel source is changed.
- **Risk:** low. The wheels are copies of the sources.
- **Fallback:** the current source-tree builds with a compiler.

## 2. Item creation: zero pages for dense caches and flag arrays (implemented)

**Change (c941d7e, `modelx_cython/_mx_sys.pxd`, 26 lines in the verbatim C).**
- In `__mx_values_alloc`, the two memsets (everything outside the values region, which holds the dense flag
  arrays) call `__mx_zero`.
- On Linux, for a range of at least 256 KiB, `__mx_zero` replaces the whole pages with zero-fill-on-demand
  pages (`madvise(MADV_DONTNEED)` on the private anonymous memory that malloc and mimalloc hand out), and
  memsets the partial pages at the ends.
- Other systems, a failed madvise, or `-DMX_NO_ZERO_PAGES` keep memset.
- A page that is never written, such as the flags of instruments beyond the book, is never touched.

**Measured** (`zp_build.sh` rebuilt W6's C and K+ with the change, `zp`, and with `CPPFLAGS=-DMX_NO_ZERO_PAGES`,
`nozp`, from the same tree; `zp_time.sh`/`zpcost.py`; the DV01 Valuation item from `lock/full_zp` against
`lock/full_lock`, `zp_dv01.py`) [measured, `results/zpcost.jsonl`]:

| Build | Item creation, nozp → zp | RSS per item | Repeat run at 100 | Repeat run at 5,000 |
|---|---|---|---|---|
| C (declared i < 5,441) | 19.7 ms → **0.02 ms** | 44.1 → 0.04 MB | 33.0 → **16.2 ms** | 566 → 467 ms (ranges 437–680 / 442–617) |
| K+ (declared i < 5,441) | 22.6 ms → **1.07 ms** | 52.7 → 2.7 MB | 24.0 → **2.6 ms** | 53.2 → **29.5 ms** |
| DV01 Valuation item (basicsize 1.5 MB) | 0.41 ms → **0.042 ms** | 0.95 → 0.10 MB | – | – |

- First and repeat runs of C and K+ are bit-equal to W6's (b) reference in every process.
- The full DV01 copy with the change gives the same digest on 1,050 policies, and DV01
  1213.0078861005604 on its own book.
- K+'s repeat at 5,000 (29.5 ms) is now K's (W6: 27.8 ms). The "cost of detail" W6 measured was this memset.
- The full DV01 collect at 1,050 policies does not change: 6.725 s [6.656, 7.111] memset against 6.769 s
  [6.570, 6.981] zero pages. Native collect reuses one spare item per worker (`_mx_reset_root_*`, a plain
  memset per coordinate), so it creates almost no items.
- Item creation is now a page-table operation. Pages are faulted in on first write, so a run that writes
  most flags pays the zeroing then, not up front [inferred].

**Risk:** low.
- Linux only, with a fallback to memset.
- The full suite passes (552 passed, 8 skipped with this change alone; 554 with all three).
- `MADV_DONTNEED` on private anonymous memory is defined to read back as zeros. A custom allocator handing
  out shared or file-backed memory would break this; CPython's pymalloc, glibc malloc and mimalloc do not
  do that [inferred].

**Recommendation: adopt.** **Fallback:** memset (`-DMX_NO_ZERO_PAGES`).

## 4. Free-threaded Python (3.14t): whole compiled models

**Environment.**
- Kernel wheels built for 3.14t (`cp314t`, with the `freethreading_compatible` directive).
- Clean venvs `venv-ft` (run, no compiler, via `nocc.sh`) and `venv-ft-build`.
- W6 form K (the N1/N2 asset model, contract (b)) compiled for 3.14t with the W7 compiler
  (`build_model.py`, 23.1 s) and installed as a cp314t model wheel.
- The lite liability (N3's horizon-600 build) compiled for 3.14t with clang -O0 (`ft_lite.sh`, 54 s).
- The first lite attempt failed: openpyxl was missing from `venv-ft-build` (lifelib's model reads an Excel IO
  spec). Its records are moved to `/root/alm_build/m2/w7/discarded/`.

**GIL status** [measured, `results/ft.jsonl`]:
- With the directive in every kernel, `sys._is_gil_enabled()` is False after all imports (numpy, pandas,
  scipy, highspy, modelx, almcore, k17, nkern, the compiled model) and at the end, in every 3.14t process.
  No import warning names a module.
- With `nkern` rebuilt without the directive (variant `nofree`), the GIL is turned on at import:
  "The global interpreter lock (GIL) has been enabled to load module 'nkern.nstep', which has not declared
  that it can run safely without the GIL". `nstep` is the first nkern module imported. Results stay
  bit-equal; the threads just do not run in parallel.
- modelx-cython's compiled model modules declare it themselves.

**Asset model, form K** (`ft_all.sh`, `ftrun.py`).
- Run[0.0] first, then four items `Run[b0 + i]`, `value(599)` each, run one after the other or in 4 threads
  started by a barrier.
- 3 processes per row, under quiet-run, not pinned (4 threads need 4 cores) [measured]:

| Interpreter | n | 4 items, 1 thread | 4 items, 4 threads | first run vs reference | digests |
|---|---|---|---|---|---|
| 3.14t, GIL off | 100 | 8.8 ms [8.6, 10.1] | 11.9 ms [10.7, 13.2] | bit-equal | equal to 3.13 |
| 3.14t, GIL off | 5,000 | 121.4 ms [119.0, 132.1] | **39.2 ms [36.8, 39.9] (3.1×)** | bit-equal | equal to 3.13 |
| 3.13 | 100 | 9.6 ms | 13.0 ms | bit-equal | – |
| 3.13 | 5,000 | 129.8 ms | 127.9 ms (no gain) | bit-equal | – |

- Every item's 600 values and cash_rep are bit-equal between 3.13 and 3.14t, and between 1 and 4 threads (one
  digest set per n).
- At 100 instruments an item takes about 2 ms, so starting 4 threads costs more than it saves.

**Liability, lite** (`ft_lite.sh`, `lock_run.py`). `Valuation.collect(-1, 1, -1)` with `_mx_collect_workers`
1 or 4, 3 processes each [measured, `results/ft.jsonl` kind `lite`]:

| Build | book | 1 worker | 4 workers | results |
|---|---|---|---|---|
| 3.14t, clang -O0 | 14 points | 37.7 ms | 57.8 ms | 1 worker: bit-equal to 3.13 (digest 58723…); **4 workers: a different digest in every process** |
| 3.14t, clang -O0 | 1,050 | 990 ms | **314 ms (3.2×)** | the same |
| 3.13, gcc -O3 (N3's `liab_O3`) | 1,050 | 184 ms | 181 ms | bit-equal at 1 and 4 |

- The 3.14t and 3.13 builds use different C optimisation levels, so their times are not comparable. The
  scaling within 3.14t is.
- **The 4-worker liability collect on 3.14t is not bit-equal** [measured, `results/ft_lite_cmp.jsonl`: fresh
  processes, against a 1-worker run]:
  - 238–259 of the 601 sums differ on the 14-point book, with a largest relative difference of 4.3e-16;
  - 471–476 differ on the 1,050 book, largest 1.8e-14;
  - the runs also differ from one another.
- Cause [inferred from `_mx_native_collect.pyx` and the sizes]: the collect's sums are worker-local. Which
  policies a worker adds depends on thread scheduling, so the order of additions changes. It is a rounding
  difference, not a race; a wrong value would not be 1 ulp.
- On 3.13 the 4 workers do not run in parallel ("threads on free-threaded Python", `collect.py`), so the
  order is fixed.
- **Fix, sized:** a deterministic reduction in `_mx_native_collect.pyx`.
  - Write each coordinate's numeric outputs to its own row, as the individual section already does, and sum
    the rows in coordinate order once all workers finish.
  - Memory is width × coordinates × 8 bytes (601 × 1,050 × 8 = 5 MB).
  - S–M, about 40 lines plus a test.
  - Until then, the brief's bit-equality rule holds on 3.14t only with 1 collect worker. Multi-worker
    collects agree to about 1e-14 relative.

**Interpreter tie** [measured, `results/ft_tie.txt`].
- The cp313 compiled package on 3.14t's path does not load its extension modules: the suffix
  `.cpython-313-x86_64-linux-gnu.so` is not among 3.14t's `EXTENSION_SUFFIXES`.
- Python falls back to `_mx_classes.py` in Cython's pure-Python mode, which fails with a misleading
  `AttributeError: __spec__` at `from cython.cimports.W6K_nomx_cy import _mx_sys`.
- The wheel's tag (`cp313-cp313`) keeps pip and uv from installing it there in the first place.
- N3's `nlink.load_sec` already checks that `_mx_classes` loaded as `.so`. A compiled package could do the
  same check in its own `__init__` and name the interpreter it was built for. That is about 5 lines;
  recommended along with the ABI check in §1.

**Recommendation:**
- **Adopt** the directive in all kernel builds; it costs nothing on 3.13.
- 3.14t runs a whole compiled asset model bit-equal with the GIL off, 3.1× on 4 threads at 5,000.
- **Open:** the deterministic collect reduction, before multi-worker liability collects are used on 3.14t
  where bit-equality is required.

## 3. A clear operation for compiled models (row #5): sized, not built

**Today** [inferred, code read]: a compiled model has no clear. The exported runtime's `_mx_clear_model`
(PC3) is removed from the compiled runtime by `cli._strip_export_hooks`. The reset is a new item; L43 says a
Reference change after a compiled run leaves an item unchanged.

**Design**:
- **Basis.** `collect.reset_function` already generates, per class, `_mx_reset_root_<cls>(root)` in the
  class `.pxd`. It returns an item to the state of a new object, for native collect's spare-item reuse: every
  object field to None, every C field to zero bytes, the values left behind their flags.
- **Change 1, `collect.py` + `transformer.py`.** Generate a second function, `_mx_clear_<cls>(self)`. It resets
  only the caches: `_has_*`, `_v_*` dict caches, `_spill_*`, numeric caches, held-array `_ready` flags. It
  keeps References, parameters and child Spaces. Large flag arrays are zeroed with `__mx_zero` (candidate
  2), so a clear costs about what a new item costs.
- **Change 2, `_mx_sys.py`.** A public method:
  - `BaseSpace.clear_cache()`: the Space's own caches, plus `_mx_items.clear()` for its ItemSpaces;
  - `mx_model.clear_all()`: every static Space.
  - It refuses while the model lock is held by a collect.
- **Kernel state.** State held by a Cell (form K's `KBookB`) goes with the Cell's cache and is rebuilt on the
  next call. Kernel objects held in References are the user's.
- **Scope rule.** An item-level clear is safe only for a class whose caches no other class reads (the
  compiler knows the readers from `usage`). Otherwise clear the model.
- **Size:** M, 150–250 lines plus tests. **Risk:** medium (a missed cache field gives stale results without
  an error).

**Fallback without it:** a new item per run.
- Item creation before candidate 2: K 1.1 ms, C 16.5 ms, K+ 19.4 ms (W6 [measured]).
- After candidate 2: see §2, tens of µs.
- So clear no longer buys speed. What it buys is returning memory without deleting items, and a reset
  after a Reference change.

**Recommendation: defer.** Revisit if W2's path items need memory returned in place (#31).

## 5. The Python lock on locked-Space misses (c7): upper bound measured, rejected

**Today:** each cache miss of a locked Space runs `with self._mx_lock:` (a Python `threading.RLock`).
- Sites: 317 in the full DV01 SEC model, 104 in the lite liability.
- Native collect gives each collect item tree its own private RLock (`collect.py`); workers = 1 still
  takes it on every miss.

**Upper bound** (`lock_build.sh`, `lock_time.sh`, `lock_run.py`):
- Copies of two existing builds. `dv01-9599` (full, compiler 9599e52) and N3's `liab_O3` (lite, 703af87).
- In the `nolock` copies every `with self._mx_lock:` is replaced by `if True:`. Both copies are
  re-cythonized and compiled with the same flags (gcc -O3 -g).
- One worker, so the nolock copy is correct.

| Build, book | lock: median [min, max] | no lock: median [min, max] | Results |
|---|---|---|---|
| full DV01, 1,050 policies, `collect_report` (1 path, 3 years) | 6.725 s [6.656, 7.111] | 6.717 s [6.553, 7.179] | digest 183fc848… both |
| lite liability, 1,050 policies, `Valuation.collect(-1, 1, -1)` | 0.181 s [0.177, 0.188] | 0.186 s [0.179, 0.213] | digest f008cca4… both |
| lite liability, its own 14 points | 20.9 ms [20.2, 44.3] | 20.0 ms [19.3, 24.6] | digest 58723…, both |

[measured, `results/lock_time.jsonl`; DV01 of both full copies on their own book = 1213.0078861005604,
`results/lock_proof.jsonl`]

- **Removing every lock entirely changes nothing measurable.** The differences are smaller than the
  ranges. An uncontended RLock acquire and release on a miss is small next to the formula the miss runs
  [inferred].
- **What a change would have cost** [inferred, code read]. An unlocked branch for `self._mx_lock is None`:
  - in `transformer._locked_body`;
  - in the spill site, `numeric_cache.py:142` and the exported dict-cache bodies, all of which use
    `with self._mx_lock` and would fail on None;
  - in `locked_entries.py`, which pattern-matches the body shape;
  - in `collect.py`, which sets the private lock to None for one worker.
  - That is 60–100 lines plus tests, size M. A C-level lock (PyMutex) is also M.

**Recommendation: reject.** **Fallback:** today's RLock.

## 6. Build time: the translation step profiled

Input: the lite liability build of N3 (`liab_clangO0`'s export, sample and spec), `--translate-only`
(`xlat_prof.py`).
- Pinned to core 3. These runs were not under quiet-run; my own test suite was running on cores 0–2 (load
  about 2.5).
- Wall time 36.1 and 36.5 s with the 2 ms stack sampler, against 36.1 s unsampled in N3 [measured,
  `results/xlat_base_sample*_phases.txt`].

**Phases** [measured, `xlat_base_sample2_phases.txt`]:

| Phase | Time |
|---|---|
| trace | 6.2–6.4 s |
| parse and build | 4.6 s |
| usage | 0.9–1.1 s |
| transform | 7.6 s |
| cache entries | 4.4 s |
| formula passes | 11.1 s |
| setup | 0.8 s |

The full DV01 (`results/full_w7_compile_phases.txt`): trace 113.0 s, translation 54.6 s (formula passes 20.7,
transform 12.8, parse 9.9, cache entries 7.6).

**Profilers.**
- cProfile inflates the run 3.3× (118 s), and its cumulative times are inconsistent: callers recorded with 0
  calls. It is kept only for self times (`results/xlat_base_cprofile.prof`).
- The stack sampler gives inclusive time per modelx-cython function (`results/xlat_base_sample2.json`).

**Top costs** (innermost modelx-cython frame, so libcst below it is included; seconds of the 36.5 s run)
[measured]:

| Cost | Seconds |
|---|---|
| `syntax.children` (libcst `node.children`, the generic tree walk under every pass) | 4.1 |
| `parser.__init__` (libcst parse of the exported module) | 3.8 |
| `scopes.Names.__init__` (a libcst visitor collecting names) | 3.2 |
| sample run itself under the tracer (`cli.run_sample`) | 3.0 |
| `formula_passes.lower_formula_semantics` (a whole-module libcst `ScopeProvider`) | 3.0 |
| `scopes.CstFacts.__init__` (libcst `ExpressionContextProvider` per formula) | 2.9 |
| `transformer.transformed` | 2.3 |
| tracer callbacks (`_on_start`, `_on_return`, `_add_arg_vals`, `log`) | 3.6 |

Inclusive by pass:
- `transformer.transformed` 7.1 s;
- `lower_formula_semantics` 6.1 s;
- `parser` 4.7 s;
- `lower_entries` 4.1 s;
- `lower_locked_entries` 3.3 s.

In all, libcst metadata and visitor dispatch is about half of translation [inferred from the table].

**Small fixes tried.** Each output was checked byte-identical to the base output (`diff -rq`):
1. One `shared_facts()` block spanning cache entries and formula passes: 35.2 s
   (`xlat_shared_facts_phases.txt`). No gain: formulas change between the phases, so the facts are not reused.
2. `Names` built with `syntax.walk` instead of a libcst visitor: 36.8 s (`xlat_names_walk_phases.txt`).
   No gain.
3. `kept_children()` around the whole translation: 35.3 s, 516 MB peak (`xlat_keep_children_phases.txt`).
   Within noise.

None was kept.

**Sized.** None of these is small enough to make in W7.
- **(a)** Replace `CstFacts`'s `ExpressionContextProvider` with a direct visitor of binding targets
  (Assign, AugAssign, For, With, comprehension, Del, NamedExpr, Import). This removes most of the 2.9 s.
  M, about 100 lines. Risk medium: every specialization pass reads these facts.
- **(b)** Compute the builtin-shadowing check of `lower_formula_semantics` from module-level statements rather
  than a whole-module `ScopeProvider`. It saves up to 3 s, but `_fold_isinstance` still needs scopes per
  formula. M.
- **(c)** A faster `children` (dataclass fields instead of libcst's collector visitor). Order is not
  guaranteed equal, and passes depend on it. M, risky.
- **(d)** Splitting translation units, to parallelize the C compile:
  - Every top-level Space of a package is in one `_mx_classes` module. Splitting siblings needs cross-module
    cimports between siblings.
  - It pays only with gcc -O3 (full model: 192–263 s for one C file), not with S0a's clang -O0 (6.9 s).
  - L, not recommended while clang -O0 is the prototyping build.
- **The trace** (6.4 s lite, 113 s full) is the larger lever on the full model. Half of it is the sample's
  own run [measured, lite]. Incremental tracing (PC5) is outside W7.

**Recommendation: defer** (a) and (b) together, about 5 s of 30 s lite translation (17 %) [inferred].

## 7. Smaller items

### 7a. Buffer view on a collect sum (N3): sized

**Today** [code read]:
- `NativeCollect.sums` is a C array of a `NumericValue` union (`double floating` / `long long integer`, 8
  bytes; `_mx_native_collect.pxd`).
- `CollectResult.sum.<field>` materializes a `CollectedSeries` (a `dict` subclass of boxed floats) in
  `_mx_collect.py`. That file is written by the modelx exporter, not by modelx-cython.
- N3's link reads `cf[k]` 600 times per path (0.16 ms, N3 [measured]).

**Design:**
- **`_mx_native_collect.pyx` + `.pxd` (about 40 lines).** A `cdef class SumView` with `__getbuffer__` /
  `__releasebuffer__`:
  - format `d`, read-only, `shape = (width,)`;
  - `buf = &owner.sums[field.offset].floating` (the union is 8 bytes, so the float members are contiguous
    with stride 8);
  - it holds a reference to its `NativeCollect`.
  - `NativeCollect.sum_view(field)` returns it for a FLOAT field with contiguous integer keys (`keys == NULL`)
    and no wide-integer fallback.
- **`_mx_collect.py` in the modelx fork's exporter (about 15 lines).** The native `CollectedSeries` gains
  `array` (that view, or None). `np.asarray(s.cf.array)` is then one copy-free read.
- **N3's `nlink`.** `pay_vec = -np.asarray(...)`.
- **Size:** S–M across two repositories, with a test of about 30 lines. **Risk:** low.
- **Effect:** 0.16 ms per path.
- **Fallback:** the 600 dictionary reads.

**Recommendation: defer** until per-path time matters (W2 at many paths: 1,000 paths save 0.16 s).

### 7b. Typed array References (L42): warning implemented, typing sized

**Implemented (7fd7f33, 50 lines with test).** `held_arrays.warn_indexed_array_refs`, called per formula from
`transformer._rewrite_powers`, logs one warning per Reference. The Reference must be `self.<ref>`, be
subscripted in a formula, and have a sampled value that is a numpy array:

> Reference 'Projection.arr' holds a numpy array (dtype <f8, 1-d) that formulas index; its elements are
> read as Python objects. A zero-argument cached Cell returning the array is read as a typed memoryview
> (index that Cell instead).

- Test `test_build_diagnostics.py::test_indexed_array_reference_is_named_once` passes. The full DV01 build
  logs none: it reads its arrays through Cells.

**Typed References, sized.**
- Extend `held_arrays`. In an item class, a full-index subscript of `self.<ref>` whose `RefInfo.array` is
  `(dtype, ndim)` with a numeric dtype becomes a held-field read: `_mx_ta_N = self.ref` once per item, typed
  `const <ctype>[:, ...]`. That is the mechanism the held typed Cells use today.
- Static classes need a typed shadow attribute set where References are assigned (`_mx_copy_refs`, `bind`,
  attach).
- Ties: the same as a typed Cell. Dtype is enforced by `bind` (§1b: a float32 array fails with "Buffer
  dtype mismatch"). A Reference reassigned after an item's first read is not seen by that item (L43).
- **Size:** M, 80–150 lines plus tests.
- **Effect:** L42's 2.96 → 0.94 s for form C, which the zero-argument Cell already gives.

**Recommendation:** adopt the warning; defer typing.

### 7c. The incremental-build reuse defect: implemented

- **Defect** (review M1, PC5 [inferred there]). `incremental.reuse_unchanged` decided per module on its own
  source. Cython's dependency check does not see the generated cimports.
- **Reproduced** [measured, `results/incremental_before_fix.log`]. Add a Cell to a child Space and rebuild
  with `--incremental`:
  - the unchanged parent is reused;
  - its import warns "`_c_C size changed ... Expected 208 ... got 216`";
  - the process dies with **SIGSEGV** (exit -11).
- **Fix (6669a87).**
  - Any generated `.pxd` that differs from the previous build's, or is new or removed, compiles every module.
    A formula-only change keeps every `.pxd` and stays incremental (PC5's measured case).
  - The fingerprint adds a sha256 of the modelx-cython `.py/.pxd/.pyx` sources.
  - The test covers the review's two reproducers: a Cell added, and a spec-only range change.
  - 28 lines in `incremental.py`, 30 in the test. Both incremental tests pass
    (`results/incremental_after_fix.log`).
- **Not done:** the finer, transitive rule (reuse a module whose cimported `.pxd` closure is unchanged). It
  needs cimport resolution over three spellings (`from pkg cimport`, `from . cimport`,
  `cython.cimports`). M. Only pays when a declaration change touches a few Spaces of a many-Space package.

## Failures, discarded runs and load

- **First nocc campaign discarded.** Another worker's unpinned callgrind (`/root/alm_build/m2/w0/...`) ran
  on core 3 at 80 % and doubled the times. The run was stopped and its file moved to
  `/root/alm_build/m2/w7/discarded/time_nocc_attempt1_callgrind_on_core3.jsonl`. From then on every timed
  process waits for core 3 to be idle (`waitq.py`; its lines, with the load, are in
  `results/queue_*.log`).
- **First ties run.** `nocc.sh` dropped `LD_LIBRARY_PATH`, so moving `numpy.libs` broke NumPy itself; a
  wrong key was also used in the dtype case. That run was moved to
  `/root/alm_build/m2/w7/ties_attempt1.jsonl`.
- **First 3.14t lite build.** openpyxl was missing (§4). Its records are discarded.
- **Machine and load.**
  - Load average at the start of timed processes: 0.6–1.0 (nocc, lock, DV01 zero pages); 1.0–2.2 (C and K+
    zero pages: other workers between my processes, core 3 idle at each start).
  - The translation profiles ran outside quiet-run, on core 3, with my test suite on cores 0–2 (load
    about 2.5).
  - The 3.14t runs ran under quiet-run, not pinned.
- **Builds run once.** Repeated: the zero-page check (one trial before the campaign, consistent).

## What remains open

- The deterministic reduction for multi-worker native collect (§4). Without it, 3.14t liability collects
  are bit-equal only at 1 worker.
- Kernel-side recommendations, not made here (the files belong to W1/W2):
  - kbook's plain-order fallback (§1c);
  - almcore's scipy/highspy requirements;
  - an ABI and interpreter check at import of a compiled model (§1b, §4).
- Not measured: wheels on another Linux (no manylinux repair), macOS or Windows; a contract (a) run with
  `set_plain(1)` and no OpenBLAS (kreal has the switch, kbook's KBook does not).
- Sized, not built: clear (§3), translation speed-ups (§6), buffer view (§7a), typed References (§7b), the
  transitive incremental rule (§7c).

## Files

- Scripts (this folder):
  - wheels: `wheels/stage.py`, `wheels/build_wheels.sh`, `wheels/model_wheel.py`, `venvs.sh`;
  - harness: `cenv.py`, `w7info.py`, `nocc.sh`, `crun.py`, `build_model.py`;
  - ties: `ties.py`, `ties.sh`;
  - timing campaigns: `campaign_nocc.sh`, `waitq.py`, `zp_build.sh`, `zpcost.py`, `zp_time.sh`,
    `zp_dv01.py`;
  - lock: `lock_build.sh`, `lock_run.py`, `lock_time.sh`;
  - free-threading: `ftrun.py`, `ft_all.sh`, `ft_lite.sh`, `ft_lite_cmp.py`;
  - translation profile and DV01 proof: `xlat_prof.py`, `full_build.sh`;
  - drivers: `queue.sh`, `summarize.py`.
- Results: `results/` (jsonl per study, `summary.json`, logs, translation samples).
