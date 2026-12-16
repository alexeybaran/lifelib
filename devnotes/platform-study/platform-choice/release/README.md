# Native MYGA release workers

These workers start from the [C# methods](../../native-performance-recovery/cs/models/myga.cs) and [Julia cells](../../native-study/julia/models/myga.jl). The transfer revision adds a typed fee helper in each language, called from the active expense branch. A language's two modes consume the same native revision. Python stages files, runs processes and verifies the reports. It never translates a formula.

## Results on AMD EPYC 9V74

The comparison uses two fresh process pairs per row, one in each order. Throughput is 11,200 divided by the median of the two process minima. Recovery is native throughput divided by the matched handover throughput. The range shows both paired ratios. The target is 90% in every row.

| Platform | Mode | Workers | Handover/s | Native/s | Recovery | Pair range |
|---|---|---:|---:|---:|---:|---:|
| C# | Loop | 1 | 9,786 | 12,740 | 130.2% | 129.4%–130.9% |
| C# | Loop | 4 | 37,701 | 48,951 | 129.8% | 127.1%–132.8% |
| C# | Recursive | 1 | 3,059 | 4,007 | 131.0% | 125.6%–136.6% |
| C# | Recursive | 4 | 10,641 | 14,016 | 131.7% | 125.2%–138.4% |
| Julia | Loop | 1 | 15,491 | 22,809 | 147.2% | 147.1%–147.4% |
| Julia | Loop | 4 | 58,430 | 72,744 | 124.5% | 115.5%–136.4% |
| Julia | Recursive | 1 | 2,772 | 3,080 | 111.1% | 110.4%–111.8% |
| Julia | Recursive | 4 | 9,529 | 10,760 | 112.9% | 108.6%–117.7% |

All 20 positive native reports passed across base, transfer, both dependency orders and the lagged edit. Each covers 110,880 FP64 values, 76,230 exact discrete values, 14 policy IDs and 14 error flags. The four combined-cycle attempts were refused. All 32 timed outputs passed the aggregate checks with zero strict errors. See the [shipped checks](evidence/checks.json), [source edits](evidence/edits.jsonl), [process timings](evidence/pairs.jsonl) and [worker audit](evidence/audit.json).

The [initial C# recursive runs](evidence/initial-cs-recursive.jsonl) showed a four-worker pair as low as 86.2%. [Power caching and forwarding calls](evidence/power-cs-recursive.jsonl) alone still left one at 80.1%. The final generator uses the planner's direct-read information for 58 single-month caches and retains 36 toolkit caches in the 16-column worker. The final C# recursion measurements use fresh controls. The loop assembly was byte-identical across those revisions and the Julia sources were unchanged, so their original measurements stand.

This is a warm CPU screen for MYGA transfer. Two pairs expose order sensitivity but give limited evidence about run-to-run variance. The measurements do not establish cold latency, VA or ULSG performance, GPU execution speed or production safety. The pinned Julia loop control emits world-age warnings on Julia 1.13.4. Its reports passed on this runtime.

## What runs

* C# keeps the Roslyn binder, typed key specialization, dependency checks and schedule from PoC 5. [Fast.cs](Fast.cs) generates calls to the toolkit's MemoF, MemoL and MemoF2 caches with a per-policy reset. For a method whose only key is the month, the planner can prove that every read is current. In that case the recursive method retains just the most recent month and result. Any other requested month recomputes on demand. Historical dependencies keep their full caches. The loop passes same-month values as typed arguments and retains arrays for historical reads. The .NET JIT can inline the steps without a separate exception region per formula. Each floating power site gets the handover's R.PowM cache for positive bases and finite exponents. Other cases call Math.Pow.
* Julia converts the existing native definitions to the toolkit's [space and model macros](fast.jl) for demand evaluation. PilotCore chooses the cache layout, pools items and inlines trivial nonrecursive cells at its built-in limit of two. The existing Julia scheduler emits inline steps with current values as arguments and typed rings for history. Each worker caches the last power arguments per site, preserving native arithmetic.
* Both run dependency checks before either mode. The [release changes](release.patch) apply only to a fresh scratch copy of the earlier study so its checked implementation and historical measurements remain reproducible. The release workers support this MYGA subset. They reject unsupported plans such as delayed schedules. A failure during speculative work aborts the release pass. Use the original checked path for models that require deferred exceptions.

## Reproduce

Use the [PoC 6 environment](../README.md#replay) with a full lifelib history, Python 3.12, NumPy, jq, .NET SDK 10.0.405, Julia 1.13.4 and a local checkout of [modelx-benchmark-toolkit](https://github.com/alexeybaran/modelx-benchmark-toolkit) containing the [pinned objects](../../native-performance-recovery/pins.env). Julia needs its pinned packages in the depot or registry access on first use. Run on an idle Linux host. Replace the CPU list with four available cores.

```bash
# From platform-choice
export KIT=/absolute/path/to/modelx-benchmark-toolkit
export RUN=$(mktemp -d)
./replay.sh reference
export GOLD="$RUN/gold"
taskset -c 0-3 ./release/replay.sh
```

The runner prints its fresh scratch path. To repeat only the offline analysis, run `python release/report.py`. The report checks for missing cells, unbalanced orders, invalid measurements and strict aggregate errors and exits nonzero below the 90% floor. Set an even `PAIRS` value to collect more pairs.

## Comparison

[control.py](control.py) extracts the pinned CPU handover and the original tuned recursive drivers. It adds the transfer charge directly inside the existing active branch of each control. Only the controls use the old prepared schedule or toolkit model bodies. [stage.py](stage.py) extracts only runtime files and Julia project metadata from the toolkit for the candidates. It stages the native planners separately. This separation is by build inputs, without a filesystem access audit.

Each cell projects 11,200 cyclic policies with 16 FP64 quantities over 495 padded months. Both sides use one warm-up and three measured passes in each fresh process. The comparison uses the best warm pass as in the handover. The recursive controls publish only that minimum. Initialization, compilation and file writes are outside the clock. Each side performs its own policy evaluation and worker reduction. C# uses server GC, tiered PGO and quick JIT for loops disabled. Julia uses -O3. All workers run on the same CPU set.

[bench.py](bench.py) verifies the shipped reports and every timed aggregate against the independent PoC 6 reference. [audit.py](audit.py) rechecks the timing files, matches the C# assembly and compares the Julia benchmark code, edits and input manifests to separate 16-column checks. Julia comparisons strip only temporary directories from macro line comments. [edits.py](edits.py) tests both dependency orders, a guarded three-month lag and rejection of the combined cycle. The full native reports include IDs, flags and discrete decisions. The original recursive controls expose continuous values only.
