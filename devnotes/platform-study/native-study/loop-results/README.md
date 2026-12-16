# Benchmark and validation records

- `handover-reproduction-256.jsonl` and `handover-reproduction-256.json` record the original C# and Julia loops compiled through both compilation routes on all three products. The check file confirms bit-identical totals for each pair.

- `native-ordered-va-256.jsonl` captures controlled one-worker VA runs of the ordered and typed-recursive Cell engines, including all warm repetitions.
- `va-recursive-timing.jsonl` records the one-worker VA timing-book comparison with the original recursive drivers. The original C# route uses its published dynamic PGO configuration.
- `julia-final-va-256.jsonl` records the original Julia loop baseline and the preceding Julia prototype runs on the same book.
- `handover-driver-va-256.jsonl` and `handover-driver-environment.json` archive the superseded driver experiments. The reproduction uses the original loop drivers.
- `handover-julia-inmemory.jsonl` records the original Julia handover backend compiled in memory and checked against the MYGA shipped reference.

- `environment.json` identifies the machine, CPU affinity and quota for the serial CPU comparison.
- `cs-ablation-256.jsonl` captures the first C# CPU comparison. It includes the earlier broad retimed warm-up, the direct loop, recursive and replay controls, and the original C#, C++, and Codon backends. The two C# pilot optimisation controls are `cs-hoist` and `cs-speed`.
- `rust-256.jsonl` captures the original Rust CPU loop, with profile-guided optimisation disabled as in its default configuration.
- `cs-scalar-history-ablation.log` captures the rejected shallow-history configuration. It is an exploratory shipped-book check, so its throughput should be used only to diagnose the collision regression.
- `ptx-build-f64.jsonl`, `ptx-build-f32.jsonl` and `ptx-images.jsonl` capture successful offline sm_86 code generation and the exact code sizes and hashes. Multiple compiler checks overlapped while verifying these images, so the recorded compilation times are diagnostic. These files contain no CUDA execution samples.

The journals retain the runtime JSON fields and elapsed measurements. Working-directory path prefixes have been removed from the copies in Git. Benchmark binaries and generated result arrays can be recreated with the commands in the [study README](../README.md).

- `julia-interim-256.jsonl` captures each completed Julia native and pilot CPU run before the matrix was stopped at the VA checkpoint.
- `cs-checkpoint-va-256.jsonl` captures the later C# VA run with historical-producer warm-up and direct accumulation into portfolio totals.
- `cs-checkpoint-va-artefact.jsonl` captures the C# VA assembly build and verified execution in a fresh process.
- `cs-myga-host-precision.log` captures the earlier C# MYGA device-host precision check.

The final validation journals capture native shipping and accounting checks, changes to assumptions and formulas, fresh-process artefacts, and the original discrete and FP32 device-host checks. `va-final-ptx-build.jsonl` and `va-final-ptx-images.jsonl` capture the offline VA recompilation after the formula change. `cs-profile-va.log` and `cs-profile-va-aggregate.json` retain the managed VA sampler report and the aggregate weights used in the assessment. `rust-input-parity.json` records the field-level comparison of Rust's native data preparation with the frozen books.
