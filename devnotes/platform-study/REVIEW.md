# Review of the platform-choice study

| | |
|---|---|
| Date | 2026-12-09 |
| Reviewer | Independent reviewer (Claude). No part in the study or in the project's implementation |
| Reviewed | `PLATFORM-CHOICE.md`, `experiments/` and `experiments/RESULTS.md`, against `devnotes/alm/NEEDS.md` (including the owner's additions of 2026-12-09) and the owner's checklist |
| Code and outputs | `review-experiments/` (see its `README.md`); build outputs in `/root/alm_build/platform-review/` |
| Labels | **[M]** measured in this review, with the file that holds the output. **[E]** estimated from measurements. **[S]** read from a source, named. **[J]** my judgement |
| Machine | 4 cores (Xeon 2.3 GHz, AVX-512), 15 GB, shared with other work (load 1 to 5). Timings are best of 2 to 5, good to about 10 %; four-thread figures are the least reliable |

Words used: a *relationship* is one variable defined from other variables. *Memoised* means
evaluated on demand and kept. A *kernel* is ordinary direct code. The *SEC models* are the
`*_US_SEC` and `*_UK_SEC` product models the owner named as the representative workload.

## 1. Recommendation

**I do not agree with the study's recommendation. I recommend Julia as the calculation
platform, reached step by step from the models that exist.**

1. **Models** stay in the form the SEC models already have: one memoised function per variable,
   per policy, with ordinary branches, stage arguments and table lookups. In Julia this needs a
   macro of about 12 lines and no engine.
2. **Kernels, the asset roll-forward and drivers** (nested valuations, solves, batches) are
   direct Julia code in the same language. Optimisation uses JuMP with HiGHS.
3. **Migration** is mechanical. The existing modelx formulas are translated by a tool and
   checked value by value against live modelx, which stays as reference and explain path until
   the Julia form is trusted.
4. **Dashboards** stay in Python or the web and call a long-lived Julia process.

**Confidence.** High (about 90 %) that the study's bespoke Rust vector engine should not be
built as proposed. Moderate (about 65 %) that Julia stays first after the pilot in section 7:
the nested DV01 structure and the Bermuda asset step were analysed but not ported.

**Runner-up.** Python stays the modelling language: modelx formulas remain the source and the
explain path, and native code is generated from them mechanically. The Julia translation
measured here is the first instance of that route. It differs from the recommendation only in
where new models are written.

**Why, in three measurements.**

| | Study's hybrid | Julia | File |
|---|---|---|---|
| Largest SEC model, `VA_US_SEC` (241 projection formulas) | 13 formulas ported by hand after 6 extensions to the model layer; 11 % of all SEC formulas pass its tracer as written | 194 of 194 exercised formulas translated mechanically; 1,567,366 values equal to live modelx bit for bit; 0.59 µs per policy-month against 3.04 for the compiled incumbent [M] | `results/sec_va_port.txt`, `sec/fits_tracer.md` |
| Liability toy against a well-written loop (0.106 s) | 0.305 s, 2.9 times slower; 10.9 times at 256,000 policies [M] | 0.101 s from relationships through a 206-line macro [M] | `results/rerun_main.txt`, `results/rerun_bond_and_scaling.txt` |
| Is a bespoke native engine needed to run the traced graph? | No: the same graph through Numba (164 lines of Python) runs in 0.159 s, same bits; through JAX in 0.206 s [M] | Not applicable | `results/rerun_main.txt` |

## 2. Alternatives considered

Figures are for the study's liability toy (1,000 policies, 64 scenarios, 600 months, one
thread) unless stated; all [M] are in `results/rerun_main.txt`.

| Candidate | For | Against | Conclusion |
|---|---|---|---|
| **Julia** | One language for relationships, kernels, optimisation; SEC model runs 5 times faster than the compiled incumbent; edit to result 0.1 s; automatic derivatives; old versions stay downloadable [M] | A runtime to install; first-use compile (3 s for the VA model); its own `exp` differs by CPU; errors in a formula appear at run time unless a static analyser is run; Python dashboards need glue [M] | **Recommended** |
| **Study's hybrid** (Python relationships traced once, Rust vector engine) | Checks at definition; no build on a model change; wheel deployment (study, re-run) | Cannot express the SEC models without a rewrite; engine slower than three existing compilers on its own graph; bespoke engine to own [M] | Not as proposed |
| Python tracer with an existing compiler (Numba, JAX) | 0.159 s (Numba), 0.206 s and 0.025 s on 4 threads (JAX); nothing native to own; GPU and derivatives through JAX [M] | Same modelling restriction as the hybrid; Numba compile 5 to 7 s at 247 variables, 15 s at 494 [M] | Right form of the hybrid, for vector-shaped models only |
| **Incumbent** (modelx, modelx-cython, Cython kernels) | Expresses every representative model today; live mode traces every value | VA build 99 s; 3.0 µs per policy-month; no invalidation when compiled; four-worker collect not reproducible [M] [S: LEARNINGS L61] | Keep as reference during migration |
| Python formulas translated mechanically to native code | Keeps 19 SEC models and their tests as they are; translator is 191 lines [M] | Two languages; generated code; only the Julia target measured | **Runner-up** |
| modelx with array-valued Cells, live | 1.05 s on one core, same bits: 3.4 times the engine, not 23 [M] | NumPy `exp` changes with CPU features and its `pow` differs from the C library [M]; per-policy branches must be rewritten | Fallback only |
| Rust for everything | Loop 0.239 s; blocked loop 0.106 s; memory safe [M] | Models as memoised cells cost 1.68 s; no interactive session; thin actuarial libraries [M] [J] | Engine language only if an engine is built |
| C++ | Fastest on the bond toy, 1.45 s [M] | `-march=native` changes bits unless `-ffp-contract=off` is given (then equal) [M]; memory errors compile | No |
| C | As C++ without abstractions [J] | It is what the incumbent already generates | No |
| Cython | Incumbent's target; near-C speed [S: project records] | 99 to 758 s builds; types from a sample | Incumbent only |
| Numba (models as loops) | Equal to Rust on the bond toy, 1.63 to 1.74 s [M] | Models must be loops unless generated | Backend and user kernels |
| JAX | Runs the traced graph; GPU; derivatives [M] | Last digits differ (64,351 of 76,800 values, 3.6e-15); fixed shapes [M] | Backend option |
| NumPy arrays (hand-written) | No build | 40 s on the bond toy (study); pricing loops fit badly | No |
| Polars or DuckDB as engine | Good for results storage | 3.38 s [M] | Results layer only |
| Java / JVM | Loop 0.222 s, memoised cells 1.58 s, same bits; mature [M] | No operator-level relationship form; SIMD API still incubating [S: JEP 529, via InfoQ] | Not a finalist; faster than assumed |
| C# / .NET | Similar to JVM [J] | Not run: `builds.dotnet.microsoft.com` unreachable | Not assessed by measurement |
| Go | Loop 0.228 s, same bits [M] | No operator overloading; solvers through C | No |
| Pythran | 0.214 s from 45 lines of Python, same bits, 2.8 s build [M] | Kernels only; needs a C++ compiler | Useful for user kernels |
| mypyc | 1.05 s, same bits, 3.8 s build; plain typed Python [M] | 4 times slower than Rust | No |
| PyPy | Not run: `downloads.python.org` unreachable | NumPy-heavy code gains little [J] | Not assessed |
| Codon | Not run: GitHub downloads refused (403) | Own NumPy; not a drop-in Python [S: exaloop documentation, via search] | Not assessed |
| Nuitka | Packaging, not speed [J] | AGPL licence on the package index [S: PyPI, 2026-12-09] | No |
| Zig, Fortran | C-class speed expected [J] | No relationship form; not run (Zig is on PyPI; no Fortran compiler available) | Not finalists |
| Mojo | 1.2.0 on the package index [S: PyPI] | Licence shown is not an open one [S: PyPI metadata]; not run | Revisit later |
| Direct LLVM or MLIR backend | The Numba backend is this route with a ready front end [M] | A hand-made one must be owned | Not needed |
| Stand-alone DSL, Lustre, Modelica | Order derived by compiler | No public code for Claude; tooling to build [J] | No |
| Reactive engines (salsa and others) | Exact invalidation | Per-node cost; pre-1.0 [S: crates.io salsa 0.28.7] | Coarse-grain caching only |

**Finalists in more detail.**

- **Julia.** Three ways to write relationships were measured. Memoised scalar cells (the SEC
  models' form): 2.07 s on the toy, 0.59 µs per policy-month on the VA model. Memoised vectors
  per month: 0.76 s, but 4.7 GB allocated per run and poor thread scaling. A macro that reads
  the relationships, checks them and emits one loop: 0.101 s, and it reports four of the
  study's five planted mistakes at definition (the fifth, a branch on a value, is legal Julia).
  The package `Memoize.jl` is 25 times slower than a dense cache (52 s) and should not be used.
- **Study's hybrid.** Its tracer accepts 1 of 14 constructs that real models use
  (`probes/probes_output.txt`). Its engine is an interpreter of whole-vector operations, so its
  cost grows with the number of rows and variables once vectors leave the cache.
- **Incumbent.** It is the only candidate that runs all representative models today.

## 3. Results

**3.1 Liability toy, 19 variables, 1,000 policies, 64 scenarios, 600 months** [M]
(`results/rerun_main.txt`; code in `handwritten/`, `backends/`, `julia/`, `other-languages/`)

| Form | 1 thread, s | 4 threads, s | Same bits as the study's engine |
|---|---|---|---|
| Study: engine | 0.305 | 0.086 | reference |
| Study: Rust, one loop per policy (its baseline) | 0.239 | 0.073 | yes |
| Study: Rust memoised cells | 1.68 | 0.50 | yes |
| Study: live Python | 6.9 (0.86 for 8 scenarios) | — | yes |
| Study: Polars | 3.38 | — | no |
| Review: Rust, time outside and policies inside | 0.106 (0.082 with `target-cpu=native`) | 0.036 | yes |
| Review: study's graph compiled by Numba | 0.159 (compile 0.94) | 0.046 | yes |
| Review: study's graph through JAX | 0.206 (compile 0.2 to 0.7) | 0.025 | no, 3.6e-15 |
| Review: memoised NumPy over scenario × policy | 1.05 | 0.31 (4 processes) | yes |
| Julia: one loop per policy | 0.265 | 0.066 | yes |
| Julia: blocked loop | 0.079 | 0.020 | yes |
| Julia: memoised cells per policy (12-line macro) | 2.07 | 0.54 | yes |
| Julia: memoised vectors per month, window kept | 0.76 | 0.42 | yes |
| Julia: relationships scheduled by a macro | 0.101 | 0.026 | yes |
| Julia: `Memoize.jl` | 52 [E, from 4 scenarios] | — | yes |
| Java loop / memoised cells | 0.222 / 1.58 | 0.058 / — | yes |
| Go loop | 0.228 | 0.060 | yes |
| Pythran / mypyc / CPython loop | 0.214 / 1.05 / 8.8 | — | yes |

**3.2 Does the engine's ratio hold at scale?** [M] (`results/rerun_bond_and_scaling.txt`;
nanoseconds per variable value, one thread)

| Case | Engine | Rust loop | Blocked loop | Numba from graph | Julia macro |
|---|---|---|---|---|---|
| 1,000 policies | 0.42 | 0.33 | 0.15 | 0.22 | 0.14 |
| 16,000 | 1.19 | 0.33 | 0.15 | 0.23 | 0.15 |
| 64,000 | 1.44 | 0.33 | 0.17 | 0.24 | 0.26 |
| 256,000 | 2.07 | 0.33 | 0.19 | 0.28 | 0.34 |
| 247 variables, 1,000 policies | 0.87 | 0.33 [E] | — | 0.18 | 0.29 |
| 247 variables, 5,000 policies | 1.18 | 0.33 [E] | — | 0.26 | 0.40 |
| 494 variables, 1,000 policies | 0.91 | 0.33 [E] | — | 0.24 | 0.40 |

The Julia macro's figures for 247 and 494 variables use its plain-loop option; its SIMD option is
slower there (0.46 and 0.76). Peak memory of the engine: 13 MB at 1,000 policies, 120 MB at 64,000.

**3.3 Bond toy, 2,000 bonds, 64 scenarios, 600 months** [M] (`results/rerun_bond_and_scaling.txt`; `julia/bond.jl`)

| Form | 1 thread, s | 4 threads, s | Bits |
|---|---|---|---|
| Study: Rust / C++ / Numba | 1.74 to 2.02 / 1.45 / 1.63 to 1.74 | 0.46 / 0.43 / 0.42 | equal to `ref.py` |
| Study: relationships on the engine | 2.78 | 0.73 | its own |
| Julia: direct code | 1.69 | 0.43 | equal to `ref.py` with the C library's `exp` |
| Julia: relationships calling kernels | 2.14 | 0.65 | equal to the study's engine |
| Julia with its own `exp` | same speed | | 598 to 684 of 2,400 values differ, up to 6e-16 |
| C++ `-O3 -march=native -ffp-contract=off` | 1.45 | | equal (the study's differing build lacked the flag) |

In Julia a relationship calls a kernel as a plain function, per instrument, inside the
generated loop; a matured bond calls the par-coupon kernel only when it matures, with no mask.

**3.4 Julia latency and ecosystem** [M] (`results/julia_deploy.txt`, `julia_latency_and_mistakes.txt`, `julia_ecosystem.txt`, `julia_pkg_install.txt`)

| Item | Result |
|---|---|
| Start of the runtime | 0.13 to 0.21 s |
| Script to first result (toy) | 1.9 to 2.5 s |
| Same as a precompiled package / system image / JuliaC executable | 0.26 s / 0.16 s (200 MB image) / 0.03 s (99 MB bundle, flag `--experimental`) |
| Edit one relationship in a session, new result | 0.09 s (macro), 0.16 s (cells), 0.10 s (VA model) |
| First compile of a 247-variable / 494-variable macro model | about 3 s / 9 s (Numba on the same models: 5 to 7 s / 15 s) |
| Install of the package set (JuMP, HiGHS, JuliaActuary, tools) | 551 s, 146 packages, 709 MB, no failure on 1.13.4 |
| JuMP with HiGHS, 200 assets: LP / MIP / QP repeat solve | 1.9 ms / 11 ms / 6 ms; first solve 2.8 s |
| ForwardDiff through the model: 12 key-rate sensitivities | 20.6 ms in one pass against 37 ms by bumping |
| JuliaActuary (MortalityTables, ActuaryUtilities, FinanceModels) | load and run |

What went wrong while I wrote about 900 lines of Julia: one syntax error in a quoted loop; a
call meant for the C library's `exp` bound silently to Julia's bundled one; a package identifier
typed from memory was wrong; a package that included files outside its folder could not be
built by JuliaC. Each was found within minutes. No type instability was found by JET on the
VA model.

**3.5 `VA_US_SEC`, the largest SEC model** [M] (`results/sec_va_port.txt`; `sec/`)

| Item | Result |
|---|---|
| Source | This repository's `VA_US_SEC` (its Projection module is identical to upstream 0.17.6) |
| Translated | 194 of 241 formulas: every formula the 23 model points exercise. 803 Python lines to 2,630 generated Julia lines, by `sec/py2jl.py` (191 lines). No hand edits |
| Left out | 47 formulas the sample never evaluates (report tables, labels); the Data space (its values are exported from the live model); cache sizes taken from the sample |
| Check | Every scalar value live modelx cached: 1,567,366 values, 194 cells, 23 points. All bit-equal, also under a generic CPU target |
| Live modelx | 1,540 to 2,170 µs per policy-month over three runs |
| Compiled incumbent (modelx-cython, build 99 s) | 3.04 µs per policy-month for `net_cf` (3.95 in a run under load); 7.1 for the 35 output cells read from Python; 8.6 with its result tables |
| Julia, 1 thread | 0.59 µs for `net_cf`; 0.72 for all outputs. First compile about 3 s |
| Julia, 4 threads, book repeated 400 times | 0.29 to 0.38 µs |
| An error in one relationship (misspelt name) | Accepted at definition; reported at run with the chain of formulas; found without running by JET in 0.8 s |
| Study's layer, extended copy (`sec/relproj_x.py`) | 13 formulas (the mortality chain) by hand; 85,608 of 86,328 values bit-equal; 720 differ up to 1e-13 (NumPy's `pow`). The other 181 form one web of 131 formulas with no smaller closed part, and were not ported |

## 4. How the finalists handle the representative models

Counts are from `sec/sec_structure.md`, `sec/uksec_structure.md`, `sec/static_schedule_*.md` and
`sec/fits_tracer.md` (scripts beside them; UK SEC models read from upstream lifelib 0.17.6).
DV01 and Bermuda rows are from reading the code. *Direct* = written as it is today.
*Rewrite* = possible after restating the formula. *Cannot* = needs a platform feature that
does not exist. Hybrid entries were tested on `relproj.py` where a probe number is given.

| Feature | Where, how often | Study's hybrid | Julia | Incumbent |
|---|---|---|---|---|
| Formulas per model | 93 to 331 (US), 111 to 159 (UK); VA 331, with-profits 157 | 11 % pass the tracer as written | Direct [M: VA] | Direct |
| Variable with no time argument | 49 to 66 % of formulas | Cannot as a variable (probe 7); becomes an input | Direct | Direct |
| Stage argument (`timing`, `kind`) | 1 to 21 formulas per model | Cannot (probe 6); rewrite as one variable per stage | Direct | Direct |
| Python branch on a computed value | 30 % of VA formulas, 31 % of with-profits | Cannot (probe 10); rewrite as `where`, both sides evaluated | Direct | Direct |
| Table lookup by computed index | 103 to 144 formulas in the annuity models | Cannot (probe 8); needs a lookup operation that clamps | Direct | Direct |
| Month as a number; entry month and horizon per policy | every model | Cannot (probes 1 to 3); all rows run to the longest horizon (18 % extra on VA) | Direct | Direct |
| Read at a month computed from data (year-open values, anniversaries) | 14 to 47 call sites per model | Cannot (window is t-1 and t) | Direct | Direct |
| Lag over one month; read of the future | 0 to 3 per model | Cannot (probes 4, 5) | Direct | Direct |
| Loop or recursion on another argument (subaccounts, searches) | 12 to 75 formulas per model | Cannot; unroll by hand | Direct | Direct |
| Error raised on invalid data | 16 to 49 formulas per model | Cannot per row; separate validation | Direct | Direct |
| With-profits: bonus declaration, smoothing corridor, guarantee charges, market value reduction | `WP_UK_SEC`: 21 comparisons of t with dates, 14 reads at computed months | Rewrite, with the gaps above | Direct [J: same constructs as VA, not run] | Direct |
| Fixed order within a month exists | After stage arguments are resolved: yes for 13 of 19 models; a cycle of 8 formulas remains in VUL and one of 2 in PA_UK; DIA, FIA, SPIA, VA and PA_UK keep a formula that calls itself in the same month | Needed, so those models need restructuring | Not needed (order by demand) | Not needed |
| DV01: items per (valuation month, policy, scenario, shock) | `dv01_sec` | Cannot (one flat model, one row axis) | Direct: a struct per item [J] | Direct |
| DV01: dynamic reference to another item; formulas shared between two Spaces with some replaced | `Valuation.act`, `_install` | Cannot | Direct: a field; dispatch on the item type [J] | Direct |
| DV01: valuation restarted from a projected state | `*_init` from `Actual` | Not shown | Direct [J] | Direct |
| Bermuda: book that grows and merges | cohorts in the carry (`X1-SPEC.md`) | Cannot (row count fixed per run) | Direct: growing vectors [J] | Direct, with fixed sizes when compiled |
| Bermuda: optimiser inside the month, solver state carried | HiGHS warm basis | Kernel call possible; state is not a vector of numbers | Direct [M: solve times only] | Direct |
| Bermuda: funding solve over trials, each released | `Trial[b, k]` keyed by a real number | Outside the engine, in Python | Direct [J] | Direct |
| Bermuda: cash by currency, collateral by netting set | small arrays of other shapes | Cannot (two shapes only) | Direct | Direct |

## 5. The owner's three added criteria

| Criterion | Julia | Study's hybrid | Incumbent |
|---|---|---|---|
| **Dashboard integration** | From Python in-process through juliacall: start 2.3 to 2.7 s, model load 2.5 s, then 1.6 ms per re-run of 1,000 policies when a parameter changes (occasional 0.2 s pauses); 3.1 ms with NumPy inputs [M: `results/dashboard_glue.txt`]. Or a service. Every cell value stays addressable for detail on request. Partial recomputation and streaming not built [J] | In-process in Python: import 0.06 to 0.12 s, trace and run 5.2 to 5.6 ms [M: `results/dashboard_glue.txt`]. Natural fit with marimo. Its `run` takes no data from Python yet. Partial recomputation claimed from the graph, not built | Live modelx invalidates dependents exactly but costs 1.5 to 2.2 ms per policy-month; compiled has no invalidation and a 99 s rebuild [M] |
| **Deployability** | Official binaries for Linux, macOS, Windows; no compiler for users; first result 0.26 s precompiled, 0.03 s as an executable with a 99 MB bundle; package set installs in 9 minutes; warm-up 3 s for the VA model unless precompiled [M: `results/julia_deploy.txt`] | A wheel per platform, standard and free-threaded Python (study). Rust toolchain only where the engine is built. Numba variant: `pip` only, compile 1 to 7 s per process | C compiler and 99 to 758 s per model build; sizes fixed at build [M] [S: project records] |
| **Reproducing a run a year later** | Record: Julia version, `Manifest.toml` (content hash for each of 144 registry packages), model and input hashes. Julia 1.0.0 of 2018 still downloads. Same bits on 1 and 4 threads and under a generic CPU target for arithmetic. **Breaks:** Julia's own `exp` gave 129 of 9,600 different values between CPU targets, and differs from the C library; a pinned software `exp` and `pow` is required [M: `results/reproducibility.txt`] | Record: wheel hash, `Cargo.lock`, compiler version, Python lock. Rust 1.30 of 2018 still downloads. Engine equal on 1 and 4 threads [M]. C library `exp` differs between builds unless the `libm` crate is used (study). **Breaks:** the live mode rests on NumPy, whose `exp` changed 93,619 of 2,000,000 values with CPU features and whose `pow` differs from the C library [M], so it is not a bit reference | Needs four emulations; four-worker collect differs by up to 1.8e-14 between runs [S: LEARNINGS L51, L61] |

These three do not change the ranking. Dashboard and deployment favour a Python-only stack by
a few seconds of start-up and one bridge. Reproducibility needs the same remedy on every
finalist: library-owned `exp` and `pow`, sums in a defined order, pinned versions.

## 6. Main findings on the study

**Blocker**

| # | Finding | Evidence | Change |
|---|---|---|---|
| B1 | The headline "1.3 times a hand-written loop" compares with a loop that cannot use SIMD, at a size where every vector fits the first cache. Against a blocked loop it is 2.9 times; at 256,000 policies 6.2 times the study's own baseline and 10.9 times the blocked loop; at 247 variables 2.6 to 3.6 times | Section 3.1, 3.2 | Withdraw the claim; state cost as a function of rows and variables |
| B2 | "The engine has to be built" rests on one weak comparison (Polars). The study's own graph runs faster through Numba and JAX with no native code to own | Section 3.1 | Drop the Rust engine from the recommendation |
| B3 | "Ported nearly line for line" is unsupported. The tracer rejects 13 of 14 common constructs; 292 of 2,579 SEC formulas pass as written. The study's own threshold for changing its mind was one fifth needing escape hatches | `probes/probes_output.txt`, `sec/fits_tracer.md` | Judge on the SEC models |

**Major**

| # | Finding | Evidence |
|---|---|---|
| M1 | The runner-up was scored without being run. Measured, Julia matches or beats the hybrid on both toys and runs a full SEC model | Section 3 |
| M2 | The fallback "modelx with array-valued Cells, 23 times slower" used one scenario at a time and a Python loop for sums. With arrays over scenario × policy it is 3.4 times, same bits | `backends/live_numpy.py` |
| M3 | The toy engine is not an engine yet: inputs are generated inside Rust, the wheel's `run` takes no arrays, kernels and their constants are compiled in, every kernel is written twice (Python and Rust), all values are 64-bit floats, errors panic. "600 lines" understates the work | `experiments/relproj/engine/src/lib.rs` lines 120 to 175, 279 to 315, 404 to 428 |
| M4 | Planted mistake 2 (a Python `if` on a value) is caught because the layer forbids what 30 % of VA formulas do | `sec/sec_structure.md` |
| M5 | Checklist criteria with no measurement: memory, GPU, distributed running, profiling. Candidates never run or named: C, Zig, Fortran, Codon, Pythran, mypyc, Nuitka, PyPy, direct LLVM backends; JVM, .NET and Go scored by judgement | `PLATFORM-CHOICE.md` section 3, 4 |
| M6 | The pilot's pass marks do not discriminate: "5 times faster than the compiled model" is the margin a memoised-cell translation with no engine reached on VA (5 times) | Section 3.5 |
| M7 | Incremental migration was not evaluated beyond a one-line fallback | `PLATFORM-CHOICE.md` section 7 |

**Minor**

| # | Finding |
|---|---|
| m1 | "C++ `-O3 -march=native` changed the bits" is the compiler's default contraction, removed by one flag [M] |
| m2 | "JAX gained nothing from four cores" holds for the hand-written bond toy only; on the liability graph it went from 0.206 to 0.025 s [M] |
| m3 | "Engine against live mode" is called independent. Both share the model source, and live mode rests on NumPy, whose functions are not bit-stable [M] |
| m4 | Human talent: the study mostly complies with the instruction; one sensitivity bullet weighs how easily people read Julia |
| m5 | Mojo is listed among tools under open licences; the package index shows a vendor licence [S: PyPI] |

**How the study handled the checklist criteria**

| Criterion | Study | Sound? |
|---|---|---|
| Execution performance | Measured on two toys | Numbers reproduce; conclusions do not scale (B1) |
| Memory | One sentence | Not measured. Review: engine peak 13 MB at 1,000 policies, 120 MB at 64,000; Julia memoised-vector form 378 MB (one thread, two months kept) to 1,092 MB (four threads, all months kept) [M] |
| Modelling flexibility | Judgement | Inheritance, dynamic references, extra arguments not examined (section 4) |
| Productivity | Line counts | Fair for toys |
| AI-driven development | Five planted mistakes, anecdotes | Thin; the repository's 19 SEC models are stronger evidence that Claude writes the scalar form at scale [J] |
| Compilation and iteration | Measured | Sound; Julia and Numba figures added here |
| Parallel scalability | Threads measured | GPU and distributed by judgement only |
| Correctness and safety | Bit equality measured | Sound and useful; `unsafe` kernel pointer unchecked |
| Debugging and auditability | One-value explain path measured | Profiling not covered |
| Ecosystem | Judgement | No solver run; JuMP measured here |
| Deployment | Wheel measured | Sound for a toy with no data interface |
| Sustainability | Judgement | Bespoke engine risk named but under-weighted |

**Checked and found correct:** the study's timings (engine 0.305 to 0.328 s, loop 0.239, memo
1.68, bond figures within 20 %); bit equality of its forms; five mistakes caught; all eleven
package versions on PyPI; the NumPy `exp` finding; its citations of project records L53, A2,
E24.

## 7. What was not done, and a suggested pilot

**Not done**

- Only one SEC model was translated and run. UK SEC models were analysed from upstream 0.17.6
  but not run.
- DV01 and the Bermuda models were read and classified, not ported. No second measured case.
- The traced approach on VA stopped at 13 formulas. The Rust engine was not extended; the
  slice ran on a NumPy stand-in for it.
- No GPU, no distributed run, no profiler comparison. Memory only as peak figures.
- Not run because their download hosts were unreachable: .NET, PyPy, Codon. Not run by
  choice: Mojo, Zig, Fortran, Nuitka, marimo, Julia's own dashboard tools.
- The system image built when run by hand and failed inside the script; not investigated.
- Four-thread figures were taken on a shared machine.

**Pilot (two to three weeks of assistant work), Julia with the incumbent as control**

| Step | Content | Pass mark |
|---|---|---|
| 1 | Translate `MYGA_US_SEC` and build `dv01_sec` on it: items per valuation month, scenario and shock; opening state from the outer projection; the market | Report equal to the test references; at least 3 times faster than the compiled route on 4 threads at 1,050 policies (8.4 s today); identical on 1 and 4 threads |
| 2 | The Milestone II asset step: growing and merging book, cash by currency, collateral, a decision with JuMP and HiGHS in the loop | Captures reproduced to the project's tolerance; within 2 times of form K (27.8 ms per repeat at 5,000 instruments) |
| 3 | `WP_UK_SEC` and one universal-life model through the translator | All test references; no hand edits to formulas |
| 4 | Change test: Claude adds a rider to VA and a new instrument type, in Julia and on the current stack | Time, lines touched, errors found late |
| 5 | Dashboard slice: Python front end, Julia process, capital at one date with nine stresses | Under 1 s for 1,000 policies after a parameter change |
| 6 | Run record: pinned `exp` and `pow`, manifest, hashes; re-run under another CPU target and thread count | Same bits |
| 7 | Control: the study's tracer with the Numba backend on the one model part that is vector-shaped | Only to size what the restricted form buys |

Stop and reconsider if step 1 or 2 needs constructs Julia cannot express directly, or if the
first-compile time of a full nested model passes about 30 s.

## Sources read (2026-12-09)

- Julia 1.13 highlights, julialang.org/blog/2026/09/julia-1.13-highlights: released 10 September 2026; JuliaC.jl; precompilation about 30 % faster than 1.12.
- julialang-s3.julialang.org/bin/versions.json: 1.13.4 is the current stable; 210 versions listed.
- PyPI metadata for modelx, modelx-cython, numba, jax, polars, marimo, maturin, mojo, highspy, cashflower, heavylight, nuitka, pythran, codon-jit, juliacall; crates.io for salsa and pyo3.
- InfoQ and The Register on JDK 25 and 26 (Vector API still incubating, JEP 529; value classes in preview).
- Project records: `NATIVE-EXECUTION-ANALYSIS.md` Part A, `experiments/m2/LEARNINGS.md` L51, L53, L61, `experiments/m2/p0/X1-SPEC.md`, `core/frameworks/bermuda/model.py`, `dv01-sec.md`.
