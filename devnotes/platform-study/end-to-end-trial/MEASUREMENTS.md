# What ran and what the clocks include

[Book rates](RATES.md) · [Raw JSONL](evidence/) · [Measurement driver](benchmark.py) · [Original worker driver](controls.py) · [Timing review](eval/README.md)

## Order and controls

The [freeze](FREEZE.md) allocated equal initial engineering time, excluding setup. The execution host clock placed setup and source audit at roughly 13:58–14:00 UTC, freeze at 14:00:30, then implementation up to 14:12:30. Independent teams used the same books and report contract. Builds, repairs, provisioning, reviewer work and serial correctness runs within each route overlapped one another. We did not establish control parity across all three before implementation began. Julia needed an SDK, package installation and precompilation. The initial separate Julia loop-build attempts omitted PILOT_DATA and the VA control hit a 240 s timeout. All nine worker/product controls subsequently ran and passed, including VA decisions. No original schedule was passed to an authoring route. [Initial attempts](evidence/checks.jsonl), [Julia build logs](evidence/julia-build-failure.jsonl), [retry](evidence/julia-retry.jsonl), [recheck](evidence/recheck.jsonl).

The [Python](py/README.md), [C#](cs/README.md) and [Julia](jl/README.md) logs distinguish initial implementation, repairs and later runs. Each model-only edit had a 45-minute ceiling. No team used the full allowance. The evaluator revealed a five-month lag and 1.75% fee, then a tiered charge after the first result. They were nonblind. File timestamps and log intervals are not timesheets. Exact staff time for design, optimization, repairs, waiting and measurement is unavailable. No labor-cost ranking follows.

CPU measurements began after the main correctness jobs finished. Original benchmark workers use the 0925d0bc code and schedules. The final pilot checker and 9786dece archive supply comparison rules. The authoring route keeps the PoC 3 stable-forms setting disabled. The original C++ worker and the separate matched control retain their own stable forms. Consequently ratios include arithmetic lowering differences in addition to scheduling. The [matched edit](matched.py) copies the original C++ generator into a private directory, grows only the premium history and inserts the guarded inline fee on the active return path. It exposes two more report fields. The [validated 22-column control](evidence/controls.jsonl) is new, never historical.

## Fresh builds

[One clean build through external checking per route](evidence/workflow.jsonl) used fresh model directories, installed dependencies and precomputed independent references. The measurement includes starting subprocesses, creating the report and launching the independent checker. It excludes downloads and oracle preparation. The RSS column is the build command's Linux wait4 peak, not concurrent machine memory. Build and verify can differ slightly from the total due to receipt handling.

| Route | Build and report, s | External check, s | Total, s | Max RSS, KiB | Important stage |
|---|---:|---:|---:|---:|---|
| C# | 12.229 | 0.182 | 12.412 | 280,640 | SDK build 4.60 s reported by MSBuild. CPU binding 0.544, analysis 0.235, generation 0.022 and emission 1.324 s |
| Python | 35.194 | 0.160 | 35.356 | 296,840 | Raw validation 0.172, scheduling 3.691, generation 0.084, compilation 4.313 and LTO link 25.429 s |
| Julia | 33.082 | 0.196 | 33.278 | 622,536 | Recursive report 13.606 s including 13.299 compiler seconds. CPU report 8.441 s including 8.329 compiler seconds |

[Workflow](workflow.py) includes the regular C# driver build and both managed images. That cold managed CPU image has the same SHA256 as the timed worker. The Python release check creates the worker first and also evaluates the recursive report. Its clean rebuild and the 20-pair binary have identical effective-source, schedule and header digests but different executable digests. The 35.356 s cold observation must not be added to the 20-pair throughput. Julia emits a fresh report and JITs per process. Its timing graph omits discrete writes and is a separate specialization. No direct C# versus Julia JIT-cost conclusion is possible.

## Warm loops

[Host](evidence/environment.log) was a shared EPYC 7763 Linux instance with five visible CPUs and four CPUs of quota. Timed workers inherited affinity 0–3. One and four worker cases used those same four permitted CPUs. We did not isolate one physical core for W1. Release C++ used GNU++17, O3, native ISA, automatic LTO, no fast math, OpenMP and default contraction. Managed workers used release JIT. Julia used -O3 with its normal floating-point semantics. No PGO retraining or memory-only C++ substitution. Compiler flags, process command, worker fields and load are in the receipts.

Each invocation used an untimed warmup, one measured pass including portfolio reduction, then external validation of the written output. The outer wall includes launch, warmup and writing. It excludes reading the output in the evaluator. C++ distributes work dynamically. C# and Julia candidates partition contiguous blocks and sum worker partials. The original Julia control permits its own horizon order. The book is always defined by cycling shipped rows, and candidates reset policy caches before each row. Neither the speed of a cached whole policy nor a recorded feed is counted.

[Python edit](evidence/timing-py.jsonl) used 20 fresh-process pairs per worker count, with both orderings balanced. Seed 4104, random initial order followed by rotations, worker order alternating by block. Compute the median of control seconds divided by candidate seconds. A paired percentile bootstrap uses 10,000 resamples of pairs with the same seed. It describes sample variability and cannot correct machine drift.

| Workers | Python median and range, s | Matched median and range, s | Paired median and 95% interval | Above 0.90 |
|---|---|---|---|---|
| 1 | 1.130 [1.051, 1.400] | 1.230 [1.091, 1.489] | 1.057 [1.012, 1.132] | 19/20 |
| 4 | 0.380 [0.312, 0.425] | 0.372 [0.291, 0.498] | 0.983 [0.939, 1.002] | 17/20 |

All 80 observations had one-minute host load above 1.0, so removing all disturbances leaves no sample. First versus second half paired medians were 1.083 versus 1.044 at W1 and 0.951 versus 0.988 at W4. Alternating pair orders gave 1.044 versus 1.096 and 0.986 versus 0.983. No data were dropped. CPU frequency, power, thermal and neighbor workload telemetry were unavailable. The 15-of-20 rule characterizes retention and is not a qualification gate.

The [C#](evidence/timing-cs.jsonl) and [Julia](evidence/timing-jl.jsonl) edited observations used one pair each at W1 and W4. Their new implementations are hybrids of a generated report loop and demand calls. These rows do not satisfy the five-rotation or 20-pair protocols. C# computes diagnostics even in timed mode and sums only requested continuous fields. Julia emits a separate timing method with the requested continuous roots. Compared to the original handover, this leaves several changes at once, including dispatch and bounds checks. No attribution to an individual runtime optimization is supported. First C# base runs overlapped a Julia namespace verification. The [original files](evidence/timing-cs-base.jsonl) and [separate repeat](evidence/timing-cs-recheck.jsonl) are both retained.

## Numerical policy

Policy-level FP64 checks require finite values, exact reference zeros and absolute error no greater than 1e-6 plus 1e-10 times the reference magnitude. Decisions and IDs are exact. [Precision controls](evidence/precision-control.jsonl) and [new release runs](evidence/precision-py.jsonl) use the final pilot threshold script, adding both VA consumers to the state set. FP32 CPU checks include shipped reports and timing totals, with integer states and double totals. The monetary helper has a double argument even in FP32 storage mode. Do not market this as a pure FP32 result.

Frozen ULSG failed on sg_pp at policy 2 month 731. State error as a fraction of that policy's maximum was 0.00482 against 0.001. Both cash-flow sum tests, monthly total tests and the discrete test passed. The [emitted diff](evidence/ulsg-fp32.diff) shows monthly-rate expressions computed as a power minus one where the pilot folded constants or used expm1/log1p. [Sensitivity script](stable.py) changed only the existing stable-forms switch in a fresh ULSG stage. [Results](evidence/precision-stable.jsonl) reduced the worst state error to 0.000129 and passed every test. That experiment changes multiple expression sites together. It is not a new qualified release or a change to the throughput evidence. Keep FP64 for ULSG.

## Standalone deployment

The [package test](deploy.py) packaged the checked 588,392-byte VA binary and inputs. The archive was 224,863 bytes, expanding to 2,642,633 bytes in 64.9 ms. Six host libraries including the loader and OpenMP runtime were mounted separately and are excluded from those sizes. No SDK, compiler or Python was mounted. After an [initial namespace failure](evidence/deploy.jsonl), the [retry](evidence/deploy-retry.jsonl) launched the namespace and ran the shipped report in 88.8 ms with 26,784 KiB peak RSS. Output digests matched. This includes execution and writing, so it only bounds startup. No equivalent native packages, long-running GC traces, retained-version measurements or VRAM readings were obtained.

## Repeated use and crossover

[Fresh Python rebuild and ten passes per configuration](evidence/reuse.jsonl) checked the executable before reuse. This rebuild took 41.163 s through verification. Each timed process did a warmup and ten repetitions, then wrote its totals for validation. Including process startup, warmup and writing, the measured build plus ten-run process cost 53.90 s at W1 and 45.29 s at W4. The table uses a narrower boundary to compare steady reuse after one checked report.

| Route | Workers | Warm seconds per use | Checked + 1, s | Checked + 10, s | Checked + 100, s |
|---|---:|---:|---:|---:|---:|
| Python | 1 | 1.149 | 42.31 | 52.60 | 156.06 |
| C# | 1 | 9.599 | 22.01 | 108.40 | 972.30 |
| Python | 4 | 0.374 | 41.56 | 44.92 | 78.58 |
| C# | 4 | 2.855 | 15.27 | 40.96 | 297.91 |

Python's first and ten-use entries add recorded loop times to checked wall time. The 100-use estimate uses the ten-run median. All C# entries extrapolate one measured warm pass with the [same managed image](evidence/timing-cs.jsonl) as the 12.412 s checked build. The estimates exclude further launches, JIT, warmup, I/O and checks. [Crossover calculation](crossover.py) divides the 28.751 s difference in initial cost by the per-use savings. Python first wins at **4 additional uses at W1 and 12 at W4**. Confidence is low given the single C# sample and cold-build variation. Julia has no comparable checked persistent specialization.

## Scale check

All [nine W4 scale observations](evidence/timing-scale.jsonl) passed the pilot's sum of per-policy tolerances. The stricter diagnostic that applies one tolerance to a portfolio total missed one entry for each of the original C++ and .NET VA controls. All other scale rows had zero misses. The timed files were hashed, then discarded. A [reconstruction from newly evaluated policies](evidence/cancellation.jsonl) predicts one miss for both workers at withdrawals month 212. The reference sum was 10,033.106445904 and both reconstructed totals were 10,033.106448826. The gap of 2.92e-6 exceeds 2.00e-6 but lies within the propagated 0.100001 allowance. Maximum policy error there was 6.72e-10. The reference gross and net agree, and changing the reference summation order moves that entry by less than 3e-10. The evidence points to repeated small policy differences. The original timed cell location cannot be independently recovered from its digest.

## Persistent VA dashboard

The [modelx session](dashboard.py) changed the rider rate from 1.25% to 1.35%, invalidating all cached net cash flows. Policy 6 month 2 moved from −1,731.350305 to −1,706.464113 and returned exactly on rollback. External checks covered the base series, every changed policy ID, 16,905 padded monthly cash flows and the drill-down. The [first run](evidence/dashboard.log) collided on a logging key after checking. The [rerun](evidence/dashboard.jsonl) separated the drill result and duration.

Loading took 426 ms, the first series 1.14 s, the edit and query 459 ms, the 23-policy recomputation 34.43 s, drill-down including policy switching 655 ms and rollback 12 ms. Repeating the changed cash-flow lookup took 5.57 microseconds. JSON serialization took 10.6 ms for 323,718 bytes. Peak RSS was 178,764 KiB. This was one recursive session. The separate concurrency probe did not exercise this entire workload. No comparable end-to-end C# or Julia dashboard measurement was obtained.
