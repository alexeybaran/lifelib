# PoC 4 · Which end-to-end architecture should we fund?

Implement and run a three-way trial in [alexeybaran/lifelib](https://github.com/alexeybaran/lifelib). Deliver working code, tests, raw measurements, a reproducible handover and **one investment recommendation**. Keep the existing modelx/Cython stack as the production control.

The question is whether a modeller can maintain one set of typed recursive formulas, inspect and change them interactively, then automatically obtain correct, fast CPU and GPU loops. Identify how little custom compiler and conversion code each route requires, especially for type resolution. Quantify what we gain or lose by keeping the entire toolchain in C# or Julia compared with Python authoring and generated C++. Give each architecture its strongest maintainable implementation. Prior platform rankings are hypotheses. Execute the trial and retain evidence even if one route fails. A plan alone is incomplete.

## 1. Build these three systems

| Candidate | Authoring and interactive execution | Dependency analysis and loop generation | CPU execution | NVIDIA execution |
|---|---|---|---|---|
| Python → C++ | Typed Python Cells. Bind a live modelx example and the actual effective product definitions. | Python analysis, scheduling and native code generation | Generated C++ in a release build, OpenMP or equivalent | Generated CUDA C++ |
| Native C# | Typed C# methods, Roslyn semantic binding, managed recursive evaluation | C# analysis, scheduling and code generation using Roslyn or equivalent .NET facilities | Generated managed loops on .NET with native JIT or AOT code | C# kernels compiled by ILGPU on CUDA |
| Native Julia | Typed Julia methods, normal dispatch and recursive evaluation | Julia analysis, specialization, scheduling and code generation | Julia-generated native loops and threads | Julia kernels compiled by CUDA.jl |

**Each candidate owns the whole path from editable source to executed kernels.** Ordinary vendor drivers, LLVM, math libraries and language runtimes are allowed. The modeller must never have to maintain a second formula, kernel, execution order, dependency list, ring size or edited schedule. A direct numerical helper or a generic kernel template is fine. Trace each business operation back to its source.

- Share requirements, raw data, output schemas, the numerical contract, external orchestration, validation and timing. A neutral schedule **format** is allowed. Each route must independently derive its contents, including the surrounding graph. There is no mandatory common intermediate language.
- Reuse the original language-specific emitters, CPU drivers, reductions and GPU launchers where useful. Port or replace anything that would make the C# or Julia candidate depend on Python for formula parsing, rewriting, dependency discovery, scheduling, emission or model execution. Neither native candidate may call a C++ actuarial worker or use a foreign generated model as its implementation.
- No candidate may read archived schedules, generated model bodies, oracle outputs, previous plans or prerecorded monthly feeds to build its first model. A subsequent incremental build may reuse its own verified cache. Count any one-time migration tools and demonstrate that normal edits never need them.
- Prove independence with an isolated, cache-empty rebuild of a changed model. Expose only approved sources, raw data, declarative types, domains and dependencies such as SDKs. Keep pilot plans, expected outputs and rival workers outside that environment. Remove Python from the C# and Julia candidate environments after provisioning. Run the independent evaluator outside. Record file inputs, processes, imports, generated code and the actual binary, JIT method or device kernel invoked. Explain every exception. Label any hybrid result separately.
- A candidate that only executes an old plan can serve as a performance control. It cannot pass the end-to-end trial. Flag any interpreted fallback in a hot loop, per-month callback, CPU fallback on a device request or replayed trace. Give performance credit only for the path actually executed.

## 2. Start from known evidence

Use these three pinned references. Resolve the full SHAs before starting. Keep new work in a separate local worktree based on PoC 3, under `devnotes/platform-study/end-to-end-trial/`. Keep commits local and leave existing branches, reference files and GitHub unchanged unless separately instructed.

| Purpose | Revision | Read first |
|---|---|---|
| PoC 3 and native prototypes | `dcc22906dfa85cedc9be60ef7c3618f652ecb176` | [Decision](https://github.com/alexeybaran/lifelib/blob/dcc22906dfa85cedc9be60ef7c3618f652ecb176/devnotes/platform-study/authoring-trial/DECISION.md) · [Native compiler findings](https://github.com/alexeybaran/lifelib/blob/dcc22906dfa85cedc9be60ef7c3618f652ecb176/devnotes/platform-study/native-study/FAST-LOOP-REPORT.md) |
| Code at the original laptop run | `0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c` | [Original backends](https://github.com/alexeybaran/lifelib/tree/0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c/devnotes/platform-study/gpu-pilot/backends) |
| Final original GPU evidence | `9786dece10b87b5c17a573eb98f1e4895248ac88` | [Report](https://github.com/alexeybaran/lifelib/blob/9786dece10b87b5c17a573eb98f1e4895248ac88/devnotes/platform-study/gpu-pilot/backends/results-laptop/REPORT.md) · [Raw results](https://github.com/alexeybaran/lifelib/blob/9786dece10b87b5c17a573eb98f1e4895248ac88/devnotes/platform-study/gpu-pilot/backends/results-laptop/results-full.json) |

Read `devnotes/alm/NEEDS.md`. The paths below are relative to `devnotes/platform-study/`.

- Read `PLATFORM-DECISION-CRITERIA.md`, `round2/{SELECTION-CRITERIA,PILOT-EVALUATION}.md`, `next/ASSESSMENT.md` and `verified/contract.json`. Keep the official scoring framework separate.
- Audit `authoring-trial/{BRIEF,RESULTS,TIMING}.md`, its manifest, independent checks, fault tests and `transfer/`. This brief supersedes the earlier permission to share one C++ executor. Start by running `python verify_archive.py` and `python measurements.py evidence` from `authoring-trial/`.
- Inspect `native-study/{README,FAST-LOOP-REPORT,LOOP-REPORT}.md`, the native product sources and `gpu-pilot/backends/{cpp,dotnet,julia}/` before designing new emitters. The existing native Cell engines and the fast original workers are different implementations. Prior work found that loading a prepared schedule was fast, while producing and running native ordered loops from editable VA Cells was much slower. Connect these capabilities and identify where any remaining gap arises.
- Read `gpu-pilot/backends/{BACKEND-SPEC,BACKEND-TASK,PRECISION}.md`, `runner/run_platforms.py` under that directory, and the laptop fixes. Use the final phase 3 rerun for GPU data. Verify the archive with `git rev-parse HEAD:devnotes/platform-study/gpu-pilot/backends/results-laptop/results-full.json` in the archive worktree. Expected Git blob `d90d37b99603aec256215ffffb50d135ebca0da6`. Keep caching experiments, AOT experiments and earlier superseded results separately labelled.

## 3. Run a fair engineering trial

Use one implementation owner per candidate and a separate evaluator if parallel agents are available. Give all routes identical test specifications, data, tool access, development and tuning opportunities. Start with an equal, recorded engineering budget. Account separately for setup, porting, compiler changes, optimization, repairs, waiting and measurement. Run performance jobs serially on the same host. Preserve failures and all attempts. If a candidate stalls, give the others the same chance to complete each step. Document an exact blocker and smallest failing case instead of silently substituting the PoC 3 C++ path.

Before implementation, freeze a short manifest of source pins, input hashes, test matrix, allowed model declarations, output contracts, run counts, machine limits and decision rules. Check actual availability of SDKs, package caches and NVIDIA hardware immediately. Use project locks and install missing dependencies where authorized. The earlier native work used .NET 10, ILGPU 1.5.3 and Julia 1.13.4. Check the pinned projects for exact versions. Record version deviations and distinguish missing infrastructure from a failed implementation. Do not incur cloud charges or publish anything.

Proceed in this order across **all three** candidates. Keep advancing runnable work when one environment or device is unavailable.

1. Reproduce the original controls and independently check a complete unedited VA report.
2. Get the live VA source through the native compiler and execute the full 2% fee edit plus the annual regression below. Prove real CPU and, when available, device execution early.
3. Complete the public VA matrix, the MYGA transfer and original ULSG workload. Give each route an equal opportunity to repair and optimize. Freeze the implementations.
4. Evaluate two new isolated formula changes, then measure the exact frozen implementations. Report any later fixes as a new version with a complete rerun. Do not erase the first attempt.

Prioritize complete paths over special-case microbenchmarks. Do not add a fourth contender. Avoid expanding the scope to the full nested DV01, rebalancing and funding suite in this iteration.

### Minimize the compiler code we must maintain

Before adding a compiler pass, determine which parts can be deleted, delegated to the language toolchain or expressed once as ordinary model declarations. For each candidate, identify the **smallest working custom compiler** that meets the same editing, correctness, CPU and GPU requirements. Apply this analysis to inherited code as well as new code.

**Map the path of a formula.** Show every representation and conversion from source to interactive execution, optimized loop, cache, CPU and device code. For each stage identify the responsible component, why the stage exists, whether it can be removed and what breaks if it is removed. Distinguish domain work such as resolving model overrides, time dependencies, annual scans and bounded history from general language work such as parsing, overload selection, type inference, numeric promotion, casts, branching and code generation.

Test a design that keeps formula bodies in their original language as long as possible. Let the custom layer discover Cell relationships, derive a schedule and replace proved Cell reads with typed accesses. Let the platform compile the remaining arithmetic, helpers, guards and control flow wherever feasible. Compare this with fully translating expressions into a second representation. Show whether a dependency graph plus typed function signatures suffices and where a richer representation is essential. Count any restrictions or annotations shifted onto the modeller.

| Candidate | Specific simplification to investigate |
|---|---|
| Python → C++ | Start with declared Cell and helper signatures, typed input schemas and one authoritative mapping to C++ types. Test whether existing static analysis or C++ deduction and overload resolution can replace handwritten local inference. Identify where Python division, integer ranges, truth tests and indexing still require explicit translation or checks. |
| Native C# | Use Roslyn’s bound operations, symbols, selected overloads and conversions. Test rewriting only Cell accesses and retaining ordinary C# expressions and helpers for both .NET and ILGPU. Identify any remaining need for a second type system or operator table. |
| Native Julia | Test whether typed method signatures, native dispatch, specialization and compiler inference can carry ordinary Julia expressions through CPU and CUDA.jl. Compare rewriting only Cell calls with inspecting typed intermediate code. Identify dependencies on compiler internals, method invalidation and unsupported device operations. |

For each proposed dependency, verify the pinned version, supported API, maintenance and licensing implications, compiler compatibility, deployment footprint and device support. Cite primary documentation and demonstrate the selected mechanism in code. Distinguish a stable public API from an internal hook that could break on upgrade.

**Make type resolution explicit.** Compare declaring parameter and return types once at Cell and helper boundaries with inferring those types. Prefer one stable result type per Cell. Measure the extra declarations, checks and compiler rules each option needs. For each type decision record the source of truth, where it is enforced and the emitted representation. Separate model semantics, cache keys, physical storage, call signatures and the FP32/FP64 execution policy. Look for repeated decisions in the binder, planner, serializer, emitter and device code. Generate necessary mappings from one schema where feasible. Treat a sampled value as evidence only. Resolve ambiguity through a declaration, a proved specialization or a source-located diagnostic. Never silently default to an integer, double or untyped object.

**Prove the reduction.** Inspect `py/bind.py`, `cs/Program.cs`, `jl/capture.jl` and `lower.py::typed_keys` under `authoring-trial/`, plus `gpu-pilot/looptool/export_schedule.py`. In each architecture remove or bypass at least one substantive layer of type resolution or expression conversion on the complete VA `amount2` path. If already delegated, demonstrate the dependency with a controlled change and show that the toolchain supplies the resolved type or conversion. Compare against the starting implementation under identical settings. A bounded experiment is enough. Do not build a second full engine.

- Trace the fractional premium `19324.641075617797`, adjacent Int64 IDs `2^53` and `2^53 + 1`, and Boolean keys through a newly named helper, actual cache hits, generated CPU code and the device path when hardware is available. Check values, selected method, intermediate types and cache identity. Require exact integer and Boolean preservation even in FP32 mode. Check monetary values under the appropriate precision contract.
- With compiler code held fixed, change a helper signature and an expression that mixes integer and floating branches. Activate a previously dormant branch. Verify rebinding, cache invalidation and the selected numeric conversion. Add an unsafe narrowing case and an ambiguous call or incompatible return type. Require an actionable diagnostic before publication. Test the same cases after rollback.
- Record which model-only edits need a new converter, visitor, type tag, hard-coded name, annotation or target-specific workaround. Explain every remaining bespoke rule with a concrete example or failing test. Retain a custom optimization only when its measured benefit justifies the extra maintenance.

## 4. Require the same modelling capabilities

### VA · full model, real changes

Use the original `round2/va-inputs` book. Preserve all policy IDs, 23 policies, 735 month positions including padding, 20 original FP64 quantities and 22 discrete diagnostics. Begin at requested report outputs. Derive the reachable Cells, helper calls, typed keys, guards, time offsets, ordering, storage and history bounds from the current source. Demonstrate genuinely bounded history or explain and measure the chosen alternative.

- Run all 17 public revisions across their 21 report/book combinations from `authoring-trial/manifest.json`, plus `h1` and both `h2` fixtures, now public. Run the additional two annual cases below. This gives **26 VA report/book combinations per candidate** before new concealed changes. Report each boundary separately. Require all on native recursive and compiled CPU paths. Run the same suite on the actual device when available.
- For `amount2`, add `fee_by_amount(premiums(t - 2))` to active expenses only when `t >= 2`, with `fee_by_amount(x) = 0.02 * x`. Preserve the scalar helper call in authored source. Its 1% version and the month-based alternatives must work. The 2% edit changes 24 original output entries across 11 policies. Time this revision with the two additional outputs `lapse_wd_factor` and `bonus_pp`, giving 22 continuous columns.
- Recheck quarterly recurrence, non-month keys, positions at widths 2, 3 and 4, unsupported width 10, inactive branches, short-circuit evaluation, partial years, pre-issue exceptions, reference overrides and restoration. Verify 3,824 changed entries for the three-position quarter edit and 6,125 for the three-position credit edit. Preserve fractional amounts, an Int64 ID of `2^53 + 1` and Boolean keys without narrowing.
- Inspect and explain the actual compiled plan before and after a structural edit. Include at least one newly activated branch absent from all calibration rows. Calibration traces alone cannot prove coverage. Reject unsupported inputs or formulas safely before publishing a result.

### Mandatory regression · annual withdrawal rule

In the raw `is_wd_year(t)`, keep the original guards, initial state and annual scan. Insert this condition **after the loop and before its final false return**. Express it idiomatically in each language.

```python
if subaccount_count() == 3 and policy_year(t) == 1:
    return True
return False
```

Reproduce the old bug in a disposable copy using `authoring-trial/lower.py::annual` and the width-three book from `next/repair.py::fixture`. Use the same executable first on the original book, then on the alternate book. The previous worker reported zero flags on both books but disagreed with the unadjusted recursive definition in **57,380 continuous entries across 10 policies** on the alternate book. For policy 1, month 1, raw `pols_if` was 0.9975195110414163 and the old worker returned 0.9961464318268703.

Those errors identify the old defect. The new target is **zero mismatches on both books**. A diagnostic refusal is safe but incomplete for this required case. No hard-coded special case for this predicate. Check the annual contract at its consumers, the running diagnostic prefix separately and both bonus and lapse consequences. Add a distinct unsupported edit that must trigger a source-located refusal. Show that changing or removing the inserted clause changes the actual executable semantics.

### MYGA · transfer to a second product

Use the full `round2/myga-inputs` book with 14 policies × 16 quantities × 495 months (110,880 original values). Run the full base case and the transfer edit from `authoring-trial/transfer/transfer.py`. Add a typed helper that charges `0.1875 * pols_if(t)` to active expenses. Independently verify the corresponding net cash flow decrease and all unaffected outputs. Check the full model. The former 576-value standalone slice earns regression credit only.

Freeze each candidate’s compiler before applying the known MYGA transfer. A new product can supply ordinary model source, schema and input mappings. It must not require a product-specific planner branch, named-root allowlist, manual plan, replacement formulas or an external callback into the evaluator. Log all interventions and distinguish initial product support from later model-only edits.

### ULSG · breadth and generality

Run the complete unedited ULSG book from `round2/unseen-inputs` (9 policies × 15 quantities × 757 months), with the same compiler, native CPU and GPU path as the other products. Explain all required domain declarations and inherited adjustments. Verify the untouched product and its benchmark rows, including exact statuses, grace months and guarantee flags. Treat the previously seen product as a breadth check.

### Live use and two new changes

Exercise ordinary source-level inheritance or composition, a derived-model reference override, a changed helper, restoration, and two concurrent isolated sessions. Prove cache invalidation for affected results and show what was recomputed. For Python, distinguish a live modelx object from an exported dictionary or simulated override. For every candidate trace one changed cash flow from policy and month through the source expression to the inputs. Include a direct numerical helper called from a recursive Cell.

After freeze, an independent evaluator supplies two new business changes, one at a time. One must change time or keyed dependencies. The other must cross a product, helper or inherited-reference boundary and activate a previously dormant case. Prepare independent expectations and an input on which the edit matters. Limit the modeller to model code and normal data declarations, with the same 45-minute allowance per change per route. Record files, time, interventions, diagnostics and the first checked result. Retain the tests for replay. Only call changes blind if separate access controls prevented advance access, including to the second solution after the first reveal. Label shared-storage tests nonblind.

## 5. Verify independently before timing

Keep the evaluator independent of candidate plans and rewrites. Use shipped references for original products and independently edited raw recursive definitions for changes. Supplement them with direct calculations of fees, cash flows, quarterly charges and annual withdrawal decisions. Agreeing with another candidate is insufficient.

1. For FP64, require finite values, exact reference zeros, exact IDs, integer keys, decisions and Booleans. Require `abs(actual - reference) <= 1e-6 + 1e-10 * abs(reference)` for each continuous entry. For each VA case validate 338,100 original values, 371,910 discrete entries and, in the extended report, 33,810 additional values. Include padding. Check fired branches and intermediate consumer values even where finances agree.
2. On cyclic timing books, independently aggregate expected rows in original order. Apply the pilot’s final `Refs.totals_tol(N)` for historical comparability and record maximum errors under a stricter independent check. Investigate discrepancies, including cancellation and reduction order. Never use a relaxed aggregate check to excuse a failed policy-level check.
3. Exercise a deterministic book of genuinely distinct policies using `native-study/distinct_book.py` or an independently validated equivalent. Include varied horizons and previously inactive states. Verify individual results against raw evaluation before scaling. Label these measurements separately from the repeated pilot books.
4. Bind every result to input and effective-source hashes, resolved model, schema, policy order, plan, executable or JIT identity, device kernel, toolchain, flags and output digest. Verify the complete expected set of runs. Inject stale plans, changed source with old code, swapped rows or IDs, missing and duplicate results, truncation, nonfinite output, FP32 mislabelled as FP64 and success exit with nonzero error flags. A failed check must prevent publication. Record wrong internal results separately from incorrect accepted results.

## 6. Benchmark against the original GPU handover

### Three different comparisons

| Comparison | Control | Question |
|---|---|---|
| Cost of live compilation | Each candidate’s **own** original worker, rebuilt locally from the pinned pilot schedule | How much of the original loop and GPU performance survives when the scheduler must derive the plan from editable source? |
| Absolute competitiveness | Original release C++/CUDA worker and all three new candidates on identical hardware and workloads | Which complete architecture is fastest for the same verified job? |
| Cost of change | Matched edited VA report with 2% fee and both extra columns, identical across candidates | What does the modeller pay from source change through verification and repeated use? |

For the third comparison, create a separate evaluator-owned matched control if needed. Extend the old C++ schedule in a private copy with a guarded inline `0.02 * premiums(t - 2)`, sufficient premium history and the two extra outputs. Validate the entire 22-column control independently. Do not feed that schedule to candidates or call it historical. Keep the original 20-column benchmark intact. If a matched control cannot be built, compare the three edited candidates directly and leave that control unmeasured.

### Historical reference values

The following are **archived best warm policies per second**, extracted from `results-laptop/results-full.json` on a Ryzen 7 5800H and RTX 3070 Laptop 8 GiB under WSL2. Values describe loop or kernel execution. They exclude the costs of going from editable source to a verified result.

| Model | Original worker | CPU FP64, 1 worker | CPU FP64, 8 workers | GPU FP64, 100k | GPU FP64, 1M | GPU FP32, 1M |
|---|---|---:|---:|---:|---:|---:|
| MYGA | C++ | 20,190 | 115,969 | 372,541 | 368,372 | 1,516,143 |
| MYGA | C# | 10,049 | 63,701 | 304,058 | 310,719 | 1,313,962 |
| MYGA | Julia | 15,051 | 89,322 | 392,452 | 323,808 | 1,862,382 |
| ULSG | C++ | 23,625 | 136,898 | 475,277 | 473,452 | 1,313,785 |
| ULSG | C# | 9,423 | 57,190 | 429,210 | 431,892 | 2,213,399 |
| ULSG | Julia | 15,576 | 95,794 | 471,333 | 474,459 | 2,279,737 |
| VA | C++ | 10,207 | 55,735 | 156,562 | 123,766 | 337,023 |
| VA | C# | 4,123 | 24,139 | 143,563 | 132,003 | 239,533 |
| VA | Julia | 6,555 | 38,053 | 85,817 | 96,403 | 246,182 |

Confirm these values from the `cases` arrays for `cpp`, `dotnet` and `julia` under `platforms` using the main `loop-run` and `gpu-run` entries. Use `policies / min(runs_s)` for the historical table. Preserve repetition counts, disturbance flags and precision verdicts. Some rows had a single measured pass. Avoid ratios across different machines, different report schemas, different precisions or best-versus-median samples.

### Workload matrix

| Run | Required book and execution |
|---|---|
| Unedited recursive and CPU loops | Each shipped book for correctness. For timing use MYGA 11,200, ULSG 9,000 and VA 6,647 policies at 1 and 4 workers. Report recursive and compiled rates separately. |
| Original CPU scale | 100,000 policies per product at 8 workers, plus 16 where supported. Construct every repeated book by cycling the shipped rows in order. Never reuse a previous policy’s result for an identical row. Reproduce the original worker placement and record the actual core quota. Show 1 and 4 workers if 8 are unavailable. |
| Edited CPU scale | Full VA `amount2` at 6,647 policies, 1 and 4 workers. Measure original and extended reports separately. Compare the full MYGA transfer with its base and peer implementations at 11,200 policies. |
| Real NVIDIA GPU | All three original products and edited VA at 100,000 and 1,000,000 policies. Also run the edited MYGA transfer on device. Verify small-book outputs first. Measure FP64 and FP32 separately. Repeat the original CPU FP32 comparison at 100,000 policies and 8 workers where supported. |
| Precision | FP64 is the correctness baseline. Run the pilot’s `precision/precision_check.py` and `precision/thresholds.json` on matching FP32 and FP64 outputs, including timing totals and discrete states. Extend the reference checks explicitly for new fields. Declare any mixed-precision exceptions and measure them separately. |

Preserve original cyclic book order, horizons, inputs, output types, stable arithmetic and semantics. Keep integer indexing and FP64 partials and totals for the original FP32 comparison. Report the fastest precision that actually passes for each job. Show the effect on downstream cash flows and discontinuous decisions. Never substitute FP32 for a requested FP64 measurement.

### Measurement protocol

- Pin CPU affinity, thread limits, compiler and SDK versions, cache state, GPU, driver and power conditions. Record memory limits, clock or load disturbances, input permutations, chunk sizes, reductions, math flags and contraction. Use original release defaults for historical reproduction. Give candidates equivalent release tuning. Compare like numerical modes and disclose differences. Do not compare an O1 edit build with an O3 release worker as evidence of architecture speed.
- Run controls and candidates in serial, randomized, balanced blocks. Record the seed and actual order. Use at least five rotations for screening. Each fresh process does an untimed warmup and a synchronized measured pass for warm throughput. Measure cold startup separately. Report raw samples, medians, spread, pass counts, policies/s and paired ratios. Retain all disturbances and failed runs. Explain any exclusions and show sensitivity.
- Confirm edited VA CPU performance at 1 and 4 workers using 20 balanced fresh-process pairs per candidate against the matched release control. Report the median of `reference_seconds / candidate_seconds` and how many ratios exceed 0.90. The previous 15-of-20 rule characterizes retained speed. It is not a new veto. Confirm decision-changing differences directly between finalists with paired measurements and a paired uncertainty interval.
- On GPU, identify the actual device and kernel. Time synchronized execution of **all chunks plus reductions**, then separately time allocation, compilation, upload, readback, validation and end-to-end wall time. Report cold and warm runs, peak device memory and out-of-memory behavior. For contested rows use at least 12 balanced rotations. If the GPU host differs from the CPU host, rerun the CPU controls on the GPU host before computing a GPU-to-CPU speedup. Host simulation, CPU accelerators, PTX generation and successful compilation earn no measured GPU throughput.
- If hardware is absent, finish CPU work and all feasible device preparation. Produce a portable, pinned NVIDIA replay bundle with a single command that runs both old controls and all new candidates, validates outputs and collects machine-readable evidence. Test the launcher’s preflight and host checks. Label all unexecuted device rows **unmeasured**. Make the recommendation conditional on the missing data. Record AMD portability separately only if demonstrated or supported by concrete implementation evidence.

## 7. Measure the workflow a modeller would use

Use the same model, changed relationship, machine and report across candidates. Give every route an idiomatic persistent session and its preferred release build. Track artifact identity across timings. Never combine one build’s edit latency with another build’s throughput without including both build costs.

| Workflow | Record |
|---|---|
| Clean source to first checked full report | Package initialization, parsing and binding, dependency discovery, scheduling, emission, compilation or JIT, data load, execution and validation, with total wall time. Separate installation and package downloads. |
| Persistent model editing | Time a scalar assumption change, a coefficient edit, a change in dependency or lag, an override and rollback. Record first correct queried value and first complete checked report separately. Show cache hits, invalidations and any full rebuilds. |
| Interactive dashboard | Query one policy and its monthly series, change an assumption, recompute the portfolio and drill into a changed result from the same process or service. Record serialization, warm latency and concurrent session isolation. |
| Repeated execution | Measure total elapsed time for 1, 10 and 100 uses of a fixed revision on the VA timing book. If extrapolated, mark the estimate and validate a sample. Report the workload where the fastest choice changes, including compilation cost exactly once. |
| Deployment and memory | Start a packaged VA calculation from a clean environment with only declared runtime dependencies. Record package and installed sizes, extraction, startup, first JIT, compiler or SDK needs, peak RSS and VRAM. Repeat edits and report retained memory, GC pauses and unloaded or stale model versions. |
| Maintenance | Show side-by-side source for one recursive formula, a typed helper, an override and a GPU-bound edit. Count handwritten product, compiler, adapter and operational code separately from generated code, tests and reused dependencies. List model-specific rules and every required manual intervention. |

Profile consequential gaps before concluding. In particular, isolate C# code generation, bounds checks, dispatch and JIT behavior, Julia dependency discovery, inference, specialization and invalidation, and Python model binding, translation, C++ compile/link and cache reuse. Use one controlled change at a time when attributing a performance difference.

### Report how much custom code remains

Deliver `COMPILER-OWNERSHIP.md` with a before-and-after table for each architecture. Link each row to source, an executable test and measurements. Cover type resolution, implicit and explicit conversions, source and expression translation, dependency and time analysis, cache and storage layout, CPU emission and GPU emission.

| Stage | Native facility used | Custom functions and rules removed / remaining | Required declarations or restrictions | Evidence and cost | Keep, replace or delete |
|---|---|---|---|---|---|
| Type resolution | Identify the compiler API or declaration | Count manual inference and promotion rules | Show annotations in one Cell | Link the type trace and timing | Explain why |

Count handwritten functions, distinct semantic rules, conversion tables, duplicated rules, model-specific exceptions and maintained lines separately. Count inherited project code we would own, including code hidden in templates and generators. Separate generated output, tests and third-party libraries. Measure before and after for correctness, diagnostic quality, engineering effort, clean and incremental build time, warm CPU/GPU speed and package size. Report unavailable measurements explicitly. Avoid rewarding a smaller codebase that lost capabilities, hid complexity in the model or added fragile compiler dependencies.

## 8. Decide and hand over

Open `DECISION.md` with a single sentence naming the one architecture to fund next and the measured reason. State confidence, runner-up, the strongest contrary result, one measurable condition that would reverse the choice and whether production migration is justified.

1. Establish eligibility from source independence, complete integrated correctness, genuine transfer, edit safety, isolation and reproducibility. List every failure and unmeasured criterion explicitly. Report CPU eligibility and verified end-to-end GPU eligibility separately. Without real device evidence, any GPU-dependent preference is provisional. A correct refusal earns safety credit but leaves required functionality incomplete. An incorrect result accepted for publication blocks qualification of that version.
2. Compare eligible paths on total ownership, real verified edit time, model clarity, dashboard use, deployment and recurring CPU cost. Show how the recommendation changes for an interactive modeller, a repeated CPU batch and a GPU-heavy workload. Rank the candidates explicitly by the custom compiler work the team would own. Identify which can support a new helper, type or operator without editing the compiler. If you prefer a more complex route, quantify the benefit that justifies it. Measure the single-language benefit through actual maintained code and release steps. Apply the repository’s existing GPU weighting to the main recommendation and show GPU-heavy sensitivity separately. Give no weight to hiring supply.
3. If all paths remain incomplete, retain modelx/Cython in production and choose one bounded engineering investment using demonstrated coverage and the cost of closing its decisive gap. If hardware or a missing implementation could reverse the ranking, make that explicit. Keep official G1–G4 and nested ALM qualifications open wherever evidence is missing. Do not manufacture a weighted score.
4. Publish one comparison table with **all three candidates on every dimension**, measured values or explicit status, confidence (high, medium or low), short commentary, limiting uncertainty and a link to the raw evidence for every material claim. Show original backend, new backend, retention ratio and end-to-end time together. Include the timing crossover calculations and the few results that actually determined the preference.

From the repository root, support `bash devnotes/platform-study/end-to-end-trial/replay.sh all` with documented `preflight`, `verify`, `cpu`, `gpu`, `all` and `summarize` modes. Run every available stage, report partial completion explicitly and make `summarize` work offline from saved results. Include source and environment locks, diff, tests, independent references, sealed-change records, raw JSONL or CSV timings, checksums, logs, code-ownership inventory, comparison table, one-page memo and hardware replay instructions. Have an independent reviewer replay at least one source change and inspect the timing boundaries. Repair and rerun any material defect discovered in the review, preserving the original failure evidence.

The final handover must distinguish what actually ran, what compiled only, what failed and what remains unknown. End with the recommended architecture, the single most important unresolved risk and the exact command to reproduce the decision evidence.
