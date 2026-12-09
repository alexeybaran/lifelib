# Pilot code review: facts for the coordinator — PART 1

**PART 1, 2026-12-09.** Per the owner's instruction, this part holds only what the harmonisation will not
change: the architecture per platform (1); the capability list and counting tools, ready to run (2); the
incumbent framework traced at pilot scope and counted whole (3); what each new model cost the machinery
(4); failure modes from the logs (5); practices (6); contradictions with the agents' own reports (7);
comparability facts that do not depend on harmonisation (8). Facts only: no scores, no conclusions.

**Awaiting `eval/harmonised`** (to be done on the harmonised code once its commit id is given):
- the size tables per capability and per category, the generated-code sizes, and the
  largest functions;
- per-Cell ceremony on the same three Cells (DV01 `Valuation.av_pp`, `Market.rate`, VA `Projection.av_pp`);
- operational steps on the common scenario (edit one MYGA formula, obtain a verified result), including
  toolchains and measured rebuild times;
- the like-for-like differences, plus a check that the harmonised versions really are alike, read against
  `HARMONISATION.md`, listing any difference that remains;
- the C9 evidence table: model code 40 %, engine and tooling 40 % at pilot scope and at parity (the parity
  basis is ready in 3.3), operational 20 %.

Appendix A gives provisional numbers measured on the code as delivered, only to test the tools. They are
labelled **provisional, as delivered** and are not for the summary.

**Material read.**
- These branches of `/home/user/modelx-benchmark-toolkit`, fetched into `origin/pilot/*`:
  - `pilot/julia` f28f193e0;
  - `pilot/incumbent` 499f53e5c;
  - `pilot/rust` e7298d7e5;
  - `pilot/dotnet` def995c93;
  - `pilot/codon` 5a772a542;
  - `pilot/mojo` f378f1e8c;
  - `pilot/base` for the brief and inputs.
- The incumbent's machinery, at its pinned commits:
  - modelx 1b82902;
  - modelx-cython 3d1d955, the tip of `origin/claude/lifelib-asset-alm-library-s3l80l` (the local
    checkout's HEAD 9599e52 is not that commit);
  - lifelib e31f07f.

File references are relative to `pilot/<platform>/` unless they name a repository.

**What was run.** Nothing was benchmarked or timed. Every repository was read with `git show`, `git ls-tree`
or `git archive`, and nothing in any repository was changed. Under `/root/alm_build/pilot-code-review/`
the following are kept:
- the scripts `count_lines.py`, `capabilities.py`, `trace/trace_build.py` and `trace/analyse_trace.py`;
- the trace's coverage data and logs (`trace/out/*.data`, `*.log`);
- the trace summaries `trace/trace_summary.{txt,json}`;
- the provisional outputs `*_as_delivered.*`.

The source extracts, the venv and the build outputs used by the trace have been removed, and so have the
scratch extracts. How to rebuild them is in Appendix B.

---

## 0. Counting rule and categories

The rule is the same on every platform, from the same script (`count_lines.py`).
- A code line is non-blank and not a comment. Docstrings and bare-string statements are excluded.
  - Python, Cython, Codon and Mojo are read with Python's tokenizer.
  - Julia: `#`, `#= =#` and docstrings are excluded.
  - Rust and C#: `//` and `/* */` are excluded.
  - Shell and TOML: `#` lines are excluded.
  - JSON: every non-blank line counts.
- Third-party code is excluded: toolchains, NuGet, crates, Julia packages, Cython, gcc, numpy and the
  lock files.
- Generated code is counted separately and is never counted as owned machinery.

The categories come from a per-platform manifest of path patterns (`count_lines.py:263-337`).
- Julia's `src/Cells.jl` is split by its own section markers into macros (translator) and caches and
  helpers (runtime).
- `model_cfg_gen` holds per-model driver specs written by a script from `results.json`:
  - .NET: `models/*.spec.json`. **The script that writes them is not committed** (`SOURCES.md:42-44`).
  - Mojo: `model/*/spec.json`, written by `tools/spec_from_results.py`.
- Rust's `tools/rehearsal_rh_myga/` is excluded because it is not built.

---

## 1. Architecture per platform

The same headings on each platform: model source and language; translation steps; runtime pieces;
drivers and workers; build.

### 1.1 Julia

- **Model source and language.**
  - The modeller's source is **Julia**: `model/dv01.jl`, `myga.jl`, `unseen.jl` and `va.jl`. These are
    py2jl output kept and committed as source; `run.sh` never calls py2jl.
  - They use `@space`/`@cell` macros, typed signatures (for example `@cell function av_pp(t::Int)::Float64`,
    `model/dv01.jl:905`) and a `Refs` struct.
  - The C1 change is a full copy of the model, `model/dv01_c1.jl` (1,052 lines), made with
    `py2jl.py --patch` (`parse_patch`).
  - Per-model config is `model/*.config.json` (1-2 lines each).
- **Translation steps.**
  1. `tools/py2jl.py` translates `formulas.json` and `types.json` into Julia source. It is run by hand.
  2. Macro expansion at package load turns `@space`/`@cell` into item structs, typed caches and memo
     methods (`src/Cells.jl:481-610` `@space`, `421-479` `memo_method`, `617-656` `@model`).
- **Runtime pieces.**
  - Caches: `Cache0/1/2/D` (`Cells.jl:32-79`). The value itself is the sentinel: `UNSET_F64` is a
    signalling-NaN payload (`:39`). `slot!` does one unsigned compare and grows geometrically
    (`:82-136`).
  - Python-semantics helpers: `pypow` through libm `pow` (`:140`), `pymax`/`pymin` first-argument rule
    (`:149-151`), and `pyround(x,n)` through Ryu (`:165`).
  - Global switches: `SHARE`, `INLINE_LIMIT`, `COUNT_GEN`, `NEVAL` (`:180-188`).
  - Memo policy: `trivial_cells` and `cell_deps` (`:192`, `:234`).
  - Explain tracing: `TRACE_*` and `rec` (`:282-293`).
  - Items and registry: the registry is a `Dict` per Space with a pool, plus `release!`/`rekey!` (`@model`).
  - Cross-item references: `@itemref`. `:ESG` is routed to `self.D.ESG` (`Cells.jl:367`).
  - Errors: Python `raise` becomes `throw(...)` (`tools/py2jl.py:310`). `Market.rate` keeps its argument
    checks as `ErrorException` (`model/dv01.jl:121-128`).
  - Input loading: `src/ModelIO.jl` (`load_refs`, `load_data`, `select_policies`).
- **Drivers and workers.**
  - `src/dv01_driver.jl` and `src/dv01_report.jl` run `Threads.@threads :static` over strided policy
    blocks (`dv01_report.jl:62-70`).
  - There is one `MM.Model(R,D)` registry per worker (`:55`), so Market items are per worker.
  - Valuation and Actual are released per policy (`:47-48`). The report makes an extra registry `Mr`
    for cs01 (`:115`). Sums are taken in index order.
  - `local M` (`:66`) is the fix for the 4-thread data race.
  - One-Space models run through `src/proj_driver.jl`.
  - Explain is `src/explain.jl`.
- **Build.**
  - `run.sh`: `first` runs under the JIT; `tuned` runs with `-O3` (`run.sh:52-56`).
  - There are package images per model: `PilotJL` (DV01), `PilotMYGA`, `PilotUnseen` and `PilotVA`
    (brief 7c), built at `-O3` (`run.sh:67,82,85`). Their `@compile_workload` runs the drivers on 2
    policies and on the shipped book, writing to a temporary directory that is then deleted
    (`PilotJL/src/PilotJL.jl`).

### 1.2 Incumbent (modelx + modelx-cython + pilot agent code)

- **Model source and language.**
  - The source is the **live modelx model, in Python**, in lifelib:
    - `dv01_sec` (633 lines in 10 files);
    - `MYGA_US_SEC` (1,511 lines);
    - `ULSG_US_SEC` (1,401 lines);
    - `VA_US_SEC` (2,468 lines).
  - The pilot applies the evaluator's `reduce.py` and the C1 change to the live model
    (`src/model_edits.py`, 120 lines).
  - Per model, lifelib holds a hand-written `spec_sec.py` and `sample_sec.py`:
    - The spec fixes the C cache sizes by parameter name; a value outside them raises `IndexError`.
    - The sample is the run used for typing.
    - Sizes: MYGA 57 lines, ULSG 44, VA 144.
- **Translation steps.** `src/build.py` (DV01) or `src/sec_build.py` (one-Space models) runs these steps:
  1. `mx.read_model` or `build_model()`, then the edits.
  2. `model.export(...)` to a modelx-free Python package (modelx `export/exporter.py`).
  3. `modelx_cython.cli` (`_ENTRY`, `src/sec_build.py:17-24`):
     a. runs `sample.py` under MonkeyType and the tracer, live, in modelx;
     b. parses the code and builds module information;
     c. applies the usage and powers passes;
     d. runs `ModuleTransformer`, which writes `.py`/`.pxd`;
     e. writes `setup.py`.
  4. Cython and gcc compile the result.
  5. For tuned DV01 only, `src/pgo.py` runs PGO (below).
  6. For MYGA and VA, `src/gather_gen.py` generates a Cython gather.
- **Runtime pieces.** These are all generated, or copied from templates into each build:
  - Item classes: `_mx_classes.py` and `.pxd`, a C class per Space.
  - Fixed C-array caches with "has" flags: for example `cdef double[1322] _v_av_pp`
    (`generated/base_tuned/model_cy/_mx_classes.pxd`).
  - Range checks: `if cast(ulonglong,t) < 1322` and otherwise `_mx_out_of_range` raises `IndexError`.
  - Untyped Cells are kept as Python objects with dict caches.
  - Locked Spaces (`ESG`, `Market`, `Data`, `Actual`, `src/build.py:37`) take a lock on the Market
    load path (`with self._mx_lock`).
  - The item registry and runtime come from `_mx_sys.py`, which is modelx `export/_mx_sys.py` with the
    export hooks stripped by `modelx_cython/cli.py:_strip_export_hooks`.
  - Gathering uses `_mx_collect.py` (a copy of modelx `export/_mx_collect.py`).
  - The helpers `_mx_helper_<hash>.pyx` are byte copies of `modelx_cython/_numeric_cache.pyx` and
    `_mx_native_collect.pyx`; I checked both with `cmp`.
- **Drivers and workers.**
  - `src/tuned.py` computes through `Valuation.collect` and `Actual.collect`, and cs01 with `np.dot`
    (`assemble`). A new model is made per repeat, outside the timer.
  - Several workers are **forked processes** (`multiprocessing.Pool`) on contiguous slices, each with its
    own model (61 Market items per process). Results come back as CSV directories.
  - The C2 re-run keeps the Actual items: only Market items are deleted and the Valuation collect cache is
    cleared.
  - One-Space models: `src/sec_run.py`, `src/myga.py`, `src/unseen.py`.
  - Explain is live modelx: `src/explain.py` (`Cells.precedents`).
- **Build.**
  - `run.sh:32` sets `TUNED_ARGS="--levers --final --cflags=-march=native"`.
  - mx2cy adds `-ffp-contract=off -g0 -w`.
  - The asset step is built with `-O3 -march=native -ffp-contract=off`.
  - PGO (`src/pgo.py`) recompiles the logged commands with `-fprofile-generate`, trains on shipped
    policies 7-13 (`table.iloc[7:]`) through `tuned.py dv01` with 1 worker, and then recompiles with
    `-fprofile-use -fprofile-partial-training`. This is done for the DV01 base and C1 tuned builds only.
    `tuned-nopgo` keeps the builds from before PGO.

### 1.3 Rust

- **Model source and language.**
  - The source is **Python, as given**: `models/dv01/{Market,Actual,Valuation}.py` and
    `models/{myga,ulsg,va}/Projection.py`. `tools/import_model.py` writes them from `formulas.json`, and
    the function text is unchanged.
  - Per-model config is `models/*/model.json`:
    - DV01 is 37 lines, including `item_refs`;
    - the one-Space models are 11 lines each.
  - The C1 overlay is `models/dv01_c1/` (`"base": "../dv01"`, 37 Python lines).
  - Types come from `types.json`.
- **Translation steps.** `tools/gen.py` (1,194 lines) generates one Rust crate per model and variant
  under `gen/gen_*`. `tools/generate_all.sh` regenerates only when its inputs changed.
- **Runtime pieces** (`rt/src/rt.rs`, 820 lines):
  - First-variant caches `Cache1/2/3` (`:8-98`).
  - Arrays and loaders (`:99-202`).
  - `Esg` (`:203-226`), which asserts path 1 (`:221`).
  - Python-semantics helpers (`:227-268`); `pow` is `powf`.
  - Epoch-stamp memos `Memo0/1/2` (`:269-480`).
  - Sentinel memos `S0/S1/S2` (`:481-760`). For example, `S1::get` checks the range `i < len`, then
    calls `get_unchecked`; growth is geometric and `#[cold]`; reset touches only the used range
    (`:587-660`).
  - A hash memo `CacheK` (`:761-782`).
  - `PySum` (`:789-820`).
  - Evaluation counters (`:821-870`).
- Items are arenas in a `Ctx`. The generated code reaches items with
  `unsafe { cx_.valuation.get_unchecked_mut(me_) }`, with no bounds check
  (`gen/gen_va_tuned/src/lib.rs:3140-3142`).
- Errors: `raise` becomes `panic!` (`tools/gen.py:742-755`).
- **Drivers and workers.**
  - `src/dv01.rs` uses `std::thread::scope` with contiguous chunks and 1 GB stacks. Each worker gets a new
    `Ctx`, so Market items are per worker (61 each).
  - The worker that holds policy 0 computes the cs01 prices. Results are merged in index order.
  - `with_policies` remaps the book at load time; this is timed inside `load_inputs_s`.
  - Warm repeats assert bit-equality.
  - The one-Space drivers `src/myga.rs`, `src/unseen_model.rs` and `src/va.rs` are sed copies of each
    other (`compute` is 98 lines in each).
- **Build.**
  - Cargo, with `[profile.release] incremental = true` shipped (brief 7c).
  - No LTO, no `target-cpu` and no `mul_add`.
  - `rust-toolchain.toml` pins 1.97.0.

### 1.4 .NET (C#)

- **Model source and language.**
  - `formulas.json` is used **as given**.
  - Per-model config is `models/*.json` (5-23 lines). DV01 has `shared_spaces: ["Market"]`, `item_refs`
    and `externals`.
  - The C1 overlay is `models/dv01_c1.overlay.py` (30 lines). `gen/mk_overlay.py` turns it into JSON.
  - Report specs are `models/*.spec.json` (127-163 lines each), written by an uncommitted script.
- **Translation steps.** `gen/py2cs.py` (1,125 lines) generates
  `src/Models/<Model>/<Model>{Tuned,First,Count}.g.cs`. **`REPORT.md:6,100,150` names
  `src/Pilot/Generated/*.g.cs` instead**, which is not where the files are.
- **Runtime pieces** (`src/Runtime/Runtime.cs`, 486 lines):
  - `Py` helpers (`:7-92`); `Py.Pow` is `Math.Pow`.
  - `PyError` (`:93-99`).
  - First-variant `Memo1/2/N` (`:100-171`); `MemoN` is a `Dictionary`, used for 3-argument VA Cells.
  - `IItem` and `IModel` (`:172-189`).
  - `ModelInputs.Load` (`:200-265`).
  - The ESG reader `EsgP` (`:320`), which checks for path 1 (`:322`).
  - `Tracer` for explain (`:329-353`).
  - Sentinel memos `MemoF`, `MemoL`, `MemoF2` (`:354-489`). `MemoF` uses the sentinel
    `0x7FF4DEADBEEF5A5A`, doubles when it grows, and `Reset` fills only the used range.
  - `SharedItems`: a `ConcurrentDictionary` plus a lock (`:492-510`).
  - `SafeMemo1/2`: `Volatile` reads, writes under a lock (`:513-end`).
- Memo policy in the tuned build: single-use Cells are not stored (`py2cs.py` `single_use_cells`).
  `--patch-av-pp` hard-codes the Cell `av_pp` for the incremental-build measurement
  (`py2cs.py:1206-1218`).
- **Drivers and workers.**
  - `src/Pilot/Dv01Task.cs:25-115` runs N `Thread`s with 512 MB stacks and takes policies dynamically
    (`Interlocked.Increment`).
  - **One `SharedItems` holds the Market items for the whole run and is shared by every worker thread**
    (`:34`). The cs01 pass uses the same items (`:82`).
  - Per worker there is one `IModel`, cleared of Valuation and Actual after each policy (`:59-60`).
  - Sums are in index order (`:75-102`).
  - `UnseenTask.cs` drives the one-Space models; `Explain.cs` drives explain.
- **Build.**
  - `dotnet build -c Release` (`run.sh:81`), then `dotnet build-server shutdown` (`:90`).
  - `run.sh:47` sets `DOTNET_gcServer=1` except for `first`.
  - **`run.sh:51`: `tuned` sets `DOTNET_TieredPGO=0`**; `tuned-pgo` leaves it on. There is no
    ReadyToRun in setup: it was tried and dropped (LOG 19:24-19:26).
  - `Directory.Build.props` sets Optimize true and AllowUnsafeBlocks.

### 1.5 Codon

- **Model source and language.**
  - The source is **typed Python**: `model/<m>/*.py`, written by `tools/extract_model.py` from
    `formulas.json` and `types.json`. For example: `def av_pp(t: int) -> float:`.
  - Each Space file starts with hand-header lines. In DV01 these are `_params`, `_item_refs` and
    `_shared_by = ('idx','scen_id')` (`model/dv01/Valuation.py:2-4`).
  - The C1 overlay is `model/dv01_C1/` (39 lines).
- **Translation steps.** `tools/gen_model.py` (804 lines) generates one `.codon` model.
  `tools/gen_calls.py` writes the driver's call list. `tools/build_series.sh` runs `sed` on
  `src/myga_driver.codon`, then `codon build -release`.
- **Runtime pieces.**
  - `src/mrt.codon` (91 lines): arrays, plus the ESG with the path-1 check (`:60`).
  - `src/pio.codon` (127 lines): I/O.
  - Memo tables, item classes and pools are emitted by the generator:
    - `MEMO_W = 1202` (`gen_model.py:810`);
    - `Slot(v, stamp)` tuples;
    - a dense window `if 0 <= t < MEMO_W` with a stamp check, and outside it a dict through
      `_fallback()` (`generated/va/model_va.codon:2817-2833`).
  - `Market.rate` is memoised in a dict, `self._m_rate[(tenor, forward)]`.
  - Ints and bools are stored as floats in the memo.
  - Errors: `visit_Raise` (`gen_model.py:134`) re-raises in Codon.
- **Drivers and workers.**
  - `src/dv01_driver.codon` uses OpenMP threads: `@par(num_threads=nth, schedule='dynamic', chunk_size=1)`.
  - Registries are per worker (4 × 61 Market items).
  - `get_Market(0,...)` serves cs01. Sums are in index order.
  - Loading is timed separately. `time.time()` was replaced with `clock_gettime`.
- **Build.**
  - `codon build -release` (`tools/build_dv01.sh:13`, `tools/build_series.sh:17`), which produces
    host-native code by default.
  - `-numerics=py`; no FMA flag.
  - The counting builds are separate (`GEN_COUNT=1`).

### 1.6 Mojo

- **Model source and language.**
  - `formulas.json` is used **as given**.
  - Overlays: `model/base` (empty) and `model/c1` (37 lines).
  - `gen/*config.json` is 1-2 lines.
  - Per-model `model/*/spec.json` (103-133 lines) is written by `tools/spec_from_results.py` from
    `results.json`.
- **Translation steps.**
  - `gen/gen.py` (849 lines) generates `model.mojo`.
  - `gen/gen_driver.py` (281 lines) generates the one-Space driver.
  - `tools/model_build.sh` deletes any old binary first (`rm -f`, the fix for the stale binary).
- **Runtime pieces** (`src/tuned/mrt.mojo`, 227 lines):
  - `cpow` (libm `pow` through `external_call`).
  - `pyround` through `rint`. This is ties-to-even, not CPython's exact decimal rounding.
  - `Memo0..3`: a dense window of (value, stamp) stored as `Float64`, plus a `Dict` fallback. The window
    is allocated on the first store.
  - Window sizes come from `memo_dims` (`gen.py:594-620`):
    - from the `types.json` ranges seen in the reference run, plus a margin;
    - or from `--default-window` = the horizon (the 7c fix).
    - For example, `Memo1(-2, 922)` for VA `av_pp` (`generated/va/model.mojo:286`).
  - The fixed cash-flow buffer is `CFW=1300` (`src/dv01.mojo:43`).
  - Errors: `raise` becomes `abort("<Space>.<Cell>: error raised by the formula")` (`gen.py:528-529`).
    The exception type and message are dropped.
- **Drivers and workers** (`src/dv01.mojo`):
  - `compute()` starts with `release_everything`.
  - With threads>1 and `share` (`run.sh:127`, tuned), the parent computes policy 0 and then **forks the
    workers inside each compute call**. The workers inherit the parent's Market memo values (61 Market
    items in total).
  - Results come back through mmap shared memory and `waitpid`. Peak RSS is summed over the processes.
  - `tools/prep.py` turns the JSON inputs into key/value text inside `process_s`. It reads the closes
    (`months`) and `scen` from `INPUTS/dv01/report.json`, which is the reference file (`prep.py:57-63`).
- **Build.**
  - `mojo build -O3 --fp-mode contract=off --disable-warnings`. `tuned` adds **`-D ASSERT=none`**, which
    turns bounds checks off (`build.sh:13,17`; `run.sh:18-19`; `tools/model_build.sh:15-16`).
  - Mojo is installed as PyPI wheels.

---

## 2. The fixed capability list (the pilot's scope) and the counting tools

| ID | Capability | Evidence that each platform has it |
|---|---|---|
| K1 | Translate a single-Space SEC model from the neutral formulas | Tasks M, U, V pass everywhere |
| K2 | Items per policy (item classes, registry, pools, release) | — |
| K3 | Memoisation of every Cell | brief 7a; item and evaluation counts in each REPORT |
| K4 | Nested Spaces with references between items (DV01) | task A passes |
| K5 | Table and data access (input loading, tables, ESG) | — |
| K6 | Error raises | translated `raise`, see 1.x |
| K7 | Driver: a book on one and on several workers, gathering totals | task A twins1050, 1 and 4 workers |
| K8 | Change of one relationship | C1 passes |
| K9 | Re-run after a parameter change | C2 passes |
| K10 | Explain one number | F passes |
| K11 | The build | — |

**No capability on the list is missing on any platform.** Every prototype passed A, C1, C2, F, M, U
and V according to its REPORT. Capabilities differ only in how separable their code is.

- Where a capability has no row of its own below, it sits inside CORE, the generator's emit routines.
  Rust K2 and K4 are an example.
- For K9, Julia, Codon and Mojo have the re-run inside their DV01 driver (K7). Examples:
  `dv01_driver.jl` reloads Refs with `shock_bp=2e-4`; `dv01_driver.codon` calls `set_ref_shock_bp`.
- Error raises (K6) are translated by:
  - Julia: `py2jl.py:310` (`throw`);
  - Rust: `gen.py:742-755` (`panic!`);
  - .NET: `py2cs.py:723` (`PyError`);
  - Codon: `gen_model.py:134` (`raise`);
  - Mojo: `gen.py:528` (`abort`, no message).

### 2.1 Counting tools, ready for `eval/harmonised`

- `count_lines.py`
  - What it does: counts lines by category, generated code per model and the largest functions.
  - Run it with `PILOT_REF=origin/eval/harmonised python3 count_lines.py --json counts.json`. It takes about
    2 s.
  - Without `PILOT_REF` it reads each `origin/pilot/<platform>` branch.
  - The path manifest is per platform (`MANIFEST`). A file it does not match falls to "build", so new
    harmonisation files need a look.
- `capabilities.py`
  - What it does: assigns every hand-written machinery line to one capability K1-K11. Lines it cannot
    place go to CORE (translation core serving K1-K6 together), B (task B drivers), FIRST (first variant
    only), MEAS (measurement) or TESTS.
  - Run it with `PILOT_REF=origin/eval/harmonised python3 capabilities.py`. It takes about 2 s.
  - It **stops with an error on any file that no rule covers**, so harmonisation changes cannot pass
    unseen.
  - Its rules are line ranges, function names and file defaults. The line ranges are tied to the
    delivered files (for example `src/Cells.jl`, `rt/src/rt.rs`, `Runtime.cs`), so **they must be
    re-checked against the harmonised files before the numbers are used**.
- The counting rule is given in section 0. It is the same for every platform.

---

## 3. The incumbent counted twice (framework; independent of the pilot branch)

**(a) The part the pilot's scope exercises (traced).**

How it was measured: `trace/trace_build.py` re-runs the incumbent's own build code (`src/build.py` with
`base --levers --final`, the tuned DV01; and `src/sec_build.py` for MYGA_US_SEC) under `coverage`
(7.18, thread concurrency). It uses the pinned sources (modelx 1b82902, modelx-cython 3d1d955, lifelib
e31f07f) in a private venv, and runs the compiler entry in-process with `--translate-only`.

The outputs were checked against the committed generated code:
- MYGA: `_mx_classes.py`, `.pxd` and `_mx_sys.py` are **byte-identical** to `generated/myga/`.
- DV01: `_mx_classes.pxd`, `_mx_sys.py`, `_mx_collect.py`, `_mx_model.py`, `__init__.py` and `spec.py` are
  identical to `generated/base_tuned/`. `_mx_classes.py` differs only in two pickled-object ids, which
  are memory addresses (6 diff lines).

Two more traces were taken:
- task F, `src/explain.py`, live modelx;
- the imports of the run drivers (`run_dv01`, `tuned`, `sec_run`, `myga`).

Not traced:
- The C compile. Cython and gcc are third-party. The owned compile driver `modelx_cython/build.py` is
  imported by the generated `setup.py`; its import was traced.
- The compiled run. At run time the compiled package runs generated code plus these files, copied from the
  framework and counted whole:
  - `_mx_sys.py`, from modelx `export/_mx_sys.py`: 348 lines;
  - `_mx_collect.py`, from modelx `export/_mx_collect.py`: 288 lines;
  - `_numeric_cache.pyx` 151 + `.pxd` 43;
  - `_mx_native_collect.pyx` 345 + `.pxd` 53;
  - `_mx_sys.pxd` 162.

  I identified the copies by `cmp` and by the generated imports.

Two measures are reported, both with the same counting rule:
- *executed*: code lines that ran;
- *exercised*: executed lines plus the whole body of every function entered.

The second is the generous one.

| part | files touched / whole | executed lines | exercised lines | whole size |
|---|---|---|---|---|
| modelx: core (model objects, live execution, inheritance, dynamic items) | 29 / 35 | 2,992 | 3,997 | 7,174 |
| modelx: serialize (reading the model) | 8 / 16 | 1,159 | 1,593 | 7,661 |
| modelx: export (exporter, transformer, runtime templates) | 4 / 5 | 953 → 1,481 with runtime templates whole | 1,248 → 1,776 | 2,127 |
| modelx: io, top level, testing | 4 / 10 | 227 | 287 | 1,567 |
| **modelx subtotal** | **45 / 66** | **5,859** | **7,653** | **18,529** |
| modelx-cython Python (translator, tracer, build) | 39 / 41 | 6,034 | 7,379 | 8,625 |
| modelx-cython Cython runtime copied into builds | 5 / 7 | 754 (whole) | 754 | 926 |
| **modelx-cython subtotal** | **44 / 48** | **6,788** | **8,133** | **9,551** |
| lifelib glue: `dv01_sec/compiled.py`, `model.py`, `__init__.py` | 3 | 159 | 166 | 269 |
| lifelib per-model spec and sample (MYGA 57, ULSG 44, VA 144) | 6 | not traced | 245 | 245 |
| pilot agent code, pilot scope | 13 | — | 1,195 *(provisional, as delivered; recount on eval/harmonised)* | — |
| **framework + lifelib, pilot scope (a), without the pilot agent code** | **about 98** | **about 13,050** | **about 16,200** | — |
| **framework + lifelib, whole (b), without the pilot agent code** | — | — | — | **about 28,590** |

Notes on the trace:
- Largest exercised modules (lines exercised / whole):
  - modelx-cython:
    - `transformer.py` 1,000/1,090;
    - `tracer.py` 632/704;
    - `builder.py` 477/565;
    - `entry_pipeline.py` 432/447;
    - `collect.py` 427/608;
    - `powers.py` 410/438;
    - `cli.py` 377/429.
  - modelx:
    - `serialize/serializer_6.py` 1,167/1,342;
    - `export/exporter.py` 898/1,245;
    - `core/space.py` 736/870;
    - `core/cells.py` 547/611.

  The full list is in `trace/trace_summary.txt`.
- **The live interpreted mode of modelx is exercised inside the pilot's scope.** The incumbent's build
  runs `sample.py` or `sample_sec.py` live in modelx to infer types (`modelx_cython/tracer.py`,
  `monkeytype_tracing.py`), and its explain path (K10) is live modelx. These modules all executed:
  - `core/execution/executor.py` 140 lines;
  - `execution/trace.py` 73;
  - `core/dynamic.py` 166;
  - `core/itemspaces.py` 53;
  - `core/inheritance/*` 194;
  - `core/collect.py` 116.

  So the parts "outside the pilot's scope" listed by the owner are partly inside the incumbent's
  measured (a). Most of what runs from `inheritance` and `dynamic` runs because modelx always runs it
  when it builds a model, not because the pilot's models use inheritance.
- **Modules not exercised**, which are part of (b) only:
  - modelx: `serialize/serializer_1..5`, most of `io/` (Excel and other readers), `testing/`, two core
    modules, one each of export, binding, edit and execution, and one inheritance module.
  - modelx-cython: `_wide_numeric_cache.pyx`/`.pxd`, plus the Python modules not touched.
- **Capabilities of the incumbent outside the pilot's scope.** Each item gives its whole size and what
  the trace exercised:
  - live interpreted mode, with editing and recalculation without a build: modelx `core` 7,174
    (exercised 3,997);
  - the explanation path (precedents of any Cell on any item): `core/node.py` 173 +
    `core/execution/trace.py` 198;
  - inheritance: `core/inheritance` 482 (194 executed);
  - dynamic references and dynamic ItemSpaces: `core/dynamic.py` 331 + `itemspaces.py` 110 +
    `reference.py` 139 + `refs.py` 119;
  - the collect mechanism:
    - modelx `core/collect.py` 360;
    - modelx `export/_mx_collect.py` 288;
    - modelx-cython `collect.py` 608;
    - modelx-cython `native_collect.py` 323;
    - modelx-cython `_mx_native_collect.pyx` and `.pxd` 398.

    The pilot uses it: `tuned.py` gathers through `Valuation.collect`.
  - input and declaration validation (the cache-size spec, IndexError on ranges, admission):
    modelx-cython `admission.py` 185, `config.py` 224, `reparse_check.py` 83;
  - type inference from a sample run: `tracer.py` 704 + `monkeytype_tracing.py` 205;
  - incremental reuse of compiled modules: `incremental.py` 88;
  - model serialization in eight format versions: `serialize` 7,661;
  - Excel and pandas I/O: `io` 1,511;
  - the whole range of SEC models through one generic route: lifelib `*_US_SEC` (4 product folders read)
    plus a per-model spec and sample.

**The challengers' input chain uses modelx too.** The neutral inputs that every challenger translates
(`formulas.json`, `types.json`, `refs.json`, `data.json` and the references) were produced by the
evaluator's scripts from a **live modelx run**:
- `round2/sec/dump_model.py`: 77 lines;
- `round2/myga/make_myga_inputs.py`: 75;
- `round2/unseen/make_unseen_inputs.py`: 63;
- `round2/dv01-reduced/dump_formulas.py` and `make_pilot_inputs.py`: 20 and 21.

I traced `dump_model.py` on MYGA_US_SEC (`trace/out/cov_dump.data`). It exercises **41 modelx files,
3,787 executed lines**, and every one of those files is also in the incumbent's (a). The live model at
e31f07f has 160 Projection Cells. `make_myga_inputs.py:28-39` keeps only the 127 Cells the live run
evaluated plus their closure. **The challengers therefore compiled a pruned MYGA of 127 Cells. The
incumbent compiles the whole lifelib model, and mx2cy includes every Space module "even when the sample
never exercised their cells"** (`modelx_cython/cli.py` `main_handler` docstring).

---

### Parity basis (for the estimate to be made on the harmonised code)

These are the incumbent's capabilities outside the pilot's scope. The challengers lack them, apart from
the partial equivalents noted; the partial equivalents are to be re-checked on `eval/harmonised`. For
each one: the incumbent code that can serve as the basis of an estimate, and its whole size in code
lines.

| capability | incumbent basis | whole lines (exercised) |
|---|---|---|
| Producing the neutral inputs from a model (the evaluator does this for the challengers) | evaluator scripts + modelx exercised by the dump | 152-177 + 3,787 executed |
| Type inference from a sample run | `tracer.py` + `monkeytype_tracing.py` | 909 (809) |
| Live interpreted mode | modelx `core` (incl. binding, edit, execution, inheritance) | 7,174 (3,997) |
| Interactive explanation (precedents of any Cell) | `core/node.py` + `core/execution/trace.py` | 371 |
| Inheritance | `core/inheritance` | 482 |
| Dynamic references and ItemSpaces | `dynamic.py` + `itemspaces.py` + `reference.py` + `refs.py` | 699 |
| Generic collect | modelx `core/collect.py`, `export/_mx_collect.py`; modelx-cython `collect.py`, `native_collect.py`, `_mx_native_collect.pyx`/`.pxd` | 1,977 |
| Validation and declared ranges | `admission.py` + `config.py` + `reparse_check.py` | 492 |
| Model reading (if modelx is not kept as host) | modelx `serialize` | 7,661 (1,593) |
| The range of SEC models through one route | mx2cy translation core | no defensible basis; use the observed per-model increments (section 4) |

## 4. What each new model cost the machinery (tasks M, U, V)

From the REPORTs and LOGs, and git history. The regeneration identity of committed generated sources was
checked with `git log`/`git diff --stat` between commits.

| | Task M (MYGA) | Task U (ULSG) | Task V (VA) | Regeneration identity (checked) |
|---|---|---|---|---|
| Julia | py2jl reads flat `types.json` (4 lines); cellcheck (5); MYGA driver ~110, then replaced by the generic `proj_driver.jl` | `pyround(x,n)` (3 lines, `Cells.jl:165`); default calls in the driver (1) | **Macro hygiene bug**: the memo local `i` overwrote the Cell argument `i`. Fixed by renaming to `__i`, `__cc`, `__x`, `__v` in both runtimes. Int literals in the driver | `model/dv01.jl` unchanged since phase 1 (1 commit). The expanded DV01 changed by 1,126 lines at V; all of them are the hygiene renames (diff `1899b82d6..629b5f679`). The REPORT's "byte-identical" (LOG 18:12) refers to the py2jl output |
| Incumbent | `sec_build.py` existed; `myga.py` driver; `gather_gen.py` (generated Cython gather). Per-model `spec_sec.py`/`sample_sec.py` are in lifelib | After wrap-up (3.0 min): default calls, a build record | Literal arguments in `gather_gen`, the fallback and the count tool. **Dynamic Reference fallback**: the `Policy` sharing (T3) was dropped because an untyped object made it 3.4× slower | `generated/base_tuned` unchanged after U and V (`git diff --stat 6f720033a..tip`) |
| Rust | `types.json` layout; a provisional float type for the self-recursive `claims` | `round(x,n)`; `mut` arguments (E0384 build error) | 3-D subscripts (`Arr::at3`); names bound in both `if` branches declared at the top (E0425); int literals; drivers copied by sed (~175 lines each) | **The DV01 crates changed**: at U, 214 lines in each of 6 crates (`mut` parameters); at V, about 230 lines (declarations hoisted). Results were re-run at 7c (commit 586addcb6) |
| .NET | One-Space layout (6 lines); spec; "quantities" output kind | `Py.Round` with digits | `data.NAME` without a call (3 lines); int literal (2 lines) | `src/Models/Dv01` unchanged from 6b642c1f8 to tip. LOG 19:04: regenerated C# identical to committed |
| Codon | Flat `types.json`; enumeration-argument detection; `gen_calls.py`; `myga_driver` | Default calls in `gen_calls` | `data.NAME`; `Arr3F`/`Arr3I`; int literals; `raise float.__pow__` → `OverflowError`. Earlier: the memo local `k` shadowed the Cell argument `k` (`discount_factor`), fixed by renaming to `_k` | `generated/tuned` single commit; only the VA files were added later. LOG 19:57: "every earlier generated file byte-identical" |
| Mojo | `gen_driver` grid driver (+170); `spec_from_results` (21). **M2 crashed the compiler and a stale binary was used** (`test -x`); scripts now delete the old binary | Round through `rint`; assigned arguments copied to `a__in`; `run.sh` unseen alignment | `Memo3`; `data.NAME` | DV01 generated files unchanged from a9f5c9e5c to tip |

7c, the cache-window fallback in Mojo: when `types.json` has no ranges, windows were -2..64 and everything
else went to the hash map. MYGA went from 18.8 to 5.4 s after the fix (commit aec7a871c).

**Model-specific special cases in the machinery** (file:line), by capability:
- **K4/K5, ESG `P_t_T_path`, hard-wired:**
  - translators: Rust `tools/gen.py:486`; Mojo `gen/gen.py:435,634`; Codon `tools/gen_model.py:102,305`;
    Julia `src/Cells.jl:367` and `tools/py2jl.py:436,463`; .NET by config (`externals` in `models/dv01.json`).
  - runtime "path 1 only": Rust `rt/src/rt.rs:221`; .NET `Runtime.cs:322`; Codon `src/mrt.codon:60`;
    Mojo `gen.py:817`.
- **K2, the policy parameter named `idx`:** Rust `gen.py:412` (policy-indexed arrays for the book
  remap); Codon `gen_model.py:252`; .NET `py2cs.py:448` (`may_be_negative` is False for `idx`); Julia
  `py2jl.py:413` (`policy_param` default `"idx"`).
- **K11 / K8, Cell `av_pp` hard-coded:** .NET `py2cs.py:1206-1218` `--patch-av-pp` (incremental-build
  measurement). The incumbent's incremental edit touches `net_cf` (`src/sec_build.py:30`,
  `src/sec_models.py:22`).
- **K7, DV01 constants:**
  - Rust `src/dv01.rs`: `CLOSES`, `NK`, `SCEN` and the `600 - m - 2` horizon (prices layout, lines ~96-113);
    plus DV01-specific variants in `tools/generate_all.sh:36-40`.
  - Julia `src/dv01_report.jl:7`: `CLOSES=(-1,11,23)`.
  - Codon `dv01_driver`: `MONTHS=[-1,11,23]`, `n % 7` twins.
  - Mojo `tools/prep.py:57-63` reads `months` and `scen` from the reference `report.json`.
- **K7, `proj_len` assumed by the one-Space drivers:** Julia `proj_driver.jl:38-47`; Codon
  `gen_calls.py:21`; Mojo `spec_from_results.py:11`; incumbent `gather_gen.py:28`.
- **K4, shared-Space declarations:**
  - .NET `models/dv01.json` `shared_spaces: ["Market"]`, `item_refs act`;
  - Codon headers `_item_refs`, `_shared_by` in the model files;
  - incumbent locked spaces `['ESG','Market','Data','Actual']` (`src/build.py:37`);
  - incumbent table of models, `src/sec_models.py:16-18`.
- **K3, cache sizes per model:** the incumbent's lifelib `spec_sec.py` per product. Its sizes are derived
  by hand from product limits and raise `IndexError` beyond them (`fixed_deferred_annuity/spec_sec.py:1-30`).

---

## 5. Failure modes recorded in the logs (as delivered)

The failure modes each LOG records, and the stage at which they showed:
- Julia:
  - a 4-thread data race on a captured `M`, which was intermittent; phase-1 results were computed under
    it (shows as wrong results, run);
  - UndefVarError for unexported helpers (run);
  - ParseError (build);
  - a boxed closure variable (silent: speed only).
- Incumbent:
  - `run.sh` edited while running gave a syntax error after setup (setup);
  - a venv race (setup).
- Rust:
  - E0384 and E0425 (build);
  - `run.sh` edited mid-run;
  - clock times invented in the LOG were later corrected.
- .NET:
  - the VBCSCompiler server left running disturbed timings (silent);
  - KeyNotFound for a new Reference (run).
- Codon:
  - `time.time()` merged by the optimiser, and variadic `snprintf` garbage (silent; timing fields only);
  - an argument shadowed by a memo local (results).
- Mojo:
  - `contract=fast` FMA broke bit-equality (results);
  - a compiler crash plus a stale binary (silent: the old binary ran);
  - cache-window fallback (speed only).
- C1, all platforms: the first attempt changed `net_cf` (the result stage) and put rider charges in a
  separate `contract_net_cf` that nothing reached (results).

---

## 6. Practices found (facts, not rankings), on the code as delivered

Practices another implementation could reuse:
- **Sentinel-in-value memos with reset of the used range only.** Julia `Cells.jl:39-136`, Rust `rt.rs:481-760`
  and .NET `MemoF` share the design: one load and one compare per hit.
- **Generator writes a file only when its text changed, and skips unchanged models.** Rust
  `generate_all.sh:27-28` keeps incremental builds small (3.7 s).
- **The Python formula as a comment above each generated function.** Rust and Mojo do this; it makes
  generated code reviewable.
- **Bit-equality asserted between warm repeats.** Rust `dv01.rs`.
- **Sums in policy-index order after the parallel part.** Every prototype except the incumbent's `np.dot`
  for cs01 does this, so 1 and 4 workers give byte-identical files.
- **Generic one-Space drivers.** Julia `proj_driver.jl` and Mojo `gen_driver.py` replaced per-model
  drivers.
- **Deleting old binaries before a build.** Mojo `model_build.sh`; this was introduced after the
  stale-binary incident.
- **Hygienic local names in macros and generators.** Julia `__i`, Codon `_k`, both after bugs.

Questionable practices:
- **Model-specific constants in drivers.** The closes, the horizon `600 - m - 2`, `n % 7` twins and
  `proj_len` assumptions are listed in section 4.
- **Reading reference outputs at run time.** Mojo `prep.py:57-63` takes the closes and scenario from
  `report.json`.
- **Bounds checks off in the scored build.** Mojo `-D ASSERT=none`; Rust `get_unchecked` on item arenas.
- **Duplicated drivers.** Rust's three ~175-line sed copies.
- **Generated configuration from uncommitted code.** .NET `spec.json`.
- **Committed generated model source used as the source of truth without regeneration in setup.** Julia
  `model/*.jl`. It can drift from formulas.json.
- **Error semantics reduced.** Mojo `abort` without the exception type or message; Rust `panic!` ends the
  process.
- **Forking inside the timed region and inheriting memo values from a parent run.** Mojo.

---

## 7. Against the agents' own reports (as delivered)

- **.NET.**
  - `REPORT.md:6,100,150` places generated code in `src/Pilot/Generated/`; it is in `src/Models/<Model>/`.
  - `SOURCES.md` says sources are complete, but the script that writes `models/*.spec.json` is not
    committed.
  - The evaluation's candidate table describes .NET as "ReadyToRun plus JIT, dynamic optimisation on".
    The branch's `tuned` is JIT with `DOTNET_TieredPGO=0`, and has no ReadyToRun (`run.sh:47-51`).
- **Incumbent.** The REPORT says the PGO training policies 7-13 are not in "the timing book". That is
  correct for twins1050, but those policies are in the shipped book, which is also run.
- **Julia.** The "byte-identical" regeneration refers to the py2jl output. The macro-expanded DV01 changed
  by 1,126 lines at task V; all of them are the hygiene renames.
- **Rust.** The REPORT says "no code changes" for its task V section, and that holds for that commit. But
  the TASK U and TASK V commits changed every DV01 crate: 214 and about 230 lines. Results were re-run at
  7c.

---

## 8. Comparability facts that do not depend on harmonisation

- **The challengers' input chain uses modelx.** It is outside their code but inside the incumbent's count.
  - The neutral inputs every challenger translates were produced by the evaluator from a live modelx
    run: `formulas.json`, `types.json`, `refs.json`, `data.json` and the references.
  - Scripts: `round2/sec/dump_model.py` (77 lines), `round2/myga/make_myga_inputs.py` (75),
    `round2/unseen/make_unseen_inputs.py` (63), and `round2/dv01-reduced/dump_formulas.py` with
    `make_pilot_inputs.py` (20 + 21).
  - All five challengers read `types.json`:
    - Julia: `tools/py2jl.py`;
    - Rust: `tools/gen.py` and `import_model.py`;
    - .NET: `gen/py2cs.py`;
    - Codon: `tools/extract_model.py` and `gen_model.py`;
    - Mojo: `gen/gen.py`.
  - The incumbent infers types itself by running a sample live in modelx (`modelx_cython/tracer.py`).
  - The end of section 3 gives the modelx code the dump exercises.
- **MYGA scope differs.**
  - The live MYGA_US_SEC at lifelib e31f07f has 160 Projection Cells.
  - The evaluator kept 127 for the challengers: the Cells the live run evaluated, plus their closure
    (`make_myga_inputs.py:28-39`).
  - The incumbent compiles the whole lifelib model, and mx2cy includes every Space module "even when the
    sample never exercised their cells" (`modelx_cython/cli.py` `main_handler` docstring).
  - For DV01, the evaluator applied `reduce.py` for the challengers; the incumbent applies it itself
    (`src/model_edits.py`).
- **Verifying an edited model needs live modelx on every platform.** The only references for an edited
  model are made by the live-modelx dump. On the incumbent, that is the same environment as its build.
- **The framework is shared with features outside the pilot.** "Exercised" in 3.1 counts what ran,
  including whole functions entered. Some modules run only because modelx always runs them when it
  builds a model (inheritance, dynamic), not because the pilot's models need them.
- **The compiled run of the incumbent was not traced.** That would need the C build, which is too much
  CPU. The run-time framework files were counted whole from their copies in the generated package.
- **Branch counts** are regex counts of `if`, `for`, `while`, `and`, `or`, `case` and similar keywords
  per language, not a parser's cyclomatic complexity.

---

## Appendix A. Provisional, as delivered (tool tests only; not for the summary)

Measured on the branches as delivered, with the scripts in section 2. The harmonised code will replace
every figure here. Full outputs are in `counts_out_as_delivered.txt` and
`capabilities_out_as_delivered.txt`, with the JSON beside them.

### A.1 Hand-written machinery per capability (provisional, as delivered)

Produced by `capabilities.py`. The judgements behind it are rules on line ranges, function names and file
defaults (`capabilities.py`, `R`). CORE means "translation core serving K1-K6 together": a generator's main
routine and its expression and statement translators. The following rows are outside the capability list
and are shown separately:
- B: task B asset-step drivers;
- FIRST: code that only the `first` variant uses;
- MEAS: measurement and timing tables;
- TESTS.

| capability | Julia | Rust | .NET | Codon | Mojo | incumbent pilot code |
|---|---|---|---|---|---|---|
| K1 front end, helpers, per-model config | 34 (5) | 200 (8) | 108 (5) | 71 (1) | 58 (5) | in framework |
| CORE (K1-K6 together) | 547 (2) | 1,044 (1) | 970 (1) | 594 (1) | 733 (1) | in framework |
| K2 items | 170 (1) | in CORE | 21 (2) | 52 (1) | in CORE | in framework |
| K3 memoisation | 243 (1) | 670 (2) | 275 (2) | 124 (1) | 273 (2) | in framework |
| K4 nested Spaces, references, shared items | 3 (1) + CORE | in CORE | 77 (2) | in CORE | in CORE | in framework |
| K5 tables and data | 83 (2) | 184 (3) | 162 (3) | 174 (3) | 120 (3) | in framework |
| K6 error raises | in CORE | in CORE | 5 (1) | 8 (1) | in CORE | in framework |
| K7 drivers | 307 (8) | 1,004 (8) | 871 (8) | 391 (5) | 909 (8) | 656 (7) |
| K8 change of one relationship | 22 (1) | 42 (3) | 86 (3) | 39 (2) | 50 (4) | 120 (1) |
| K9 re-run | in K7 | 25 (1) | 18 (1) | in K7 | in K7 | 36 (2) |
| K10 explain | 63 (2) | 26 (1) | 122 (2) | 39 (1) | 18 (1) | 73 (1) + framework |
| K11 build | 328 (13) | 215 (5) | 204 (8) | 222 (5) | 214 (4) | 310 (4) |
| **pilot scope, total** | **1,800 (29)** | **3,412 (26)** | **2,919 (25)** | **1,714 (16)** | **2,375 (22)** | **1,195 (13) + framework (section 3)** |
| B task B drivers | 54 | — | — | — | 18 | 154 |
| FIRST only | 486 | not separable | not separable | not separable | 131 | — |
| MEAS | 268 | 446 | 311 | 248 | 276 | 142 |
| TESTS | 79 | 0 | 0 | 0 | 0 | 57 |

Notes on the table:
- **Languages** of the pilot-scope machinery:
  - Julia: Julia, plus Python (py2jl 453) and shell.
  - Rust: Rust, plus Python (gen.py, import_model) and shell.
  - .NET: C#, plus Python (py2cs) and shell.
  - Codon: Codon, plus Python (generator) and shell.
  - Mojo: Mojo, plus Python (generators, prep) and shell.
  - Incumbent pilot code: Python and shell. The framework is Python and Cython.
- **Generated configuration is included in the drivers row (K7):**
  - .NET `models/*.spec.json`: 431 lines;
  - Mojo `model/*/spec.json`: 351 lines.
  Without it, K7 is 440 for .NET and 558 for Mojo.
- **Duplicated driver code is included in Rust's K7:** `src/myga.rs`, `unseen_model.rs` and `va.rs` are
  sed copies of each other, about 175 lines each.
- **The task B asset step itself, in code lines** (from `count_lines.py`, outside the list):

  | Julia | incumbent (Cython) | Rust | .NET | Codon | Mojo |
  |---|---|---|---|---|---|
  | 816 (two variants) | 394 | 922 | 809 | 992 | 1,149 |

- **Totals by category, all hand-written** (`counts_out.txt`):

  | platform | model source kept | generated per-model config | per-model hand config and overlays | asset | translator | runtime | drivers | build and run | tests | files |
  |---|---|---|---|---|---|---|---|---|---|---|
  | Julia | 5,376 Julia (py2jl output kept as source, incl. the C1 copy) | 0 | 5 | 816 | 1,148 (453 Py + 695 Jl macros) | 371 | 630 | 454 | 79 | 52 |
  | incumbent pilot | 0 (model is in lifelib) | 0 | 120 | 394 | 223 | 0 | 912 | 236 | 57 | 21 |
  | Rust | 2,890 Python (imported unchanged) | 0 | 112 | 922 | 1,288 | 960 | 995 | 503 | 0 | 40 |
  | .NET | 0 (formulas.json) | 431 | 70 | 809 | 1,185 | 617 | 522 | 405 | 0 | 34 |
  | Codon | 2,903 typed Python (extracted) | 0 | 39 | 992 | 892 | 218 | 366 | 447 | 0 | 29 |
  | Mojo | 0 (formulas.json) | 351 | 42 | 1,149 | 1,148 | 481 | 325 | 453 | 0 | 33 |


### A.2 Like-for-like differences seen in the delivered code (provisional, as delivered)

This is the input for the harmonisation check. Each row is to be re-read against `HARMONISATION.md` on
`eval/harmonised`.

| item | Julia | incumbent | Rust | .NET | Codon | Mojo |
|---|---|---|---|---|---|---|
| Market items per run (twins, 4 workers) | per worker registry (`dv01_report.jl:55`), plus an extra registry for cs01 (`:115`) | per process, 61 each | per worker `Ctx`, 61 each | **one shared `SharedItems`** for all threads (`Dv01Task.cs:34`) | per worker, 4×61 | parent computes policy 0, then forks: **workers inherit the parent's Market values** (61 total) |
| Workers | threads (`@threads :static`, strided blocks) | **forked processes**, contiguous slices, CSV results | threads (`thread::scope`, contiguous) | threads (dynamic `Interlocked`) | OpenMP threads (dynamic, chunk 1) | **fork per compute call, inside the timed region**; mmap results |
| Memo structure and bounds | growable dense arrays, sentinel NaN, one unsigned compare | **fixed C arrays sized by the per-model spec; IndexError outside**; Python-object dict caches for untyped Cells | growable sentinel arrays with a range check; **arena access `get_unchecked`** | growable sentinel arrays; `MemoN` dictionary for 3-argument Cells; locked `SafeMemo` for Market | fixed window `MEMO_W=1202` with stamps, dict fallback | windows sized from the reference run's ranges or the horizon, dict fallback; **`-D ASSERT=none`** |
| Memo policy (7a) | every Cell | every Cell (C2 keeps the Actual items) | every Cell | **single-use Cells not stored** in tuned | every Cell | every Cell |
| Compiler and FP | `-O3`; no `@fastmath`/`muladd` | **`-march=native`**, `-ffp-contract=off`; **PGO** in `tuned` (the candidate is `tuned-nopgo`) | release; no LTO, no target-cpu; incremental=true | JIT; **`tuned` = `DOTNET_TieredPGO=0`**, server GC | `codon build -release` (**host-native by default**), `-numerics=py` | `-O3 --fp-mode contract=off`, `-D ASSERT=none` |
| PGO training set | — | shipped policies 7-13 (`pgo.py`, `table.iloc[7:]`). These are **not** in twins1050 (policies 0-6, `run_dv01.py:28`), **but are in the shipped book**, which is also run (A shipped, C1, C2) | — | dynamic PGO only in `tuned-pgo` | — | — |
| Warm state before the timer | `GC.gc()` before each warm repeat, outside the timer (`dv01_driver.jl:58-59`); package images hold compiled code | new model per repeat, outside the timer | assert bit-equality between repeats | — | — | — |
| Package-image content | I read every module-level mutable in the image: `SHARE`, `INLINE_LIMIT`, `COUNT_GEN`, `NEVAL`, `TRACE_*`, `ModelIO.DTYPES`, the model's `EXTRA_REFS` (empty). No computed Cell values are retained. **The claim is consistent** | — | — | — | — | — |
| Input loading | `load_inputs` with `select_policies` `n%7` | CSV through the lifelib loader | `with_policies` remap, timed in `load_inputs_s` | `ModelInputs.Load` | loaded and timed separately | **`prep.py` JSON → text conversion inside `process_s`; reads the reference `report.json`** |
| cs01 and sum order | index order | `np.dot` (`assemble`) | index order; the worker with policy 0 prices | index order | index order | index order |
| Explain (F) | traced macro build | live modelx | explain crate | `Tracer` in the count build | trace build | `explain` in `dv01.mojo` |

---

### A.3 Per-Cell ceremony and the MYGA edit scenario as delivered (provisional, as delivered)

The same three Cells on every platform: DV01 `Valuation.av_pp`, DV01 `Market.rate`, and VA
`Projection.av_pp` (a `for` loop).

**Python source (formulas.json / lifelib), for reference.**
- `Valuation.av_pp`: 6 code lines.
- `Market.rate`: 19 code lines, including two `isinstance` argument checks that raise `ValueError`.
- VA `av_pp`: 4 code lines:

  ```python
  total = 0.0
  for j in range(subaccount_count()):
      total = total + sa_pp(t, subaccount_id(j))
  return total
  ```

  Source: lifelib `VA_US_SEC/Projection/__init__.py:2041-2051` and `rust/models/va/Projection.py:1023-1033`.

| | incumbent | Julia | Rust | .NET | Codon | Mojo |
|---|---|---|---|---|---|---|
| What the modeller edits | Python formula in the live modelx model | **Julia** (`model/*.jl`) | Python file = formulas.json text | formulas.json (Python inside JSON) | **typed Python** (`model/*/*.py`) | formulas.json, or a Python overlay file |
| Per Cell, beyond the formula | 0 | Header `@cell function av_pp(t::Int)::Float64` + `end`, plus an `end` per block. The whole Cell is Julia to keep in step with the Python, or to regenerate with py2jl. `Market.rate` becomes 21 Julia lines, with `throw(ErrorException(...))`, `pypow(...)`, `!` and `&&` (`model/dv01.jl:119-141`) | 0 | 0 | Type annotations on the def line, written by `extract_model.py` from types.json; 0 added lines | 0 |
| Per Space or model, beyond the formulas | `spec_sec.py` (hand-reasoned cache sizes) + `sample_sec.py`: MYGA 57, ULSG 44, VA 144. DV01: `dv01_sec/compiled.py` `spec()` and `sample.py` (lifelib) | `@space` header, a `Refs` struct, `*.config.json` (1-2) | `model.json` 11-37 | `models/*.json` 5-23 + generated `spec.json` 127-163 | DV01: 3 header lines per Space (`_params`, `_item_refs`, `_shared_by`); one-Space: 2 | `spec.json` 103-133 (generated), `config.json` 1-2 |
| Generated memo wrapper per Cell | 11 lines: range check, has-flag, C array, `IndexError` outside (`generated/va/VA_US_SEC_nomx_cy/_mx_classes.py:6303-6313`) | 21 lines after expansion: `slot!` + `@inbounds` + sentinel (`generated/dv01.tuned.expanded.jl:3261-3281`) | 5 lines: `S1::get` / `set` on an unchecked arena item (`gen/gen_va_tuned/src/lib.rs:3139-3144`) | 1 line: `MemoF` `TryGet`/`Set` (`src/Models/Va/VaTuned.g.cs:1487`) | 16 lines: dense window with stamp, dict fallback (`generated/va/model_va.codon:2817-2833`) | 8 lines: `Memo1.get`/`put` with epoch (`generated/va/model.mojo:2424-2432`) |
| Generated body of VA `av_pp` | `_f_av_pp` C-typed, cache reads inlined | `__av_pp`, `for j in 0:(subaccount_count() - 1)` | `for j in 0_i64..projection_subaccount_count(...)`, Python as comments | `for (long j = 0, _end1 = subaccount_count(); j < _end1; j += 1)` (`VaTuned.g.cs:1488-1496`) | Python kept | `for j in range(...)`, Python as comments, `abort` after the return (`model.mojo:2410-2422`) |

**What a modeller must know to add or change a Cell, beyond Python:**
- Incumbent: nothing for the formula. For a new argument range, the per-model `spec_sec.py` sizes, or
  `IndexError` is raised at run time. A rebuild takes minutes (A.3).
- Julia: Julia syntax and the `@cell` typed form, if `model/*.jl` is edited. Otherwise py2jl and
  `types.json` (a dump from live modelx).
- Rust and .NET: nothing for the formula. A changed type or a new Cell needs `types.json` (live-modelx
  dump).
- Codon: the type annotation, and the Space headers for a new reference.
- Mojo: nothing for the formula. A new or changed argument range needs `types.json` ranges, or the
  horizon default, for the memo windows (7c).

---

The scenario: change the body of one Projection Cell of MYGA_US_SEC, for example `commissions`; rebuild;
run the shipped book; check the result against a reference for the edited model. **The only references
for an edited model come from live modelx:** the evaluator's `dump_model.py` plus
`make_myga_inputs.py`, then `pilot-package/myga-inputs/check_myga.py`. On the incumbent, the live model
is the same source as the compiled one, in the same environment.

| | where the edit is made | steps after the edit | measured build after a one-Cell edit (7c, from REPORTs) | toolchains |
|---|---|---|---|---|
| incumbent | lifelib `MYGA_US_SEC/Projection/__init__.py` (Python) | (optional: see the value at once in live modelx) → `src/sec_build.py` (export, typing run, translate, Cython, gcc) → `src/gather_gen.py` → `run.sh myga` → reference with live modelx → check | about 105 s (MYGA); ULSG 104/96 s and VA 166/163 s clean/incremental; DV01 incremental 351-378 s | Python + modelx + modelx-cython + Cython + gcc |
| Julia | `model/myga.jl` (Julia), or formulas.json → `tools/py2jl.py` | live-modelx dump for the reference (and for formulas.json/types.json if py2jl is used) → py2jl → rebuild the `PilotMYGA` image (or run under the JIT) → `run.sh myga` → check | image incremental 10.0 s (clean 10.4) | Python + modelx (reference), Python (py2jl), Julia |
| Rust | `models/myga/Projection.py` (Python), or formulas.json → `tools/import_model.py` | dump → import → `generate_all.sh` (gen.py) + `cargo build --release` → `run.sh myga` → check | 3.7 s incremental (10.0 clean) | Python + modelx, Python, Rust/cargo |
| .NET | formulas.json (the Python source inside a JSON string) | dump → `gen/generate.sh` (py2cs) → `dotnet build -c Release` → (`spec.json` if outputs changed; its script is not committed) → `run.sh myga` → check | 3.8-4.4 s incremental (4.1 clean) | Python + modelx, Python, .NET SDK |
| Codon | `model/myga/Projection.py` (typed Python), or formulas.json → `extract_model.py` | dump → extract → `tools/build_series.sh` (gen_model, gen_calls, sed, `codon build -release`) → `run.sh myga` → check | about 17-22 s whole program (no incremental) | Python + modelx, Python, Codon (+ g++) |
| Mojo | formulas.json, or an overlay file | dump → (`spec_from_results.py` if outputs changed) → `tools/model_build.sh` (gen.py, gen_driver.py, `mojo build`) → `run.sh myga` → check | 10-17 s, incremental = clean | Python + modelx, Python, Mojo (PyPI wheels) |

## Appendix B. Rebuilding the incumbent trace (read-only on all repositories)

1. In `trace/src/`, run `git archive`:
   - modelx `1b82902` (`modelx` and `setup.py`) → `src/modelx`;
   - modelx-cython `3d1d955` (`modelx_cython` and `pyproject.toml`) → `src/modelx-cython`;
   - lifelib `e31f07f` (`lifelib`) → `src/lifelib`.
2. Copy the incumbent branch's `pilot/incumbent` (without `generated/` and `results/`) to
   `src/pilot_incumbent`.
3. Extract `pilot-package/inputs/dv01/reduce.py` from `pilot/base` to `trace/pilot-package/inputs/dv01/`.
4. Create the venv with Python 3.13, then
   `pip install numpy pandas scipy openpyxl cython setuptools libcst networkx asttokens MonkeyType coverage`.
5. Run `venv/bin/python trace_build.py {dv01|myga|explain|runimports} out`. This takes about 3.5 min,
   52 s, 3 s and 2 s.
6. Run `venv/bin/python analyse_trace.py`.

For the evaluator's dump: `coverage run --source=src/modelx/modelx dump_model.py out/dump_myga <MYGA_US_SEC>`,
from the product folder (21 s).
