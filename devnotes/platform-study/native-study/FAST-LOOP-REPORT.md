# Reproducing the handover loops in C# and Julia

## Result

The reproduction uses the original handover schedules, formula emitters, CPU drivers and reference books. The C# route calls the original `Gen.Emit`, parses its source with Roslyn, and emits a managed assembly in memory. The runner saves that assembly for execution in a fresh process with the handover’s runtime configuration. Julia loads the original emitter’s source directly with `include_string` and uses the existing Julia loop driver. The handover calculation and reduction code is unchanged in both routes.

```sh
python bench_loops.py --book 256 --workers 1 --reps 3 \
  --pilot cs --pilot cs-roslyn --pilot julia --pilot julia-memory \
  --out build/handover-reproduction
```

| Product | C# handover | C# Roslyn | Julia handover | Julia in memory |
|---|---:|---:|---:|---:|
| MYGA | 7,819 | 6,814 | 14,326 | 16,525 |
| VA | 2,816 | 3,035 | 7,329 | 6,677 |
| ULSG | 7,793 | 8,394 | 14,976 | 14,833 |

Rates are best warm FP64 policies per second across three serial passes on the same machine, with 256 policies and one worker. All six pairs returned bit-identical totals and passed the published reference checks. The compilation routes landed within 16% of their paired script runs. These short passes establish the speed range of the original loops. They give no evidence of an optimisation gain. Roslyn compiled the generated program and the original driver in 1.36–1.51 s, separate from generating the source and running the new assembly. Julia’s in-memory generation and loading cost is separate from the first projection’s JIT. [Raw runs](loop-results/handover-reproduction-256.jsonl) · [Paired checks](loop-results/handover-reproduction-256.json)

The separate native Cell engines are an authoring and lifecycle experiment. Their checked VA implementations missed the original loop and recursive throughput targets. These results do not settle the platform choice.

| VA, 256 policies, one worker | C# | Julia |
|---|---:|---:|
| Original handover loop | 2,930 | 6,906 |
| Original C# caching and scalar-history patch | 3,394 | |
| Ordered native Cell loop | 744 | 957 |
| Native recursive Cells | 1,073 | 145 |

Rates are best warm FP64 policies per second across three passes on the same AMD EPYC 9V74 cloud instance. The runs used the shipped rows repeated to 256 policies, identical output quantities, one worker and one benchmark process at a time. The machine had a two-CPU quota. The earlier baseline runs and the new runs were separate sessions on that instance. [Ordered VA raw runs](loop-results/native-ordered-va-256.jsonl) · [C# baseline and optimisation](loop-results/cs-ablation-256.jsonl) · [Julia VA baseline](loop-results/julia-final-va-256.jsonl)

The original timing book contains 6,647 policies. On that book the native C# recursive engine ran at 1,015 policies/s in the initial run and 1,090 with tiered compilation, dynamic PGO and server GC enabled. The original C# driver ran at 1,398 with those settings. The native Julia recursive engine ran at 152 policies/s, versus 1,226 for the original driver. The Julia rerun used the same arrays and expected totals. Its input adapter filled nine declared reference fields absent from the shipped metadata after checking that none were read by the pinned formula source. All runs passed the original timing-book checker. [Timing-book raw runs](loop-results/va-recursive-timing.jsonl) · [C# PGO run](loop-results/va-recursive-cs-pgo.jsonl) · [Parity results](loop-results/va-recursive-parity.json)

## Connect native authoring to the production loop

The original scripts accept a typed, ordered schedule. The schedules already contain the specialised formula bodies, temporal delays, history depths and quantities. A new formula whose dependencies change still needs to update that structure. The narrow integration point is the native front end before emission. Roslyn can provide resolved Cell calls and return types. Julia can provide parsed methods and typed expressions. The backend can keep its existing invariant layout, scalar reads, bounded history, steady-state loop and GPU launch path. Use the existing prepared books and checkers to compare changes to the backend itself.

The reproduction still starts from the published schedules. Lowering a live native Cell edit to that same backend contract remains open. This matters for changes to dependencies, keys and temporal offsets as well as edited arithmetic. Julia’s file-based path can reuse its generated-source cache. Its in-memory path rebuilds the generated module in each process. The in-memory MYGA shipped run passed all 110,880 reference values. [MYGA in-memory run](loop-results/handover-julia-inmemory.jsonl)

## Native compiler findings

- The ordered C# compiler resolves Cell invocations through the Roslyn semantic model and substitutes direct reads when the producer’s key and execution order are proved. VA resolved 371 direct reads across 134 of 152 ordered instances. Zero- and one-month state use scalar fields. Larger histories use bounded typed buffers. Domain validity, guarded paths and unsupported dynamic calls still require state checks or ordinary formula calls. VA took 4.23 s for temporal scheduling, 0.13 s for code generation and 1.08 s for Roslyn emit. First-projection JIT took 0.11 s.
- Julia transforms native expressions and emits ordered month methods in memory. It uses typed history banks and leaves the existing Julia math functions in the CPU formulas. VA took 36.55 s for schedule construction, of which 33.62 s was compilation in dependency discovery. Month generation and module loading took 4.39 s, then cold projection JIT took 9.09 s. The observed compile cost therefore sits mostly in compiling the discovery evaluation. The original Julia loop avoids this phase by consuming an existing ordered schedule.
- Both prototypes discover some keyed and temporal dependencies by exercising calibration policies and compile a reusable union of the observed paths. The scheduled representation has 152 instances on VA and carries no portfolio-sized execution trace. A newly active cyclic dependency outside that union can fail at runtime. Complete control-flow coverage and automatic live-model integration with the original emitters remain open.
- Both add a typed recursive cache for single-month Cells. C# VA benefited overall from direct native calls versus the earlier interactive dispatch path. Its dense-cache variant did not beat the immediately preceding ring-cache sample on the 256-policy book. Julia still has a large recursive throughput gap. The checked output and recursion target should travel together in future comparisons. `--require-recursive-parity` makes a missing comparison or slower warm run fail the benchmark command.

The earlier follow-up contains product accounting checks, production artefact tests, lifecycle measurements, and FP32/FP64 device-host checks. Offline PTX and host execution are separate from physical GPU execution. This environment has no NVIDIA device. [Prior native lifecycle, device and profiling evidence](LOOP-REPORT.md) · [Reproduction commands](README.md)

The ordered native CPU implementations passed the shipped FP64 checks for all three products. The C# VA assembly was 150,528 bytes and loaded in 4 ms in a fresh process. RyuJIT took another 116 ms during its first projection. That process reproduced all 338,100 shipped VA outputs bit for bit. [MYGA and ULSG shipped runs](loop-results/native-ordered-shipped.jsonl) · [VA shipped runs](loop-results/native-ordered-va-shipped.jsonl) · [C# fresh-process VA run](loop-results/native-ordered-va-cs-artefact.jsonl)

Julia built a 21.8 MB ordered MYGA package image in 56 s. Keeping the generated methods in the package’s own module allowed incremental precompilation to persist the code. A fresh process loaded the image in 66 ms, spent 3 ms in first-projection compilation, and passed all 110,880 shipped references. This exercise used MYGA for Julia and VA for C#, so the artefact sizes are separate lifecycle measurements. [Julia fresh-process MYGA run](loop-results/native-ordered-myga-julia-artefact.jsonl)
