# Verified projection experiments

Read [the decision memo](DECISION.md), [independent review](REVIEW.md) and [the writer investigation](writers.md). This directory belongs under devnotes/platform-study in lifelib. The base is alexeybaran/lifelib codex/native-loop-compilation at d6c569c8311c1f702e93863d30e2adf5a64b228e. All later changes are local. No separate recheck_d6c569c.py was supplied.

## Run locally

Tested on Linux x86-64, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, GNU Bash, GNU core utilities, GCC 14.2.0 with OpenMP and glibc. Use trusted repository sources only. The evaluator executes Python formulas and is unsuitable for untrusted input. From this directory use either command.

```sh
bash suite.sh smoke
bash suite.sh full
```

Smoke runs the fault, edit, direct composition, holdout and deterministic risk probes, creates two fresh VA revisions, compiles C++, checks each against recursion and verifies the native edit exports against the derived plan. It includes a changed input book and a sparse explanation. Full adds lag 1, MYGA, ULSG, four-worker checks, 256 and timing controls, the history and calendar probes, context experiments and the historical DV01 interpreter. The full suite prepares the original DV01 model's ignored input directory. Avoid concurrent full suites. Both commands exit on a failed check. Scope excludes optional SDK builds and profiling. They print a fresh build directory. Use that directory as RUN below.

```sh
RUN=build/replace-with-run-directory
python interactive.py "$RUN/va/lag2"
python cross.py "$RUN/va"
python incremental.py
python deploy.py "$RUN/va/base"
# Use a full O3 run for the pair
bash control-build.sh > "$RUN/published.log"
python paired.py "$(head -1 "$RUN/published.log")" "$RUN/va/base"
```

The control build intentionally opens the historical schedule. The candidate builder stages only explicit formula, metadata, compiler and generic runtime files. There is no calibration data, expected output or existing schedule in the staging tree. A malformed decoy lives in a separate sibling tree. This tests file selection on trusted sources, without OS-level isolation. The original book and output values enter the evaluator and binary runner separately. The C++ worker is under RUN/va/lag2/cpp/build/va/f64/bin/pilot and reads the prepared input directory through PILOT_DATA. CPU execution requires the executable and its shared libraries. PGO is off. Headers and raw binaries stay in ignored build folders.

## SDK replays

These trials require additional installations. See [controls](controls/README.md) for historical runs, toolkit cac62ffaca21f09b3815764fb4bd4c7c3d3231f7, fixture repairs and the external references. The original checkers remain in round2 and gpu-pilot. The controls replay extracts the unmodified study into a separate directory. [Strict comparison](strict/README.md) describes the standalone manifest and receipt contract. [Risk](risk/README.md) gives the finite-shock, strategy and cache assumptions.

1. Prepare Julia 1.13.4 and its pinned project and a .NET 10 SDK using ../native-study/README.md. Set STUDY_JULIA, JULIA_DEPOT_PATH, STUDY_DOTNET and TOOLKIT. Put julia and dotnet on PATH for authoring tests. Run the independent [Julia](julia/README.md) and [Roslyn](roslyn/README.md) commands to regenerate their expression exports. Native toolchains are unnecessary for replaying the recorded expression fixtures.
2. Run `bash rust/setup.sh` once with network access. The Codon runner checks and extracts the toolkit's local 0.20.8 archive. Prepare normal build caches. Use `bash workers.sh "$RUN"` for all four extra CPU backends. Their receipts refer to the lag-2 source plan hash before input path relocation. The current replay wrappers locate checked outputs via the journal. Initial receipts used an isolated directory containing a single C++ result pair. [Julia](controls/README.md), [.NET](dotnet/README.md), [Rust](rust/README.md) and [Codon](codon/README.md) each describe the observed runs.
3. For chunk verification follow [writers.md](writers.md). The Julia host-only test takes the unmodified gpu_static.jl source as an argument. Neither host emulation path provides hardware evidence.

## Evidence map

Run `python audit.py` to reconcile the saved schedule and file hashes across the five workers. This checks archived receipts only.

* contract.json declares expected runs, tolerances and decisions. The required discrete names were frozen after the independent review and before the final reruns. bindings.json pins the reviewed raw-to-adjusted pairings. Changes to a covered raw Cell or an overlay require new review. The planner still infers types in Python. Its guard checks are deliberately limited.
* evidence/full and evidence/smoke contain journals, input hashes, output order, policy lengths, schedule diffs, measured samples, compiler flags and hashes. The earlier diagnostic builds and independent review are retained separately. The smoke replay used O1 and the full replay O3. Historical backend receipts sometimes contain a best value. Use the individual runs.
* evidence/cross.txt contains source expressions, schedule diffs and generated hashes. evidence/interactive.jsonl, session.jsonl, negative.jsonl, stress.json and calendar.jsonl cover interactive replay, isolated sessions, rejection, history wrap and calendar boundaries. The full and smoke reruns include sparse and unseen JSON. evidence/edit*.json records O2 trials. evidence/deploy.jsonl records a Linux relocation and totals scaling trial. evidence/paired*.jsonl contains process-pair observations and bootstrap intervals.
* All initial measurements were taken on a shared machine with four CPU equivalents. The full and smoke commands evolved during the work. The added session, stress and calendar probes were also run individually. No result file is an input to candidate code generation.
