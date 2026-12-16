# Native recursive-to-loop compilation

This iteration starts from [`a597d22`](https://github.com/alexeybaran/lifelib/tree/a597d22/devnotes/platform-study/native-study). Its primary throughput baseline is the original [pilot at `9786dece`](https://github.com/alexeybaran/lifelib/tree/9786dece/devnotes/platform-study/gpu-pilot), which generated monthly loops before running the portfolio. The recursive and replay modes from `a597d22` remain useful controls for understanding where the new implementations spend time.

## Design

The product definitions still use normal Julia functions and typed C# methods. The same Cell body supplies the recursive engine, the direct CPU methods and the device formulas. `cell` and `series` still evaluate on demand with caching. `project` selects the compiled monthly program in a `static` session.

- **Julia.** The Cell macro produces native methods and a small source-expression dependency inventory. The CPU compiler builds a monthly `Expr`, evaluates it in the product module and lets Julia specialise the result for concrete policy input, assumption and history types. The device compiler rewrites bodies against a concrete device policy and uses CUDA.jl and GPUCompiler for the LLVM/PTX pipeline. Typed IR is available through `inspect`. Source expressions carry the Cell names, keys and temporal offsets before compiler inlining can erase those distinctions.
- **C#.** Roslyn binds Cell calls to their declared methods and exposes invocation arguments and control-flow graphs. The compiler emits typed, direct monthly calls and compiles the augmented program into a managed assembly in memory. RyuJIT compiles those methods on first use. The device compiler rewrites the same formulas with typed history reads and lets ILGPU handle device compilation. Roslyn's operation analysis provides symbol and type resolution. The study does not implement a separate arithmetic analyser or general type inference.
- **Temporal analysis.** A bounded calibration on the original shipped model points discovers concrete stage and fund keys and relative offsets. The compiler merges those observations into one graph keyed by the Cell and its non-month arguments. For each reader and target, the graph keeps the minimum and maximum observed offset. Relaxing the delay constraints ensures the target is scheduled by the time the reader executes. A topological order covers the tight same-tick edges, and each target's largest retimed age determines its history depth. The last projection month is followed by enough ticks to flush delayed results and supported terminal reads.
- **Execution.** CPU monthly loops explicitly advance the cycles in the calibrated state graph. Direct typed demand methods handle the remaining value-dependent calculations, with bounded tagged caches and a checked overlap path. The device loop emits one ordered sequence of direct operations per tick. It stores typed real, integer and Boolean values separately and uses a validity tag so an unused speculative path can fail without producing an apparently valid value. An active missing value fails the run with a diagnostic. Invariant zero-argument Cells can be evaluated once per policy. C# uses scalar fields for eligible one-key short histories, and the device compilers size individual rings from the discovered depths. Julia's residual CPU demand stage uses fixed-capacity typed banks.

This is hybrid compilation. Calibration observes the runtime values used to construct the schedule. The production loop owns no model-point traces or dependency table. Static lexical analysis alone cannot prove all possible keys and offsets in the current native formulas. Changing the supported range of fund keys, projection horizons or temporal index expressions can require a new calibration or a different storage strategy. CPU residual calls can evaluate additional paths under their normal guards. The device compiler has a narrower contract and checks scheduled reads at runtime. These are limits of the prototypes.

For these products, the first argument of a monthly Cell is `t` in Julia and `month` in C#. Additional arguments use integer keys. The compilers retain integer and Boolean results through production storage. Device compilation supports the native mathematical operations, branches, loops and typed data accesses exercised by the three models. Host-only I/O and mutable external state belong outside the projection Cells.

For *V* distinct keyed Cell instances and *E* merged dependency edges, repeated relaxation and the current per-instance cycle reachability pass take at most *O(VE + V²)* time. Sorting the tight edges and calculating history bounds are linear in the graph size. Probe cost includes the full recursive visits on the calibration book, so it still grows with that book's size and duration. Production schedule size follows the finite Cell/key graph. Input storage and per-policy result emission still grow with portfolio size. The full-month checker output necessarily grows with the sum of policy projection lengths.

The new scheduler and CPU storage/emission core are roughly 300 handwritten lines in each language, including the C# emitter added to the existing compiler. The new device generator and driver also add about 300 per language. These totals exclude existing actuarial formulas, runners and checkers. See `cs/TemporalSchedule.cs`, `cs/LoopCache.cs`, `cs/Compiler.cs`, `julia/TemporalSchedule.jl` and `julia/NativeLoop.jl` for the CPU paths. See `cs/gpu/MonthDeviceCompiler.cs` and `julia/StaticDevice.jl` for device emission.

## Formula authoring

VA's `WdInYear` and `wd_in_year` are Boolean Cells that record whether a withdrawal has occurred so far in the contract year. Their recurrence resets at a year boundary and accounts for withdrawals recorded before the start of the projection. ULSG's `GraceExpired` and `grace_expired` are also Boolean Cells. The device compilers retain their types when the precision checker projects them as discrete outputs.

ULSG's `MortImproveFactor` and `mort_improve_factor` previously evaluated the same fixed cap month from each later month. The new `MortImproveCappedFactor` and `mort_improve_capped_factor` are independently editable policy invariants that delegate to the original monthly Cell at the cap. The monthly Cell uses that result only after the cap. Both compilers cache this policy invariant using their existing Cell caches.

## Lifecycle and portability

Assumptions are supplied separately from generated code. Interactive changes clear recursive values and reuse the optimised program. Julia replaces edited method bodies for the same layout. Its invalidation checks cover changed Cell calls, argument expressions, branch predicates, assignments and signatures. Edits to integer and Boolean Cells conservatively refresh the schedule because those values can supply keys or select paths. C# compiles an edited source revision in memory and keeps a bounded set of loaded versions so reverting can reuse the previous optimised assembly and its JIT state. The prototype does not attempt per-Cell Roslyn assembly partitioning.

The C# artefact contains the managed monthly implementation and still requires the pinned host and runtime. The Julia artefact is a workload-precompiled package image with its own depot and requires a matching Julia toolchain. Both accept fresh runtime inputs. Device compilation currently produces offline PTX for inspection and lets the platform's GPU loader compile and load the live kernel. Persistent reuse of an already compiled GPU kernel across process restarts has not been demonstrated.

## Measurement method

The new measurements used one Linux cloud instance with an AMD EPYC 9V74, a two-CPU quota and no NVIDIA device. `bench_loops.py` ran each process serially and checked the FP64 aggregates before logging the result. The 256-policy book repeats the original model-point rows in their original order. The original timing book contains 11,200 MYGA, 9,000 ULSG and 6,647 VA policies. Results report the best warm rate to match the pilot and retain every pass in JSON Lines. End-to-end wall time records process startup and any implicit toolchain work. C# and Julia also report model compilation or registration, calibration, code generation, first execution, runtime compilation and peak process RSS. Julia's runtime compilation counter can exceed elapsed time when multiple threads compile concurrently.

The pilot schedules and input binaries match `9786dece`. The repository carried two later changes to the pilot Julia and Codon generators for optional native nodes. The three frozen schedules used here contain no such nodes. The C# `cs-speed` baseline applies the published diagnostic patch in an isolated copy with `PILOT_HOIST=1` and `PILOT_SPEED=cache,hist`. `cs-hoist` enables the original maths memoisation switch without that patch. The baseline comparisons use each backend's native loop. The earlier laptop numbers describe a different CPU and worker count and provide historical context.

The original Rust data-preparation run reproduced every scalar and array in the three frozen books, including byte equality for all array files. Subsequent benchmark builds can use the frozen arrays directly. Mojo reads the same binary arrays and a text rendering of the frozen scalar metadata.

The distinct-book checks preserve the shipped range of product variants, assumption tables and scenarios. They expand per-policy fields, including VA's policy-by-fund opening account matrix, and give the rows distinct policy weights and identifiers. The compiled run calibrates on the original book. The comparison also changes maintenance assumptions and a different conditional boundary per product. This checks changed paths and calibration reuse under a larger evaluation book. It does not sample the full space of future product features.

The device logs distinguish offline compilation from host execution of the generated kernel. Device host execution validates arithmetic and scheduled reads. PTX sizes and successful code generation do not establish achievable occupancy or throughput. These kernels stage per-policy output in chunks before reduction and require a device study to understand the GPU memory and data-transfer trade-offs. Use `--gpu-chunk` to control that allocation during a hardware comparison.

## Interim results

These are the best warm FP64 rates on the checked 256-policy book. Figures are policies per second with one worker. The ULSG and MYGA C# results are from the earlier broad warm-up configuration. The C# VA row includes the later warm-up and accumulation changes. The raw records keep these configurations separate.

| Engine | MYGA | ULSG | VA |
|---|---:|---:|---:|
| Native C# static | 1,926 | 1,519 | 1,055 |
| Native C# replay | 1,200 | 807 | 568 |
| Original C# loop | 7,387 | 8,584 | 2,930 |
| Original C# loop with caching and scalar histories | 11,354 | 10,449 | 3,394 |
| Native Julia static | 729 | 409 | 272 |
| Native Julia direct loop | 654 | 609 | 378 |
| Original Julia loop | 15,071 | 14,874 | Pending |
| Original C++ loop | 16,675 | 17,896 | 10,328 |
| Original Rust loop | 15,973 | 19,713 | 8,710 |
| Original Codon loop | 17,117 | 15,747 | 9,940 |

VA's monthly graph has 151 instances in both implementations. Of the 67 instances belonging to cycles, 21 produce values needed by later ticks. Restricting the unconditional warm-up to those producers and writing C# aggregate results directly into worker totals moved C# VA from 583 to 1,055 policies/s. This combined change was 1.8× faster on the checked book. The original C# loop remains 2.8× faster than that checkpoint. The broad scalar-storage ablation recorded 1.55 million overlap reads during three shipped-book passes through VA. Restricting scalar storage to the eligible noncyclic Cells eliminated those overlaps on the measured C# VA run.

The Julia one-worker calibration spent 24.0 of 24.8 seconds in runtime compilation for MYGA and 42.5 of 45.4 seconds for VA. Emitting the monthly program took 0.36 and 0.25 seconds respectively. Julia VA's warm direct loop also beat its retimed version, which indicates additional state warm-up and tagged-cache access still cost more than they save for that implementation. The original Julia loop's MYGA and ULSG throughput shows that these figures reflect the current lowering strategy.

At this checkpoint C# takes less time to build its first monthly program and runs the tested native CPU loops faster. The original compact pilot loops remain the performance standard for both platforms. A platform choice based on CPU/GPU production throughput should wait for a comparison of more aggressive scalar lowering and hardware GPU execution. The original C# scalar-history and memoisation patch gives a concrete target for work on the cost of residual Cell calls and intermediate memory writes.

## Checkpoint status

- Completed original-input FP64 CPU aggregate runs across MYGA, VA and ULSG on both platforms. The journal includes repeat timings and phases for each completed configuration. The Julia VA baseline and two-worker matrix were still in progress at the checkpoint.
- Completed offline sm_86 PTX compilation for all three models in both platforms and precisions. Early MYGA static-device host execution passed the original FP64 check on both platforms. The C# MYGA host run passed the shipped FP32 precision checker with zero FP32/FP64 discrete differences. The expanded matrix that also checks FP64 discrete output against the original loop remains pending.
- Completed same-machine CPU reruns of the original C#, C++, Rust and Codon backends on all three products. The Mojo compiler was installed, but the first run was blocked by its default cache path on the read-only home filesystem. The runner now supplies Mojo with the frozen pilot data. Rerunning with a writable `XDG_CACHE_HOME` remains pending.
- Built the 193,536-byte C# VA assembly and loaded it in a fresh process. Assembly loading took about 5 ms, and the shipped book matched all 338,100 original FP64 results bit for bit. Fresh-process reuse for the other model/platform combinations remains pending.
- Pending the complete timing-book sweep, distinct-book and changed-signature regression matrix, formula-edit and compilation-reuse timings, and VA profiler captures. No CUDA execution or GPU memory high-water measurements were possible in this environment.

See the [raw checkpoint records](loop-results/README.md) and [reproduction commands](README.md).

## Profiling follow-up

A .NET thread-time trace of the fresh-process C# VA artefact put 62.7% of managed projection samples in generated cache-fill methods. Those samples include formula work that RyuJIT inlined into the fills. The withdrawal-year check accounted for 10.0% inclusive and 2.1% exclusive. It scanned the current contract year repeatedly from the lapse and bonus calculations.

Both models now query the Boolean withdrawal recurrence at the last covered month of the year. For the bonus Cell, the anniversary is already a precondition, so the existing recurrence value at that month suffices. For lapse, the same source formula expresses the bounded future-month read directly. This preserves the treatment of pre-valuation withdrawals and avoids scanning earlier months in each evaluation. The new VA graph contains 152 instances and advances 20 historical producers. C# and Julia passed the shipped FP64 reference with the revised formula, and the final C# device-host run passed the original FP32 precision checker.

C# additionally emits direct calls for single-consumer, same-month Cells that have no retimed history and no independent reporting root. Roslyn resolves the consuming method and its argument relationship. The VA artefact emits 17 such Cells without a cache slot. Run with `STUDY_CS_INLINE_SINGLE_USE=0` to keep those slots for an ablation. Julia uses the same fixed-width month and key representation as the recursive engine for its CPU tags. The tags fell from 32 to 16 bytes, saving about 0.66 MiB per VA worker for the 43,193 typed slots. Formula argument and return types retain their native integer width.

## Correctness and production reuse

Both platforms passed the shipped FP64 reference and the recursive accounting audits for MYGA, ULSG and VA. The C# outputs were bit-identical to the shipped references. Julia's small floating-point differences stayed within the original actuarial tolerances. The changed-assumption and expanded-book cases compare the compiled results with native recursive evaluation on the same inputs. A 256-point VA run in C# compared 3,763,200 output values exactly while retaining the 152-instance schedule calibrated on the 23 original points.

Each generated device program passed the shipped FP64 and FP32 host checks. The FP64 discrete comparisons against the original loop covered 76,230 MYGA values, 95,382 ULSG values and 371,910 VA values in each language. All matched. The FP32 checks passed the pilot's continuous tolerances and matched all FP64 discrete values. The host checks exercise the device formulas and scheduled reads on the CPU. The offline compiler additionally emitted sm_86 PTX for all six model/platform combinations in both precisions. The final VA PTX was regenerated after the withdrawal-year change.

Fresh-process tests loaded and executed the CPU artefacts for every product on both platforms. C# emitted managed assemblies in the 0.1–0.2 MB range. Julia emitted workload-precompiled images of about 17–23 MB. The final VA artefacts were 184,832 bytes for C# and 22,992,661 bytes for Julia. The C# runtime still JITs those assemblies on startup. The Julia VA package reused its precompiled native methods in the fresh process. The raw lifecycle records keep image build time, image load time and child-process wall time separate.

The interactive suite changed an assumption, edited arithmetic, added a dependency, changed a Cell signature and restored the starting source for every model. Assumption changes reused the optimised program. The Julia arithmetic edit reused the generated month program and specialised the affected native methods. C# compiled a new managed revision and reused the opening revision on restore. Julia rebuilt the program after restoring a source with a different signature. The recorded lifecycle times are diagnostic because some of those validation runs shared the machine with other correctness checks. The serial benchmark records provide the controlled throughput comparison.
