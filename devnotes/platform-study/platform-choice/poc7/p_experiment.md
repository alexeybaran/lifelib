# Python CPU loop experiments

These are development comparisons against a freshly built editable Python baseline. The handover controls, primary builds and qualification records remain unchanged. The script creates an isolated directory under RUN and takes the campaign lock before it stages or builds anything. Reserve an idle machine even for the separate compiled probe.

## Run

Use the PoC 7 README environment, activate the Python environment, set RUN and complete both modes of the specified P cases. Run from platform-choice/poc7.

```bash
python -m unittest p_experiment_test
python p_experiment.py --case myga-base --variant counters --blocks 0
python p_experiment.py --variant counters --variant memo --variant short --variant both
python p_experiment.py --variant checked --variant contiguous --variant checked-contiguous --variant combined
python p_experiment.py --variant inline-auto --variant no-lto
```

With no case filter, the six base and edited revisions run. The default worker counts are 1 and 4. To run the original size, use an eight-CPU host and specify only the three base cases with `--workers 8`. Each command prints its own output directory and retains the staged source, compiled images, diffs, invocation logs and raw data. A partial failure leaves its attempt and stops the run. An even `--blocks` count controls paired screening. Zero restricts the run to shipped validation and optional profiling.

## Experiments

| Register | Switch | Hypothesis and implementation |
|---|---|---|
| Math reuse | memo | Repeated arguments justify storing the last FP64 value and flags for each emitted pow, expm1 or log1p site. Record the hit rate before attributing a speed difference. |
| Short histories | short | For constant age at equal delay, rotating up to three values may reduce indexed reads. Other reads retain the checked ring. |
| Interaction | both | Use memo and short together to expose competition for registers or instruction space. |
| Measurement | counters | Count exact-key hits and misses per site, function and operation during one W1 shipped warmup. This instrumented binary never enters a timed pair. |
| Interior schedule | checked | Disable the interior MonthG path. On an already checked-only shape both paths are identical by construction. See the monthg field in builds.jsonl. |
| Report layout | contiguous | Make fields adjacent within each worker month. Invert that layout inside the timed reduction in the original worker order. Delayed fields keep their own month. |
| Interaction | checked-contiguous | Test the report layout without the interior schedule. |
| Interaction | combined | Combine contiguous fields, exact-key reuse and short histories. |
| Inlining | inline-auto | Let GCC decide whether to inline. Inspect pilot_bytes alongside elapsed time. |
| Deployment | no-lto | Remove link-time optimization while retaining native code, optimization level and floating-point settings. |

The active emitter in gpu-pilot/backends/cpp/gen.py already has cached pure functions, rings and a size-limited interior path. Its FP64 math operations directly call the runtime. The archived results-laptop/followup/item1-cpp-caching comparison identified two additional transforms. The script applies its generator patch only to a staged copy from the verified P schedule. It removes the speculative classifier and retains exact runtime argument matching at the original call sites. This avoids inferring whether an expression behind a guard is safe to evaluate at policy initialization. The bitwise comparison distinguishes signed zero. A cached error is merged into existing flags on each use. Cache validity and history scalar storage are reset before policy code runs. On the first month a short read before the start still reaches the history check. The independent small compiled probe exercises these invariants and the delayed fallback.

## Interpretation

Inspect builds.jsonl for original and generated identities, plan digests, code size, settings, per-site counters, cold build phases, compiler resource usage and shipped results. The extra team-size check applies to every variant including the experimental baseline. When the measured variant changes the FP64 bits, a worker count, a discrete value or a flag, the comparison fails. Each binary is validated on the shipped book before any timing. The timed path repeats the original cyclic policy order with fixed static scheduling, one complete warmup and three measured projections. It verifies all passes and rechecks the totals against the independent aggregate. No pass from the profile build is used for speed.

Pairs are in pairs.jsonl. A is the same editable baseline in each comparison and B is the named variant. The block order alternates AB and BA. Within each block the workload order is shuffled from the registered seed. Summary ratios are minimum elapsed A divided by minimum elapsed B for each pair. A ratio above one favors B. Summary intervals resample complete pairs with the registered percentile procedure. The screen does not decide eligibility. Inspect tail behavior, build cost, code size and regressions across products and workers before selecting a candidate for a fresh full verification and confirmation. A no-op switch is never evidence of a speedup.

No business formula or support input changes. The responsible engine rules are math generation and error propagation, history lowering and bounds, interior dispatch, worker layout and deterministic reduction. Count maintained staged transforms and their imported generator code if promoted. The experimental diffs alone do not establish net savings or a production engine count.

## MYGA shipped observations

The three records in p_experiment_shipped.jsonl cover the editable baseline, the instrumented memo and short-history build, and the uninstrumented combined build. Each matched all 110,880 continuous entries exactly. The source schedule digest and output digest match the primary P CPU record in evidence/runs.jsonl. The instrumented version emitted 11 scalar reads among 15 history sites. Eight power sites recorded 35,044 hits and 2,175 misses during the first shipped projection. The mva_rate power saw zero hits in 871 calls. This merits testing a selective cache once the pattern is verified on additional books. The combined executable grew from 322,032 to 338,744 bytes. There is no paired timing or speed claim in this extract.

Reproduce the build and export its small receipts with these commands, setting OUT to the scratch directory printed by the first command. Toolchain and path changes can alter binary hashes.

```bash
python p_experiment.py --case myga-base --variant counters --variant combined --blocks 0
python -c 'from pathlib import Path; import sys, p_experiment as p; p.export_checks(Path(sys.argv[1])/"builds.jsonl", Path(sys.argv[1])/"shipped.jsonl")' "$OUT"
```
