# Julia native candidate

Run from the PoC 5 directory with Julia 1.13.4 and jq.

```bash
export STUDY_JULIA=/path/to/julia
export POC5_BOOKS=/path/to/poc5/run/books
export POC5_JULIA_ARTIFACTS=/path/to/case-artifacts
bash jl/replay.sh verify base-2 recursive /path/to/va-report
POC5_JULIA_ASSUME=phi_glwb_curr=0.0135 bash jl/replay.sh query base-2 recursive 3 phi_glwb 0
bash jl/replay.sh verify ulsg-base cpu /path/to/ulsg-report
bash jl/replay.sh verify-bench ulsg-base cpu /path/to/ulsg-benchmark-report
bash jl/replay.sh timing ulsg-base cpu 1 9000 /path/to/ulsg-totals.bin
julia --startup-file=no --threads=2 -O1 jl/diagnostics.jl /path/to/probe-artifacts
```

The runner stages native source from the pinned `native-study/julia/models`, typed override declarations, input arrays and TSV schema. The original source has one ordinary function body per Cell. A new Julia module is created for every source revision. The module receives the effective override bodies when expanding `@cells`. Editing the signature of a helper creates a new set of methods in that module. A caller that already holds an old revision can continue using it. Julia world-age handling occurs at the outer evaluation boundary.

To edit a case, copy the captured `revision.jl`, change a typed function or helper, and pass the revised file as `POC5_JULIA_EDIT`. The file supplies all overrides for the new build. Unchanged ordinary formulas still come from the pinned model.

## Lazy recursion

Typed wrappers preserve Julia calls and return types. Each wrapper addresses a Float64, Int or Bool bank. Scalar Cells use one slot. A bounded integer key uses a dense row of slots. Month Cells with simple positions and phase selectors have a compact 16-wide window per extra axis. A full typed tuple in a sparse map covers exact keys outside the fast window. An epoch distinguishes each evaluation of a model point. A negative epoch detects cycles and exceptions roll back the entry. Bank values are separate from validity, so zero, negative values and Boolean false cache normally. A policy reset clears sparse maps and advances the epoch, with a full clear on rollover.

The older revision route installed a trampoline inside an edited Cell and looked up a method in the current world during calculation. A fresh module removes those trampolines, method deletion, and per-Cell revision selection. The diagnostic changes the fee helper from `Float64` to `Real`, changes the rate and lag, preserves concurrent instances, exercises epoch rollover, and recovers after a failed helper edit. It uses exact adjacent IDs above `2^53` and verifies out-of-range keys and cycle errors.

## Scheduled CPU path

The CPU build expands the same Cell declarations into definitions without emitting any recursive Cell entry points. The planner starts at report roots, specializes known phase selectors and derives relative edges with their lower and upper month offsets. It assigns delays to logical months, orders equal-tick producers before consumers and sizes typed history from the final possible read. Computed results are read by generated array references. Dynamically keyed, acyclic table and arithmetic helpers can remain ordinary direct native calls. The planner rejects unsupported dynamic dependency edges, non-month recurrences and cycles.

The compiler preserves original lazy control flow within a body. A producer may be calculated speculatively when its eventual consumer has a runtime guard. A typed ring slot preserves a speculative error until a consumer attempts the read. The checked slot stamp prevents a missing or overwritten month from supplying a value. This preserves report correctness and has an execution cost. A scalar absolute month can be retained in a dedicated anchored slot, as in the ULSG capped mortality-improvement factor. Attempts to read it before availability fail. The implementation uses typed ring slots even for same-tick reads.

The local probe runs the same native definitions at lag 2 and lag 5, confirms ring depth 2 with four slots and depth 5 with eight slots, projects across wraparound and recovers the original output after a rollback. The optional artifacts contain generated code and LLVM for both probe reports. Full report validation is performed by the separate evaluator. Use `verify-bench` to generate shipped per-policy outputs with the precise columns and report graph used by `timing`. Timing retains three warmed passes for recursion and one for the CPU loop. It includes a real reset for every cyclic policy evaluation and the aggregate reduction.

The build identity hashes effective source and generated code together with the active runtime and driver source. The separate input manifest includes raw data. The recipe digest is an identity for a Julia source build, while the independent evaluator verifies executed outputs. Generated native binaries and Julia caches are transient.

## Observed coverage and remaining work

The prototype ULSG CPU report passed 102,195 continuous and 95,382 discrete oracle comparisons. MYGA base and transfer each passed 110,880 continuous and 76,230 discrete comparisons. The final candidate performs a scheduled method-table audit before reporting. Its receipt includes the artifact digest, original Cell count, scheduled instance count and zero original Cell entry points. [Checked reports](evidence/checked-cpu-prototypes.jsonl)

The frozen CPU planner refuses the VA fund selector because the report's dynamic fund IDs need a declared finite key domain and a static layout for all resulting phases. A disposable extension admitted the fund selectors and bounded quarterly lookback, then failed to establish a safe month interval for the guarded annual scan. The latest experiment adds loop interval clipping, calendar branch refinements and issue-month anchors. It did not complete its VA run before the screening window and caused a captured-binding error on ULSG. The experimental extensions were removed from the candidate while these tests remain open. [Planner refusals](evidence/va-planner-refusals.tsv) [Experimental patch](evidence/va-planner-experiment.diff)

The next scheduling experiment is to preserve each guarded consumer's calendar interval and active fund domain in the graph. The bonus can consume the whole-year predicate at an anniversary when the last eligible withdrawal month is available. Monthly lapse can consume the same predicate later in its retimed phase. An input guard such as `max(t_entry(), first)` or `min(first + 12, proj_len()) - 1` narrows the annual scan without changing either the calendar interval or the separate running-prefix diagnostic. Test the partial year and future-withdrawal alternate books with the same plan before recovering faster storage. Remove the experimental local name collision between dependency instances and output targets first.

Replay the most advanced experimental code from the frozen checkout in a disposable copy. The patch passes `git apply --check` and intentionally preserves the incomplete experiment.

```bash
study="$(pwd)/devnotes/platform-study"
candidate="$study/native-performance-recovery"
scratch="$(mktemp -d /workspace/scratch/poc5/julia-va-experiment.XXXXXXXX)"
mkdir -p "$scratch/devnotes/platform-study"
cp -a "$study/"{native-study,round2,verified,native-performance-recovery} \
  "$scratch/devnotes/platform-study/"
(
  cd "$scratch"
  git apply "$candidate/jl/evidence/va-planner-experiment.diff"
  jl=devnotes/platform-study/native-performance-recovery/jl
  bash "$jl/replay.sh" verify base-2 cpu "$scratch/va-report"
)
```

The VA recursive profile is an exploratory 256-policy W1 run collected while other setup and verification jobs were active. The warmed pass allocated 499,072,824 bytes and spent 0.63 wall seconds attributed to GC. The samples include dense memo access, exception-frame setup and integer boxing. The measurements do not separate the costs of these changes. The next controlled comparison is to retain the same Cell graph and compare per-Cell exception recovery with one recovery boundary per query or batch. That comparison must exercise failed edits, repeated errors and cycles before timing. [Profile settings and counts](evidence/va-recursive-summary.tsv) [Raw samples](evidence/va-recursive-profile.txt) [Typed expense method](evidence/va-recursive-native-cell.types) [Optimized expense method](evidence/va-recursive-native-cell.llvm)
