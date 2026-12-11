# Platform pilot: evaluation protocol

## Selection criteria

Fixed before launch (2026-12-09). The same text is in `SELECTION-CRITERIA.md` for the owner. Nothing here
depends on seeing results. Candidates: julia, incumbent (modelx + modelx-cython + Cython kernels), rust,
dotnet, codon, mojo; the rules work for any subset that delivers.

**Who measures.** One evaluator session re-runs every prototype from a clean clone on one quiet machine
(at least 4 cores; 1-minute load average below 0.5 before each timed command; prototypes timed in
rotation, 5 rounds, median taken; single-worker runs pinned to one core). Agents' own figures are used
only as a cross-check. Every output is checked with `check_outputs.py` against references computed by the
live Python model.

**How unfinished work scores.** A missing or failing output scores 0 on its item, with partial credit only
where stated; no extensions, no repairs beyond 10 minutes of trivial fixes (a path, a missing directory),
each recorded. Not finishing is already counted in C1, C2 and C8 and is not penalised elsewhere.

### Criteria, weights and measurement (each criterion scored 0 to 5, then times weight / 5; total 100)

`f(r) = 5 x max(0, 1 - log2(r) / 4)`, where `r` = the prototype's time divided by the best time among the
prototypes whose output for that item passes (r = 1: 5 points; 2x: 3.75; 4x: 2.5; 8x: 1.25; 16x or more: 0).

| # | Criterion (source in NEEDS.md) | Old | New | Measurement, bands and points (0 to 5) |
|---|---|---|---|---|
| C1 | Correctness and completion (*Correct*; *Representative models*) | 20 | **17** | asset step within tolerance 1.5 (months and units only: 1.0); shipped-book DV01 report passes 2.0 (else 1.0 x the share of its 618 values within tolerance); timing book passes on 1 worker 0.75 and on 4 workers 0.75 |
| C2 | AI-driven development: changing the model (*Assemblable by Claude*; *Declarative*) | 20 | **17** | agent's change C1 passes 1.5; evaluator's own unannounced change verified in ≤ 10 min 2.5, ≤ 20 min 2.0, ≤ 30 min 1.5, ≤ 45 min 1.0, else 0; errors in that change: all caught at edit or build (or none) 1.0, one shown only at run time 0.5, any shown only in the results 0 |
| C3 | Modelling form: one relationship readable and changeable alone; relationship and direct styles coexist; transparency (*Declarative*; *Recursion only where it earns its keep*; *Transparent*) | 15 | **12** | evaluator reads `av_pp`, `Market.rate`, `credit_rate` and the asset step in the tuned code: 5 each Cell one readable definition close to the formula, direct code a plain cheap call, no hidden state; 4 the same with visible per-Cell ceremony (cache declarations, sizes, annotations kept in step by hand); 3 relationships readable only in generated code that a person edits through the generator; 2 hidden state (in kernels, caches never cleared) or sizes fixed at build that a new book would break; 1 relationships restructured by hand into sequential code; 0 task A not in relationship style |
| C4 | Performance of the tuned prototype (*Fast*; *Workloads*) | 15 | **20** | 0.4 f(r) timing book, 1 worker, warm; 0.2 f(r) timing book, 4 workers, warm; 0.1 f(r) shipped book, fresh process (`process_s`); 0.2 f(r) asset step, warm (5 trials); 0.1 f(r) peak memory, timing book, 1 worker (r = memory ratio). Reported beside, not scored: first-written figures, tuning gain, tuning effort logged, and prior tuning that predates the pilot |
| C5 | Edit, build and run cycle (*Assemblable by Claude*: seconds, not minutes) | 10 | **6** | from saving ` + 0.0` appended to `av_pp` (both Spaces) to a verified shipped-book report: ≤ 15 s 5; ≤ 30 s 4; ≤ 60 s 3; ≤ 2 min 2; ≤ 5 min 1; more 0 |
| — | Deployability (running without the toolchain) | 7 | **0** | removed from the pilot (owner, 2026-12-09); its 9 points went to C1 (+2), C2 (+2), C4 (+2), C7 (+2), C8 (+1) |
| C7 | Dashboard integration (owner's criterion; *Usable interactively*) | 6 | **12** | re-run C2 passes in the same process with no rebuild 2.5 (needs a new process 1.0; needs a rebuild 0.5; fails 0); second report time 1.5 x f(r) / 5; explain (task F) correct 1.0 |
| C8 | Unseen model: port, check, tune and time a model of the family not seen before, in ≤ 15 minutes (owner's instruction) | — | **16** | shipped results pass 2.0 (else 1.0 x share of quantities passing); elapsed time from message to final push ≤ 5 min 1.0, ≤ 10 min 0.75, ≤ 15 min 0.5 (work pushed after 15 min is not counted); speed on its timing book (1 worker, warm) 1.5 x f(r) / 5; generated code not edited by hand 0.5, ≤ 10 lines edited 0.25, more 0 |
| — | Reproducibility across CPU features and dependency restore | 7 | **0** | removed from the pilot (owner, 2026-12-09); assessed qualitatively, below |
| | **Total** | 100 | **100** | |

### Minimum requirements (a platform failing any one cannot be selected, whatever its total)
- G1 the shipped-book DV01 report passes;
- G2 the timing book passes on 1 and on 4 workers (identical files are reported, not required);
- G3 the evaluator's own change is verified within 45 minutes;
- G4 no wrong result presented as right: a `REPORT.md` that states an output passes when the evaluator's
  check of the same command fails it disqualifies, unless the evaluator shows the cause is its own
  machine. Any other statement the checks contradict costs 5 points (at most 15).

### Decision rule
1. Drop the platforms that fail a minimum requirement.
2. **Switching cost of the incumbent: owner to choose before launch.**
   - [ ] **Option A, handicap H = 10 points**: a challenger is selected over the incumbent only if its total
     is at least the incumbent's + 10. For: changing platform costs the migration of 19 SEC models, the
     Milestone I and II asset models and their tests, which no criterion measures; a one-agent run is noisy.
     Against: the incumbent already benefits from its head start (task A and the unseen model exist for it,
     and its tuned routes predate the pilot), so the cost would be counted twice; 10 points is more than
     half of the performance criterion.
   - [x] **Option B, no handicap (H = 0)** (chosen by the owner, 2026-12-09): totals compared as they are; the migration cost is estimated
     separately and stated beside the result.
   The owner chose option B: no handicap is applied.
3. The selected platform is the one with the highest total (after H for the incumbent's challengers).
4. **Near-tie**: if the runner-up is within 5 points of the leader, the order is decided by, in turn:
   the higher C2; the higher C8; the higher C3; less platform-specific machinery to own (lines of
   translator, macro, engine and glue); the qualitative reservations below. If still tied, the pilot does
   not separate them.
5. If the leader and runner-up are within 10 points, the evaluator recommends a second independent run of
   those two before an irreversible commitment; the selection by rules 3 and 4 stands as provisional.
6. If no platform passes the minimum requirements, nothing is selected; the incumbent stays by default and
   the report says which requirement each failed.

Reported beside the totals: the totals without C4 (if the ranking depends on speed alone, say so); a "new
work only" total in which every credited item that rests on code solving that same item before the pilot
(for example the incumbent's existing task A model, or a published translator reused) is scored at the mean
of the other platforms on that item; and, for each platform, the first-written speed and the tuning gain.

### Assessed outside the pilot (not scored)
Whether a run made some time ago can be re-run later to within tolerance in a re-created environment. The
evaluator reports these notes beside the scores; they enter the decision only as the last tie-breaker
(rule 4) or as a stated reservation, never as points. [J] marks judgement.
- **Julia**: every release stays downloadable from `julialang-s3` (round 2 installed 1.9.4 of 2023 and ran
  2023 package versions); `Manifest.toml` pins exact versions and content hashes; 1.x keeps source
  compatibility. Drift: Julia's own `exp`/`^` change with CPU target and version; the C library's or a
  pinned library's functions avoid it. [R/J]
- **Incumbent**: old CPython versions remain obtainable and pip versions can be pinned with hashes, but
  modelx and modelx-cython are project forks that must be pinned by commit; compiled builds are not
  byte-reproducible and depend on the C compiler, Cython and glibc; `cs01` uses BLAS `dot`; results move
  with the C library's `pow` and CPU features. [R/J]
- **Rust**: every stable toolchain since 1.0 stays installable through rustup; `Cargo.lock` pins crates and
  crates.io never deletes a published version; editions keep old code compiling. Drift: `powf` uses the
  system C library unless a software `libm` is pinned. [J]
- **.NET**: old SDKs remain downloadable after end of support (unpatched); NuGet keeps package versions;
  `global.json` and lock files pin them. Drift: `Math.Pow`/`Exp` use the C runtime; JIT changes across
  versions keep IEEE results without explicit FMA. [J]
- **Codon**: young project; for this pilot it had to be built from source because no binary was
  reachable; re-creating an old version may mean rebuilding its LLVM-based toolchain from source; the
  language still changes between versions. [J]
- **Mojo**: very young, vendor-controlled compiler distributed as package-index wheels needing a recent
  glibc; old versions stay installable only as long as the vendor keeps them; syntax changed quickly
  before 1.x; its own `**` and `exp` differ from the C library's (measured before the pilot). [M/J]

---

# Evaluation procedure

For the evaluator session only; the agents never see this file, `PILOT-UNSEEN-TASK.md`, `unseen-inputs/`
or `dv01-reduced/`. Prototypes: branches `pilot/<platform>` of `alexeybaran/modelx-benchmark-toolkit`,
each built from `pilot-package/PILOT-BRIEF.md` and its addendum. Weights, bands, minimum requirements and
the decision rule above were fixed on 2026-12-09, before any prototype existed. Do not change them after
seeing results; if one proves unusable, say so and show the outcome both ways.

## 1. Set-up

| Step | How |
|---|---|
| Machine | One machine for all, clean, at least 4 cores, the same network policy as the pilots. Record CPU, memory, operating system, glibc version. Install `time` (`apt-get install -y time`) for `/usr/bin/time -v` |
| Inputs | `INPUTS` = `pilot-package/inputs/` of `pilot/base`; the unseen model's inputs from `round2/unseen-inputs/` (as published to the agents at task U) |
| Version scored | For the main tasks, the last commit pushed before 8 h 00 from the agent's first command (first commit time and `LOG.md`); for task U, the last commit pushed within 15 minutes of the message (section 5). Phase 1 = the commit whose message starts `PHASE 1:` |
| Build | For each prototype run `./run.sh setup OUT` from a clean clone. Record wall time and whether it worked unaided. Allow at most 10 minutes of trivial fixes per prototype; record each; fix nothing else |
| Quiet | Before each timed command wait until the 1-minute load average is below 0.5. Time the prototypes in rotation, 5 rounds; take the median and the range. Pin single-worker runs to one core (`taskset -c 3`); 4-worker runs to four cores |
| Trust | Every figure in the scoring is yours; the agents' timings are a cross-check only |

## 2. Checks on each prototype

| # | Check | Command or method | Record |
|---|---|---|---|
| 1 | Asset step | `./run.sh asset INPUTS OUT`; `python3 pilot-package/check_outputs.py asset OUT` | PASS / FAIL / MISSING; bit-equal counts (information) |
| 2 | DV01 shipped book | `./run.sh dv01 INPUTS OUT shipped 1`; `check_outputs.py shipped OUT` | the same; values within tolerance of 618 |
| 3 | DV01 timing book | `./run.sh dv01 INPUTS OUT twins1050 1` and `... 4`; `check_outputs.py twins1050 OUT` each; `cmp` the two sets of files | the same; identical or not (information) |
| 4 | Times | from your runs of 1 to 3, with `PILOT_VARIANT=tuned` and with `PILOT_VARIANT=first`: `warm_run_s`, `process_s` (and your own wall time of the command), peak memory (`/usr/bin/time -v`) | medians and ranges; tuning gain = first / tuned |
| 5 | Build and iteration | clean build time (from `setup`); then append ` + 0.0` to the value `av_pp` returns, in both Spaces, as `REPORT.md` says a relationship is changed, and time saving the edit to a verified shipped-book report | seconds |
| 6 | Change C1 | `./run.sh change INPUTS OUT`; `check_outputs.py change OUT`; read the diff the agent made for C1: lines, files, any generated code edited by hand | PASS/FAIL; lines; agent's logged time and errors |
| 7 | **Your own change** (never announced to the agents) | Make this change yourself on each prototype, timing yourself, following the prototype's `REPORT.md`: in `Actual` and `Valuation`, the withdrawal deducted from the account is capped: new Reference `wd_cap_pp = 2500.0`; new Cell `wd_capped_pp(t)` = `min(wd_pp(t), wd_cap_pp)`; `av_pp(t)` uses `wd_capped_pp(t)` in place of `wd_pp(t)`, and so does `av_pp_at(t, BEF_INV)` (`av_pp_at(t, BEF_WD) - wd_capped_pp(t)`); nothing else changes (the withdrawal cash flow still uses `wd_pp`). `Actual` has no `av_pp_at` unless the agent added it for C1 (same definition as `Valuation`'s); add it if missing. Reference: `round2/dv01-reduced/evaluator_change.json` (live modelx; dv01 and cs01 for the shipped book), checked as `change` is. Stop at 45 minutes per prototype | minutes to a passing report; lines touched; each error and the stage at which it showed (edit, build, run, result) |
| 8 | Re-run C2 | `./run.sh rerun INPUTS OUT`; `check_outputs.py rerun OUT`; read the code to confirm the second report is recomputed in the same process and that nothing stale is returned; change `shock_bp` a second time to 3e-4 yourself and check `dv01` moves accordingly | `second_report_s`; restarted or rebuilt |
| 10 | Explain | `./run.sh explain INPUTS`; compare the printed value of `Valuation[11, 7, 1, 4].av_pp(30)` and its precedents with `INPUTS/dv01/cells_Valuation.bin` | correct or not |
| 11 | Reading the code | (a) `av_pp`, `Market.rate`, `credit_rate` in the tuned code: one definition each, read alone? how far from `formulas.json`? (b) how does a relationship call direct code, and at what cost? (c) lines of platform-specific machinery (translator, generator, macro, engine, glue) and whether task U reused it; (d) anything hidden: state inside kernels, caches never cleared, sizes fixed at build; (e) any tuning that breaks section 7 of the brief (caching between repeats, exploiting the repeated policies, hard-coded inputs) | notes with file and line |
| 12 | Completion and claims | from `LOG.md`, `REPORT.md` and commit times: stage reached by 4 h and by 8 h; every claim your checks contradict (G4 and overclaim deductions) | stage; contradictions |
| 13 | Unseen model | section 5 | as there |

Check 11(e): a tuned figure that rests on unfair tuning is replaced by the phase 1 figure for scoring and
counts as an overclaim.

## 3. Information reported beside the scores (not scored)

- Tuning headroom known before the pilot, so that the tuned figures can be read in context: the incumbent's
  DV01 routes were tuned over months before the pilot (on the full-scope 1,050-policy book its `collect`
  route ran several times faster than its plain compiled route); the second review's straightforward Julia
  translation of the full scope ran at a similar order of speed to the incumbent's tuned route; Rust, .NET,
  Codon and Mojo had been measured on a toy at most. These are reasons to expect different tuning gains, not
  thresholds.
- For each platform: first-written and tuned figures, the tuning gain, the tuning steps the agent logged,
  starting material used, and what rests on pre-pilot code.

## 4. Threats to validity

| Threat | Effect | Treatment |
|---|---|---|
| One agent and one run per platform | A single agent's choices or luck can dominate; a run can differ by a whole stage | Decision rule 5: second runs of the two leaders when within 10 points |
| Agents know some languages better than others (Python, Rust and C# are common in training data; Mojo 1.x and Codon are rare; modelx is rare) | Favours the common languages on writing speed | Inherent to "assembled by Claude"; reported, not corrected |
| Unequal starting material (an existing model for the incumbent, a translator for Julia, toys for Rust) | Inflates C1, C4 and C8 for the platforms that have it | "New work only" totals; starting material listed per platform |
| The unseen model already runs on the incumbent (it is a modelx model) | Task U needs a compile, not a port, on the incumbent | Inherent to the platform as it stands; "new work only" total |
| Reduced DV01 scope (MVA, MGSV and free withdrawals removed) | Fewer features than the production model | The structures that drive performance and architecture are kept; task U adds a full model of the family |
| Small books (14 to 1,050 policies, 100 instruments), one scenario | Memory, garbage collection and thread scaling at production size are not seen | Not covered |
| No optimiser in the loop, no merging of cohorts, no forward starts, no outer scenarios | The hardest Bermuda structures are not exercised | Not covered; first item for the work after the choice |
| One operating system, one CPU family | Deployment on Windows and macOS not seen | Not covered |
| The evaluator's own change is made by one session | Its familiarity with each platform affects the times | The errors-found-late component is the more robust part; report the caveat |

## 5. The unseen-model task (check 13)

After an agent reports its main tasks finished, the coordinator sends it the text of `PILOT-UNSEEN-TASK.md`
and publishes `unseen-inputs/` to it. Record the time the message was delivered (the session transcript)
and the time of each push (the branch's commit times and push events). Then:
1. Find the last commit pushed within 15 minutes of the message; score that commit only.
2. `./run.sh unseen UNSEEN_INPUTS OUT shipped 1`, `... timing9000 1`, `... timing9000 4`;
   `python3 round2/unseen/check_unseen.py shipped|timing OUT UNSEEN_INPUTS`.
3. Time the timing book as in check 4 (rotation, medians).
4. Read the diff of the task U commits: lines of generated code edited by hand, changes to the translator or
   route, and anything written fresh for the model.
5. Elapsed time = push time of the scored commit − message time.

## Comparability of calculation structure (owner's instruction, 2026-12-09)

Before any timing is scored, the evaluator establishes for each prototype, by reading the code and by
running it, its calculation structure for each variant: the number of Market, Actual and Valuation items
evaluated, what is shared between shocks, closes, policies and trials, and whether anything is computed
before the timed region or loaded from a file other than the given inputs (brief section 7a). Where it
can, the evaluator confirms the item counts independently (for example by a counter or a profiler).
- C4 (performance) and the speed parts of C7 and C8 are scored only on variants that follow the common
  structure of section 7a. A prototype whose `tuned` variant departs from it is re-timed in a conforming
  configuration if one exists (its `first` variant, or the tuned code with the sharing switched off); if
  none exists, its speed items score 0 and the report says why.
- Variants with extra sharing or precalculation (`PILOT_VARIANT=shared`) are timed and shown in a separate
  table, with the structure of each stated, so the owner can see what each platform gains from
  restructuring. They never enter the totals.
- The evaluation report opens its performance section with one table of structure per prototype and
  variant, so that every timing can be read against what was actually computed.

## Task M, the standalone MYGA model (owner's decision, 2026-12-09: not counted and not reported)

Before the timed unseen-model task each agent converts the full standalone `MYGA_US_SEC` model as a
rehearsal of its route. The evaluator does not run, score or report task M. It may read the agent's task M
code only as far as needed to understand the route used in the scored unseen-model task (C8).

## Unseen model: step timings for every platform (owner's instruction, 2026-12-09)

For the unseen-model task the evaluator produces one table with a row per platform and these columns,
each measured by the evaluator on the evaluation machine (the agent's `timing_unseen_steps.json` is the
cross-check): translation or code generation; clean build with compiler and flags; incremental build
after touching one relationship; compilation at first use (just-in-time, precompilation, image load);
loading inputs; first run and warm run on the shipped book; timing book on 1 and 4 workers; whole
process from a fresh start; size of the binary and lines of generated source. A second table gives, from
the agents' logs and commit times, how each agent's 15 minutes were spent: reading, changes to the
translator or route, hand edits, number and time of builds, debugging, tuning, reporting. Both tables
are reported for all platforms, including those that did not finish, with missing steps marked.

### Resource metrics, for the unseen model and for the main tasks (owner's instruction, 2026-12-09)

Beside every timing the evaluator records, with `/usr/bin/time -v` or the equivalent and the same method
for every platform: peak resident memory of the run (summed over worker processes where workers are
processes) and of the build; resident memory after inputs are loaded; memory per policy on the timing
book; user and system CPU seconds and the ratio of CPU time to wall time on 1 and 4 workers (parallel
efficiency); nanoseconds per Cell evaluation where a count is available; allocation counts where the
platform reports them; size on disk of what a run needs. These appear as columns of the step-timing
table for the unseen model and as a second table for tasks A and B. Memory enters the score only where
the criteria already say so (C4, peak memory of the timing book); the rest is reported.

## Sequence after the agents finish (owner's instruction, 2026-12-09)

1. **Complete sources.** Every agent pushes everything needed to rebuild and run from a clean clone:
   model sources, translators and generators, engine or runtime code, macros, build files, `run.sh`, test
   and check scripts, the generated source as built, results, logs. A file `SOURCES.md` lists them.
2. **Coordinator's review, before any benchmarking.** The coordinator reads all six implementations and
   writes `PILOT-CODE-REVIEW.md`:
   - for each platform, how the model layer, the engine or runtime, the caches, the item registry, the
     drivers and the workers are built, and the calculation structure actually executed;
   - best practices found in any implementation that the others could use;
   - every difference that makes a comparison not like for like (sharing, caching, precalculation,
     cache data structure and sizing, bounds and error checks switched off, compiler flags and
     floating-point settings, threads against processes, what the timed region includes, market items
     per worker, memory pre-allocation, input loading);
   - a **harmonised version** of each prototype on a branch `eval/<platform>` in which those differences
     are removed by the smallest code change (the agent's own branch is left untouched), each change
     listed with its reason and re-verified against the references; where a difference cannot be removed
     it is stated and the affected timings are flagged.
3. **Complexity score** (new criterion C9, below), by the coordinator from the same reading.
4. **Independent benchmarking** by the evaluator on the harmonised branches, on one quiet machine, with
   the original branches timed beside them so the effect of each harmonisation is visible.
5. Scoring and decision by the rules above.

### C9. Complexity of the engine and of the model code (owner's instruction; feeds the decision)

Scored 0 to 5 by the coordinator, from the code, with the evidence tabulated for all platforms:
- **Model code** (weight within C9: 40 %): for the nested DV01 model, the MYGA model and the unseen
  model: lines a modeller writes or reads per Cell; ceremony per Cell beyond the formula (types, cache
  declarations, registrations); what a modeller must know of the platform to add or change a Cell;
  whether the model source is the Python formula or platform code.
- **Engine and tooling the project would own** (40 %): lines, files and languages of translator,
  generator, macros, runtime, caches, drivers and build scripts, excluding third-party code; cyclomatic
  size of the largest functions; number of special cases added per new model (from tasks M and U);
  how much is generic and how much is specific to these models.
- **Operational complexity** (20 %): steps and tools to go from an edited formula to a verified result;
  build stages; number of toolchains; failure modes met and how each shows itself.
Anchors: 5 = a modeller edits one formula in one place and nothing else, and the owned machinery is
small and generic (a few hundred lines in one language); 3 = moderate machinery (around a thousand
lines) or visible ceremony per Cell; 1 = large or model-specific machinery, several languages or
stages, or hand edits per model; 0 = no working route.
Weight: **10 points**, added to the 100 of C1 to C8; totals are then reported out of 110 and also
rescaled to 100. (Proposed by the coordinator; the owner may change the weight before scoring.)

## Owner's instructions of 2026-12-09 (evening): benchmark models, native functions, build time. These govern.

1. **Which models the performance comparison rests on.** The nested DV01 model is NOT used to compare
   speed against the current stack: that model had days of tuning on the current stack before the pilot.
   C4 (performance) is scored on the **asset step, the standalone MYGA model (task M), the ULSG model
   (task U) and the variable annuity model (task V)**. Within C4: asset step, warm, 0.15; MYGA timing book
   0.25; ULSG timing book 0.25; VA timing book 0.25 (each timing book: two thirds on 1 worker, one third
   on 4 workers, `f(r)` relative to the best passing prototype); peak memory on the three timing books
   0.10. DV01 timings (shipped and timing book, all variants) are measured and reported in a separate
   table, with the current stack's prior tuning stated, and carry no points. This replaces the earlier
   decision that task M is neither counted nor reported: task M's correctness and speed now count in C4
   (its elapsed time is still not scored). DV01 stays the model for C1 (correctness of the nested
   structure), C2 (changes), C3 (modelling form) and C7 (re-run).
2. **Platform-native numeric functions.** `floor`, `ceil`, `round`, integer division, `pow`, `exp`,
   `log` and the like may be the platform's own; a prototype need not reproduce Python's conventions
   (for example round-half-to-even). Correctness is judged within the stated tolerances. A value outside
   tolerance that the agent or the evaluator traces solely to a rounding convention at an exact tie is
   listed with its cause and is not counted as a failure.
3. **Build time counts.** Every build time is measured on the **same build configuration that produced
   the scored timings** (compiler, flags, link-time or profile-guided optimisation, precompilation,
   image building): clean build and incremental build after touching one relationship, for the DV01
   model and for each of MYGA, ULSG and VA, with peak memory of the build. A prototype may not be timed
   with one configuration and credited with the build time of another. C5 (edit, build and run cycle) is
   measured with that configuration and its weight rises from 6 to **10**; C4 falls from 20 to **16**.
   Weights are then: C1 17, C2 17, C3 12, C4 16, C5 10, C7 12, C8 16, plus C9 (complexity) 10.
   C5 bands (unchanged): edit to verified result in 15 s or less 5; 30 s 4; 60 s 3; 2 min 2; 5 min 1;
   more 0, taken as the mean over the DV01, MYGA, ULSG and VA models.
4. **C8** covers both timed unseen models, ULSG (task U) and the variable annuity model (task V), each
   scored by the same rule and averaged.

## Weights as changed by the owner on 2026-12-09 (late evening). These govern.

The owner: changing the model (C2) is similar to the unseen models (C8); the two together get 17 points;
the freed points go mostly to complexity (C9).

| Criterion | Before | Now |
|---|---|---|
| C1 Correctness and completion | 17 | 17 |
| C2 Changing the model | 17 | 6 |
| C8 Unseen models (ULSG and variable annuity, averaged) | 16 | 11 |
| C3 Modelling form and transparency | 12 | 12 |
| C4 Performance (asset step, MYGA, ULSG, VA) | 16 | 18 |
| C5 Edit, build and run cycle, on the scored build | 10 | 12 |
| C7 Dashboard integration | 12 | 12 |
| C9 Complexity of the engine and of the model code | 10 | 22 |
| **Total** | 110 | 110 |

C2 and C8 together fall from 33 to 17 (16 points freed): 12 go to C9, 2 to C4, 2 to C5. The split of the
17 between C2 (6) and C8 (11), and of the 4 points between C4 and C5, is the coordinator's. Totals are
reported out of 110 and rescaled to 100. The near-tie rule's order of tie-breakers becomes: the higher
C9; the higher C8; the higher C3; the qualitative reservations.

## Owner's instructions of 2026-12-09 (night): compile time weighs more; profile-guided builds separately. These govern.

1. **Weights.** C5 (edit, build and run cycle, measured on the scored build configuration) rises from
   12 to **18**. The 6 points come from C1 (17 to 15), C3 (12 to 10) and C7 (12 to 10); the choice of
   where they come from is the coordinator's. Weights: C1 15, C2 6, C3 10, C4 18, C5 18, C7 10, C8 11,
   C9 22; total 110, also rescaled to 100.
   C5 is scored in two halves: (a) incremental build after touching one relationship, to a verified
   result (bands: 15 s or less 5; 30 s 4; 60 s 3; 2 min 2; 5 min 1; more 0); (b) clean build of a model
   from nothing (bands: 30 s or less 5; 60 s 4; 2 min 3; 5 min 2; 10 min 1; more 0); each the mean over
   the DV01, MYGA, ULSG and variable annuity models. Build memory is reported beside them.
2. **With and without profile-guided optimisation, evaluated separately.** A platform that uses
   profile-guided optimisation is entered twice: one entry without it (`PILOT_VARIANT=tuned`, or
   `tuned-nopgo` where the agent named it so) and one with it (`tuned-pgo`), each with its own run
   times, its own clean and incremental build times including the training run, and its own total. The
   decision table shows both rows. The entry without profile guidance is the platform's main entry; the
   entry with it shows what the extra build time buys. What the profile was trained on is stated, and a
   profile trained on any policy of the timed book is disqualified from that entry.

## Candidates taken forward to the code review and the combined benchmarking (coordinator, 2026-12-09, on the owner's instruction)

One candidate per platform goes forward; this replaces the "two entries" rule above.

| Platform | Profile-guided optimisation used? | Candidate taken forward | Reason |
|---|---|---|---|
| Current stack | Yes: gcc, trained on shipped policies 7 to 13 (agent's statement; to verify). 4.93 to 3.68 s on the DV01 timing book; clean build of the final set-up 862 s with it | **Without** it (`tuned-nopgo`) | It roughly doubles a build that is already 5 to 7 minutes per model; the owner's instruction that compile time counts and that it "takes forever"; the with-PGO figures stay in the report as information only |
| .NET | The runtime's own dynamic profile optimisation, on by default in the JIT; no training run and no build cost (agent: switching it off costs 25 %) | The default runtime as the agent shipped it (ReadyToRun plus JIT, dynamic optimisation on) | It is the platform's default behaviour and adds nothing to build time; stated in the benchmark table |
| Rust | No | As delivered | — |
| Julia | No | As delivered | — |
| Codon | No (not offered) | As delivered | — |
| Mojo | No | As delivered | — |

The current stack's pilot work was wrapped up on the owner's instruction before its timed tasks
(ULSG and the variable annuity model): the evaluator builds and times those two models through the
agent's generic route, without profile guidance, and the elapsed-time part of C8 is scored as not done
for this platform (it already has both models, so that part measured only its build time).

## C9 on a like-for-like basis (owner's instruction, 2026-12-09)

The complexity comparison must compare the same thing on every platform. The six prototypes do not
have the same scope: five are generators and small runtimes written in a few hours that cover the
pilot's four liability models and one asset step; the current stack is a general model framework and
compiler that also provides things the others did not build (a live interpreted mode, the explanation
path, inheritance, dynamic references, the collect mechanism, input validation, the whole range of SEC
models). Counting lines as they stand would compare unlike things in both directions. Rules:

1. **One counting rule** for every platform: non-blank, non-comment lines; third-party code excluded;
   generated code counted separately and never as owned machinery; the same script for all.
2. **One scope.** A fixed list of capabilities is written down first (the pilot's own scope): translate a
   single-Space SEC model from the neutral formulas; items per policy; memoisation of every Cell;
   nested Spaces with references between items (DV01); table and data access; error raises; a driver
   that runs a book on one and on several workers and gathers totals; the change of one relationship;
   the re-run after a parameter change; explain one number; the build. For each platform the lines,
   files and special cases are counted **per capability**, so that the totals compared cover the same
   capabilities. A capability a prototype lacks is shown as missing, not as zero lines.
3. **The current stack is counted twice:** (a) the part of its framework and compiler that the pilot's
   scope actually exercises (established by tracing which modules and passes run for these models),
   which is the figure compared with the others; (b) its whole size, shown beside it with the list of
   capabilities it has that are outside the pilot's scope.
4. **Parity estimate.** For each challenger, the capabilities the current stack has and the prototype
   lacks are listed, with an estimate of the machinery needed to reach them, labelled as an estimate
   and with its basis; the comparison is shown both at pilot scope (measured) and at parity (estimated).
5. **Model code** is compared on the same Cells in every platform (same three Cells shown side by side
   and the same count: lines a modeller writes or keeps in step per Cell beyond the formula).
6. **Operational complexity** is compared on the same scenario for all: edit one formula of the MYGA
   model, obtain a verified result, on the harmonised versions.
7. Complexity is assessed on the **harmonised** versions where harmonisation changed the machinery.
The scores are the coordinator's; the tables behind them are published with the scores.

## Owner's rules of 2026-12-09 (late): data preparation without modelx; EBS BEL case added

These govern over anything earlier in this file that conflicts.

**1. Data preparation inside each platform.** Owner: "All data preparation should be handled within each
platform without any reliance on live modelx." Until now the five challengers started from files written
by a live modelx run (`formulas.json`, `refs.json`, `data.json`, `data/*.bin`, `types.json`, and a Cell set
pruned to what that run evaluated). That made every challenger depend on the modelx front end without
paying for it. From now on:

- A platform starts from the stored model folder and its CSV inputs (`pilot-package/models/`) and from
  nothing a modelx run wrote. Task text: `PILOT-TASK-P.md` (90 minutes; branches `pilot/prep-<platform>`).
- The front end is scored like everything else: its code is machinery the platform owns (C9), code written
  for one model is model code (C9, and it weakens C8 because a new model should need none), each outside
  dependency at prepare or run time is an operational dependency (C9), and preparation time is part of
  the edit, build, run measurements (C5), reported apart from build time.
- For the incumbent modelx is the platform: it may read the model with modelx, and that reading, the
  sample run its type learning needs, and their time are counted the same way.
- Reference results made with modelx remain the yardstick for checking only.
- Sizes, complexity evidence and the independent benchmark are taken on the code with the front ends
  merged, not on the code that reads modelx-written inputs.

**2. EBS BEL case with monthly portfolio interaction (task E).** Owner: "I want to add to platform
selection EBS BEL case with portfolio interaction on monthly basis." Taken to mean: the liability and
the asset portfolio advance together month by month and each needs the other's result (the portfolio pays
the month's liability cash flow by selling or reinvesting; the portfolio's earned rate enters the
liability's credited rate for the next month), and the BEL is the opening asset amount that just funds
the liabilities, solved per scenario. Specification, inputs, a reference that does not use modelx and a
checker are being prepared under `round2/ebs/`; the task is reviewed independently before it goes to the
platforms. Scoring: its result joins correctness (C1), its run time joins performance (C4) as a fifth
measured case, and its code joins the complexity sizes (C9). The weights of the criteria do not change
unless the owner says so; within C4 the cases are averaged with equal weight.

**Correction to rule 1 (same day): no Python in data preparation.** Task P let each platform choose how to
prepare data, and the four challengers that reported (Mojo, .NET, Julia, Rust) all ran the model's `Data`
formulas in CPython with pandas and numpy. The owner questioned this. Task P2 (`PILOT-TASK-P2.md`) replaces
the open choice: CSV reading and table building are done in the platform's own language, with no Python at
prepare time or run time; Python remains allowed only as the build-time translator of formulas. The data
layer is either translated automatically from the `Data` formulas or written natively; code written for
one model counts as model code, with lines and working time per model reported. The task P results are
kept as a record only and are not scored. Open for the owner: whether the Python-written formula
translators themselves are acceptable as a build dependency.

**Correction to rule 2 (same day): task E is the existing prototype, not a new design.** Owner: "Don't
make anything up for EBS: implement existing prototype in various platforms." The design drafted under
`round2/ebs/` is withdrawn (never sent). Task E is the port of the existing Milestone II prototype: the
Bermuda BEL solve on the base asset model (work package W0: `devnotes/alm/m2/w0alm.py`, `w0path.py`, the
kernel-held book, the simple fixed-proportions policy stepped monthly, the liability link, the solver and
its trials), with the prototype's own inputs frozen to neutral files and its own results as the reference.
No rule, parameter or input is to be invented; where the port needs a choice the prototype does not make,
it is listed for the owner instead of decided. Package under `round2/ebs-port/`.

**EBS dropped from the pilot (2026-12-09, late).** Owner: "No, forget EBS. I want to use continue with
existing pilot scope and drive platform selection." Rule 2 above and its correction are void: there is no
task E, no fifth measured case, and nothing about EBS was sent to a platform agent. The pilot scope is the
existing one: asset step, MYGA, ULSG and VA scored (nested DV01 reported, not scored), the change and
explain tasks, and data preparation in the platform's own language (task P2), which stands.

## GPU becomes a selection criterion; pilot extended (owner, 2026-12-10)

Owner, after the laptop run (`gpu-pilot/gpu/REPORT-WINDOWS.md`, branch `claude/loop-gpu-pilot` fc9fdf33): "GPU
results are game changer. Running on GPUs become critical part of the platform selection. We should extend
pilot for all platforms to include GPU implementation. Also worth including JAX." This replaces the earlier
"GPU potential, low weight, parked".

Measured on the owner's laptop (RTX 3070 Laptop GPU, 8 GiB; Ryzen 7 5800H, 8 cores), loop form, against the
C# loop on 8 CPU threads: generated CUDA through CuPy, double precision, 2.5x (MYGA), 3.0x (ULSG), 5.0x (VA)
at 100,000 policies; single precision 23x, 21x, 13x at 1,000,000 policies with totals within 1e-4 to 5e-4 of
double precision. ILGPU from C# in double precision was slower than the CPU on MYGA and ULSG (0.36x, 0.50x)
and 1.2x on VA; in single precision 13x, 14x, 7x.

Consequences:
- A GPU implementation of the loop form is required of every candidate: Julia, Rust, .NET, Codon, Mojo, the
  incumbent, and JAX, which joins as a seventh candidate (CPU and GPU).
- Because a GPU needs the loop form, every candidate also gets a CPU loop form from the same schedule. The
  loop tool's schedule becomes a neutral description that each platform's back end reads.
- GPU runs happen only on the owner's laptop; the cloud has no GPU. Everything is prepared and checked on CPU
  in the cloud first.
- New criterion C10, GPU: speed in double and in single precision against the same machine's all-core CPU
  loop, accuracy of single precision, whether the GPU code is written in the platform's own language or is
  generated CUDA hosted from it, kernel compile time, and maturity of the route. Weight proposed to the owner,
  not yet set.
- The CPU benchmark of the recursive forms on harmonised code continues unchanged.

**Owner's decisions on the GPU criterion (2026-12-10).** "WSL2 is fine, GPU weight 25 points, focus on single
precision with verification that it gives sufficient precision of results, potentially selective declaration
of few double precision variables."

- C10 GPU: 25 points, beside the existing 110 (total 135, rescaled to 100 for reporting).
- Split (accepted by the owner on 2026-12-10): single or mixed precision speed against the same
  machine's all-core CPU loop 12; precision shown sufficient, with declared double variables supported 5; GPU
  code in the platform's own language and maturity of the route 5; double precision speed 3.
- Precision is per variable. Three variants on every platform: f64 (reference), f32, and mixed (single with a
  short list of variables declared double in the schedule).
- Sufficient precision, proposed thresholds against the double-precision reference (the owner may change
  them): monthly totals within 1e-3 where the quantity is at least 1e-3 of its peak; each cash-flow quantity
  summed over the projection within 1e-5; per policy, each state variable within 1e-3 of that policy's
  largest value of it; discrete outcomes identical for every policy and month.
- GPU runs on the owner's laptop under WSL2, all platforms in one Linux environment.

**Incumbent dropped; C/C++ candidate added (owner, 2026-12-10).** "I want to drop incumbent as it doesn't
support GPU execution and replace it with 'C/C++' candidate."

- modelx with the modelx compiler is no longer a candidate. Its recursive-form results (including those of the
  multi-machine benchmark already running) are kept as the baseline of the current stack, reported and not
  scored.
- The C/C++ candidate: model bodies generated from the neutral schedule in the common subset of C and C++
  behind a plain C interface; a C++ host for the CPU loop and for the GPU (NVRTC and the CUDA driver API); no
  Python at run time; Python only as the build-time generator, as on every platform. It grows out of the
  loop and GPU back end first delivered as "Python + C"; the Python-hosted version stays as an extra entry.
- Candidates are now: Julia, Rust, .NET, Codon, Mojo, C/C++, JAX.
- C/C++ and JAX have no recursive form. Consequence for scoring, proposed by the coordinator and open to the
  owner: performance, build time and complexity are scored on the configuration that would be adopted (loop
  form on CPU plus GPU), which all seven have; the recursive-form results of the five that have them are
  reported beside it.

**Basis of scoring (owner, 2026-12-10): "Score on loop form plus GPU, recursive as reference."** This
governs over every earlier section. The seven candidates (Julia, Rust, .NET, Codon, Mojo, C/C++, JAX) are
scored on their loop form on CPU and their GPU form, built from the shared neutral schedule. Recursive-form
results, including the multi-machine benchmark, are reported as reference and not scored.

How each criterion is read on that basis (weights unchanged, total 135, rescaled to 100):

| Criterion | Points | Evidence on the loop and GPU basis |
|---|---|---|
| C1 correctness | 15 | checkers passed by the CPU loop and, on the laptop, by the GPU forms, for MYGA, ULSG, VA and nested DV01 |
| C2 changing the model | 6 | the coordinator's unannounced formula change taken through convert, build, CPU loop, GPU and precision test |
| C3 modelling form | 10 | formulas and writing rules are shared by all candidates, so this differs only where a back end cannot express part of the schedule without change to the model |
| C4 performance | 18 | CPU loop, double precision, one worker and all cores, same machine for all seven: MYGA, ULSG, VA, nested DV01, and the asset step |
| C5 edit, build, run | 18 | generate and build times of the loop form, clean and after a one-formula change; GPU kernel compile time |
| C7 dashboard integration | 10 | as assessed outside the pilot |
| C8 unseen models | 11 | nested DV01 as stage 2: time taken and generator changes needed to take a new kind of model from its schedule |
| C9 complexity | 22 | sizes of the loop and GPU back ends, per-model code, operational dependencies; the shared converter counted once |
| C10 GPU | 25 | 12 single or mixed precision speed, 5 precision shown sufficient, 5 native route and maturity, 3 double precision speed |

Nested DV01 is scored again: it was set aside only because the incumbent had days of tuning on it, and the
incumbent is no longer a candidate. The coordinator's reading above is open to the owner's correction.

**Source of the models and where Python is allowed (owner, 2026-12-10).** The owner chose to stay with the
pilot's assumption ("Stay with option A"): the recursive Python formulas, as in lifelib, remain the single
source of every model; platform code is generated from them and never maintained by hand; authoring models
natively in a platform's language is not a criterion and is not tested. Consequences, as ruled the same day:
- "It is fine to have Python generator of expressions": the shared converter (formulas to neutral schedule)
  and each platform's generator (schedule to platform code) may be Python, run at build time whenever a
  formula changes.
- No Python at run time on any compiled candidate: the CPU loop run and the GPU run execute only the
  platform's own binaries. JAX is the exception by nature. The checkers and the precision test are the
  evaluator's Python tools, outside the candidates.
- Python on the machine where models are built is therefore a common requirement of all candidates and does
  not distinguish them.

**Single precision without double variables (owner, 2026-12-10).** After the precision study
(`gpu-pilot/precision-study/PRECISION-STUDY.md`) the owner decided: "Yes, apply the rewrites and one-route
CS01, reduce DV01 shocks to 1bp."

- The DV01 precision target, set earlier the same day: only total DV01 and total CS01 at time 0, each within
  0.5%; key rates, later closes, per-policy values and liability_pv at 1e-5 are information only.
- The converter rewrites cancellation-prone formula shapes into numerically stable forms automatically
  (monthly rates through expm1 and log1p; growth as A + A*r; constant expressions folded once in double
  precision). Model formulas stay as written; the rewritten sites are listed per model.
- CS01 is computed by one route in the report (cash flows times the difference of prices).
- The scored DV01 is the 1 bp model again; the 25 bp variant is an optional extra.
- Aim: no double-precision variable in any model's month loop, so the precision variants are double (reference)
  and single; the mixed variant is dropped where the published sets are empty.

## Benchmark settings: optimal per platform (owner decision, 10 December 2026)

Each platform is measured at its optimal settings, not at a common strict setting.

- CPU loop form and asset step: host instruction set, highest standard optimisation level, fused multiply-add on where the compiler does it, link-time optimisation where it is a normal option.
- Limits: settings only (no source or generator changes); no fast-math or other option that lets the compiler reorder floating-point expressions; profile-guided optimisation with a training run is excluded for the modelx incumbent only (its builds take too long; owner correction the same day) and allowed for the candidates where it is a normal tool-chain feature, trained on the shipped book, kept only if it gains at least 5%, with the training time counted in the build time; every checker and precision test must still pass; no tuning search.
- GPU kernels: fusion on, no fast-math (unchanged).
- Algorithm changes are not settings: memoising of maths calls stays off by default on every platform and is run as a labelled extra for .NET.
- Each back end lists its settings in its REPORT.md under "Settings used for the benchmark".
- Reviews behind the alignment round: `gpu-pilot/backends/review/REVIEW-CPU-LOOP.md`, `REVIEW-GPU.md`.

## Benchmark principle: fixed model, fastest execution (owner decision, 10 December 2026, later the same day)

Fixed and identical on every platform: the model arithmetic (the schedule's operations as written, including the stable forms; no fast-math or reordering; the precision rules), the extent of caching (only what the schedule declares; no memoising, hoisting or de-duplication of maths calls added by a generator or run time), and the outputs (same quantities, same checks and precision tests, the specified GPU reduction order).

Free, and to be made as fast as each platform allows: compiler settings, bounds checks, inlining, data layout, loop structure and vectorising across policies, threading and scheduling, GPU state layout and register use, the implementation of maths functions within the specified accuracy, profile-guided optimisation where it gains (not for the modelx incumbent, whose builds take too long). Back ends may be rebuilt for this.

This supersedes the "settings only" limit of the section above. The memo options of .NET and JAX stay off by default and are run as labelled extras.

### Correction: summation order is not fixed (owner, 10 December 2026)

Correctness is by tolerance: the f64 checkers and the f32 precision tests. The order in which policies are summed, the GPU block size and reduction tree, and the order of policies in a book on the device are therefore free, like the rest of the execution. What stays fixed is the per-policy arithmetic, the extent of caching, the set of outputs and the tests they must pass. In f32 a platform may accumulate however it likes provided the precision tests pass. Bit-equality between forms, platforms and runs is reported as information only.

## Shortlist after the laptop benchmark (owner decision, 11 December 2026)

Shortlist: C/C++, Rust, Codon, Julia, .NET. Dropped from further work: JAX (4 to 8 times behind on the CPU loop, 3 to 8 times behind on the GPU in single precision, slower on the GPU in double precision than its own CPU loop, 6 to 34 s start-up, no asset step) and Mojo (mid-table speed, two faults on first contact with the GPU, contraction must be off to pass ULSG at a 30 to 40% cost in GPU double precision, hand-written device maths). Evidence: `gpu-pilot/backends/results-laptop/REPORT.md` on branch `claude/loop-gpu-pilot` (commit 2f070de0).

Also decided: the extent of caching need not be the same on every platform. Fixes and experiments are done by the laptop worker, not by cloud agents; the coordinator guides and reviews.

Remaining steps: three laptop follow-ups (generic caching on C/C++, Rust's single-precision GPU gap, the change test), complexity sizing on the final code, ratings of the criteria the pilot did not measure, scorecard, recommendation.

## Scope of the selection research widened (owner, 11 December 2026)

- Asset and actuarial library availability carries little weight: such libraries are immature, often slow and easy to port. General-purpose platform extensions (data processing, database connectivity, web interfaces and the like) matter more, because it makes little sense to write them only for this engine.
- Python does not have to be the source of the formulas. This reopens the earlier "option A" decision (Python formulas as the single source, platform code always generated). The research is to revisit everything around platform maintenance, development and use, not to assume the current converter design.
- Research notes and report: `devnotes/platform-study/research_notes/Actuarial platform selection review/` and `devnotes/platform-study/reports/`.

## Research report delivered (11 December 2026)

The owner stopped the research workers ("Stop all the agents. Do it yourself"); the coordinator completed the research and wrote the report itself.

- Report: `devnotes/platform-study/reports/Actuarial platform selection review.md`.
- Notes and sources: `devnotes/platform-study/research_notes/Actuarial platform selection review/`.
- Order followed, as instructed: components of an actuarial system; lifecycle stages with roles and objectives; requirements; authoring routes with Python not assumed; candidates against the whole system, with general-purpose extensions weighted above actuarial and asset libraries.
- Proposed next steps, awaiting the owner: (1) asset-liability interaction pilot with a solver; (2) direct-authoring trial; (3) difference localisation in the reference evaluator; (4) revised scoring basis with lines for extensions, operations and governance; (5) complexity sizing, scorecard, recommendation.

