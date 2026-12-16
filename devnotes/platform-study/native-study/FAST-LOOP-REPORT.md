# C# and Julia month-loop follow-up

## Result

Keep the original handover’s C# and Julia loop backends as the production performance reference. They have a compact steady-state month body, read current values directly and reuse bounded history. The native Cell engines pass the published reference checks, but the tested VA implementations miss both the loop and recursive throughput targets. These results do not settle the platform choice.

| VA, 256 policies, one worker | C# | Julia |
|---|---:|---:|
| Original handover loop | 2,930 | 6,906 |
| Original C# caching and scalar-history patch | 3,394 | |
| Ordered native Cell loop | 744 | 957 |
| Native recursive Cells | 1,073 | 145 |

Rates are best warm FP64 policies per second across three passes on the same AMD EPYC 9V74 cloud instance. The runs used the shipped rows repeated to 256 policies, identical output quantities, one worker and one benchmark process at a time. The machine had a two-CPU quota. The earlier baseline runs and the new runs were separate sessions on that instance. [Ordered VA raw runs](loop-results/native-ordered-va-256.jsonl) · [C# baseline and optimisation](loop-results/cs-ablation-256.jsonl) · [Julia VA baseline](loop-results/julia-final-va-256.jsonl)

The original timing book contains 6,647 policies. On that book the native C# recursive engine ran at 1,015 policies/s, versus 1,398 for the handover’s recursive C# driver with its published dynamic PGO configuration. The native Julia recursive engine ran at 152 policies/s, versus 1,226 for the original driver. The Julia rerun used the same arrays and expected totals. Its input adapter filled nine declared reference fields absent from the shipped metadata after checking that none were read by the pinned formula source. All four runs passed the original timing-book checker. [Timing-book raw runs](loop-results/va-recursive-timing.jsonl)

## Reuse the production loop

The original scripts accept a typed, ordered schedule. The schedules already contain the specialised formula bodies, temporal delays, history depths and quantities. A new formula whose dependencies change still needs to update that structure. The narrow integration point is the native front end before emission. Roslyn can provide resolved Cell calls and return types. Julia can provide parsed methods and typed expressions. The backend can keep its existing invariant layout, scalar reads, bounded history, steady-state loop and GPU launch path. Use the existing prepared books and checkers to compare changes to the backend itself.

This checkpoint adds two opt-in changes to the original drivers while retaining their generated actuarial calculations. C# runs a checked startup and tail around the existing guard-free timing-book month body. Julia uses the result tuple’s known size when reducing each steady-state month. Julia also exposes an in-memory entry point that loads a handover-generated module through `include_string` and accepts a native expression transformation. The file-based path still provides a reusable generated-source cache. This entry point consumes the original schedule and does not yet lower arbitrary live Cell edits to it.

| Handover VA, 256 policies, one worker | Baseline policies/s | Changed policies/s | Difference |
|---|---:|---:|---:|
| C# split the guarded and steady-state phases | 3,035 | 2,917 | −3.9% |
| Julia specialised the reduction on the result tuple length | 7,147 | 8,173 | +14.4% |

Each pair passed the original reference check and produced bit-identical totals within the pair. Both changes remain opt-in. The existing C# caching and scalar-history patch still has the stronger positive evidence on this book. The Julia in-memory build separately passed all 110,880 MYGA shipped references. [Controlled driver A/B runs](loop-results/handover-driver-va-256.jsonl) · [MYGA in-memory run](loop-results/handover-julia-inmemory.jsonl)

```sh
python bench_loops.py --book 256 --workers 1 --model va \
  --pilot cs --pilot cs-tuned --pilot julia --pilot julia-tuned \
  --out build/handover-driver-comparison
PILOT_IN_MEMORY=1 python study.py pilot --platform julia --model myga --book shipped \
  --out build/handover-julia-inmemory
```

## Native compiler findings

- The ordered C# compiler resolves Cell invocations through the Roslyn semantic model and substitutes direct reads when the producer’s key and execution order are proved. VA resolved 371 direct reads across 134 of 152 ordered instances. Zero- and one-month state use scalar fields. Larger histories use bounded typed buffers. Domain validity, guarded paths and unsupported dynamic calls still require state checks or ordinary formula calls. VA took 4.23 s for temporal scheduling, 0.13 s for code generation and 1.08 s for Roslyn emit. First-projection JIT took 0.11 s.
- Julia transforms native expressions and emits ordered month methods in memory. It uses typed history banks and leaves the existing Julia math functions in the CPU formulas. VA took 36.55 s for schedule construction, of which 33.62 s was compilation in dependency discovery. Month generation and module loading took 4.39 s, then cold projection JIT took 9.09 s. The observed compile cost therefore sits mostly in compiling the discovery evaluation. The original Julia loop avoids this phase by consuming an existing ordered schedule.
- Both prototypes discover some keyed and temporal dependencies by exercising calibration policies and compile a reusable union of the observed paths. The scheduled representation has 152 instances on VA and carries no portfolio-sized execution trace. A newly active cyclic dependency outside that union can fail at runtime. Complete control-flow coverage and automatic live-model integration with the original emitters remain open.
- Both add a typed recursive cache for single-month Cells. C# VA benefited overall from direct native calls versus the earlier interactive dispatch path. Its dense-cache variant did not beat the immediately preceding ring-cache sample on the 256-policy book. Julia still has a large recursive throughput gap. The checked output and recursion target should travel together in future comparisons. `--require-recursive-parity` makes a missing comparison or slower warm run fail the benchmark command.

The earlier follow-up contains product accounting checks, production artefact tests, lifecycle measurements, and FP32/FP64 device-host checks. Offline PTX and host execution are separate from physical GPU execution. This environment has no NVIDIA device. [Prior native lifecycle, device and profiling evidence](LOOP-REPORT.md) · [Reproduction commands](README.md)
