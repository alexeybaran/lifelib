# Standalone C# and Julia workers

Set `POC7_REPLAY=1` for the [native handover generators and drivers](PILOT-REPLAY.md). Use a separate RUN for this profile.

From this directory, set RUN to an empty writable scratch path and KIT to the pinned toolkit checkout. Use Bash, Git, jq, coreutils, sed, grep and the appropriate .NET 10 SDK or Julia 1.13.4. The restricted launch path includes one language runtime. It does not expose a Python interpreter. The separate evaluation suite uses Python for cross-platform comparison and the modelx candidate.

```bash
./replay.sh standalone C verify-bench S-fee recursive "$RUN/c-report"
./replay.sh standalone J verify-bench S-fee recursive "$RUN/j-report"
./replay.sh standalone C query S-fee recursive 0 Expenses '[2]'
./replay.sh standalone J query S-fee recursive 0 expenses 2
./replay.sh standalone C timing S-fee recursive 1 36 "$RUN/c-totals.bin"
./replay.sh standalone J timing S-fee recursive 1 36 "$RUN/j-totals.bin"
```

Use cpu for the scheduled mode. Use verify for the complete decisions and report. The timing command requires verify-bench first. The small timing example exercises the worker protocol only. Use resident to run a long-lived VA session on standard input.

The C# worker uses Roslyn, NativeEdits.cs and a pinned .NET runtime source import. The Julia worker loads Julia expressions, changes.jl, edits.jl and the staged Cells.jl module. Both modes use the same authored source. Source and report digests for each route are compared with the earlier checked reports by native_isolation.sh. This external check needs strace. Its inspect argument reads an existing run without executing the workers again.

## Direct CSV input

The standalone launchers read the SEC policy table and assumption tables under
`lifelib/libraries/uslib/products`. Set `POC7_CSV_ROOT` to a different directory
containing the same product subdirectories to try a changed CSV. The product
directories are `fixed_deferred_annuity`, `variable_annuity` and `guaranteed_ul`.
Leave the model files in the checkout. The external directory supplies data only.

C# parses the tables with .NET. Julia parses them with Julia. Both check input
digests across execution and require fresh verification if the inputs change
before timing. The live Python candidate uses modelx Data cells. Its compiled
recursive version binds the Data space to the same directory. The generated CPU
executable reads CSV with the handover C++ table code. Existing JSON files supply
the model contracts, field names and scalar references. The workers still write
binary **outputs** for exact comparisons. No conversion to a binary input book
is required for standalone execution.

The scope here is the six shipped SEC benchmark revisions. The C++ worker
requires the compiled dimensions. Synthetic alternate and expanded books from
older experiments retain their own replay path. The historical H controls use
their pinned loaders. Their inputs are kept separate from the editable workers.

## Report replay

After preparing the independent gold reports and the compiled incumbent builds
as described in the README, use the following from this directory. The evaluator
requires Python and strace. It runs outside the two native implementations.

```bash
for name in myga-base myga-transfer base-2 amount2-2 ulsg-base S-fee; do
    ./replay.sh csv-check P-compiled "$name" recursive || exit 1
    for route in P C J; do
        for mode in recursive cpu; do
            ./replay.sh csv-check "$route" "$name" "$mode" || exit 1
        done
    done
done
./replay.sh csv-check audit > "$RUN/csv-reports.jsonl"
RUN="$RUN/csv-reports" ./native_isolation.sh inspect
```

Each invocation saves the file trace and report separately. The audit checks
the required table paths, compares shipped reports to gold, rejects binary
book reads and checks native process names. For original VA the standalone
Python check selects the 20 requested fields from the full 22-field report.
Use the separate 20-field loop build for performance comparisons. These
traced correctness runs carry no performance credit.

## Short performance diagnostics

Use a prepared control root and turbo builds, with the original reports verified
as above. Rebuild the CSV C++ performance image for each revision before its
first comparison. One example follows.

```bash
source runtime.sh
export POC7_CSV_ROOT="$(realpath ../../../../lifelib/libraries/uslib/products)"
POC7_WIDE=1 POC7_TURBO=1 python -c 'from pathlib import Path
import loops, os
loops.run(Path(os.environ["RUN"])/"turbo-handover","myga-base","F",1)'
python csv_compare.py check P myga-base cpu 1
timeout -k 8 510 python csv_compare.py run P myga-base cpu 1 --order HF
```

For C and J, the standalone verification provides the checked artifact.
The comparison script takes the campaign lock, runs the matched control and
candidate separately, and checks the aggregate and artifact before recording
a diagnostic. Use FH for the reverse order. Raw records are written to
`$RUN/csv-reports/diagnostics.jsonl`. A single pair cannot establish parity.

## Test changed and missing CSV files

Run `./native_csv_test.sh C` and `./native_csv_test.sh J` with RUN and KIT set.
Each script copies the MYGA tables to temporary scratch, changes the first
premium to 100000.125, checks both the initial and memoized query and then
removes the SEC policy table. Both workers must refuse the missing input.
The tests leave the original product directory untouched.

## Julia layout comparison

Use `POC7_JULIA_PROFILE=handover` for a separate experiment that retains the
compact schedule and its checked tail, skips dense-key specialization, and
writes worker totals in column-major order. Recursive timing partitions cyclic
policy indices by worker stride as in the Julia control. The default profile
is `dense`. Use a separate report folder to keep both artifacts.

```bash
experiment="$RUN/layout"
RUN="$experiment" POC7_JULIA_PROFILE=handover ./replay.sh csv-check J ulsg-base cpu
python csv_compare.py run J ulsg-base cpu 4 --julia-profile handover \
    --reports "$experiment/csv-reports" --order HF
```

A profile change requires new verification. The timing worker checks its
staged inputs and generated artifact against the selected report directory.

## Recursive cache experiments

The Julia `unary` profile extends the handover layout with a specialized
single-integer lookup. A nonzero lower bound or cache miss uses the original
checked growth routine. To reproduce it, substitute `unary` for `handover`
in the layout example and use `myga-base recursive`. Run
`julia --startup-file=no -O0 test_unary.jl` for the boundary and growth tests.

The compiled modelx experiment verifies the generated wrapper syntax and
Cython declarations before inlining a scalar report cache lookup. Unsupported
methods and projections outside the checked range use the public call.
The following assumes a prepared stock and editable compiled build, the
independent references and the original source CSV root. Run in a new
experiment directory so existing builds remain available.

```bash
source runtime.sh
folder="$RUN/inline-gather"
mkdir "$folder"
for path in inc screen gold; do ln -s "$RUN/$path" "$folder/$path"; done
(
    export RUN="$folder" POC7_TURBO=1 POC7_INLINE_GATHER=1
    export POC7_CSV_ROOT="$(realpath ../../../../lifelib/libraries/uslib/products)"
    name=ulsg-base
    ./replay.sh incumbent build --side F --case "$name"
    out="$folder/compiled-$name"
    strace -f -qq -e trace=openat -s 256 -o "$out.trace" \
        bash replay.sh incumbent verify --side F --case "$name" --workers 1 >"$out.log"
)
python csv_compare.py run P ulsg-base recursive 4 --inline-gather --reports "$folder"
```

## What is identical to the handover?

The native conversions reuse parts of the handover. They generate different
model source. Run `./compare_sources.sh` after preparing the matched controls
and the native CSV reports. The [12 source comparisons](evidence/source-comparison.jsonl)
cover the three original products in both modes. All 12 pairs differ at
the source level. These hashes do not compare JIT machine code, establish a
cause for timing differences or test numerical equivalence.

| Path | Handover | Standalone conversion |
|---|---|---|
| C# recursive | Tuned generated model with a memoized method per Cell | Roslyn-generated projection methods and memo storage, using pinned Runtime.cs and Util.cs |
| C# scheduled | Model.g.cs from the archived schedule and .NET loop generator | Generated.cs from the native planner, using the handover R.cs helpers |
| Julia recursive | The toolkit model file loaded by its precompiled package | A generated Projection expression using the same pinned Cells.jl machinery, captured before macro expansion |
| Julia scheduled | model_f64.jl emitted by the archive's gen.jl from its schedule | A report expression from the native temporal planner, with generated scheduled methods |

For example, the default Julia recursive worker divides a contiguous range
among workers, whereas the toolkit recursive driver strides by worker count.
The optional handover profile matches that stride. The scheduled controls in
prepared.py use fixed contiguous partitions for deterministic comparison.
The original archive uses dynamic task assignment. Neither change establishes
that the full code paths are identical.

### Stock compiled modelx check

For P only, compare the unmodified generated gather and the matching
instrumented runner sources before timing. Use the prepared editable F
and H builds under the original evaluation root. Omit the turbo prefix.

```bash
source runtime.sh
folder="$RUN/stock-csv"
mkdir -p "$folder"
export POC7_CSV_ROOT="$(realpath ../../../../lifelib/libraries/uslib/products)"
name=myga-base
out="$folder/compiled-$name"
strace -f -qq -e trace=openat -s 256 -o "$out.trace" \
    bash replay.sh incumbent verify --side F --case "$name" --workers 1 >"$out.log"
python csv_compare.py run P "$name" recursive 4 --order FH --stock-gather --reports "$folder"
```

The check compares the generated gather, worker scripts, class declarations
and generated Python class source. It also compares the parsed class code
after removing docstrings. Identical source does not imply identical compiled
binaries, execution environment or elapsed time.
