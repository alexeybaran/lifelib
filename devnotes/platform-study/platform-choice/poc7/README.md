# PoC 7 development trial

See [monthly scheduling](SCHEDULING.md) for the common semantics, native conformance tests and latest six-revision audit.

See [native handover replay](PILOT-REPLAY.md) for the Roslyn and Julia generators and matched comparison commands.

The current standalone workers read source CSVs for MYGA, VA and ULSG. See [results](CSV-RESULTS.md) and [CSV paths and report replay](NATIVE.md#direct-csv-input) for all four execution paths and the separate compiled modelx check. Historical diagnostic ratios predate this change.

For the Python-free C# and Julia implementations, see [native builds and checks](NATIVE.md). Run `./replay.sh standalone` with C or J and the desired command. The broader research harness below includes the Python candidate and independent scoring.

All 366 primary checks and 72 benchmark-width reports passed in development. Performance and selection remain open. See [DECISION.md](DECISION.md) for gates and [reuse.md](reuse.md) for the execution paths. A passing correctness report verifies a particular report against the independent oracle. It does not certify edit isolation, speed, engine cost or release eligibility.

## Replay

Use Linux x86-64, Python 3.12, g++ 14 with OpenMP, .NET SDK 10.0.405, Julia 1.13.4, Git, Bash, jq, patch, taskset, flock, strace and bubblewrap. Put the SDK and Julia on PATH. Use a disposable workspace for these trusted research inputs and a full clone of each repository.

```bash
git clone -b poc7-platform-choice https://github.com/alexeybaran/lifelib.git
git clone https://github.com/alexeybaran/modelx-benchmark-toolkit.git kit
git -C kit switch --detach cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
export KIT="$PWD/kit"
export RUN="$(mktemp -d)"
cd lifelib
python3.12 -m venv "$RUN/venv"
source "$RUN/venv/bin/activate"
python -m pip install -r devnotes/platform-study/end-to-end-trial/requirements.txt
p7=devnotes/platform-study/platform-choice/poc7
python -m pip install -r "$p7/audit-requirements.txt"
"$p7/replay.sh" preflight
"$p7/replay.sh" audit
"$p7/replay.sh" reference
"$p7/replay.sh" verify --route P --product va --mode cpu --case V-current-fee-alt
"$p7/replay.sh" verify --resume
"$p7/replay.sh" collect
```

Use a dedicated RUN per revision. Keep a clean tree for resume. The verify filters are repeatable. Alternate selections also run source prerequisites. The underlying C# driver supports multiple reports per invocation. Use a single writer per RUN. A full grid can take hours. The catalogue has 59 positive cases and two invalid revisions, each in two modes and three routes. Compare IDs, exact decisions, zero flags, all padded monthly entries and both extra VA consumers. Exact zero is mandatory. For other values the absolute tolerance is 1e-6 plus 1e-10 times the absolute reference value.

The initial audit reads the frozen Git objects and checks 128 historical entries, seven patched files, two fast emitters and eight imported runtime sources. Changes to the business models or inherited ownership file require the historical check in a clean base worktree.

## Regression probes and evidence

```bash
git worktree add --detach "$RUN/base" 972f0f869bfab125bd321c91a3c1efb3906fc79f
probe="$PWD/$p7/probe_va.py"
(cd "$RUN/base" && python -B "$probe" > "$RUN/before-preview.json") || test "$?" = 1
(cd "$RUN/base" && python -B "$probe" --release > "$RUN/before-release.json") || test "$?" = 1
"$p7/replay.sh" faults
python "$p7/diagnostics.py" "$RUN"
```

The two baseline probes should return 1, indicating wrong output. Exit 2 indicates a runner error. The repaired probes must exit 0. Faults also requires the C# driver built by verify. Probe comparisons cover 20 fields. The separate verify command compares 22 fields and decisions. The state of the initial screens is retained in evidence/initial.jsonl. Some early attempts failed during adapter development. In particular two running shell scripts changed before the invocation finished. Their retries are separate from those failures.

## Offline tables and limitations

```bash
cp "$p7/evidence/runs.jsonl" "$RUN/runs.jsonl"
"$p7/replay.sh" score || test "$?" = 2
"$p7/replay.sh" bench || test "$?" = 2
```

Use an empty scratch directory for offline replay to avoid overwriting fresh results. Score checks slot identity, writes coverage, build, performance, score and sensitivity tables, and exits 2 for incomplete qualification. Blank scores mean unknown. The default bench action only writes seeded block orders and exits 2. Use explicit phases below to validate and run portfolio measurements. Optional confirmation.jsonl is for externally validated pairs only. The statistics code checks dimensions, pass evidence, block counts and order balance. It cannot establish independent control provenance. No confirmation file is supplied.

Profile captures static JIT diagnostics for all three C# base reports. Session first checks live modelx inheritance, a helper edit and rollback across two independent spaces. Session and package also invoke the earlier diagnostic tools. Their scope is limited to the cases supported by those tools. The all command attempts every stage and propagates an incomplete result. No speed or packaging claims follow from these commands. Large native artifacts stay in RUN.

Run `python "$p7/check_evidence.py"` from the lifelib root to replay the saved tables and cross-check probe counts, full-report dimensions, reused binaries and loaded JIT images. The earlier attempts include different revisions of the adapters. Git HEAD alone is insufficient to identify these development builds. Use the individual source, plan and executable hashes, and rerun from a clean checkout for confirmation.

## Portfolio campaign

Use the full checkouts and scratch directory from Replay. The incumbent setup needs uv, a C compiler, nm, network access to the pinned sources and packages, and a managed CPython 3.13 with headers. Keep the environment dedicated to trusted inputs. Install the Julia JSON dependency at the pinned toolkit version before using the prepared Julia loops. The recursive Julia preparation does this too.

```bash
"$p7/replay.sh" incumbent setup
"$p7/replay.sh" bench plan || test "$?" = 2
"$p7/replay.sh" bench prepare --workers 1 --workers 4
"$p7/replay.sh" bench screen --workers 1 --workers 4 --resume
```

Preparation checks the full correctness reports in both modes first. It builds each side once and verifies the shipped output for the benchmark width. For example, use the same filters `--route C --case myga-base --mode recursive` on prepare and screen for a single development workload. Preparation replaces the selected scratch builds and stages a common C# driver. Use a fresh RUN for a changed revision. Keep compilers, downloads and other jobs off the host during timing. Only benchmark commands share the advisory file lock. The user of the evaluation host must reserve it separately. The runner records CPU capacity, affinity and load. On a host with fewer than eight available CPUs, unfiltered screen skips W8 and exits 2.

Screen uses six balanced blocks. Each timed side starts a new process. Preparation and diagnostic runs do not enter the timing table. The timing attempts log retains partial pairs and errors. After an infrastructure failure, review its cause and restart with the same filters and `--resume`. Never rerun a failed safety check as an infrastructure retry. The driver enforces a clean study tree during timing. A confirmation additionally requires a reviewed finalists.json in RUN with commit, screen (SHA256 of screen-pairs.jsonl), and artifacts indexed by route/case/mode and H or F. Results carry pending bias review. Treat the confirmation grid as unqualified until review, replays and all other gates are complete. Preserve stock dispatch measurements separately from these fixed-order controls.

The P accelerated path applies the captured editable Projection to the stored model before reachable-cell analysis, sampling, compilation and generation of the gather. The stored models also contain unused reporting Cells absent from the editable export. The build rejects any missing reachable formula. Controls apply the expense edit directly to the pinned model. The driver checks the loaded extension path, every pass against the warmup, item count, worker count and the independent report or aggregate. The primary Python recursive screen still uses live modelx. A benchmark-width compiled report does not extend that proof to every edit or every discrete output.

## Safety, simplification and qualification

Run `"$p7/replay.sh" safety` after verification. The adjacent-ID trial replays the alternate withdrawal portfolio with two labels set to 9007199254740992 and 9007199254740993. Monetary results and decisions must remain unchanged. The two-session test activates verified on-disk reports, holds a request open while the other session reads, and rejects cancellations and results superseded by edits, including edit then restore. This tests publication of checked reports. It does not interrupt an executing native kernel. The Julia stale-artifact check covers generated source, without a persisted machine-code image.

Run `"$p7/replay.sh" simplify` to apply the three simplification experiments in disposable directories, save patches and count changed source. Each experiment checks a subset of full reports. Do not copy component deltas to qualified engine savings.

Without independent review packets, score leaves qualification blocked. A qualification.json in RUN must contain the route's build ID, gates G1 through G4, E, category evidence, interaction samples and selected images. It must bind the raw coverage, confirmation, independent review and ledger by SHA256. See selection.py for the schema. Review and final selection are external judgments. A local pass alone cannot assert them.

### Large integer IDs and Julia identity

The six records in evidence/adjacent.jsonl exercise the alternate ULSG book with adjacent Int64 IDs at the binary64 precision boundary. Each run checked the IDs against the changed input, revalidated every field and compared the worker with its baseline. The first Julia attempts failed the identity comparison because generated macro locations retained random staging directories. The report now records only the two known generator filenames and their original line numbers. This transformation runs on a detached copy. The staged generator itself is still hashed. A per-case and mode lock prevents replacing the Julia tree during a diagnostic or benchmark. The first concurrent rebuild interrupted one CPU diagnostic while it was collecting its artifact. Such runs are excluded from timing.

The twelve MYGA records in evidence/smoke7.jsonl are integration tests. They cover one worker configuration per route and mode with both the original and the editable side, including three measured passes and checked totals. Other builds ran at the same time. No speed ratio from these runs enters bench.csv. The first Python recursive candidate attempt lacked a compiled receipt. The first Julia recursive attempt exposed the macro location problem. Both were retried, as was the interrupted Julia CPU diagnostic.

## Development campaign and targeted experiments

The primary coverage and shipped portfolio snapshot precede the Julia key guard experiment. The development attempt ledger in evidence/screen is from 5e39f9b6. Validate the original schedule and rebuild its descriptive rates with the commands below. The independent command returns 2 for the incomplete campaign. Preserve the interrupted attempt when replaying. Use a fresh RUN for a different build.

```bash
cd "$p7"
./replay.sh independent --campaign "$p7/evidence/screen" --commit 5e39f9b6b14b9022fea3fc3dd25dd6ae01a73cee
python screen_report.py evidence/screen
python check_evidence.py
./replay.sh julia-probe base-2 --fresh
./replay.sh julia-probe amount2-2 --fresh
```

The Julia probe stages and validates a separate benchmark-width worker. It checks two cycles of the input book and estimates the cost of a full run before scheduling one. Exit 2 flags an estimate over 600 seconds. The candidate invocation itself has a ten-minute timeout. A small probe cannot qualify a workload. The raw before and after probes and full follow-up are in evidence/j-key-*.jsonl.

See [independent.md](independent.md), [lifecycle.md](lifecycle.md), [CS-GAP.md](CS-GAP.md), [p_experiment.md](p_experiment.md) and [j_experiment.md](j_experiment.md) for additional replay commands. The corresponding runner stages are independent, lifecycle, cs-gap, experiment-p and experiment-j. Each timing experiment needs the host to itself.

## Native handover integration

Use the original RUN for the checked workers, inputs and controls. The native prefix redirects every writable candidate path to a separate native-handover directory. It stages the pinned generic C# memo types, Backend.R and Julia Cells module. Only the original control branch reads prepared plans. The C# worker derives its calls from Roslyn symbols. The Julia worker uses the model's parsed methods and typed keys. In traced Julia recursion, internal leaf calls remain memoized to make repeated queries visible. Those counts do not measure production misses.

```bash
./replay.sh native-check
./replay.sh native verify --route C --route J --case myga-base --case myga-transfer
./replay.sh native compare prepare --route C --case myga-base --case myga-transfer
./replay.sh native compare prepare --route J --case myga-base --case myga-transfer
./replay.sh native compare measure --route C --case myga-transfer --workers 1 --blocks 2
./replay.sh native compare measure --route J --case myga-transfer --workers 1 --blocks 2
```

Preparation replaces the staged C# driver. Prepare all intended cases together and measure them under that same build. Timing compares the newly validated worker to the prevalidated H in RUN. Each comparison records both artifacts, exact input revision, native dependencies, pass observations, counters and failure details under native-handover/migration-*.jsonl. Replaying a checked projection in the C# hot loop is a failed fast-path diagnostic. The targeted blocks carry no confirmation credit. Keep results from different builds separate.

The prior checked worker snapshot and original timing prefix are preserved in commit 7ac929bd. The original signed-zero and floating-key issue is documented in [recursive_probe.md](recursive_probe.md). It affects reuse of the checked cache on those additional inputs. The opt-in handover converter uses exact bit keys.

### Comparing converter revisions

The checked worker, initial handover integration and compact converter use separate scratch directories. Preserve the same parent RUN and its validated controls. Use the same input books for every variant. For a transfer-only replay of the compact worker, run the following from this directory.

```bash
./replay.sh compact verify --route C --route J --case myga-transfer
for route in C J; do
    ./replay.sh compact compare prepare --route "$route" --case myga-transfer
    ./replay.sh compact compare measure --route "$route" --case myga-transfer --workers 1 --blocks 1
done
```

The compact C# schedule binds helper powers through Roslyn and passes prior-month values as typed locals when the graph proves their age. The recursive emitter checks exact keys, clears validity on reset and caches eligible calls to System.Math.Pow. The Julia loop generates typed calls and explicit storage for histories. If a speculative call fails after some months were added to totals, the checked projection resumes output at the first uncommitted month. The Julia recursive emitter creates PilotCore spaces from native cell declarations. Unsupported helpers, key shapes and unproved graphs use the checked pool. A MYGA compact comparison requires evidence of the selected lowering at benchmark width.

Run `./replay.sh native-check` for Julia boundary cases, including recovery into partially committed totals, changes of book, adjacent large identifiers and cyclic calls. Regenerate full and benchmark reports before comparing a modified emitter. The saved first integration is in `evidence/native`. The compact reports are in `evidence/compact`. The previous checker, converter and raw transfer attempts remain accessible through commits 7ac929bd, a7aebbb3 and 590aa4e6.

### Isolating remaining gaps

To repeat the reverse order separately, use `--start-block 1 --blocks 1` on a prepared comparison. To test the release JIT flags, export `DOTNET_TC_QuickJitForLoops=0 DOTNET_TieredPGO=1 DOTNET_gcServer=1` for both .NET launches. The `inline` prefix adds an acyclic-call proof and vectorized reduction of only the projected months. The `memo` prefix keeps every PilotCore cell memoized in Julia recursion. Each prefix uses its own directory. Keep the already prepared controls in the parent RUN.

```bash
(
    export DOTNET_TC_QuickJitForLoops=0 DOTNET_TieredPGO=1 DOTNET_gcServer=1
    ./replay.sh compact compare measure --route C --case myga-transfer --mode cpu --blocks 2
    ./replay.sh inline verify --route C --case myga-transfer --case M-cycle --case V-invalid
    ./replay.sh inline compare prepare --route C --case myga-transfer
    ./replay.sh inline compare measure --route C --case myga-transfer --mode cpu --blocks 2
    ./replay.sh inline compare measure --route C --case myga-transfer --mode recursive --blocks 1
)
./replay.sh memo verify --route J --case myga-transfer
./replay.sh memo compare prepare --route J --case myga-transfer --mode recursive
./replay.sh memo compare measure --route J --case myga-transfer --mode recursive --blocks 1
```

The C# plan records `inlineSafe`. A symbol-bound analysis rejects calls with unknown effects and retains cycle guards for methods that can reach themselves. An eligible miss publishes only on success. A separate table holds legitimate values equal to the toolkit sentinel. Checked loop recovery finishes before the active-month reduction reads the row.

### Cross-product fast paths

The `wide` prefix stages an independent candidate under `$RUN/wide-handover`. Keep RUN pointed at the validated parent workspace. This prefix enables the extended retimed schedules, generated Julia space helpers and per-worker math reuse, Roslyn-proved typed caches, the source-derived C++ generator changes and the compiled Cython gather. Prior converter switches remain available. Native Julia scheduling counts policy recoveries in the timing receipt.

For a new diagnostic build, start with the checked parent reports and controls described above. Run these commands in the PoC 7 directory. Prepare all C# cases together since driver replacement invalidates earlier receipts. For P the runner copies the corresponding checked effective models and uses the existing Python 3.13 environment. It never writes through the checked screen path.

```bash
cases=(--case myga-base --case myga-transfer --case base-2 --case amount2-2 --case ulsg-base --case S-fee)
./replay.sh wide verify --route C --route J "${cases[@]}"
for route in C J P; do
    ./replay.sh wide compare prepare --route "$route" "${cases[@]}"
done
./replay.sh wide compare measure --route C --case ulsg-base --mode cpu --workers 1 --blocks 1
./replay.sh wide measurements "$RUN/wide-results"
```

Each `compare measure` invocation can run a single product, mode and block. The comparison verifies the shipped artifact, checks the pinned comparator against the original validation grid and records the actual worker hashes. Use `--start-block 1 --blocks 1` for the reverse order. These comparisons are development probes. They do not enter the confirmation journal. Use `python gate_audit.py --summary` to audit the original grid and its remaining gaps.

### Live interruption

`./replay.sh interrupt` uses two independent VA resident processes per route. A diagnostic request pauses the first portfolio after its first real policy and withholds all rows. While it is paused, the second session changes an assumption, rejects an invalid lag and verifies the effective revision. The first client cancels its request, then reuses that session to run a new complete portfolio. The checker verifies restored identities and every month of net cash flow against the independent reference. The operation tests cooperative cancellation at a policy boundary in the resident recursive clients. The scheduled publication guards and batch timing workers have separate coverage.

### Replaying the wider conversions

The [base receipts](evidence/wide-base.jsonl) cover the full and benchmark reports for every base product in each mode. Run `python wide_proofs.py evidence/wide-base.jsonl --check` for the offline audit. With all six revisions prepared, use `RUN="$RUN/wide-handover" python wide_proofs.py "$RUN/all-wide.jsonl" --edited` to reinspect the live reports and emissions.

The [paired diagnostics](evidence/cross-wide/results.md) compare independent candidate processes to controls from the parent workspace. To start or resume the balanced development schedule after verification and a clean freeze, run `./replay.sh wide bench screen --workers 1 --workers 4 --one --resume`. Each invocation takes at most one new pair in seeded order. Keep the same filters and checkout throughout. Inspect the pair journal after each invocation. Once every eligible pair is present the command exits without launching a worker. Diagnostics stay outside both the development journal and the confirmation sample.

### Reordered books

The [independent interpreter results](evidence/distinct7.jsonl) cover shuffled, exposure-adjusted books for all three edits at their shipped sizes. To regenerate from the checked input tree, use a fresh destination.

```sh
python distinct7.py prepare "$RUN/distinct7"
python distinct7.py oracle "$RUN/distinct7" --compare-cyclic
python -m unittest test_distinct7
```

The ULSG diagnostic activates 79 withdrawal months where the cyclic control has zero. VA has 12 charged months on both books. MYGA has 6,048 on each. The recorded cache counts come from the independent interpreter. The month loads describe work assigned to contiguous slices. They do not measure native cache hits or elapsed times. Use `--timing-size` consistently with a separate destination for the large books.

The [six-revision receipts](evidence/wide-all.jsonl) cover 36 wide workers with 2,272,320 benchmark values per route. Check offline with `python wide_proofs.py evidence/wide-all.jsonl --check --edited`. The wide Julia workers used the earlier loop source at commit 410ec648. Their staged code was retained unchanged through measurement. The [additional native converters](TURBO.md) have independent artifacts and separate work directories.

### Checking coverage across native variants

The [diagnostic grid](DIAGNOSTIC-GRID.md) reconciles all archived paired attempts with the 90 required comparisons. Regenerate it with `python diagnostic_grid.py > DIAGNOSTIC-GRID.md`. Run `python -m unittest test_diagnostic_grid` to check the journal bindings. Use `julia -O0 --startup-file=no j_wide_test.jl` for Julia schedule tests including reordered, repeated and missing keys, changed books, epoch rollover and failure propagation through interval scans.
