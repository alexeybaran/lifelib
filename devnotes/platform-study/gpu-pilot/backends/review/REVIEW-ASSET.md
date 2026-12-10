# Review: the asset step across seven implementations, like for like

Scope: the asset step (task B) of julia, rust, dotnet, codon, mojo, the incumbent, and the later C/C++ candidate.
The question is whether its timings can be compared before the step is run on a laptop.

How this review was done:
- Read-only. No implementation file was changed. No benchmark, timing or build was run.
- Path prefixes used below:
  - `P/` = `/home/user/review/toolkit-harmonised/pilot/`. Its asset files are the ones the 8-machine benchmark ran:
    `git diff 8b8468042 HEAD` over the asset sources, run.sh files and build configs is empty, and 8b846804 is the
    ref in `aggregate.md`.
  - `C/` = `/home/user/review/lifelib-laptop/devnotes/platform-study/gpu-pilot/backends/cpp/`. Its `asset/` folder is
    identical to the one under `/home/user/lifelib/...`.
  - `R2/` = `/home/user/lifelib/devnotes/platform-study/round2/`. `BRIEF` = `R2/PILOT-BRIEF.md`; inputs are in
    `R2/pilot-inputs/`.
  - `HARM` = `/home/user/review/toolkit-harmonised/HARMONISATION.md`; `TODO` = `.../HARMONISATION-TODO.md`.
  - `KIT` = `benchmark/kit/` on `origin/pilot/benchmark` (read with `git show`).
- Numbers are the preliminary 8-machine medians (`R2/benchmark-8machines/aggregate.md:8-54`), plus each
  implementation's own REPORT.md. The C/C++ figure comes from one other cloud machine.

## 1. Summary

All seven implementations run the same algorithm. Each is a line-for-line port of `w6ref.py`:
- month outer, instrument inner;
- the 5 trials and the 40 bisection runs, each in full from the opening state;
- no early exit, no reuse between runs, no skipped quantity;
- the same sum order and float64 throughout.

The outputs are the same set everywhere: 102,000 month values, 1,125 unit values and the answer. All pass. Six are
bit-equal. C/C++ in its default build is not, because of FMA contraction.

So the spread of warm times does not come from doing different amounts of work. It comes from how each
implementation was built and measured. Largest effect first:

| # | Finding | Class | Evidence | Likely effect |
|---|---|---|---|---|
| 1 | **Bounds checks are not aligned in the asset kernels.** Julia turns them off by hand. The incumbent turns off Cython's default checks. C/C++ has none. Rust, .NET, Codon (lists) and Mojo keep them on. The harmonisation's rule ("each platform at its safe default") was applied to Mojo's asset build but not to Julia's or the incumbent's asset code. | (ii) | `P/julia/src/asset_tuned.jl:86,392` (`@inbounds` over the whole run); `P/incumbent/asset/asset_step.pyx:1` (`boundscheck=False, wraparound=False`); `P/mojo/run.sh:18-19` (checks back on); `TODO:26`; `HARM:144` | Mojo's own log: `-D ASSERT=none` took warm from 0.087 to 0.055 s (`P/mojo/LOG.md:52`), so 37% of its time. That alone explains most of Mojo's gap. Rust, .NET and Codon: not measured. |
| 2 | **Only Julia transposes the per-unit tables** to month-major at load. A month then reads about 2 KB per table. Everyone else reads the given row-major layout: one cache line, and about one page, per instrument per month. | (ii) (data layout is "fair" tuning, `BRIEF:253`) | `P/julia/src/asset_tuned.jl:10-17`; others index `row*601 + t` (e.g. `P/rust/src/asset_tuned.rs:37,92`) | Julia measured 0.229 → 0.200 s when its code was still slow (`P/julia/REPORT.md:185`). Effect on today's 0.036 s: undetermined. |
| 3 | **.NET is measured in a JIT warm-up state, on a core shared with its runtime threads.** The kit pins each 1-worker run to core 3. Tiered JIT (tier 0, on-stack replacement, a background tier-1 rejit) and the server GC threads share that core. Warm is the best of only 3 repeats, starting right after the first run. | (i) + (iv) | `P/dotnet/run.sh:59,63`; `KIT/README.md:80`; `HARM:146`; `P/dotnet/REPORT.md:357-358` | First run 0.12 s against 0.091 s warm. Its own unpinned figures are 0.064 s (PGO off) and 0.075 s (PGO on) (`P/dotnet/REPORT.md:31,46`), against 0.09 s in the kit. |
| 4 | **The measurement is too short and too thin to rank** 0.04–0.1 s runs. There is 1 process per machine (`ROUNDS=1`), and warm is the best of 3 repeats. The per-machine ratio ranges overlap: incumbent 1.07–1.57 against rust 1.2–1.76; codon 1.86–2.56, dotnet 2.08–2.86 and mojo 2.06–3.26. | (iv) | `KIT/README.md:42,91,153`; `aggregate.md:44-54` | Only "Julia fastest" holds on all 8 machines. |
| 5 | **C/C++ is not measured like the others.** It ran on a different machine, outside the kit. Its default build contracts FMAs, unlike the incumbent it ports. It has no `run.sh asset` command and no `process_s`. | (iv); (ii) for the flag | `C/asset/build.sh:4,8-9`; `C/REPORT.md:128-129`; `C/asset/asset_step.cpp:405` (`process_s` null) | Its 0.041 s cannot be ranked against the incumbent's 0.047 s. They are essentially the same C code. Its own table shows contraction off at 0.042 s. |
| 6 | **Whole-process time and memory mostly measure other things.** `process_s` = start-up + load + **4** computes + output writing. Memory = runtime baseline + about 12 MB of inputs. Julia loads a package image that also holds the DV01 models. .NET runs the server GC for the asset step too. | (i), and (ii) for the image contents and the GC choice | `P/julia/PilotJL/src/PilotJL.jl:11-18`; `P/dotnet/run.sh:59` | Julia: about 0.42 s of start-up out of 0.564 s, and 292 MB. .NET: 61 MB. |
| 7 | Small choices, none above a few %. Julia merges two loops over the instruments. The incumbent and C/C++ store the 34 quantities in the 40 solve runs too. .NET keeps its work buffers across warm repeats. Codon allocates lists in decision months. Rust rebuilds a 50,806-entry leg offset table per compute. Output buffers are zeroed inside the timer on some platforms and outside on others. Julia's clock is wall time. | (ii)/(iv) | Section 4 | Each below about 2%. |

**Ranking verdict:** 0.04–0.1 s is not a sound basis for a platform ranking as it stands. Section 6 gives the
smallest measurement change. Measurement alone is not enough: finding 1 (and, to be like for like, finding 2) has to
be aligned or stated beside the numbers.

## 2. What the task text asks

- The step is `w6ref.py` `run(refs, tb, b, T=600)` (`BRIEF:83-94`; `R2/pilot-inputs/README.md:62-91`). It is not a
  cash-flow projection of independent units. It is one book that grows by new issues at 49 decision months. The
  month loop carries cash by currency, collateral by netting set, FX, a 4-step fixed-point decision, pro-rata
  funding and a sweep. Instruments: 100 at opening, up to 225 per trial.
- 5 trial amounts, then 40 halvings in [0.80, 1.30] × `ratio*liab0`. The answer is the final midpoint
  (`README.md:88-91`).
- Every trial and every solve run starts in full from the opening state. Only the input tables may be shared
  (`BRIEF:281-283`). Nothing is precalculated outside the timed region (`BRIEF:284-287`).
- `first_run_s` = the first complete computation. `warm_run_s` = the best of 3 further repeats in the same process,
  each recomputing everything. Compiled code, loaded inputs and reset storage may be kept (`BRIEF:197-210`). The
  harmonisation adds: storage allocated inside the timed region, no buffers carried from one repeat to the next, and
  output writing outside it (`TODO:20-22`).
- Contraction to FMA is allowed if every output passes and it is stated. No fast-math (`BRIEF:253-258`).
- Bounds checks: nothing in the brief. The harmonisation decision is "each platform at its safe default" (`TODO:26`).
- Checker: all 5×600×34 month values and 5×225 units within `1e-6 + 1e-10|ref|`; the answer within `1e-9|ref|`
  (`R2/pilot-inputs/check_outputs.py:63-75`). It reads only the trial runs, so the 40 solve runs' monthly values
  need not be stored.

## 3. Per implementation (A–F)

### A. Timed region, clock, repetitions, "warm"

All seven do the same outline. One process: load, time `compute()` once (first), then time it 3 more times and keep
the minimum (warm). Each `compute()` = 5 recorded trial runs + 40 unrecorded solve runs. Nothing is cached between
computes. Outputs are written outside the timer.

| | Clock | Inside the timer besides the 45 runs | Outside | Reference |
|---|---|---|---|---|
| julia | `time()` (wall clock, µs) | new `Work`, `zeros(34,600,5)` and units | load + transposition; JSON/bin writing; `@assert` | `P/julia/src/asset_driver.jl:10-24`; `asset_tuned.jl:423-433` |
| incumbent | `time.perf_counter` | per-run `malloc`/`calloc` of the state (inside `_run`) | load and `AssetStep(...)`; zeroing the output buffers before each repeat; file writes | `P/incumbent/asset/run_asset_tuned.py:28-42,52-81`; `asset_step.pyx:79-113` |
| rust | `Instant` (monotonic) | `LegOff::new` (50,806 entries) per compute; per-run `Vec`s; output `Vec`s grown by `extend` | load; writes | `P/rust/src/asset.rs:543-565`; `asset_tuned.rs:378-393` |
| dotnet | `Stopwatch` (monotonic) | new output arrays per compute; a new `double[T*NQ]` per trial run plus `Array.Copy`; `[ThreadStatic] Work` reused across runs **and repeats** | load; writes | `P/dotnet/src/Pilot/Asset.cs:402-453`; `AssetTuned.cs:29,45,83` |
| codon | `clock_gettime(CLOCK_MONOTONIC)` | lists per run and per decision month; output lists per compute | load; writes; `process_s` patched afterwards by Python (outside the clock) | `P/codon/src/asset_tuned.codon:519-562`; `src/pio.codon:145-149`; `run.sh:32-36,153-158` |
| mojo | `perf_counter_ns` | first run only: `mmap` of the shared output buffers (zero-filled pages). Each compute: zeroing 816 KB of outputs, Lists allocated per run | load (meta scalars already converted to text at setup); writes; `solve_json.py` after the clock | `P/mojo/src/asset_tuned.mojo:635-676,561-580`; `run.sh:91-104` |
| cpp | `steady_clock` | per-run `std::vector` (value-initialised) state | load; zeroing outputs before each repeat; writes | `C/asset/asset_step.cpp:84-93,356-399` |

Warm repeats per process: 3 on every platform (lines in section 6). For the JIT platforms, warm is simply "after one
compute". The first compute includes the tier-0 JIT and on-stack replacement on .NET. Julia's asset code is
compiled ahead of time into its package image: the setup workload runs `AssetDriver.main` on the real inputs to
compile it, and keeps no results (`P/julia/PilotJL/src/PilotJL.jl:51-62`).

### B. Algorithm as executed

| | Loops | Runs per compute | Reuse between runs | Bisection | Records the solve runs? | Other |
|---|---|---|---|---|---|---|
| reference | month outer, instruments inner; dicts and lists | 45 | none | 40 halvings, no early exit | n/a | `w6ref.py:71-283` |
| julia | same | 45 | none (workspace reused, reset per run: `asset_tuned.jl:71-73`) | 40, `asset_tuned.jl:408-421` | no (`months === nothing`, :387) | tables transposed (:12-17); the units update and the market value / netting loops merged into one pass, same index order (:322-345); legmap `< 0` check per leg (:133,306) |
| incumbent | same | 45 | none (fresh malloc per run) | 40, `run_asset_tuned.py:57-63` | **yes**, into scratch (`asset_step.pyx:379-408`; driver :59) | per-month `memset` of `hasdq` over `cap` = 541 (:191); hand-written Cython, **not** generated from formulas by mx2cy |
| rust | same | 45 | none | 40, `asset.rs:506-519` | no (`record=false`, `asset_tuned.rs:391`) | leg offsets precomputed per compute (:14-16,379); row offsets per instrument (:37,237); small vectors on the stack, `MX=32` checked (:7,32) |
| dotnet | same | 45 | none (thread-static buffers kept) | 40, `Asset.cs:429-434` | no (`Asset.cs:432`) | row offsets per instrument; legmap lookup per leg through a local function that can throw (`AssetTuned.cs:59,115,282`); `hasDq` reset sparsely (:301-308) |
| codon | same | 45 | none | 40, `asset_tuned.codon:505-516` | no (:511) | row offsets per instrument (:202-210); legmap per leg (:270,419; legs checked `< 0` when an instrument enters, :206); `trd`, `H`, `hsv`, `at`, `dmin`, `newc`, `xg`, `buy`, `f`, `E` allocated in each decision or funding month (:311-392); a `vals` list per recorded month (:488) |
| mojo | same | 45 at 1 worker (the default; the kit sets no `ASSET_WORKERS`) | none | 40, `asset_tuned.mojo:572-580` | no (:576) | row offsets per instrument (:146-149); legmap per leg (:222,384); `dqv`/`dqin` rebuilt by `append` each month (:257-261) |
| cpp | same | 45 | none (fresh vectors per run) | 40, `asset_step.cpp:373-378` | **yes** (:323-343) | port of the incumbent's Cython; `std::fill` of `hasdq` per month (:150) |

Common to all: no vectorisation by design (the arithmetic order is fixed). No precomputed result tables. Nothing
independent of the trial amount is hoisted out of the runs: the opening `wpv` is recomputed in every run. No output
quantity is skipped; only its storing in the solve runs is.

### C. Arithmetic, compiler, checks

| | Compiler and flags | FMA contraction | Bounds / other checks in the kernel | Types |
|---|---|---|---|---|
| julia | Julia 1.13.4, `-O3` (`P/julia/run.sh:52`), package image (host CPU) | none (no `muladd`/`@fastmath`; `REPORT.md:189-190`) | **off**: `@inbounds` over the whole run (`asset_tuned.jl:86-392`); explicit row/leg `< 0` checks kept | Float64, Int64 |
| incumbent | Cython → GCC; `-O3 -march=native -ffp-contract=off -fno-semantic-interposition` plus Python's CFLAGS (`P/incumbent/asset/setup_asset.py:9-10`) | off | **off**: `boundscheck=False, wraparound=False, cdivision=True, initializedcheck=False` (`asset_step.pyx:1`); no row/leg `< 0` check | double, long long |
| rust | rustc 1.97, release (opt 3), incremental off, `-C target-cpu=native` (`P/rust/.cargo/config.toml`; `run.sh:23-30`) | none (LLVM does not contract) | **on**: every `Vec` index; `assert!` on `rowmap < 0` (`asset.rs:125-129`); overflow checks off | f64, usize/i64 |
| dotnet | .NET 10 RyuJIT, `Optimize=true`, tiered compilation on, dynamic PGO on (main) or off; server GC (`P/dotnet/run.sh:59,63`; `src/Directory.Build.props`) | none (`REPORT.md:172`) | **on**: every array and `Span` index; legmap `< 0` throws | double, long, int |
| codon | `codon build -release` (host-native, Python numerics per `REPORT.md:163,168-169`) | none | **on** for lists (`u`, `ig`, `po`, `held`, refs arrays); **off** for the 5 tables (raw `Ptr`, `asset_tuned.codon:193-197`); Python numerics checks (per REPORT) | float, int (64-bit) |
| mojo | `mojo build -O3 --fp-mode contract=off`, default `ASSERT` level (`P/mojo/run.sh:17-19`) | off | **on** (List indexing checked by default, `REPORT.md:186`; harmonisation item 4, `REPORT.md:351`); no row/leg `< 0` check | Float64, Int |
| cpp | `g++ -std=gnu++17 -O3 -march=native -fno-fast-math` (`C/asset/build.sh:8`) | **on** (GCC default `-ffp-contract=fast`); off with `PILOT_ASSET_CONTRACT=off` (:9) | **off** (`std::vector::operator[]`, no `_GLIBCXX_ASSERTIONS`) | double, long long |

No maths library function is called in the step (`BRIEF:89-91`). There are only `+ - * /`, compares and `abs`
written as a branch, so `pow`/`exp` conventions play no part.

### D. Outputs

Every implementation writes the same files and layout:
- `asset_months.bin` [5, 600, 34] = 102,000 float64;
- `asset_units.bin` [5, 225] = 1,125 float64, zero-padded;
- `asset_solve.json` with the decimal and hex answer.

Check results:
- julia, incumbent, rust, dotnet, codon, mojo: all bit-equal (their REPORTs; HARM:125-126: 78/78 PASS).
- cpp default: 56,560 of 102,000 month values and 904 of 1,125 units bit-equal, all within tolerance, answer
  bit-equal. With contraction off: all bit-equal (`C/REPORT.md:128-129`).

The numbers in the C/C++ report (102,000 and 1,125) match the task. The set is identical across implementations.

### E. Parallelism and hidden threads

- All seven run the 45 runs on one thread. The kit pins 1-worker runs with `taskset -c 3` (`KIT/README.md:80`).
- Threads the runtime may add:

| | Runtime threads that may share the pinned core |
|---|---|
| julia | `-t 1`. The runtime may add GC and interactive threads by version default. Little allocation happens in the loop, so GC rarely runs. Not verified. |
| incumbent | none (CPython, kernel runs `nogil`, no threads) |
| rust | none for the asset step (`P/rust/src/main.rs` dispatch, no spawn) |
| dotnet | **yes**: the tiered-JIT background compiler, server GC thread(s), finalizer (`HARM:146`) |
| codon | bdwgc may start marker threads; OpenMP is bundled but not used. Not verified. |
| mojo | the Mojo runtime may start a thread pool; no pool or forks at 1 worker (`asset_tuned.mojo:652-653`). Not verified. |
| cpp | none |

The kit's `measure.py` records the peak thread count per process. The raw per-run `.measure.json` files would
settle the "not verified" cells. Only `aggregate.md` was available here.

### F. Prepared before the timed region

| | Before the timed region | Inside it, where others do it outside (or the reverse) |
|---|---|---|
| julia | tables transposed in `load` (`asset_tuned.jl:12-17`); code compiled into the package image at setup | output arrays allocated inside |
| incumbent | `cap` from `isdec` (`asset_step.pyx:42-46`); output buffers allocated once and zeroed outside the timer | malloc/calloc per run inside |
| rust | none beyond load | `LegOff` table per compute inside |
| dotnet | none beyond load | work buffers carried across repeats (allowed by `BRIEF:203-205`, against harmonisation rule f, `TODO:20-21`) |
| codon | none beyond load | lists allocated per run and per decision month |
| mojo | `meta.json` scalars converted to text at setup, outside the process (`run.sh:52-55`, `tools/prep.py:11-28`) | output zeroing inside the timer |
| cpp | `cap` at load; outputs zeroed outside the timer | vectors per run inside |

None of these precomputes a result or an intermediate value that depends on a trial.

## 4. Comparison matrix

"same" = as the reference structure, and the same as the majority. Otherwise the difference is stated.

| Item | julia | incumbent | rust | dotnet | codon | mojo | cpp |
|---|---|---|---|---|---|---|---|
| A1 runs per compute | same (45) | same | same | same | same | same | same |
| A2 computes per process | same (1 + 3) | same | same | same | same | same | same |
| A3 warm statistic | same (min of 3) | same | same | same | same | same | same |
| A4 clock | wall `time()` | same (monotonic) | same | same | same | same | same |
| A5 output alloc/zero in timer | inside | outside | inside | inside | inside | inside | outside |
| A6 state alloc per run | reused within compute | malloc per run | per run | **kept across repeats** | per run + per decision month | per run | per run |
| A7 first run includes JIT | no (image) | no | no | **yes** (tier 0, OSR) | no | no (but `mmap` faults) | no |
| B1 loop order and sums | same | same | same | same | same | same | same |
| B2 no reuse between runs | same | same | same | same | same | same | same |
| B3 bisection 40, no early exit | same | same | same | same | same | same | same |
| B4 solve runs store 34 quantities | no | **yes** | no | no | no | no | **yes** |
| B5 table layout | **month-major (transposed)** | row-major | row-major | row-major | row-major | row-major | row-major |
| B6 instrument loops after trades | **one merged pass** | two | two | two | two | two | two |
| B7 leg offsets | legmap per access | same | **precomputed per compute** | same | same | same | same |
| C1 optimisation | `-O3` | `-O3` | opt 3 | JIT tier 1 (eventually) | `-release` | `-O3` | `-O3` |
| C2 host CPU targeting | same | same | same | same | same | same (default) | same |
| C3 FMA | none | off | none | none | none | off | **on (default)** |
| C4 bounds checks | **off (by hand)** | **off (by directive)** | on | on | lists on, tables off | on | **off** |
| C5 GC / allocator in loop | none | none | none | server GC (idle) | bdwgc (decision months) | none | none |
| D outputs | same | same | same | same | same | same | same, not bit-equal by default |
| E threads | `-t 1` (+ runtime?) | 1 | 1 | **1 + JIT + GC** | 1 (+ GC markers?) | 1 (+ runtime?) | 1 |
| F prepared outside | **transposition** | same | same | same | same | JSON → text at setup | same |
| Measured in the kit | yes | yes | yes | yes | yes | yes | **no, other machine** |

## 5. The preliminary discordances, explained from the code

Warm times (medians of 8): julia 0.0356, incumbent 0.047, rust 0.0549, codon 0.0811, dotnet 0.091, mojo 0.0991;
cpp 0.041 (elsewhere).

**Work per compute is the same everywhere.** 45 runs × 600 months × about 100–225 instruments × 3 passes is about
16 million instrument-steps. At 0.036 s that is about 2 ns per instrument-step. At that grain, small per-access
costs decide the result: a bounds check, a reload of a list's pointer and length, a cache or TLB miss.

**Why Julia is fastest.** It combines every cheap-access choice. No bounds checks (`@inbounds`, finding 1). Tables
month-major, so one month's reads sit in about 2 KB per table instead of one line and one page per instrument
(finding 2). One merged pass after trades. No stores in the solve runs. Its own figures agree with the kit (0.035
own, 0.0356 kit), so the kit measures it well.

**The incumbent (1.21×)** has no bounds checks and is compiled C, but keeps the row-major layout, two passes and the
solve stores. C/C++ is the same code (a port of the incumbent's Cython). Its 0.041 s against the incumbent's 0.047 s
is a machine difference until both run in the same kit (finding 5).

**Rust (1.38×)** keeps bounds checks on every `Vec` index and the row-major layout. Its own figure equals the kit's
(0.055). The size of its bounds-check cost is not measured.

**Codon (2.3×)**: list bounds checks, Python numerics checks, and lists allocated in each decision month through the
GC. Its own figure (0.086) equals the kit's. Which of these dominates is not shown by the code. A profile is needed.

**.NET (2.6×)**: bounds checks on every access, and the JIT state. Its own figures were 0.064 s (dynamic PGO off) and
0.075 s (on) (`P/dotnet/REPORT.md:31,46`). In the kit both entries give about 0.09 s. The kit pins to one core, which
the JIT's background compiler and the GC threads share, and takes the best of 3 runs right after the first. The code
does not say whether tier-1 code of the 380-line `Run` method is installed before the warm repeats. Look at: a run
with `DOTNET_TieredCompilation=0` (or ReadyToRun), or many more repeats, pinned and unpinned.

**Mojo (2.8×)**: its asset was tuned with `-D ASSERT=none`. The harmonisation dropped it (`P/mojo/run.sh:18`). Its
own log measured that switch at 0.087 → 0.055 s (`P/mojo/LOG.md:52`). Scaled to the kit, Mojo would be near 0.06 s,
level with Rust. Other contributors: per-access legmap lookups, and `dqv`/`dqin` rebuilt by `append` each month.

**The 2.8× spread** is therefore mostly implementation choices (bounds-check policy, table layout) and, for .NET,
measurement state. It is not mostly the platforms. Codon is the one case where the code alone does not explain the
gap.

**.NET first run against warm (0.12 against 0.091 s, +32%).** The first compute runs `Run` at tier 0 and then through
on-stack replacement, and compiles at tier 1 in the background on the same pinned core. Every other platform is
compiled ahead of time (Julia: package image), so their first runs are within 3–8% of warm. Mojo's +6% is the
first-touch page faults of its `mmap`ed outputs (`asset_tuned.mojo:651-652`). Class (i), and (iv) for the shared core.

**Whole-process time.** `process_s` includes 4 computes. Subtracting first + 3 × warm from the median `process_s`
gives a rough start-up + load + write (medians do not add exactly):

| Platform | Approximate start-up + load + write |
|---|---|
| rust | ≈ 0.02 s |
| codon | ≈ 0.025 s |
| mojo | ≈ 0.04 s |
| incumbent | ≈ 0.05 s (CPython start, extension import) |
| dotnet | ≈ 0.075 s (runtime start, JIT of the loader) |
| julia | ≈ 0.42 s (runtime start, and loading the `PilotJL` image, which also holds DV01, C1 and the `Shared` variant: `PilotJL.jl:11-32`) |

Apart from Julia, the `process_s` ranking repeats the warm ranking 4 times over. It is not an independent cold-start
measure.

**Memory.** The inputs are about 12 MB: 6.3 MB of tables and about 5.5 MB of reference arrays. Rust's 18.5 MB is
those inputs plus little else. Codon, Mojo and the incumbent (26–28 MB) add their runtimes. .NET's 61 MB is runtime +
server GC (`run.sh:59`; the project file says workstation, `Pilot.csproj:7`, but the environment variable takes
precedence). Julia's 292 MB is the runtime plus the package image (`HARM:139`); its transposed copy adds about 6 MB.
These figures rank runtimes, not the asset code.

## 6. Classification and cost to align

| Difference | Class | Common rule | Cost to align |
|---|---|---|---|
| Bounds checks off in Julia, incumbent, C/C++ asset kernels | (ii) | "each platform at its safe default" (already decided, `TODO:26`), applied to the asset kernels too | julia 2 lines (drop `@inbounds`, `asset_tuned.jl:86,392`); incumbent 1 line (`asset_step.pyx:1` directives); cpp 1 flag (`-D_GLIBCXX_ASSERTIONS`). The other way round (all unchecked) costs Mojo 1 flag, but Rust and .NET have no switch: tens of lines of `get_unchecked`/`unsafe` each. |
| Month-major tables in Julia only | (ii), fair by `BRIEF:253` | either read the tables as given everywhere, or transpose at load everywhere | julia about 15 lines (drop `permutedims`, swap the index order in about 12 reads); or about 5–15 lines in each of the other six. At minimum, state it beside the figures. |
| Merged instrument pass (Julia) | (ii) | either way, stated | about 8 lines |
| Solve runs store their monthly quantities (incumbent, cpp) | (ii) | store only what the checker reads (trial runs) | about 5 lines each (a `record` flag) |
| Work buffers kept across warm repeats (.NET) | (ii) (brief allows, harmonisation rule f does not) | allocate inside each compute | 2 lines (`AssetTuned.cs:45`: new `Work` per compute) |
| Output allocation and zeroing inside or outside the timer | (iv) | inside (rule f) | 2 lines each (incumbent, cpp) |
| Rust rebuilds `LegOff` per compute; others look up `legmap` per access | (ii) | either | none needed (small) |
| Codon lists per decision month; Python numerics | (i)/(ii) | n/a (platform style) | not estimated |
| .NET tiered JIT, server GC, threads on the pinned core | (i), and (iv) for the pinning and the 3 repeats | steady state before warm timing | measurement only (section 7) |
| FMA contraction in the C/C++ default build | (ii) (allowed by `BRIEF:254-256` and stated, but unlike its parent and every other platform) | contraction off | 1 flag; its own table shows no speed effect |
| C/C++ outside the kit, other machine, no `process_s` | (iv) | same kit, same machines | a `run.sh` with `setup` and `asset`, and an entry in `platforms.sh` (about 20 lines) |
| Julia `time()` wall clock | (iv) | monotonic clock | 1 line (`time_ns()`); negligible effect |
| Julia image holds all DV01 code; .NET server GC for the asset step | (ii) for the choices, (i) for the runtimes | report as runtime baseline | not worth aligning; label memory and `process_s` as runtime figures |
| Incumbent asset = hand-written Cython, not modelx-generated code | (ii) | the brief allows direct code for task B (`BRIEF:83`) | none; but do not read the incumbent asset figure as a measure of modelx's generated code |

No deviation from the task text (class iii) was found in any of the seven. All run the full 45 runs from the opening
state, on the given inputs, with all outputs. The only questionable point against the text is .NET's
buffer reuse across repeats. The brief explicitly allows it; only the harmonisation rule forbids it.

## 7. Is 0.04–0.1 s a sound basis for ranking?

**No, not as measured now.**
1. Each machine contributes one process (`ROUNDS=1`, `KIT/README.md:153`). Warm is the best of 3 repeats taken right
   after the first, so about 0.1–0.3 s of timed work per process. On a JIT platform this samples a state that may not
   be steady. A 3-sample minimum is also sensitive to frequency changes on a cloud core.
2. The across-machine ratio ranges overlap for every pair except Julia against the rest (`aggregate.md:44-54`).
3. Even a perfect measurement would rank the bounds-check policy and the table layout before the platforms
   (findings 1–2).

**Smallest change to the measurement (inputs unchanged):**
- In each of the 7 drivers, raise the warm repeats from 3 to a fixed N that gives at least about 1 s of timed work:
  N = 25, so 25 × 0.04–0.1 s = 1–2.5 s per process. Report the median beside the minimum. The loops to change are
  `P/incumbent/asset/run_asset_tuned.py:74`, `P/julia/src/asset_driver.jl:19`, `P/rust/src/asset.rs:554`,
  `P/dotnet/src/Pilot/Asset.cs:441`, `P/codon/src/asset_tuned.codon:545`, `P/mojo/src/asset_tuned.mojo:657` and
  `C/asset/asset_step.cpp:384`. That is one constant each plus about 3 lines for the median, or one shared
  `PILOT_WARM_REPEATS` variable.
- Run with `ROUNDS=3`, so each machine gives 3 processes and a disturbed round costs one round, not a machine.

This lets .NET reach its tier-1 steady state inside the warm phase. It turns the warm figure into a stable sample of
about 1–2.5 s. It costs about 2–3 minutes per round. With it, plus the aligned bounds-check rule (4 lines,
section 6), the ranking measures the platforms. Without the bounds-check alignment, it measures the same choices more
precisely.

## 8. Undetermined

- How much of Julia's lead comes from the transposed tables, `@inbounds`, the merged pass, or code generation. The
  code shows all four. Only an A/B run of each would split them. Its own log gives 13% for the transposition, measured
  at a slower stage (`P/julia/REPORT.md:185`).
- The cost of bounds checks on Rust, .NET and Codon in this kernel. Only Mojo's is measured (37%).
- Whether .NET's warm repeats run tier-1 code of `AssetTuned.Run`, and how much the pinned core shared with its JIT
  and GC threads costs. Why its own figures (0.064/0.075 s) are lower than the kit's (0.09 s).
- What dominates Codon's 2.3× (list checks, Python numerics, GC allocation, or code generation). Its REPORT gives
  no asset profile.
- Hidden runtime threads on Julia, Codon and Mojo. The kit's per-process peak thread counts in the raw
  `.measure.json` files would show them; only `aggregate.md` was available.
- Whether Codon's default numerics are `py` for this build. This review relies on its REPORT (`REPORT.md:163,169`),
  not on a compiler check.
- Load times (`load_inputs_s`) are not in the aggregate, so the start-up figures in section 5 are estimates from
  differences of medians.
- C/C++ against the incumbent on the same machines: not measured. Its 0.041 s comes from one other cloud machine.
