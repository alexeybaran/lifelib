# Julia prepared CPU edit bridge

This bridge starts from the original fast FP64 Julia worker at `0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c`. It reuses the original emitter, input layout, runtime, month methods, worker allocation, and reduction. It derives the changed expense formula and premium history from editable native Julia. The prepared schedule still supplies the rest of the projection. These runs measure a fast-code-first edit bridge. Full Julia source-derived scheduling and recursive recovery are separate open work.

```bash
export POC5_HOME=/workspace/scratch/poc5/run
export STUDY_JULIA=/workspace/scratch/poc5/sdk/julia/bin/julia
export JULIA_DEPOT_PATH=/workspace/scratch/poc5/julia-depot:
study="$PWD/devnotes/platform-study"
bridge="$study/native-performance-recovery/fast/jl/replay.sh"
raw="$study/round2/va-inputs"
out=/workspace/scratch/poc5/fast-julia-example

bash "$bridge" build amount2-2 "$out/artifact/amount2" 22
bash "$bridge" run "$out/artifact/amount2" shipped 1 "$raw" "$out/report/amount2"

export PILOT_REPS=1 PILOT_CPU_SORT=0
bash "$bridge" build matched-amount2-2 "$out/artifact/manual" 22
bash "$bridge" run "$out/artifact/manual" 6647 1 "$raw" "$out/timing/manual"
bash "$bridge" run "$out/artifact/amount2" 6647 1 "$raw" "$out/timing/amount2"
```

The same `build` and `run` commands accept `base-2` and `new1-2`. Select 20 or 22 report columns at build time. The `run` command expects the raw book directory containing `data.json` and `data/`. It verifies the staged source, plan and generated code against the build manifest, then names their digests and each output digest in its receipt. A shipped report contains the four evaluator files. A timing report writes a totals matrix using the original warmup and synchronized timed worker pass. With multiple workers, `PILOT_CPU_SORT=0` preserves cyclic dispatch order.

The default SDK arguments are `--startup-file=no -t W -O3` and the emitter defaults to `PILOT_GEN_INLINE=all` as at the pinned revision. `PILOT_GEN_INLINE=auto` is available for a separate compiler diagnostic. The bridge checks the emitter, driver, runtime, package manifest and original plan against their pinned digests. `POC5_LOOP_BACKEND` and `POC5_MATCHED_SCHEDULE` can point at equivalent staged locations. PoC 5 `controls` stages the original and the independent manually edited schedules.

## Making and checking an edit

Copy `models/amount2.jl`, change the Float64 fee helper, the lag expression or the existing lower-bound guard, and set `POC5_JULIA_FEE_SOURCE` to that file when building. The binder reads the ordinary native method declarations with `Meta.parseall`. It supports one typed amount helper and one guarded call. Its proof requires an integer month lag, a lazy lower bound at least as large as the lag and a zero false branch. Other authored expressions in the native amount helper are compiled by Julia.

The producer and consumer both execute with delay 10 in the prepared schedule. The derived elapsed distance is therefore the source lag. The original two-slot premium ring covers depth 1. Amount2 requires depth 2 and a four-slot ring. New1 requires depth 5 and an eight-slot ring. The original emitter assigns every ring's layout. The single lowered read calls the inlined FP64 `h_premiums` accessor at the proved month. It performs a direct packed history-array read. The surrounding native multiplication and lazy guard stay in Julia, and the expense edit is inserted inside the prepared active branch. The existing net cash flow consumer reads the resulting expense Cell without a second edit.

The build directory keeps the active native edit, lowered expression, generated worker, plan and build manifest. Check a structural edit by comparing the `source_derived_edit` object in `layout-plan.json` and the lowered expression. Compare complete reports with the independent evaluator. A fee-only rate edit changes the generated source and keeps the storage plan. A lag edit changes both.

Use `run-pair ARTIFACT WORKERS RAW1 OUT1 RAW2 OUT2` to validate two compatible books through one loaded method table in the same process. Both reports include the original padded months and reuse the native compilation. Both books must carry the pinned data shapes, types and scalar references. The runner compares their schema and reference metadata before loading policy data. It accepts changed array contents within that contract.

## Initial observations

The recreated, unedited 20-column worker was byte-identical to native Julia emitted by the original CLI. The original CLI evaluated 256 policies on one worker in 0.05417 warm seconds after a 61.08-second first pass. The independent totals check found zero strict errors. [Source identity](evidence/base-20-source-identity.log) [Original run](evidence/original-base-20-256-w1.json) [Totals check](evidence/original-base-20-256-w1.oracle.json)

The stock 22-column Julia amount2 bridge and the manually edited Julia control both passed the 6,647-policy W1 totals check with zero strict errors and the same output digest. The observed warm passes took 3.5026 and 6.1013 seconds respectively. The timing window included other build and verification processes, and compiler and host load differed between the two fresh processes. This is an exploratory observation. [Bridge run](evidence/series-w1-amount2-2.json) [Manual run](evidence/series-w1-matched-amount2-2.json) [Bridge totals check](evidence/series-w1-amount2-2.oracle.json) [Manual totals check](evidence/series-w1-matched-amount2-2.oracle.json)

A changed helper rate of 2.5% retained the amount2 layout-plan digest and changed the generated worker digest. An expense guard starting at month 1 with a lag of 2 was refused during binding. [Rate revision](evidence/rate-only.build.json) [Rate edit check](evidence/rate-only.proof.txt) [Unsafe edit refusal](evidence/unsafe-guard.stderr.txt)

## Prepared-equivalent emission

```bash
POC5_JULIA_LOWERING=prepared-equivalent bash "$bridge" build amount2-2 "$out/artifact/equivalent" 22
cmp "$out/artifact/equivalent/model_f64.jl" "$out/artifact/manual/model_f64.jl"
```

This optional lowering accepts the canonical typed helper when its body is a single finite Float64 literal multiplied by its argument. It expands that expression, the proved lazy guard and the dated read into the original emitter's existing operations. The amount2 worker was byte-identical to the independently hand-edited Julia control. The default native helper route differed from that control only in the expense method and its helper declaration. The native route supports ordinary Julia code in the helper within the recognized dated-call shape. [Prepared-equivalent build](evidence/equivalent-amount2-2.build.json) [Worker identity](evidence/amount2-source-identity.log) [Native-helper region](evidence/amount2-native-helper-region.diff)

The month 74 trace for policy ID 4 reads the month 72 premium of 19,324.641075617787. Expenses rise by 386.4928215123558 and net cash flow falls by 386.4928215123554. [Trace](evidence/amount2-policy4-trace.json)

The same prepared-equivalent generation produced a byte-identical Julia worker for new1 against the independent lag-5 prepared control. The independent manual new1 schedule is reproduced by the jq command in the C# controls note. To build the Julia comparator, supply it as `POC5_MATCHED_SCHEDULE` and select `matched-new1-2`. The bridge itself read the pinned unedited schedule and the canonical `models/new1.jl`. [Worker identity](evidence/new1-source-identity.log) [Prepared-equivalent build](evidence/equivalent-new1-2.build.json) [Independent manual control recipe](../cs/evidence/matched-control.md)

The independent reviewer checked new1 on the shipped and perturbed data through the same loaded Julia module. Each passed all 371,910 continuous and 371,910 discrete comparisons. The first projection took 98.69 seconds including native compilation in that run. Reusing the loaded worker on the perturbed book took 0.03756 seconds. [Same-process receipts](evidence/new1-same-worker.jsonl)

One fresh-process W1 amount2 pair ran serially through the shared timing lock, bridge first and manual prepared Julia second. At 6,647 policies and 22 columns, the warm passes were 1.43654 seconds and 1.40799 seconds respectively. The bridge retained 98.01% of the manual comparator's throughput in this observation. Both aggregates were byte-identical and passed strict validation. This is a single-pair estimate. [Locked pair with raw timings and host observations](evidence/locked-amount2-w1-pair.json)
