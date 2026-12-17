# Lifecycle evidence

## Batch

Run in the PoC 7 directory after preparing and validating all portfolio sides. The compact CSV can also be regenerated offline. Each row points to its original JSONL line and SHA256, excluding the line terminator. Shipped checks run during development and may have competed with other builds. Use the timing pairs for performance work.

```bash
python -m unittest lifecycle_test
python lifecycle.py --builds evidence/lifecycle_builds.jsonl --out "$RUN/lifecycle.csv"
cmp lifecycle.csv "$RUN/lifecycle.csv"
python lifecycle.py --extract "$RUN" --builds "$RUN/lifecycle_builds.jsonl" --out "$RUN/lifecycle_full.csv"
python lifecycle.py --builds "$RUN/lifecycle_builds.jsonl" --timings "$RUN/screen-pairs.jsonl" --out "$RUN/lifecycle_screen.csv"
```

The published lifecycle.csv contains 72 shipped checks. All 12 compiled modelx build records and 12 native C++ build times are present. Child peak RSS is available for 60 checks. The remaining 12 compiled modelx checks report worker peak memory only. First-run clocks are present on 60 records and all three warm passes on 48. Blank cells preserve the difference between an unobserved phase and a measured zero.

For the six Python candidate revisions, compiled modelx builds took 501.15–1,013.34 seconds and the C++ driver reported 28.01–162.51 seconds for its build phase. The clocks cover different operations. Neither is an incremental edit timer. The ranges are the minima and maxima of total_build_s and native_build_s respectively across rows with route P and side F. They describe the development host under concurrent builds and do not support a speed ranking.

The extraction pass verifies the compiled Python artifact inventory and writes build measurements from the matching scratch trees. Keep the compact file for regeneration without native binaries. Each build record retains the relative scratch origin, source digest and compiled identity. The build record is adjacent to the compiled modules and outside their original signed-off inventory. A hash recorded at extraction cannot attest to earlier build-log custody.

The timing option accepts one complete or partial pairs log, including a confirmation file. It rejects duplicate block keys, altered grid columns and unverified artifacts. Each invocation gets its own row. Never pool the observations across builds, phases, workloads or worker counts. Rejected attempts remain in timing-attempts.jsonl. This export cannot promote a result.

| Field group | Interpretation |
|---|---|
| Native build | C++ generator, compiler and link times are the driver's measurements. No allowance is added for source capture or plan construction outside that driver. |
| Compiled modelx | Read, export, copy, mx2cy and gather times overlap. Use total_build_s for the recorded build total. A changed revision compiled from scratch is a fresh build. |
| Invocation | Parent wall includes the measurement wrapper. Child wall includes launch and output inside the worker. Parent validation after exit is excluded. |
| First result | first_run_s is the reported warmup, first run, or C# full report Run timer. JIT included in Julia warmup is listed separately where recorded. Other compilation, startup and I/O can overlap. Do not recover missing phases by subtracting unrelated timers. |
| Memory | child_peak_kib uses Linux child high-water RSS. worker_peak_mb and peak_rss_build_mb retain the worker's units and process boundaries. These values cannot be added to estimate simultaneous process-pool memory. |
| Workers | Reported thread or worker count and distinct worker PIDs are recorded separately. Empty fields mean unavailable. |
| Warm execution | Three passes must share the verified output and worker identity. The first, best and median times remain separate. |

## Resident VA sessions

Use the same exported RUN and Python environment as replay.sh. The VA gold files and C# driver must exist. Reserve an idle Linux host. The client shares the batch benchmark lock. A new path is required for every trial so failed attempts survive.

```bash
source runtime.sh
export POC5_JULIA_SCRATCH="$RUN/stages"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python lifecycle_resident.py run "$RUN/lifecycle_resident.jsonl" --economic > "$RUN/lifecycle_summary.json"
python lifecycle_resident.py summarize "$RUN/lifecycle_resident.jsonl" --economic > "$RUN/lifecycle_replay.json"
cmp "$RUN/lifecycle_summary.json" "$RUN/lifecycle_replay.json"
```

For a diagnostic subset add the same options to both commands, for example `--routes P --sessions 1`. The default rotates route order across five fresh sessions per route. Each session starts with the VA two-month expense edit and checks 1,000 cached local responses. Each route then receives 20 distinct assumptions, 20 distinct helper rates and 20 distinct lag edits. A lag change occurs with the just-edited helper active. The client checks the complete point 6 series after every edit type and the entire 23-policy by 735-month net cash-flow dashboard after each lag edit. It exercises invalid input, unchanged revision after rejection and restoration of the original lag and fee.

A separate calculation starts with the raw VA baseline. The delayed premium surcharge uses the active indicator at the destination month. Changed assumptions use the unadjusted raw interpreter and a separate surcharge ledger. Baseline, amount and override checks guard the ledger. Checks include exact zeros, finite values, shape, ordered integer IDs and per-entry tolerance. A dashboard counts only the requested cash-flow series. It cannot certify the full batch field set.

Cold starts run from process launch through the first parsed local reply, including C# driver construction and Julia staging. Request timers include JSON transfer and parsing. The dashboard starts before the lag command, including that response, client checking and logging, and ends at the parsed portfolio. Cache evidence uses modelx memo counts and retained cells or the native workers' cumulative hit and miss counts. Memory samples use the largest visible process VmHWM after a response. A child that exits between samples can be missed. The client records every duration, median and p95. The additional interval resamples session medians 10,000 times with the frozen seed. It describes the median of those medians.

With `--economic`, each session also applies a source helper change before 1, 10 and 100 requests using distinct fee assumptions. The observed total includes submission of that edit and all local point 6 month 2 answers, including intervening client checks and trace writes. The session remains resident. Restores between groups are measured separately. These are assumption changes on one book. They cannot establish a changed-book or optimized-worker crossover.

The clients reuse PoC 6 live modelx, instrumented Roslyn recursion and the Julia resident adapter at -O0. These clients have distinct build and revision boundaries from the batch candidates. They provide no timing for a resident edit through an optimized full report. Never substitute their dashboard latency for that missing observation or award the interactive score from these diagnostics.
