# Review: the CPU loop form of the seven back ends, like for like

Scope: `loop-build`, `loop-run`, `data-prep` and the times they report, for julia, rust, dotnet, codon, mojo, cpp
and jax. The GPU form is reviewed elsewhere.

How this review was done:
- Read-only. No back-end file was changed. No benchmark or timing was run. No generator was run: every claim about
  generated code comes from the generator source.
- File references are relative to `backends/`. For .NET they refer to the newer tree (commit `2866f537`, folder
  `dotnet/`), not to the assembled folder, which is one commit behind.
- Numbers come from the cloud dry run, `../results/backends/dry-run-quick/<platform>/journal.jsonl` (one 4-vCPU
  machine, all seven platforms on the same day), and from each back end's `REPORT.md`.
- **Caution on the numbers.** The dry run predates the stable forms (`expm1`/`log1p`), one-route CS01 and the 1 bp
  DV01 (`README-LAPTOP-WSL.md:11-14`). Its DV01 is `dv01_25bp`. It ran the quick stage, which is **one timed run
  after one warm-up** (`PILOT_REPS=1`, `runner/run_platforms.py:13`). The REPORT.md figures are newer but come from
  different sessions on shared machines, so they cannot be compared across platforms.

## 1. Summary

The seven loop forms all compute the same outputs, for every policy and every month the schedule asks for, and
all pass the checkers on the timing books. I found no skipped months, no skipped policies, no early exit and no
dead outputs. Every month cell feeds a quantity (a dependency walk over the schedules: 79/79 MYGA, 95/95 ULSG,
175/175 VA, 38/38 and 71/71 DV01 cells are needed).

The differences that matter for comparability, largest first:

| # | difference | class | effect |
|---|---|---|---|
| 1 | .NET memoises `pow`, `expm1`, `log1p` per call site on their last arguments. No other back end does. | (ii) | .NET's own figures: MYGA 1 worker 1.01 s → 0.70 s, DV01 4.55 s → 3.19 s (a 1.4× gain) |
| 2 | JAX runs a different algorithm: vectorised over chunks of policies, both sides of every branch, every month to T + DMAX masked. Its chunk size depends on W. | (i), and (ii) for the chunk rule | 4× to 11× slower; super-linear speed-ups (4.66, 5.43) inflate its 1-worker times |
| 3 | JAX pins itself to the first W logical CPUs; the others are not pinned. On the laptop (8 cores, 16 logical CPUs) 8 JAX workers may share 4 physical cores. | (iv) | possibly up to about 1.5× on the 8-worker JAX times; unknown until the CPU numbering is checked |
| 4 | .NET VA is 2× the median, for code reasons the memo does not hide (no forced inlining in the CPU form, bounds-checked managed arrays for rings and data, `expm1`/`log1p` as `exp`/`log` pairs). | (i) and (ii) | 2.07× (1 worker), 2.01× (4 workers) |
| 5 | C++'s DV01 driver has no lower bound of 64 on the task size. | (iii) | twins1050 on 8 workers: tasks of 17 instead of 64, a balance gain of roughly 10% for C++ only |
| 6 | Instruction set and FMA: C++ uses `-march=native` with GCC's default contraction (FMA on); JAX's XLA contracts too; Rust builds for baseline x86-64; the others use the host ISA with no contraction. | (ii) | small: C++ measured 0.745 s vs 0.755 s with contraction off (`cpp/REPORT.md:159-160`) |
| 7 | Single-precision deviations: Julia computes `Float32 ^ Float32` in binary64; JAX sums each chunk's month in float32 in the f32 build. | (iii) | changes f32 timings (Julia ULSG f32 is slower than f64) |
| 8 | Build time is not the same thing everywhere. Julia, JAX and .NET compile again inside each `loop-run`; Mojo's `loop-build` also builds its data layer. | (iv) | `loop-build` ratios 0.34 to 2.05 of the median mean little alone |
| 9 | `data-prep` times are defined differently. Codon and C++ compile their data layer inside the first `data-prep` (12-15 s and 9 s of wall time) but leave it out of `prepare_s`; Julia's `prepare_s` includes JIT; .NET reports no `prepare_s`. | (iv) | Codon's "slow data-prep" is a compile, not preparation |
| 10 | Worker start-up inside the timed region differs: Rust and .NET start threads, Mojo forks processes, each run; C++, Codon, Julia and JAX reuse a pool. Data scalars are compile-time literals in Codon, .NET, Julia and JAX, run-time loads in Rust, C++ and Mojo. | (iv), (ii) | small (milliseconds; a few loads per month) |

## 2. Per-platform facts (items A to H)

### A. The timed region (`best_s`)

All seven: one warm-up run, then `PILOT_REPS` timed runs (default 3), `best_s` = the minimum, a monotonic clock.
Data loading, input conversion (including f32 rounding) and output writing are outside the timer everywhere. The
worker-order merge of the totals is inside everywhere. For DV01 the report (index-order sums, dv01, one-route cs01
with `mkt_price`) is inside everywhere.

| platform | inside the timer besides the month loop | clock | evidence |
|---|---|---|---|
| rust | spawn of W scoped threads (W > 1), per worker `Box<St>` and totals `Vec`, merge | `Instant` | `rust/host/src/main.rs:260-336`, `346-386`; DV01 `rust/host/src/dv.rs:205-226` |
| cpp | OpenMP region (thread pool created in the warm-up, reused), per-worker buffer allocation and memset, merge; `State` on the worker's stack | `steady_clock` | `cpp/host/pilot.cpp:51-145`, `cpp/host/common.h:23-24`, `157-169`; DV01 `cpp/host/nested.h:118-166` |
| codon | per-worker totals lists, OpenMP `@par` region (pool reused), merge; worker states are made **before** the timer | `clock_gettime(CLOCK_MONOTONIC)` | `codon/loop.codon:21-77`, `91-100`; `codon/rt.codon:12`, `22-24`; DV01 `codon/loop_dv01.codon:110-162`, `183-190` |
| dotnet | per-worker `State` with its ring arrays and totals, `new Thread` per worker, merge | `Stopwatch` | `dotnet/src/Loop.cs:32-42`, `159-200`; DV01 `dotnet/src/Levels.cs:27-37` |
| mojo | `fork()` of W processes and `waitpid`, loop in the children, merge; shared buffers zeroed before the timer | `perf_counter_ns` | `mojo/drv/loop_main.mojo:82-110`; `mojo/drv/io.mojo:45-58`, `68-78`; DV01 `mojo/drv/dv01_loop.mojo:113-161` |
| julia | totals and contexts allocated, `Threads.@spawn` of W tasks on the `-t W` pool, merge; called through `invokelatest` | `time_ns` | `julia/src/cli.jl:171-193`, `julia/src/loop.jl:57-92`; DV01 `julia/src/cli.jl:121-145` |
| jax | Python loop over chunk launches of the pre-compiled executable, accumulators on the device, `block_until_ready`; the book was uploaded before | `perf_counter` | `jax/jaxrun.py:321-332`, `443-447`, `461`; DV01 `jax/nested.py:336-341`, report with **un-jitted** `mkt_price` calls and device-order sums `jax/nested.py:231-268` |

Compilation and the warm-up:
- Rust, C++, Codon, Mojo: compiled ahead of time; the warm-up only warms caches.
- .NET: tiered JIT with dynamic PGO (`dotnet/src/Backend.csproj.in`); the warm-up absorbs tier-up (VA warm-up 1.85 s
  against best 1.66 s).
- Julia: the source is regenerated and JIT-compiled in every `loop-run` process (`julia/src/cli.jl:38-45`); the
  warm-up holds the JIT (MYGA 2.6 s, VA 6.9 s against best 0.74 s and 0.81 s).
- JAX: compiled before the runs and reported apart (`compile_s`); the warm-up is a plain run.

### B. The algorithm as executed

| platform | loop order | month cells | rings | beyond the schedule |
|---|---|---|---|---|
| rust | policy outer, month inner, one policy at a time | `st.c_*` fields | fixed arrays in `St`, masked index (`rust/gen.py:376-378`, `437`) | none in the generator |
| cpp | same | `s->c_*` fields | fixed arrays in `State` on the worker's stack (`cpp/gen.py:299-318`) | none in the generator |
| codon | same | `st.c_*` fields | heap `Ptr` buffers per state, padded (`codon/gen.codon:565-567`, `634-644`) | none in the generator |
| dotnet | same | `s.c_*` fields of a `ref State` struct | **managed arrays** referenced from the struct, bounds-checked (`dotnet/gen/Gen/Gen.cs:456`, `483`, `507`) | **memo per call site of `pow`, `expm1`, `log1p`** on the last arguments (`Gen.cs:272-298`, `dotnet/src/R.cs:37-51`): 11 / 7 / 5 / 27 sites (MYGA / ULSG / VA / DV01, `dotnet/REPORT.md:41`) |
| mojo | same | `St` fields | `Array[T, size]` in `St` (`mojo/gen.py:436-446`) | none in the generator |
| julia | same | locals of the `month` function | slots in per-type vectors of a context (`julia/src/gen.jl:181-194`) | none in the generator |
| jax | **a chunk of B policies at once; months by `lax.scan` over 0 .. T + DMAX − 1 for every policy, masked** (`jax/jaxrun.py:174-241`) | arrays `[B]` | carried arrays `[size, B]`, `dynamic_update` (`jax/rt.py:173-183`) | **both sides of every `if`, `select`, `and`, `or`** (`jax/gen.py:1-14`, `260-272`); **trace-time memo of every function call** with the same month and argument objects (`jax/rt.py:198-206`); XLA's own CSE, folding and fusion |

Points that hold for all seven:
- Month-cached pure functions are cached per month as the schedule says; nothing else is cached by the generators
  except in .NET and JAX (above).
- No month or policy is skipped. Every back end runs months `[start, L + DMAX)`, except JAX, which runs all T + DMAX
  months for every policy (masked), and, in DV01, every item of a chunk up to the chunk's largest horizon
  (`jax/nested.py:80-103`).
- From the shipped books' outputs the average share of months a policy really needs is about 0.88 (MYGA), 0.68
  (ULSG) and 0.85 (VA). JAX therefore does about 1.14×, 1.46× and 1.17× the month work before its branch cost. This
  is a lower bound on the policies' horizons (estimated from the last non-zero output month).
- Compiler-level common-subexpression elimination or hoisting of maths calls was not checked in the binaries (see
  section 6).

Data scalars (`data_scalar`) are compiled in as literals in Codon (`codon/gen.codon:297-303`), .NET (`Gen.cs:211-216`),
Julia (`julia/src/gen.jl:295-299`) and JAX (`jax/gen.py:294-299`, `jax/jaxrun.py:117-118`), so their compilers can fold
them. Rust (`rust/gen.py:326-330`), C++ (`cpp/gen.py:176-179`) and Mojo (`mojo/gen.py:242-244`) load them at run time.
They are used 6 (MYGA), 6 (ULSG), 17 (VA) and 3 + 3 (DV01) times in the month code, mostly as index bounds.

### C. Arithmetic

| platform | compiler and flags | target ISA | FMA contraction | pow / expm1 / log1p | rounding | checks |
|---|---|---|---|---|---|---|
| rust | rustc 1.97, `opt-level=3`, `codegen-units=1` (`rust/host/Cargo.toml:16-20`) | **x86-64 baseline** (`rust/rb.py:22`) | off (`rust/REPORT.md:36`) | glibc through `f64::powf`, `exp_m1`, `ln_1p` (`rust/host/src/main.rs:15-27`); floor, fmod, rint from the pure-Rust `libm` crate (`rust/rt/src/lib.rs:87-88`) | `libm::rint` | data through raw pointers, no bounds checks (`rust/gen.py:333-334`); integers wrap (release) |
| cpp | g++ 13, `-std=gnu++17 -O3 -march=native -fno-fast-math -fopenmp` (`cpp/run.sh:19-21`) | host | **on** (GNU default `-ffp-contract=fast`) | glibc `pow`, `expm1`, `log1p` (`cpp/pyrt.h:59-62`, `133-146`); `-fmath-errno` left at its default | `nearbyint` (`cpp/pyrt.h:170-185`) | none |
| codon | Codon 0.20.8 `build -release` (`codon/run.sh:28`, `198`) | host (Codon's default, `codon/REPORT.md:43`) | off | `**` (LLVM pow, C library), libc `expm1`/`log1p` (`codon/rt.codon:160-214`) | `rint` | `Ptr` everywhere in the hot path |
| dotnet | Roslyn Release, RyuJIT, tiered compilation, dynamic PGO (`dotnet/src/Backend.csproj.in`) | host (JIT) | off (RyuJIT does not contract) | `Math.Pow`/`MathF.Pow` (C runtime); **`expm1` as `(e^x − 1)·x / log(e^x)` and `log1p` as `log(u)·x/(u − 1)`: two library calls instead of one** (`dotnet/src/R.cs:145-199`) | `Math.Round` | managed arrays: bounds checks on rings and data; **cell, pure and keyed methods are not marked for inlining in the CPU form** (`Gen.cs:328`) |
| mojo | Mojo 1.2.0 `build -O3 --fp-mode contract=off`, `-D POW_LIBM` (`mojo/adapter.py:27`, `202`) | not set (Mojo's default; see section 6) | off | libc `pow`/`powf`, `expm1`, `log1p` by `external_call` (`mojo/rt/rt.mojo:350-361`, `690-712`) | own round-half-even | `UnsafePointer` data |
| julia | Julia 1.13.4, `-O3 -t W` (`julia/run.sh:16`) | host (JIT) | off (no `muladd`/`@fastmath`) | **Julia's own** `^`, `expm1`, `log1p` (Base.Math, not libc) (`julia/src/runtime.jl:57-75`, `148-155`) | `round` in the value's precision | `@inbounds` in the generated code |
| jax | XLA CPU defaults; `--xla_cpu_multi_thread_eigen=false` (`jax/jaxrun.py:32-46`) | host (XLA) | **on** (measured, `jax/REPORT.md:53`) | XLA's lowering of `jnp.power`, `jnp.expm1`, `jnp.log1p` (`jax/rt.py:98-118`, `jax/gen.py:273-276`) | `jnp.round` | gathers with `mode="clip"` |

All seven use 64-bit integers and accumulate the per-policy error flags. None uses fast-math.

### D. Parallelism

| platform | workers | hand-out | per-worker state | merge | 1 worker |
|---|---|---|---|---|---|
| rust | scoped threads, started each run | atomic `fetch_add`, `clamp(ceil(N/8W), 64, 4096)` | own `St`, own totals | worker order | same closure, no threads (`main.rs:295-302`) |
| cpp | OpenMP threads, pool reused | `omp for schedule(dynamic, 1)` over task indices, same task size | own buffers, 64-byte aligned | worker order | plain loop. **DV01: task = `min(ceil(N/8W), 4096)` with no floor of 64** (`cpp/host/nested.h:124-125`) |
| codon | OpenMP threads, pool reused | `@par(schedule='dynamic', chunk_size=task)` over policies (`codon/loop.codon:57-68`) | own state, own totals | worker order | plain loop |
| dotnet | `new Thread` per worker, each run | `Interlocked.Add` | own `State`, own totals | worker order | calling thread |
| mojo | **forked processes**, each run (`mojo/REPORT.md:333-334`) | atomic `fetch_add` on `mmap` memory | own process memory | worker order | no fork |
| julia | `Threads.@spawn` tasks on `-t W` threads | `atomic_add!` | own context, own totals | worker order | direct call |
| jax | W XLA CPU devices, one thread each, **process pinned to the first W logical CPUs** (`jax/jaxrun.py:36-46`) | **static, equal split** of each chunk (`shard_map`), no counter; chunk size depends on W (`jax/jaxrun.py:431-438`) | per device | worker order | one device, one core |

The data are shared read-only in every back end (Mojo: copy-on-write after fork). Only JAX pins.

### E. Outputs

Every back end produces, for the same command, the same outputs:
- timing and N books: the totals `[Q][T]` of every quantity, float64;
- shipped book: per-policy results and the discrete cells (inside the timer for all);
- DV01: `liability_pv` for all 39 items of every policy, `dv01`, `cs01`.

Small extras: JAX's DV01 also computes device-order sums inside the timer (`jax/nested.py:135-137`); Rust writes
`cf_base.bin` outside it. In the f32 build, JAX sums each month over the chunk in float32 and converts the chunk's
sum to float64 (`jax/rt.py:21-36`, `jax/jaxrun.py:209-212`); the other six add every policy's value in float64, as
BACKEND-TASK section 2 asks for the CPU loop.

### F. DV01

- **Market level.** No back end tabulates market prices or curves in the loop form. All evaluate `mkt_price`,
  `mkt_rate` and the other keyed functions where they are called, per item and month, as spec section 10 says. The
  exceptions are the .NET memo (last arguments per call site, carried across items in the item state) and JAX's
  trace-time memo plus vectorisation over 13 curves × C policies per close (`jax/nested.py:105-118`).
- **Items.** All 39 items of every policy are computed, close by close, base curve first: 39 revaluations per
  policy plus the policy level. No back end reuses base results for the bumped items.
- **Loop start.** Months from m + 1 to the item's horizon everywhere; JAX to the chunk's largest horizon, masked.
- **CS01.** One route, in the report, inside the timer, everywhere: `rust/host/src/dv.rs:53-62`,
  `cpp/host/nested.h:84-92`, `codon/loop_dv01.codon:154-161`, `dotnet/src/Levels.cs:139-146`,
  `mojo/drv/dv01_loop.mojo:155-160`, `julia/src/nested.jl` (report), `jax/nested.py:244-249`.
- **Task size.** As section D: C++ alone has no floor of 64.
- Minor: Mojo's book projection end takes each policy's last item's horizon, not the largest
  (`mojo/drv/dv01_loop.mojo:60-62`); no effect on time.

### G. Data preparation

- `data-prep` writes the same fields on every platform; every `loop-run` reads them outside the timer.
- Rows: six back ends index the shipped rows by `n mod P` (a few KB, always in cache). JAX materialises one row per
  policy of the book at upload, outside the timer (`jax/jaxrun.py:148-155`, `391-395`), and reads N rows in the loop.
- Nothing is precomputed at data-prep or build time beyond the literals of section B (data scalars in four back
  ends) and the schedule's own constants.
- What `prepare_s` measures differs:

| platform | `prepare_s` covers | one-off compile, where it shows |
|---|---|---|
| rust | the prep binary, from the shell (`rust/run.sh:66-73`) | cargo build of the prep tool on first use, else at setup |
| cpp | the work inside the binary (`cpp/data/main.cpp:78-88`) | g++ of the data layer on the first `data-prep` (`cpp/run.sh:62-69`): 8.9 s wall in the dry run |
| codon | the recipe binary (`codon/run.sh:110-113`) | `codon build` of each recipe on its first use (`codon/run.sh:64-77`, `107`): 12-15 s wall per model |
| dotnet | none; `process_s` = the `dotnet` process (`dotnet/run.sh:108-116`) | generator tool build, once |
| mojo | the prep binary (`mojo/run.sh:34-55`) | built by `loop-build` (`mojo/adapter.py:125-141`); in `loop-build`'s wall, not its `build_s` |
| julia | in-process, **including the JIT of the data layer** (`julia/src/cli.jl:59-72`) | none apart |
| jax | Python and NumPy (`jax/data_layer.py:86-113`) | none |

### H. Precision variants

- All seven convert the data to binary32 once, at load, outside the timer, and round literals at generation.
- `powf`, `expm1f`, `log1pf` from the C library: Rust, C++, Codon, Mojo. .NET: `MathF.Pow` and the two-call forms in
  binary32. JAX: XLA in float32.
- **Julia computes `Float32 ^ Float32` through binary64** (`julia/REPORT.md:72-74`). Spec 2a says binary32 only.
  Whether Julia's `expm1(::Float32)` and `log1p(::Float32)` work in binary64 inside was not determined.
- Rounding in binary32 by default in all seven.
- Totals: float64 per policy in six; JAX sums per chunk in float32 (section E).
- `mixed` runs the f32 build in .NET (`dotnet/run.sh:70`); the dry run still timed `mixed` everywhere.

## 3. Comparison matrix

`=` same as the majority (or as the spec), `≠` different, with the difference in a few words.

| item | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|
| A timed region | = (JIT in warm-up) | ≠ threads started each run | ≠ threads started each run | = (states made before timer) | ≠ processes forked each run | = | ≠ Python launch loop; DV01 report has eager JAX calls |
| A reps, best, clock | = | = | = | = | = | = | = |
| B loop order | = | = | = | = | = | = | ≠ chunk-vectorised, all months, masked |
| B rings | ≠ slots in vectors | = fixed arrays | ≠ managed arrays, bounds-checked | ≠ heap buffers | = | = | ≠ carried arrays |
| B memo / CSE beyond schedule | = none | = none | ≠ pow, expm1, log1p per call site | = none | = none | = none | ≠ call memo at trace time, XLA CSE |
| B branch evaluation | = | = | = | = | = | = | ≠ both sides |
| B data scalars | ≠ literals | = run time | ≠ literals | ≠ literals | = run time | = run time | ≠ literals |
| C ISA | = host | ≠ baseline x86-64 | = host | = host | ? not set | = host | = host |
| C FMA contraction | = off | = off | = off | = off | = off | ≠ on | ≠ on |
| C maths library | ≠ Julia's own | = glibc | ≠ CRT pow; expm1/log1p as exp/log | = libc | = libc | = glibc | ≠ XLA |
| C bounds checks | = none (`@inbounds`) | = none | ≠ on | = none | = none | = none | ≠ clip |
| D workers | = threads | = threads | = threads | = threads | ≠ processes | = threads | ≠ devices, pinned |
| D hand-out | = counter | = counter | = counter | = counter | = counter | = counter (≠ DV01 floor) | ≠ static split |
| D 1-worker path | = | = | = | = | = | = | = |
| E outputs | = | = | = | = | = | = | = (+ device sums in DV01) |
| F market level | = at call site | = | ≠ memo | = | = | = | ≠ vectorised over curves |
| F items, CS01 | = | = | = | = | = | = | = |
| G `prepare_s` | ≠ includes JIT | = | ≠ absent | ≠ compile not counted | = | ≠ compile not counted | = |
| H f32 maths | ≠ pow through f64 | = | = | = | = | = | = |
| H f32 totals | = | = | = | = | = | = | ≠ float32 chunk sums |

## 4. The preliminary numbers and their discordances

Dry run, quick stage, one timed run, f64, seconds; in brackets the ratio to the median of the seven. Bold: outside
0.75 to 1.33, or a 4-worker speed-up outside 3.0 to 4.0. Build = `generate_s + build_s` of `loop-build f64`.

**MYGA** (timing book, 11,200 policies)

| measure | median | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|---|
| loop 1 worker | 0.601 | 0.740 (1.23) | 0.603 (1.00) | 0.585 (0.97) | 0.578 (0.96) | 0.601 (1.00) | 0.556 (0.92) | **2.561 (4.26)** |
| loop 4 workers | 0.159 | 0.200 (1.26) | 0.153 (0.97) | 0.159 (1.00) | 0.152 (0.96) | 0.169 (1.07) | 0.141 (0.89) | **0.631 (3.98)** |
| speed-up | | 3.69 | 3.94 | 3.69 | 3.81 | 3.55 | 3.95 | **4.06** |
| loop-build | 4.76 | **6.36 (1.34)** | **2.43 (0.51)** | **2.74 (0.58)** | **7.53 (1.58)** | 6.31 (1.32) | **3.36 (0.71)** | 4.76 (1.00) |
| data-prep `prepare_s` / wall | | 3.18 / 6.7 | 0.004 / 0.0 | – / 0.1 | 0.016 / 14.6 | 0.011 / 0.0 | 0.001 / 8.9 | 0.96 / 1.1 |

**ULSG** (timing book, 9,000 policies)

| measure | median | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|---|
| loop 1 worker | 0.489 | 0.644 (1.32) | 0.421 (0.86) | 0.509 (1.04) | 0.402 (0.82) | 0.407 (0.83) | 0.489 (1.00) | **2.914 (5.95)** |
| loop 4 workers | 0.138 | 0.164 (1.19) | 0.118 (0.86) | 0.159 (1.15) | 0.128 (0.93) | 0.138 (1.00) | 0.127 (0.92) | **0.625 (4.54)** |
| speed-up | | 3.93 | 3.56 | 3.20 | 3.15 | **2.95** | 3.85 | **4.66** |
| loop-build | 3.99 | **5.86 (1.47)** | **2.60 (0.65)** | **2.97 (0.74)** | **8.16 (2.05)** | **5.41 (1.36)** | 3.93 (0.99) | 3.99 (1.00) |
| data-prep `prepare_s` / wall | | 2.44 / 5.4 | 0.004 / 0.0 | – / 0.1 | 0.009 / 13.0 | 0.010 / 0.0 | 0.001 / 0.0 | 0.18 / 0.3 |

**VA** (timing book, 6,647 policies)

| measure | median | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|---|
| loop 1 worker | 0.805 | 0.805 (1.00) | 0.772 (0.96) | **1.663 (2.07)** | **0.535 (0.67)** | 0.688 (0.85) | 0.918 (1.14) | **9.132 (11.35)** |
| loop 4 workers | 0.235 | 0.234 (1.00) | 0.272 (1.16) | **0.472 (2.01)** | **0.164 (0.70)** | 0.191 (0.81) | 0.235 (1.00) | **1.680 (7.15)** |
| speed-up | | 3.44 | **2.83** | 3.52 | 3.27 | 3.60 | 3.91 | **5.43** |
| loop-build | 11.37 | 11.78 (1.04) | **5.77 (0.51)** | **3.85 (0.34)** | 11.37 (1.00) | 13.65 (1.20) | **4.92 (0.43)** | 14.96 (1.32) |
| data-prep `prepare_s` / wall | | 4.06 / 7.8 | 0.008 / 0.0 | – / 0.3 | 0.015 / 12.0 | 0.017 / 0.0 | 0.003 / 0.0 | 0.27 / 0.5 |

**DV01** (the dry run's `dv01_25bp`, twins1050, 1,050 policies × 39 items)

| measure | median | julia | rust | dotnet | codon | mojo | cpp | jax |
|---|---|---|---|---|---|---|---|---|
| loop 1 worker | 3.068 | 3.638 (1.19) | 3.054 (1.00) | 2.703 (0.88) | 3.068 (1.00) | 3.472 (1.13) | 3.027 (0.99) | **16.089 (5.24)** |
| loop 4 workers | 0.906 | 0.958 (1.06) | 0.816 (0.90) | 0.712 (0.79) | 0.880 (0.97) | 0.954 (1.05) | 0.906 (1.00) | **4.591 (5.07)** |
| speed-up | | 3.80 | 3.74 | 3.80 | 3.49 | 3.64 | 3.34 | 3.50 |
| loop-build | 7.40 | 8.29 (1.12) | **3.22 (0.43)** | **2.64 (0.36)** | 8.48 (1.15) | 7.40 (1.00) | **4.87 (0.66)** | **13.08 (1.77)** |

### Each discordance, and whether the code explains it

| discordance | explained? | by what |
|---|---|---|
| **JAX 4.3× to 11.4× slower** (every model, 1 and 4 workers) | Yes, mostly | (1) Both sides of every branch computed for every policy (VA about 7,700 vector operations per month, `jax/REPORT.md:36-39`; VA has 115 `select` nodes in its month cells). (2) All T + DMAX months run for every policy: about 1.14× (MYGA), 1.46× (ULSG) and 1.17× (VA) more months; this is why ULSG (5.95×) is worse than MYGA (4.26×). (3) Inflated 1-worker times from the chunk rule (next row). (4) XLA's per-month fusion over `[B]` arrays rather than scalar registers. Platform property, except the chunk rule. |
| **JAX speed-ups 4.06, 4.66, 5.43 (super-linear)** | Yes | The per-device chunk is `ceil(N / (W · ceil(N / (W · 4096))))`, rounded up to 128 (`jax/jaxrun.py:431-438`). At W = 1 the VA chunk is 3,328 policies; at W = 4 it is 1,664. The ring and temporary arrays of a chunk scale with B (VA: 57 rings × ring size × B × 8 bytes, several tens of MB), so the 1-worker run works out of cache more. The 1-worker JAX times are therefore inflated by up to about 1.36× (5.43 / 4). Implementer's choice. |
| **.NET VA 2.07× and 2.01×** | Partly | The memo, which keeps .NET at the median on MYGA, ULSG and DV01, has almost nothing to save in VA (5 sites; VA's month has 2 `expm1` + 2 `log1p` and no `pow`), while VA's month is the largest: 175 cells, 162 keyed and 38 pure calls, 57 rings, 30 delayed cells. Candidates in the .NET code: no forced inlining of cell, pure and keyed methods in the CPU form (`Gen.cs:328`; only the GPU form gets `AggressiveInlining`), with RyuJIT's default size limits and per-method inlining budget on one 175-cell `Month` method (`Gen.cs:499-525`; the reference C# emitter splits a month into parts of at most 100 cells, spec section 9); bounds-checked managed arrays for every ring read and write and every data access; a large `ref State` struct. **To look at:** a JIT disassembly summary of VA's `Month` (`DOTNET_JitStdOutFile`, `DOTNET_JitDisasmSummary=1`) to see which calls stay calls; one run with `AggressiveInlining` on the CPU form; one run with `PILOT_HOIST=0` on MYGA to see .NET's speed without the memo. |
| **.NET DV01 0.88 / 0.79 (faster than median)** | Yes | The memo: `dotnet/REPORT.md:33` gives DV01 4.55 s → 3.19 s on 1 worker (1.43×). Without it .NET would sit at about 1.25× the median. |
| **Codon VA 0.67 / 0.70 (fastest)** | No | No skipped work: the timing-book checker passes, every cell feeds an output, and the generator caches nothing beyond `month_cached`. Codon inlines the whole month into `run_policy` and accumulates directly into the totals (`codon/gen.codon:596-660`). Julia is also relatively fast on VA (VA ≈ MYGA time), while C++, Rust and Mojo take 1.4× to 1.75× MYGA. **To look at:** `perf stat` (instructions, cache misses) of Codon, C++ and Rust on VA, and whether C++ loses registers to aliasing between `State*` stores and the data pointers. |
| **Julia 1.23 to 1.32 on MYGA and ULSG** | Partly | Julia's own `^`, `expm1`, `log1p` replace glibc; constants and rings live in per-type slot vectors reached through a context; months return tuples. No extra work found. Within the band on VA and DV01 4 workers. |
| **Julia's start-up** | Yes | Not in `best_s`. Each `loop-run` starts Julia, regenerates the source (`julia/src/cli.jl:38-45`), includes it and JIT-compiles it during the warm-up (MYGA 2.6 s, VA 6.9 s); command wall 10-18 s against about 1 s for the AOT back ends. `loop-build`'s `generate_s` of 4.4-5.5 s is the JIT of the generator itself. Platform property. |
| **Codon's data-prep** | Yes | `prepare_s` is 0.009-0.016 s. The 12-15 s wall is `codon build -release` of each model's data-layer recipe on its first use (`codon/run.sh:64-77`, `107`). C++ does the same once (8.9 s on MYGA). A build cost, not preparation. |
| **Rust VA speed-up 2.83; Mojo ULSG 2.95** | No | Nothing in the drivers differs from the platforms that reach 3.5-3.9. The dry run is one timed run on a shared 4-vCPU machine; the REPORTs note ±10% to ±40% on 4 workers. But Rust's VA speed-up is also low in its own report (1.180 / 0.443 = 2.66, `rust/REPORT.md:162`), as is .NET's (1.678 / 0.607 = 2.76, `dotnet/REPORT.md:165`), so it may be real. **To look at:** three or more timed runs; `perf stat` for cache misses per worker on VA; whether the cloud vCPUs are SMT siblings. |
| **loop-build: Rust, .NET, C++ low; Codon, Julia, Mojo, JAX high** | Yes | Tool chains differ (platform property), and the figure means different things (measurement): Rust, C++, Codon, Mojo build the final binary; .NET builds IL only and JITs in every run; Julia's `build_s` is a JIT that each `loop-run` repeats; JAX's is an XLA compile for a 4,096-policy chunk that `loop-run` repeats for its own chunk (`compile_s`); Mojo's command wall also builds the data layer. Codon's front end is slow (7.5-11.4 s). |
| f32 slower than f64: Julia ULSG (1.19), Codon VA (1.10), C++ VA (1.06) | Partly | Julia: `Float32 ^` through binary64, plus conversions. Codon and C++ VA: not explained (scalar code; possibly conversions at the boundaries of integer and float cells). |

## 5. Classification of every difference

Classes: (i) platform property, legitimate; (ii) implementer's choice another platform could equally make;
(iii) deviation from BACKEND-SPEC/BACKEND-TASK; (iv) measurement difference.

| difference | platforms | class | common rule proposed | cost to align |
|---|---|---|---|---|
| Memo of `pow`/`expm1`/`log1p` per call site | dotnet | (ii) | No memoisation beyond the schedule's `month_cached`. Report .NET with the memo as a separate, labelled line if wanted. | 0 lines: `PILOT_HOIST=0` at `loop-build` (`Gen.cs:537`), or 1 line (`Gen.cs:279`). Giving it to the others instead: about 30-60 lines per generator. |
| Branch-free, all-months, chunk-vectorised evaluation | jax | (i) (prescribed for JAX by BACKEND-TASK section 3) | Keep; label JAX's loop as "vectorised, masked". | – |
| JAX chunk size depends on W | jax | (ii) | Same per-device chunk for every W (for example 1,024 or 2,048 policies). | about 3 lines (`jax/jaxrun.py:433-436`) |
| JAX trace-time call memo | jax | (ii), small | Accept (XLA's CSE would do the same). | – |
| JAX pinned to the first W logical CPUs | jax | (iv) | Pin every platform the same way (one logical CPU per physical core, from `lscpu`), or pin none. | about 5-10 lines in the runner, or delete 6 lines (`jax/jaxrun.py:41-46`) |
| ISA: baseline x86-64 | rust | (ii) | Host ISA everywhere. | 1 line (`rust/rb.py:22`: `-C target-cpu=native`) |
| ISA not stated | mojo | (iv) | State it; set `--target-cpu native` explicitly if needed. | 1 line (`mojo/adapter.py:27`) |
| FMA contraction on | cpp, jax | (ii) for C++; (i) for JAX (XLA's default) | Contraction off on the CPU, as five others. | 1 line for C++ (`cpp/run.sh:21`: `-ffp-contract=off`); JAX: not known whether XLA CPU allows it |
| Maths library: Julia's own; XLA's; .NET's two-call `expm1`/`log1p` | julia, jax, dotnet | (i), and (ii) for .NET (it could call libm's `expm1`/`log1p` by P/Invoke) | Accept the platform's library (spec 6a). For .NET, either accept and say so, or P/Invoke libm. | .NET: about 6 lines (`dotnet/src/R.cs:151-199`) |
| No forced inlining in the CPU form; managed, bounds-checked rings | dotnet | (ii) partly, (i) partly | Keep, but test `AggressiveInlining` and a split `Month` before the laptop run. | 1 line to test (`Gen.cs:328`); a split month about 20 lines |
| Data scalars as compile-time literals | codon, dotnet, julia, jax | (ii), small | Either all literals or all run-time loads. | about 5 lines per back end |
| DV01 task size without the floor of 64 | cpp | (iii) | `clamp(ceil(N/8W), 64, 4096)` as BACKEND-TASK section 2. | 1 line (`cpp/host/nested.h:125`) |
| Static split, no shared counter | jax | (iii), allowed for JAX | Accept. | – |
| `Float32 ^` through binary64 | julia | (iii) (spec 2a) | binary32 `powf`. | about 3 lines (`julia/src/runtime.jl:73`, a `ccall` to `powf`) |
| f32 chunk sums in float32 | jax | (iii) for the CPU loop (BACKEND-TASK section 2) | float64 per policy, or accept for JAX. | 0 lines: `PILOT_JAX_F32_SUMS=0` (`jax/rt.py:21-23`) |
| Workers started inside the timer (threads per run; forks per run) vs reused pools | rust, dotnet, mojo vs others | (iv), small | Either start workers before the timer or say so; the cost is milliseconds. Mojo's forks matter most at 8 workers on books under 0.2 s. | Rust and .NET about 15-20 lines for a pool; Mojo would need threads |
| Per-worker state allocated inside or outside the timer | codon outside; others inside | (iv), negligible | Accept. | – |
| JAX DV01 report with un-jitted `mkt_price` calls and device-order sums inside the timer | jax | (iv), small (72 eager calls) | Jit the price function, or accept. | about 2 lines (`jax/nested.py:257-267`) |
| JAX reads a materialised book | jax | (i)/(ii), small | Accept. | – |
| Data scalars, rows `n mod P` | six back ends | = | – | – |
| `loop-build` means different things | julia, jax, dotnet (JIT); mojo (data layer in wall) | (iv) | Report "time to first result" = `loop-build` + (`warmup_s` − `best_s`) or JAX's `compile_s`. | runner only |
| `prepare_s` defined differently | julia, codon, cpp, dotnet | (iv) | `prepare_s` = the run of an already built data layer, in a fresh process; the compile reported apart. | Julia, Codon, C++, .NET: about 2-5 lines each |
| Quick stage = 1 timed run | runner | (iv) | At least 3 timed runs (the full stage does this); median and best both reported. | runner only |
| Dry run predates the stable forms and 1 bp DV01 | all | (iv) | Rerun the quick stage on the current commit before reading ratios. | – |

## 6. Not determined

- **Mojo's CPU target.** `mojo build` is called without `--target-cpu`; whether that means the host CPU or a
  generic x86-64 was not checked.
- **Implicit memoisation by the compilers.** Rust (`llvm.pow` intrinsic), Codon (`**`) and Julia (pure-Julia `^`)
  give LLVM maths calls it may hoist out of the month loop or merge when the arguments are loop-invariant; C++ keeps
  `pow` opaque because of `-fmath-errno`; Mojo, .NET and the libc `expm1`/`log1p` calls are opaque. Only the
  machine code would tell. The arguments of most sites change monthly or yearly, so the effect is probably small.
- **XLA CPU's maths**: which implementation of `pow`, `expm1`, `log1p` XLA emits, and whether its FMA contraction
  can be turned off.
- **Why Codon is fastest on VA**, and why Rust's and .NET's VA speed-ups are about 2.7-2.8. No code difference
  explains them.
- **Whether RyuJIT inlines the cell and keyed methods in VA's `Month`.** The generated `Model.g.cs` is not in the
  tree, and .NET is not installed here.
- **The laptop's logical-CPU numbering under WSL2** (are CPUs 0-7 eight physical cores or four pairs?). This decides
  whether JAX's pinning hurts its 8-worker times.
- **Whether the cloud's 4 vCPUs are SMT siblings**, which bears on every 4-worker speed-up in the dry run.
- **Julia's `expm1` and `log1p` for `Float32`**: binary32 throughout or binary64 inside.
- **Policy horizons.** The 0.88 / 0.68 / 0.85 shares of months used are estimated from the last non-zero output
  month of the shipped books; they are lower bounds on L / T.
- **The current code was not timed.** The dry-run numbers predate the stable forms and the 1 bp DV01, and the
  REPORT figures come from different machines and sessions. All explanations of ratios above are from the code, not
  from new measurements.
- Garbage-collector activity in .NET and Julia during the timed runs (allocations per run are small, but not
  measured).
