# Native performance recovery

The initial engines and their recovery checks are recorded below. The [fast-worker generation results](fast/RESULTS.md) cover the subsequent implementation that generates edited code into the pinned original workers.

## Host and controls

The host was Linux x86-64 on an Intel Xeon Platinum 8573C with a four-CPU quota. The paired runner used CPUs 0–3. The toolchain was Python 3.12.14, .NET SDK 10.0.405 with runtime 10.0.16, Julia 1.13.4 and g++ 14.2.0. The independent startup hook observed server GC for the tuned recursive C# control when requested through `DOTNET_gcServer=1`. The prepared .NET worker reported workstation GC. [Preflight](evidence/preflight.log) [Runtime probe](evidence/recursive-cs-gc.jsonl)

The recursive toolkit ULSG Julia control initially stopped at a missing `class_count` field. The pinned formulas declare it once and do not read it. The adapter reconstructed its value of 6 by counting the pinned class-factor table rows. The repaired original shipped report passed. The original prepared Julia VA shipped process timed out during concurrent setup. Both attempts remain in the control log. [Control attempts](evidence/control-checks.jsonl) [Metadata repair](evidence/class-count-repair.json)

## Independent correctness

The evaluator rebuilt the 31 reference cases and verified them against the pinned archive, then added guarded fee, threshold, annual future-event and distinct-book truth. Its networkless `new1-2` recursive builds passed both languages. Both release-gate runs rejected 17 injected mutations and verified restoration. The nonblind lag-13 extension passed both recursive candidates. It traced the fee for policy 4 from premium month 72 to expense month 85. The separate width-three extension exercised a typed helper that is dormant at width two. [Independent evidence](evidence/) [Evaluation contract](eval/README.md)

C# scheduled code can run verified base and edited VA reports as well as MYGA base and transfer and ULSG base. It emits ordered native steps and rewrites verified reads to state slots, rings or a checked historical table. The stateful authored methods are replaced by throwing entry points in the checked schedule build. Julia's scheduled implementation passed independently checked MYGA base and transfer and ULSG. Its runtime audit observed zero original demand Cell methods after loading the schedule. The frozen Julia VA CPU route refuses a dynamic fund selector before producing report files. A separate experimental patch reached guarded calendar planning and retains that limitation for further work. [C# generated-path receipts](cs/evidence/) [Julia generated-path receipts](jl/evidence/)

## Throughput and uncertainty

The [historical PoC 4 rates](../end-to-end-trial/RATES.md) refer to different implementations. In PoC 4 the C# ULSG loop measured 1,058 policies/s at W1 and 3,204 at W4. The Julia ULSG loop measured 448 and 1,168. PoC 4 did not provide a complete comparable native-recursive throughput series. The earlier W1 VA recursive study measured 1,398 policies/s for original C# and 1,090 for native C#, and 1,226 for original Julia and 152 for native Julia.

The initial C# recursive VA W1 screen validated the exact 20-field graph and totals in two pairs. The original and candidate warm minima were 35.07 s and 32.35 s in one pair, and 48.01 s and 10.79 s in the next. Other CPU-intensive jobs ended between members of the second pair. These observations show strong run-order and load sensitivity. They remain diagnostic. [Initial pairs](evidence/bench/initial-cs-recursive-va-w1/pairs.jsonl)

### Dedicated ULSG pairs

The paired runs used the original cyclic policy order and exact 15-column throughput graph. Candidate confirmation launches ran in a networkless namespace with the oracle unmounted. The benchmark graph was verified separately on shipped policy rows and every measured aggregate was checked. The experiment-level classification still depends on the full verification and edit gates.

| Route | Workers | Valid pairs | Original policies/s | Candidate policies/s | Median recovery | 95% paired interval | Pairs ≥90% |
|---|---:|---:|---:|---:|---:|---:|---:|
| C# CPU loop | 1 | 20 | 9,032 | 1,323 | 15.5% | 13.9–16.2% | 0 |
| C# CPU loop | 4 | 20 | 27,785 | 3,106 | 11.6% | 11.0–12.8% | 0 |

Both C# ULSG intervals fall below the 90% target. The W1 order-stratified median ratios were 14.2% control-first and 15.9% candidate-first. W4 gave 12.4% and 10.8%. Even the larger order-stratified result left a substantial recovery gap. [Confirmation observations](evidence/bench/confirmation-cs-ulsg.jsonl) [Timing pairs](evidence/bench/)

## Work that remains in the scheduled path

The C# ULSG benchmark plan has 94 ordered phases, 200 exact same-month edges and 26 past edges. Removing the deferred exception handlers and metadata from that exact plan reduced W1 elapsed warm time from 6.202 s to 2.580 s in one 9,000-policy pair and from 7.429 s to 2.663 s in the reversed pair. Both variants passed the shipped checks and all four aggregates were byte-identical. The faster variant aborts when speculative work raises an exception, so it only isolates a cost. Repeated time-bound guards and per-read checks remain. [Ablation configuration](cs/evidence/ulsg-exception-ablation.json) [Ablation timings](cs/evidence/ulsg-exception-ablation-timings.jsonl)

A separate active-prefix reduction change matched padded totals byte for byte in its first 256-policy experiment. Its 2.192 s versus 1.961 s warm observations were collected while the host was busy. A controlled full-book comparison is still open. [C# observations](cs/evidence/) [Planner implementation](cs/ScheduledEmitter.cs)

The Julia VA recursive profile recorded approximately 499 MB of warm allocations for 256 policies and 0.63 wall seconds attributed to GC during its warm pass. Sampled hot frames included scalar key comparison, dense memo reads and exception setup. Use those observations to choose ablations and keep comparisons conditional on the same book, typed keys, report and process settings. [Julia profile](jl/evidence/va-recursive-summary.tsv)

The prepared Roslyn VA bridge completed 256-policy aggregates during concurrent setup. Its warm rates were 335 policies/s for the prepared original and 249 for the in-memory bridge on that diagnostic. The bridge demonstrates independent source recompilation of the prepared program. It supplies no VA scheduling evidence. [Bridge observations](evidence/cs-bridge-256.jsonl)

## Edited controls

The original C# and Julia recursive `amount2` controls use a single active-guarded 2% fee addition to the original native model and a 22-column report specification. Their shipped vectors passed. A changed lag, an additional report field and an edited comparison need their own rates. The benchmark runner checkpoint retains exploratory failures and reserves confirmation status for 20 valid pairs at the verified candidate identity. [Edited control checks](evidence/control-checks.jsonl) [Full matrix definition](FREEZE.md)
