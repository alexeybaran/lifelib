# C# native candidate

The authored models are ordinary C# methods in [models](models). `Models.cs` applies the public scenario source edits before compilation. Persistent fixtures and the `InputBook` adapter come from the pinned native study. `replay.sh` copies only the policy inputs, references and selected report metadata into a fresh stage. No prepared schedule or reference report enters the candidate build.

## Run

With .NET SDK 10.0.405, jq and GNU coreutils on `PATH`, set `POC5_OUT` to an output root and `POC4_BOOKS` to the evaluator's staged alternate books.

```bash
CS_MODE=recursive bash cs/replay.sh base amount2 annual myga-base ulsg-base
CS_MODE=cpu bash cs/replay.sh ulsg-base myga-base myga-transfer
bash cs/probes.sh
CS_MODE=recursive CS_REPORT=benchmark bash cs/replay.sh base myga-base ulsg-base
bash cs/replay.sh timing base-2 recursive 6647 1 "$POC5_OUT/va-total.bin"
```

Build a frozen driver with `POC5_OUT=/path/stage bash cs/replay.sh build-driver`. Other output roots can share it through `CS_REUSE_DRIVER=/path/stage/cs/driver`. Verify `source.sha256` against the paths relative to this directory and `host.sha256` from the driver directory. `inputs.sha256` records the source stage and sanitized input files. Use a fresh stage for ad hoc edits, alternate raw books and clean isolation.

A case writes `$POC5_OUT/cs/$mode/$case/{ids,flags,discrete,values}.bin`. Model source, rewritten formulas, generated entry points, plan and assembly are under `artifacts/$mode/$revision`. `CS_REPORT=benchmark` emits only the original continuous report and `CS_REPORT=benchmark22` emits both VA consumers too. The full report emits the discrete diagnostics. Timing reopens the verified benchmark image, performs the requested passes, combines worker totals and writes the result in FP64. It reports process GC mode, actual column count, image and plan hashes. `CS_CACHE` must match the artifact build and timing commands.

Use `CS_REUSE=1 CS_BOOK=/absolute/book` in the same output root to run an alternate policy input with the exact source, assembly and plan hashes checked. Save the original report separately first. Set `CS_MODE=recursive CS_ISOLATE=1` for the networkless namespace build with SDK `csc`, bubblewrap and a file/subprocess trace. The verifier may use the top-level evaluator's equivalent isolated staging command.

## Lazy queries

```bash
bash cs/replay.sh query va 3 Expenses '[74]'
CS_ASSUMPTION='{"phi_glwb_curr":0.0135}' bash cs/replay.sh query va 3 PhiGlwb '[0]'
```

The row is zero-based. The first call evaluates the chosen Cell on demand. The second reads its exact key from the cache. An assumption edit creates an independent worker with a new assumption object. `CS_REVISION=amount2` selects the 2% helper and `CS_REVISION=new1` selects the separate lag-five source revision. `CS_EDIT=/absolute/model.cs` can stage a complete ordinary C# source file for a report build.

## Implementation

`Compiler.cs` binds Cell attributes and invocation targets with Roslyn, preserves native arithmetic and rebinds the generated sources with its Release compiler. In the recursive mode it renames a Cell body and keeps its original typed entry point as the memo wrapper. `RecursiveEmitter.cs` emits scalar fields, dense exact integer axes and a closure-free typed sparse fallback. A negative epoch denotes an in-flight calculation. On exception the pending entry is cleared. `Runtime.cs` maintains epoch and worker isolation. The epoch increment is checked before row reassignment. Dense keys outside configured capacity fall back to their full typed key. The logical period helpers come from the PoC 4 host. `CS_CACHE=legacy`, `sparse`, `mono`, `dense` and `column` supply cache ablations. The column experiment stores months contiguously within a typed key, while the default dense experiment stores keys contiguously within a month. The full `legacy` candidate caches every marked Cell in this host, while P4 used a reachable-only wrapper analysis.

`ScheduledEmitter.cs` starts from the requested report and specializes bound fixed keys. Same-tick ordering is producer-first. Exact lag storage uses typed scalars or power-of-two rings sized from the last read in retimed ticks. Positive exact offsets extend producer tails where needed. Where the source shape does not establish a finite lag, the candidate retains a typed projection table and verifies the planned timing bound at the direct read. An out-of-bound access raises an exception instead of loading uninitialized data. Direct acyclic helpers retain ordinary native calls. Scheduled stateful originals are poisoned in the emitted source, so a call into demand execution fails numerically checked reports. Model parameters can declare a finite keyed axis with a bound derived from an assumption. The compiler records assumptions used in specialization and rejects a conflicting assumption before the scheduled run.

`ScheduledEmitter.cs` initially rejected phase self-cycles caused by visiting code after the early return in a specialized timing branch. The current generator prunes statements after a deterministic exit. A finite fund domain can use the authored active membership functions to avoid stepping unheld keys. Its ordinal pass can bound the last required key using the authored clock. The annual scan now has a future-window phase for arbitrary report consumers and a closing-month phase for guarded readers. Dynamic timing bounds remain checked during direct reads. The worker refuses an unsupported bound before writing a report.

The first active-lane run independently matched VA base, amount2 and the annual post-loop edit at widths two and three. The first future-window run independently matched the VA shipped base and the future-event regression on the shipped book. The same-image alternate book and final full matrix are separate evaluator results. MYGA base and transfer and ULSG base matched exactly after poisoning the original stateful entry points. [Checked receipts](evidence/).

Set `CS_REDUCTION=short` only for the reduction experiment. It accumulates the same verified candidate worker's active prefix of each field and leaves padded contributions zero. The first 256-row W1 pair matched the padded reduction byte for byte. Its warm minima were 2.192 s padded and 1.961 s short during concurrent setup and validation. The second pair was interrupted for the final verification window. These observations lack the repetitions and host isolation needed to estimate the effect. [Raw timing](evidence/short-reduction-1-padded.jsonl) [Short variant](evidence/short-reduction-1-short.jsonl).

## Profiling

Run a matching benchmark image with a .NET JIT disassembly filter, outside formal throughput samples.

```bash
COMPlus_JitDisasm='NativeStudy.Models.Projection:FillPremiums' \
COMPlus_JitStdOutFile="$POC5_OUT/premiums.jit.txt" \
bash cs/replay.sh timing amount2short-2 recursive 256 1 "$POC5_OUT/profile-total.bin"
```

The generated plan records the Roslyn target and the actual source line for each planned dependency. `Generated.cs` identifies the `StepN` and the `ReadN` functions by plan node. `Formulas.cs` contains authored expressions plus rewritten entry points and demand poisoning for scheduled state. `dotnet --info` and source/input file hashes are available from the launch stage. Keep unsupported cases and failed runs separate from acceptance receipts.
