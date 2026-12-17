# Additional native conversions

Keep the checked wide workers and original controls in place. The `turbo` prefix selects a separate build directory and enables all the wide settings. The [20 worker receipts](evidence/turbo.jsonl) cover six recursive P gathers, twelve C# workers and both Julia workers for ULSG base. This is a correctness experiment. It does not choose a finalist.

* Python reads the compiled Projection layout to emit a reset for the worker's private item. Each rebinding clears validity, sparse helper caches and math reuse flags. The gather can read a completed value directly after bounds and validity checks. Misses call the same compiled Cell. Unknown private fields reject the build. The scheduled C++ path is unchanged.
* The C# schedule uses Roslyn to find row constants and inline small typed bodies. Boundary months keep the original guards. The ULSG benchmark loop hoists 31 constants and removes the remaining 47 interior HotStep calls. VA retains eight calls. Recursive workers specialize additional ordinal key combinations and retain sparse overflow.
* Julia specializes a finite selector family only when all calls have provable keys. Dynamic calls keep the original typed cache. The ULSG recursive worker emits 22 specialized Cells. The scheduled worker forwards previous values into primitive locals and moves six invariant expressions out of the loop. Both still execute the supplied Julia revision.

Use the same parent workspace as the wide builds. Prepare the controls and verified editable Python models there first. Run the following in the study environment with the benchmark machine reserved. Split large verification batches by case when needed.

```sh
cases=(--case myga-base --case myga-transfer --case base-2 --case amount2-2 --case ulsg-base --case S-fee)
./replay.sh turbo verify --route C "${cases[@]}" --case V-invalid --case M-cycle
./replay.sh turbo compare prepare --route C "${cases[@]}"
./replay.sh turbo verify --route J --case ulsg-base
./replay.sh turbo compare prepare --route J --case ulsg-base
./replay.sh turbo compare prepare --route P --mode recursive "${cases[@]}"
RUN="$RUN/turbo-handover" python wide_proofs.py "$RUN/turbo.jsonl" --turbo
python wide_proofs.py evidence/turbo.jsonl --check --turbo
python -m unittest test_turbo
./replay.sh turbo compare measure --route C --case ulsg-base --mode cpu --workers 1 --blocks 1
```

## First paired results

The [one-worker comparisons](evidence/cross-turbo/results.md) and [all measured passes](evidence/cross-turbo/sensitivity.md) cover three C# base loops and the Julia ULSG loop. The C# ULSG worker dropped from 1.9612 seconds in the wide trial to 1.3520 seconds. MYGA dropped from 2.0891 to 1.4919 seconds. VA increased from 12.4788 to 12.9710 seconds despite the ratio improving because the control took longer. VA still requires investigation. Julia recorded 1,156 policy recoveries over 26,588 projections on the earlier wide VA worker, a frequency consistent with a single late-entry row on the 23-policy book. The two ULSG loop ratios exceed one on the best pass. The C# ULSG conclusion reverses on the first pass. Fresh balanced pairs are needed for qualification.

## Reusing validated VA inputs

The next [VA build](evidence/reuse.jsonl) reuses the already checked policy horizon and key list. Julia propagates a leading guard only to unretained values whose consumers agree on the same condition. C# stores proven helper values for the current policy and defers speculative input faults. The [paired journal](evidence/cross-reuse/results.md) records 36.6% for C# and 41.7% for Julia. The Julia worker recorded zero recoveries. Both Julia subprocesses exited successfully and all pass digests matched, but the outer shell printed a failure after the pair was journaled. Its exit reason was not captured. Treat this observation as diagnostic and repeat independently.

Use the same commands as above with the `reuse` prefix and the VA case `base-2` in both modes. Prepare the CPU benchmark for each route. Check the archived source and report bindings with `python reuse_proofs.py evidence/reuse.jsonl --check`. The reuse workers were staged in a separate checkout with the same converter files as commit a03f8b88.

### VA method size and failed ordinal entries

The [split variant](evidence/cross-split/results.md) emits nine guarded and nine interior methods for the VA benchmark, with 24 phases per full section. Its one-worker candidate time was 7.305 seconds. The [prefix variant](evidence/cross-prefix/results.md) also propagates the original exception from a failed quarterly entry directly to the next dependent entry. It preserves the failure for a demanded read. The separate [startup hook](exception_probe/README.md) verified identical shipped output and counted 14 exceptions, down from 706.

The two prefix pairs reached 51.0% and 64.7% in opposite orders. The four-worker observation reached 48.4%. These development results remain below the target. For either prefix, prepare and measure each case separately. An additional prepare rebuilds the C# driver.

```sh
for variant in split prefix; do
    ./replay.sh "$variant" verify --route C --case base-2
    ./replay.sh "$variant" compare prepare --route C --case base-2 --mode cpu
    ./replay.sh "$variant" compare measure --route C --case base-2 --mode cpu --workers 1 --blocks 1
done
./replay.sh prefix compare measure --route C --case base-2 --mode cpu --workers 1 --blocks 1 --start-block 1
./replay.sh prefix compare measure --route C --case base-2 --mode cpu --workers 4 --blocks 1
```

### Direct output and worker-local state

The [fast observations](evidence/cross-fast/results.md) use the same timing workers as the checked reports. The C# emitter generates typed status checks and a single policy membership mask. It reuses worker state, shortens lag copies and reduces active output lanes with vectors. The Julia schedule handles 22 delayed ticks directly, protects 37 speculative inputs and avoids 93 redundant ring tags. Both retain their checked recovery paths.

For the first C# pair the measured candidate minima were 3.3118 seconds with one worker and 1.2684 seconds with four. These correspond to 111.0% and 116.7% of the matched controls. Julia still missed its target with one worker at 59.9%. Its first four-worker attempt wrote a valid pair, then the wrapper reported a shell parse failure after a live edit. The worker exits, hashes and times remain in the journal. This attempt is diagnostic only. The wrapper must stay unchanged during a measurement.

To replay, use `fast verify` for both modes on base-2 and `fast compare prepare` for the CPU benchmark. C# was also checked on amount2-2 and V-invalid. The [profiling notes](va_profile/README.md) describe the separate workload that informed these changes.

### Julia interior and common keys

The [interior variant](evidence/cross-interior/results.md) groups membership tests inside the safe monthly interval and lays out monthly totals contiguously for the inner loop. The original VA comparison reached 82.8% with one worker and 97.9% with four. The [launcher log](evidence/cross-interior/launcher.log) also records a clean four-worker repeat of fast at 65.6%. Both fast observations remain visible.

The dense variant derives the ordered key tuple from input data. It checks each policy before using the specialized schedule and retains the general schedule for other tuples. For the base VA report this excludes 84 nodes from the common path and narrows five selectors. One bounded Boolean scan can reuse a previous result within the same policy epoch while its producer data remain available. Neither the key tuple nor an answer is supplied by the model author.

Run each step separately from this directory. Use the same parent workspace as the original controls. Repeat the last command for four workers and for amount2-2.

```sh
./replay.sh dense verify --route J --case base-2 --case amount2-2 --mode recursive
./replay.sh dense verify --route J --case base-2 --case amount2-2 --mode cpu
./replay.sh dense compare prepare --route J --case base-2 --case amount2-2 --mode cpu
./replay.sh dense compare measure --route J --case base-2 --mode cpu --workers 1 --blocks 1
```

The [dense journal](evidence/cross-dense/pairs.jsonl) records zero recoveries for every timed pair. The [four comparisons](evidence/cross-dense/results.md) all exceeded the matched control on the best measured pass. The original one-worker median pass was closer, at 2.0091 seconds against 2.1667. For the edited four-worker control, the three passes ranged from 1.3142 to 2.3015 seconds. See [pass sensitivity](evidence/cross-dense/sensitivity.md) before interpreting the observed speedup. These are single control-first observations.

### C# recursive cache layout

The rows build adds `CS_MEMO_ROWS=1` to dense. For two-key direct caches whose first parameter is month, the physical slot is the secondary key times the horizon plus the month. That matches the handed-over MemoF2 orientation. The bounds check precedes the multiplication. Overflows still use the typed sparse cache and cycle errors retain the logical slot. The original and edited VA plans each contain 12 such tables. Both modes also rejected M-cycle and V-invalid.

The [four-worker recursive comparisons](evidence/cross-rows/results.md) reached 142.9% of matched speed on the original book and 132.2% on the edit. The earlier [wide comparisons](evidence/cross-wide/results.md) were 93.2% and 88.0% respectively. The controls also varied between runs. Isolating the layout effect requires paired repeats with all other options held fixed.

```sh
./replay.sh rows verify --route C --case base-2 --case amount2-2 --case V-invalid --case M-cycle
./replay.sh rows compare prepare --route C --case base-2 --case amount2-2
for revision in base-2 amount2-2; do
    ./replay.sh rows compare measure --route C --case "$revision" --mode recursive --workers 4 --blocks 1
done
```
