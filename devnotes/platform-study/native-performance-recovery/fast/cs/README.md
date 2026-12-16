# C# prepared-kernel edit bridge

This route starts with lifelib's original prepared FP64 CPU worker at `0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c`. The bridge preserves the native worker layout, month phases, reductions, book adapter, exception flags and driver. It derives the selected VA expense edit and its premium history from an ordinary C# source revision. The remainder of the graph is the immutable prepared schedule from LOOP. This route establishes a narrow fast edit bridge. Full source derivation for all Cells is still open.

## Rebuild and run

From the PoC 5 directory, with .NET SDK 10.0.405, jq, Git, GNU coreutils and patch available:

```bash
bash fast/cs/replay.sh build /path/amount2 amount2 22
bash fast/cs/replay.sh run /path/amount2 shipped 1 /path/amount2-report
bash fast/cs/replay.sh run /path/amount2 timing 4 /path/amount2-total
bash fast/cs/replay.sh build /path/new1 new1 22
bash fast/cs/replay.sh run /path/new1 shipped 1 /path/new1-report /path/alternate-book
```

Use a fresh build directory. The numbers 20 and 22 select the original timing report or the extended report. The 22-column selection adds output routes for the prepared `lapse_wd_factor` and `bonus_pp` Cells. The shipped projection always preserves the original 22 discrete fields. Alternate books can change input values while keeping the archived shape and assumptions. The compiled input schema and assumptions are checked before the original runner starts. The full report has exactly four files. The unchanged driver writes values and discrete decisions in row order. The wrapper supplies the book's Int64 IDs in that order and supplies the zero flags only after the driver attests that every policy finished without flags.

The launcher writes a source, plan and executable checksum manifest. It verifies the manifest on every run, records the actual book checksum, and emits execution and output hashes. Raw runner output and the input checksum manifest are beside the output directory or below `TMPDIR`. Replaying an alternate book uses the same artifact files.

## Source and storage

[amount2.patch](model/amount2.patch) and [new1.patch](model/new1.patch) each add a typed amount helper and one ordinary guarded call to the existing VA Expenses method. Both edit files apply to the same full ordinary C# VA source in the native study. Set `CS_FAST_SOURCE` to a complete edited C# file to exercise the supported edit shape directly. [Bridge.cs](Bridge.cs) binds the authored methods against the native source, checks that restoring the return and removing the helper recovers the original syntax, and rejects other bound call shapes.

The default compiler reuses the native guard and binds the fee helper as one FP64 multiplication. It inlines that multiplication and generates the prepared worker's checked `R.Hist` read. Both the guarded and fast paths write premiums before evaluating expenses at delay 10. The original cash-flow consumer needs one month of history. Since the current-month value is already written, the ring needs at least `max(1, lag) + 1` entries. The old size two becomes four at lag two and eight at lag five. The prepared writer masks, history masks and checked depth follow that lifetime. The authored guard excludes reads before month zero, and every earlier premium month was written on that policy before it can be read.

The original `CS_FAST_LOWERING=direct` diagnostic emits an aggressively inlined native helper and a direct masked ring read under the same guard. It keeps the original cash-flow bound while updating the physical mask. Both variants change the in-cover Expenses computation. Net cash flow still subtracts that Cell through the original dependency. See the [default amount2 emitted diff](evidence/amount2-equivalent-generated.diff), [default new1 emitted diff](evidence/new1-equivalent-generated.diff), and [direct amount2 emitted diff](evidence/amount2-generated.diff).

The default amount2 and new1 bridge images each produced source bytes identical to their corresponding hand-amended prepared controls. The included emitted-IL comparison checked all 343 method definitions and 339 method bodies in each pair, including signatures, operand bytes, local metadata, stack maxima and exception regions. The assembly file hashes differ, while compiled method code is identical. [Amount2 IL receipt](evidence/amount2-equivalent-il.jsonl) [New1 IL receipt](evidence/new1-equivalent-il.jsonl).

```bash
cmp "$WORK/worker/Model.g.cs" "$MATCHED/Model.g.cs"
dotnet "$WORK/bridge/bin/Release/net10.0/Bridge.dll" compare-il \
  "$MATCHED/bin/Release/net10.0/Backend.dll" "$WORK/worker/bin/Release/net10.0/Backend.dll"
```

## Validation and controls

The pinned independent evaluator accepted all 371,910 FP64 and 371,910 discrete values of each shipped revision. IDs and flags matched. The largest absolute FP64 error was `3.754394128918648e-8` for each revision. Separate artifacts preserve the native helper binding, derived lag, planned storage and clean stage times. [Verification receipts](evidence/ship-verification.jsonl).

The independent prepared matched control is the original .NET worker generated from a manually amended prepared schedule. The amount2 control uses the evaluator's 22-column schedule. The new1 control changes its fee to 0.0175, lag to five, ring to eight. Neither control reads the authored candidate file or its emitted patch. See [matched control commands](evidence/matched-control.md) and [paired runner](paired.py). The matched runs are exploratory and apply to the narrow prepared schedule bridge.

The earlier direct amount2 diagnostic produced candidate/control throughput ratios of 0.616 and 0.633 at W1, and 0.908 and 0.662 at W4. All four same-pair timing aggregates matched byte for byte. Concurrent host activity and two pairs per cell limit these observations to exploratory evidence. [Raw pairs](evidence/amount2-matched-pairs.jsonl).

The default prepared-equivalent W1 pair used the original driver command on both independently verified 22-column amount2 images under the shared measurement lock. Across 6,647 policies, the source-derived edit took 1.751730 s and the hand-amended prepared control took 1.899321 s. The ratio was 1.084 and the timing aggregates were byte-identical. This single exploratory pair establishes successful execution of the equivalent worker. It leaves statistical recovery across worker counts and edits open. [Equivalent pair](evidence/amount2-equivalent-pair.jsonl).
