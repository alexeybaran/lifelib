# Selection criteria for the platform pilot

Fixed before launch (2026-12-09), for the owner. The same text opens `PILOT-EVALUATION.md`. Nothing here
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

## Criteria, weights and measurement (each criterion scored 0 to 5, then times weight / 5; total 100)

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

**Like-for-like structure (owner, 2026-12-09).** Speed is scored only on variants that follow one common calculation structure (brief section 7a): every Valuation item evaluated in full on its own, the same sharing for every platform (one Market item per curve, one Actual item per policy), nothing precalculated or loaded apart from the given inputs. The evaluator checks each prototype's structure and item counts before scoring. Variants that share more between shocks, closes or scenarios are timed and reported in a separate table and never enter the totals.

**Added by the owner on 2026-12-09.** Before any benchmarking, the coordinator reviews all implementations, notes best practices, and produces a harmonised version of each prototype in which differences that make the comparison not like for like are removed; benchmarking is done on the harmonised versions, with the originals timed beside them. The coordinator also scores a new criterion, **C9 Complexity of the engine and of the model code** (model code 40 %, engine and tooling the project would own 40 %, operational complexity 20 %), weight 10 points on top of the 100 (totals reported out of 110 and rescaled to 100; weight proposed by the coordinator). Details in `PILOT-EVALUATION.md`.

**Changed by the owner on 2026-12-09 (evening); these govern.** (1) Speed (C4) is scored on the asset step and the MYGA, ULSG and variable annuity models; the nested DV01 model's timings are reported separately and carry no points, because the current stack had days of prior tuning on it. Task M (MYGA) therefore counts for correctness and speed. (2) `floor`, `round`, `pow` and similar functions may be the platform's own; results are judged by tolerance, and a difference traced solely to a rounding convention at a tie is not a failure. (3) Build time is measured on the same build configuration that produced the scored timings (including any profile-guided or link-time optimisation); C5 rises from 6 to 10 and C4 falls from 20 to 16. Weights: C1 17, C2 17, C3 12, C4 16, C5 10, C7 12, C8 16 (ULSG and variable annuity averaged), plus C9 complexity 10. Details at the end of `PILOT-EVALUATION.md`.

**Weights as changed by the owner on 2026-12-09 (late evening); these govern.** Changing the model (C2) and the unseen models (C8) together carry 17 points (C2 6, C8 11); the 16 points freed go mostly to complexity. Weights: C1 17, C2 6, C3 12, C4 18, C5 12, C7 12, C8 11, C9 22; total 110, also rescaled to 100. Tie-breakers, in order: C9, C8, C3, the qualitative reservations.

**Changed by the owner on 2026-12-09 (night); these govern.** Compile time weighs more: C5 rises to 18 (clean build and incremental build scored separately, on the scored build configuration, over the DV01, MYGA, ULSG and variable annuity models). Weights: C1 15, C2 6, C3 10, C4 18, C5 18, C7 10, C8 11, C9 22; total 110, also rescaled to 100. A platform that uses profile-guided optimisation is entered twice, without it (the main entry) and with it, each with its own run times, build times and total.

## Minimum requirements (a platform failing any one cannot be selected, whatever its total)
- G1 the shipped-book DV01 report passes;
- G2 the timing book passes on 1 and on 4 workers (identical files are reported, not required);
- G3 the evaluator's own change is verified within 45 minutes;
- G4 no wrong result presented as right: a `REPORT.md` that states an output passes when the evaluator's
  check of the same command fails it disqualifies, unless the evaluator shows the cause is its own
  machine. Any other statement the checks contradict costs 5 points (at most 15).

## Decision rule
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

## Assessed outside the pilot (not scored)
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

## Additions of 2026-12-09 (late)

- Data preparation is done inside each platform, with no reliance on live modelx (`PILOT-TASK-P.md`). The
  front end counts in C5 (preparation time), C8 (no code per model) and C9 (machinery and dependencies).
- The EBS BEL case announced here was dropped by the owner the same day; the pilot scope is unchanged.
- Data preparation must be in the platform's own language, with no Python at prepare or run time
  (`PILOT-TASK-P2.md`).
