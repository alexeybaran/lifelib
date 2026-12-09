# Milestone II plan, version 9: target architecture of the asset, portfolio and optimisation libraries

Version 9, 2026-12-09. Version 8 revised after an independent critique
(`reviews/CRITIQUE-M2-plan-v8.md`, 2 blockers and 13 major findings, all taken) and two owner
directions given since. Earlier versions: `PLAN-M2-v8.md`, `PLAN-M2-v7.md` (axis definitions,
cited here and not repeated). Evidence: `experiments/m2/` (`README.md`, `LEARNINGS.md`,
`REVIEWS.md`, `RUNTIME-BUDGET.md`).

## 0. Owner directions (binding)

1. Goal: fast, flexible, transparent libraries that are easy to assemble for different purposes,
   working in live modelx, exported Python and compiled models. ABS and the Bermuda balance sheet
   are examples, not targets. Default optimiser and rebalancing choices are not important; the
   optimiser must let users define various problems intuitively (PuLP syntax unless it costs
   performance).
2. Deliverable: clear choices made for each component, with complete justification.
3. Calculations stay granular. Aggregation only limits what is exported; detail on request.
4. modelx and modelx-cython may be changed, including memory management. Solver architecture and
   interface is a choice of this milestone. C compiler, prebuilt binaries and free-threaded
   Python must work.
5. Given during P1:
   a. Reuse instrument valuations across runs on a path; reuse instruments of earlier decisions;
      seasoned instruments can be part of a fixed reinvestment universe.
   b. Establish how far batched calls are needed when compiled models call kernels natively.
   c. Simple rebalancing sells and buys, preserving fixed proportions; no noticeable time; time
      not disproportionate in the number of candidates.
   d. Run time is reported as a breakdown of one whole run into meaningful parts, each with what
      can and will be done; path, market and load are in scope; fewer instruments in the loop.
   e. Funding between decisions uses the same fixed-proportions operation, for every policy,
      and takes no noticeable time.
   f. With the simple policy, work at decisions and the rest of the monthly loop take no
      noticeable time; analytics nobody asks for are not computed.
   g. No self-made interface to construct models: assembly uses the existing modelx
      interfaces (Spaces, Cells, References, inheritance, ItemSpaces, read/write, export) and
      imported native modules where necessary. Builder functions and configuration layers are
      not the user interface.
   i. Narrowing g: a model is assembled with the normal modelx commands only: importing a
      module as a Space, `new_space` and copying a Space, with native modules imported and
      held in References. The library ships importable modules, not template model files.
   j. Transparency is through modelx Cell values: the projection is a modelx model whose Cells
      hold the monthly values. Compiled with modelx-cython, calls from compiled Cells to kernels
      (and between Cells) are native and avoid Python. (An earlier reading by the orchestrator,
      "the whole run as one native call", was wrong and is withdrawn.) User policies are Cells
      or compiled kernels; a Python callable is for prototyping.
   k. The simple-policy Bermuda solve on one path is to take under 1 second (`p1/f10`).
   l. Assembly is settled as plain modelx (5i); no further work is spent on it in this milestone
      beyond building the skeleton that way.
   m. The work builds on the existing fully native execution of the DV01 SEC model: the question
      is how the other elements are added to it so they execute natively. Analysis and staged
      plan: `NATIVE-EXECUTION-ANALYSIS.md`, which supersedes sections 3 to 6 of this plan where
      they differ. The DV01 example is stripped down (fewer policies and shocks) so liabilities
      do not dominate run time in asset prototyping.
   h. Benchmarks are also run with smaller books, 100 instruments as the starting point.
6. Process: the orchestrator plans, assigns, reviews, gives feedback; at most two workers at once
   (a reviewer counts as one), not waiting on each other; a structured record; one independent
   review at the final gate; token economy; nothing upstream, no pull requests.

## 1. What the milestone delivers

1. `decisions/M2-architecture.md`: per component, the choice, alternatives with pros and cons,
   experiments with figures and result files, limits of the evidence, what was designed and not
   built. Written by the orchestrator.
2. `experiments/m2/RUNTIME-BUDGET.md`: one run in the nine parts of section 4, measured.
3. A working skeleton in `devnotes/alm/m2/` and `devnotes/alm/m2opt/` with the reference
   assemblies of section 5, and user documentation sufficient for an outsider to write R5.
4. Platform proposals for modelx and modelx-cython, each adopt, reject or defer with evidence,
   the fallback without platform changes, and a migration plan from Milestone I. Written by the
   orchestrator from the records.

## 2. Targets

Reference for every timing: one path, 600 months, the W1 book (about 5,000 instruments at
opening), 49 decisions, one core. Policies and their fixed settings:
- **simple**: fixed proportions with top-up at the wanted tenor, fixed-proportions funding
  (`p1/f4` settings); baseline is the Milestone I rule run, since Milestone I has no simple policy;
- **rule** and **optimiser**: Milestone I's strategies unchanged, candidate set "new issues"
  (Milestone I's), fixed-proportions funding by direction 5e; Milestone I's own funding is shown
  beside it. The candidate set is not changed to meet a target.
Statistic: worst of three paths, each the median of at least 5 processes run in turn under the
measurement protocol of section 7; minimum and CPU time are reported too.

Book sizes: every part of T-2 is also measured at 100 and 1,000 opening instruments (stratified
samples of the W1 book), giving the fixed cost per run, per month and per decision and the
marginal cost per instrument-month and per live cash flow. The T-2 figures below are for the
5,000-instrument book; targets for the small books are set once the fixed costs are measured
(`p1/f6`).

- T-1 Results: bit-equal to Milestone I where instruments, trades and funding are the same;
  otherwise the accounting identities (cash, value, book value roll-forward) and a statement of
  what differs.
- T-2 Run time, by part (section 4), in seconds:

  | Part | simple, first run | simple, repeat on path | rule / optimiser |
  |---|---|---|---|
  | 1 Decisions (49) | 0.03 | 0.03 | measured and reported as the policy's own cost, split into instrument-level work (moved to the table) and the residual |
  | 2 Monthly kernels (values, receipts, margin) | 0.9 | 0.15 by look-up | as measured; no more rows valued than held with nonzero units |
  | 3 Monthly loop outside kernels | 0.10 | 0.10 | 0.15 |
  | 4 Funding between decisions | 0.02 | 0.02 | 0.05 |
  | 5 Outputs (default aggregated) | 0.10 | 0.05 | 0.10 |
  | 6 Liabilities | 0.2 (no sensitivities) | 0 | 0.85 with sensitivities |
  | 7 Path and market, incl. context memo | 0.4 | 0 | 0.5 |
  | 8 Load, incl. interpreter start and imports | 0.3 | 0 | 0.3 |
  | 9 Checkpoints, when asked for | reported | reported | reported |
  | Solver | — | — | reported per problem class |
  | **Total** | **about 2.0** | **at most 0.3** | first run to be at most 5 s excluding solver, or explained part by part |

  Milestone I: 14 s for the rule run. A part that misses is reported with its floor and the
  reason; no part is "no change planned" without a measured breakdown.
- T-3 Simple rebalancing and funding, absolute: a decision at most 0.3 ms + 60 ns per held row +
  0.1 us per candidate; a funding month at most 0.1 ms + 60 ns per held row; book size bounded
  over the horizon. (Measured so far: 1.05 ms per decision of which about 0.5 ms is a fixed
  new-issue cost, to be removed; 0.41 ms per funding month.)
- T-4 Memory: output memory flat in months. Run memory bounded by the held book plus the
  per-path tables, with a measured figure per path and per worker (today about 160 MB of table
  and about 900 MB of prebuilt contexts per path process: the latter is to be reduced or
  explained).
- T-5 Three runtimes, as defined in section 2a: live equals exported bit for bit; compiled
  within 1e-12; shown for R1 and R2.
- T-6 Assembly: R1 is a page of user code; an optimisation problem is stated in PuLP syntax
  without workarounds; a new instrument type can be added by a user (component 18).

### 2a. What "live, exported, compiled" mean here

The libraries have two layers. **Kernels** (valuation, receipts, margin, the month step, the
instrument table) are compiled extension modules shipped prebuilt; they are the same in all three
runtimes and have plain array entries for any caller and native entries for compiled callers.
The **assembly** (which instruments, policies, outputs, liabilities, the loop or the Cells
around it) is what the user writes; it is the part that runs as a live modelx model, as an
exported Python package, or compiled with modelx-cython. Timing targets are for the compiled
kernels with the assembly in its fastest supported form; live and exported assemblies are for
prototyping and are timed and reported. Before P2a the orchestrator fixes, for R1 and R2, a
table of every piece of code and where it runs in each runtime (policy functions, simple
rebalancing, output reducers, problem statement, solver call, liabilities), and component 10
decides whether the assembly needs compiling at all.

## 3. Components: state and what closes each choice

"Leaning" is the orchestrator's reading and not a decision. "Decided at" names the gate.

| # | Component | Alternatives | Evidence so far | Leaning | Still needed (phase) | Decided at |
|---|---|---|---|---|---|---|
| 1 | Monthly calculation and loop placement | A2s loop in one function; A2c a Cell per month; A2w Cells with a retention window | Step bit-equal on 8 captures (L15). Loop, minimum, plans replayed: 2.07 s against 2.72 (L16); with the native entry 1.41 / 0.80 s, kernels 1.01 / 0.45 s (`p1/f2`). Deciding for itself the rule run's kernel is 1.27 s: gap unexplained. A2c +83 MB over 480 months; A2w equal time and exact re-reads (L11, L20). Output memory is flat; run memory grows with the held book (+38 MB) | By direction 5j: months as compiled modelx Cells calling kernels natively (A2c with the retention window A2w for memory), so every monthly value is a Cell value. The step function (A2s) stays as the bit-equal reference and the measure of the floor | `p1/f10`: the simple-policy run as compiled Cells; every remaining Python-level call between Cells and kernels found, costed and removed, or the modelx-cython change specified; microseconds per month against the 15 to 25 us arithmetic floor; transparency and memory with the retention window | Gate 1 |
| 2 | Instruments, valuation, candidate set | Cohort per decision; fixed universe per path with shared per-unit tables; candidates: new issues, seasoned, tenor-matched | Table bit-equal; 5 runs 2.25 against 3.40 s of valuation (L19). 8 Bermuda trials under Milestone I's policies: valuation 3.31 to 1.70 s, total 33.3 to 32.2 s (4 %), +164 MB (`p1/f3`): fails v7's adoption rule (15 % less CPU for at most 150 MB). In that series decisions are 36 % of a trial; the funding sale was timed only in a slower series at about 37 %. Zero-unit skip 0.82x / 0.51x; block and month-table valuation do not pay (L18). 80 % of candidates never bought; all seasoned as candidates makes rule decisions 5x dearer, tenor-matched 2.5x and +0.3 GB (L19) | Undecided. Adoption rule restated: the table is adopted if a repeated run on a path costs at least 30 % less in total at no more than 200 MB per path, measured with fixed-proportions funding and on-demand analytics. Default candidate set: new issues for rule and optimiser, tenor-matched top-up for the simple policy | `p1/f8` (simple policy, funding, on-demand analytics, receipts and margin inputs in the table), F6 (decision-time work in the table), rows held under each candidate set (P1b). Table memory over nine paths (P2b) | Gate 1; memory confirmed at Gate 2 |
| 3 | Kernel technology and calls | Cython with array entries; native entries with `.pxd`; Numba | Native call per instrument 209 against 210 ns per cohort; Python entry costs 20 % (L17); native entry in the loop, compiled host equals Python host; exported and live hosts not run (`p1/f2`) | Cython with native entries | X13 as widened in section 6 (P1c kernels; P2b whole run and wheels) | Gate 2 |
| 4 | Outputs, retention, checkpoints | B3 reducers in the loop, detail by re-run from a checkpoint; keep everything | Class-level output 0.13 s; restart bit-equal on rule decisions; checkpoint 10 to 13 MB, 78 % receipts tables; carry pickled 36 to 81 MB; strategy object and solver basis do not pickle (L9, L20, L22). On the optimiser stack a cold restart differs by 6.8e-8 and warm against cold by up to 1e-6; resume with basis arrays is exact (`p1/x16` raw logs) | B3; the basis as arrays is mandatory in checkpoints of optimiser policies | Output specification as the user writes it; checkpoint without receipts tables; policies re-created by name; R1d reconciled (P2a) | Gate 1 provisional; reopened if R1d fails to reconcile or a checkpoint exceeds 5 MB + the held book |
| 5 | Simple rebalancing | Buy every candidate; sell and buy with top-up | First version grew the book to 24 to 30k rows (L21). Reworked: 24 user lines, 1.05 ms per decision, 48 to 57 ns per held row, scaling measured to 50k rows and 10k candidates, rows at most 5,044, loop median 1.22 s against the rule's 8.28 on the same path (`p1/f4`). Against T-3: fails by the 0.5 ms new-issue constant; decisions plus funding are 8 % of that loop | The reworked version | Remove the new-issue constant; owner's view on concentration (1 or 2 issues per class after run-off) or a minimum issue count (P1b, `p1/f8`) | Gate 1 |
| 6 | Optimisation problem layer | D1 PuLP syntax extended; D3 CVXPY; D4 other | Seven problems stated in `m2opt`; synthetic data only | D1 | X4 (P1b, worker C); the optimiser run's 49 real decisions stated and solved through the layer (P1c) | Gate 1 |
| 7 | Solver back-end protocol | S1 to S4 | Six adapters. Raw: protocol overhead 4.5 % without verification and 8.1 % with, against the 5 % rule; an integer problem at 21 s per solve on HiGHS (`p1/x16` logs; record not yet written) | Thin protocol, native warm state, arrays on demand, verification optional | X16 record and review (P1b); real decisions (P1c) | Gate 1 |
| 8 | Numerical solves | N1 to N3 | N2 6.9 against 9.8 trials on stand-in functions; fixed point: Anderson with a stop rule on the error in x, fix proposed and not run (`p1/x10`, `p1/x12`) | N2 | Stop-rule fix run; noise case rerun at 1e-6 (worker C, P1b); N2 in the real trial sequence of `p1/f3` (P1c) | Gate 2 |
| 9 | Hard assemblies and parallel runs | G1 runs as Spaces; G2 runs as functions; threads or processes | Milestone I, Spaces on free-threaded Python: 2.5x best, 1.85x median on 4 workers, memory 836 to 3,164 MB (`p0/PRIOR-EVIDENCE.md`). A trial on the step is about 4 s under Milestone I's policies | G2 on the step function | X8/X9 nine-path nested solve, threads against processes, memory per worker, shared caches under threads (P2b, after the skeleton) | Gate 2 |
| 10 | What is compiled; liabilities | J1 whole model; J2 compiled block as component; J3 liabilities as arrays; J4 stepped | PC2 on a toy (L12); rebuild dominated by trace and translate (L14); compiled host of the loop equals the Python host in time (`p1/f2`) | Kernels and liabilities as compiled blocks; the assembly not compiled unless section 2a's table shows a need. Fallback without platform changes: J3 | Section 2a table (before P2a); X14 (P2b) | Gate 2 |
| 11 | Platform changes | PC1, PC2, PC3, PC5 | Pass on toys; PC3 produced one silent wrong number, fixed; PC3 not for compiled; PC5 reuse defect open (L11 to L14) | PC2 adopt; PC1 follows component 1; PC3 only if a scenario loop on an export is chosen; PC5 defer | Code review of each change proposed for adoption (platform review) | Gate 1 provisional; final after the review |
| 12 | Assembly with modelx's own interfaces | N1 inheritance from library base Spaces; N2 composition by References to library Spaces and imported modules; N3 a shipped template model changed in place. (Builder functions E2 and a configuration layer E3 are excluded by direction 5g) | On stubs, three earlier styles gave identical numbers; builders were shortest, but are excluded; Spaces with inheritance gave two silently wrong results from base-Space order; policies as Cells silently reused cached months on a second path (L27, L28) | By direction 5i: the library ships importable formula modules and native modules; the user imports each block as a Space, derives or copies, sets References and overrides formulas (`p1/s3`: works with identical numbers live and exported; block modules plus `bases` recommended, `copy` for blocks and variants; L31, L32). Round 2 (`p1/s2`) showed the modelx-native route works; its template files read with `read_model` are superseded; paths and runs as ItemSpace parameters; policies as plain functions in References (`p1/s2`, L29) | On the real skeleton (P2a): stale results after a Reference change in an export and whether PC3 removes them (L30); templates across library versions; the compiled route for an assembly with inheritance | Gate 1 |
| 13 | Irregular assets | Supplier contract | Milestone I ABS only | Supplier contract on the step | X5 second irregular asset, no core edit (P3) | Gate 2 |
| 14 | Path, market and load | Today's path Cells and per-instrument binding; contexts on demand, array binding, lazy import | Fitted only. Context memo fill 0.26 s per path sits inside today's kernel time (`p1/f1`); about 900 MB of prebuilt contexts per path process (`p1/f3`) | — | F7 breakdown, reductions and floor; interpreter start and imports timed (P1b) | Gate 1 |
| 15 | Collateral, derivatives, cash | As Milestone I inside the step | 19 of 19 items reproduce; threshold and minimum transfer on a fixture only | Keep | Threshold and minimum transfer on a captured run (P2a); reserved fields listed as designed | Gate 2 |
| 16 | Between-decision policies (funding, sweep, buffer, haircut schedule, encumbrance, reinvestment) | Milestone I's per-row rules; array-level policies declared by the assembly; plain functions or Cells | Milestone I's funding sale is a Python loop per row: 2.6 s of a 4.0 s loop when cash sits at the floor (`p1/f4`), 1.3 to 2.7 s per Bermuda trial; array-level pro-rata funding 0.41 ms per funding month | Array-level policies as plain functions, fixed-proportions funding the default (direction 5e) | `p1/f8`; functions against Cells: cost and inspectability (P1c, with the style comparison) | Gate 1 |
| 17 | Market and scenario input | As Milestone I | None in this milestone | Scope proposal to the owner at Gate 1: design note only (how scenario sets and curves enter, what a path object holds), nothing built beyond component 14 | Design note (orchestrator) | Gate 1 scope; Gate 2 |
| 18 | A user adds a regular instrument type | Kernel contract with a compiler; numpy fallback kernels; both | Milestone I has numpy references for each kernel | Both: a contract for compiled user kernels and a numpy fallback that needs no compiler | One instrument type added both ways on the skeleton, time and results (P3, with X5) | Gate 2 |
| 19 | Credit events and accounting basis | — | Lots for purchases at market price (`p1/x17`) | Scope proposal at Gate 1: lots, book value and realised gains built (needed by seasoned purchases); defaults, downgrades and amortised cost as a field-level design walk-through | Lots end to end (P2a); walk-through (orchestrator) | Gate 1 scope; Gate 2 |
| 20 | Many scenarios | Processes; threads | None on the step | — | Throughput and peak memory over 1,000 scenarios with aggregation across scenarios (P3, R5) | Gate 2 |

## 4. Run-time convergence

`experiments/m2/RUNTIME-BUDGET.md` is rebuilt on the nine parts of T-2. Rules:
- each part is defined by named timers in the harness; the parts sum to wall-clock time within
  3 %, and whatever is not attributed is shown as its own line;
- part 5 is counted inside the run (reducers run in the loop); Milestone I's read-back is its
  comparison;
- the context memo fill belongs to part 7; shocked contexts belong to the decision or the
  liability sensitivities that ask for them;
- Milestone I figures are regrouped once into the same parts from `perf/REPORT.md`, without
  double counting stresses and margin, and frozen;
- every expected figure becomes a measurement before Gate 2 or is marked as an estimate with the
  reason.

Largest open amounts: decisions for rule and optimiser (about 6 s in Milestone I; F6); funding
and decisions in a Bermuda trial (`p1/f8`); liability sensitivities (0.63 s, on demand not built);
path, market and load (about 1.1 s, F7); solver time (about 1 s per optimiser run; 21 s per solve
for one integer problem).

## 5. Reference assemblies

R1 (simple policy, aggregated output), R1d (detail for a chosen year) and R2 (an optimisation at
each decision) are built in P2a in three runtimes. R4 (nested solve over nine paths) is built in
P2b. R3 (an irregular asset) and R5 (an allocation study over many scenarios, written from the
documentation by a worker who built nothing) are built in P3. None is a target.

## 6. Remaining work

At most two workers at any time, the platform reviewer included.

| Phase | Work | Closes | Worker |
|---|---|---|---|
| P1b (running) | A3: F5 other paths; `p1/f8` funding by fixed proportions, on-demand analytics, receipts and margin inputs in the table, the new-issue constant, per-month fixed cost and a native month step; F6 decision-time work in the table and the nine-part budget for three policies; F7 path, market, load. C: X16 record; X4; the stop-rule fix; the noise case at 1e-6; a requirements file in the repository | 2, 5, 14, 16; 6, 7 | A3 (this machine); C (cloud) |
| Review | Orchestrator reviews A3 and C against raw results, merges, rebuilds the run-time table | — | orchestrator |
| P1c | One worker on this machine, after A3: A2w against A2s with the native entry and a live host; the replay against own-decision kernel gap; the optimiser run's 49 real decisions through `m2opt` and the protocol; N2 in the real trial sequence; kernels on free-threaded Python with 4 threads (at least 3.5x; GIL asserted off). One short-lived worker in parallel, on stubs: R1 and a variant in three assembly styles, and a between-decision policy as a function and as Cells | 1, 6, 7, 8 (evidence), 12, 16 | A4; S1 |
| **Gate 1** | Decisions written with justification for components 1, 2, 5, 6, 7, 12, 14, 16; provisional for 4 and 11; scope proposals 17 and 19; the section 2a table. The owner reads the step function, the simple policy and funding, the seven problems, the chosen assembly style, the run-time table | | orchestrator, owner |
| P2a | Skeleton on the chosen options: instrument table with lots, native kernels, policies by name, outputs and checkpoints (with basis arrays); R1, R1d, R2 in three runtimes to T-5; threshold and minimum transfer on a captured run; user documentation; the run-time table measured on three paths | 1 to 5, 15, 16, 19 | A5 (this machine) |
| P2b part 1 (with P2a) | Work that does not touch the step: a wheel of the kernels built once and installed on a clean machine with no compiler and no source tree, then a model compiled against the wheel's `.pxd` files; the import list of a whole run checked for free-threading compatibility (solvers and generated modules included) | 3 | C2 (cloud) |
| P2b part 2 (after P2a passes T-5) | R4 on nine paths: G2, threads against processes, memory per worker, shared caches (context memo, table fill) under threads; X14 liabilities as arrays against stepped; table memory over nine paths | 2 (memory), 9, 10 | A6 |
| Platform review | Code review of each platform change proposed for adoption | 11 | one reviewer, when a slot is free after Gate 1 |
| P3 (after P2b) | By workers who built nothing, one at a time: X5 a second irregular asset and a user-added instrument type both ways; R5 from the documentation with throughput and peak memory over 1,000 scenarios and one change scenario | 13, 18, 20, T-6 | short-lived workers |
| **Gate 2** | `decisions/M2-architecture.md` complete; run-time table final; platform proposals and migration plan; one independent review of the whole; owner's decision | all | orchestrator; independent reviewer |

Not testable in this environment: Windows and macOS builds. The deliverable states this and
proposes a build matrix for the owner to run or authorise; Linux is tested with and without a
compiler present.

## 7. Decision and measurement rules

- A choice is made on measured figures against section 2 and on what the user writes and can
  inspect; within the noise band, the simpler option for the user wins.
- Gate figures follow one protocol: no other worker running on the machine; at least 5 processes
  per configuration, configurations taken in turn; minimum, median and CPU time reported; the
  noise band is the spread of the reference configuration, and differences inside it are ties.
- Every figure states whether plans were replayed or decided by the policy.
- A choice may rest on a toy only if the record says so and names the re-check on the real step.
- Nothing is chosen on one path: gate timings are on three paths.
- A variant that changes results is compared by the accounting identities and reported with what
  differs, never by identity.
- No strategy and no candidate set is tuned to meet a target.

## 8. Labels

| Folder | Content | Version 7 label |
|---|---|---|
| `p1/x06`, `p1/f4` | Fixed proportions, first and reworked | X10 |
| `p1/x15` | Checkpoint and restart | X6 |
| `p1/x10`, `p1/x12` | Numerical solves: scalar search; fixed point and interface | S-num |
| `p1/f1` to `p1/f8` | Follow-ups to the step harness | — |
| P1c, stubs | Assembly styles; policies as functions against Cells | X12, X15 |

## 9. Risks

| Risk | Mitigation |
|---|---|
| Decisions for rule and optimiser stay the largest part and cannot go to a table (the rule's own analytics, unit tables that depend on holdings) | F6 splits instrument-level work from the residual; the residual is reported as the cost of that policy, not hidden |
| Timing noise on a shared machine exceeds the differences being judged | The protocol of section 7; workers scheduled so gate figures run alone |
| Evidence on one path and one book | F5; three paths at the gates; scaling tables |
| Platform changes pass on toys and fail on real models (one silent wrong number already) | Fork suites, regression tests, code review before adoption; fallback J3 needs no platform change |
| Users would depend on forked modelx and modelx-cython while nothing goes upstream | Each platform change carries its fallback; the deliverable says what works on released versions |
| Evidence lives on paths that do not last (cloud scratch environment, `/root/alm_build`) | Requirements files and regeneration scripts in the repository; raw results committed; captures regenerable by script |
| Free-threaded Python is defeated by one incompatible extension or a locked shared cache | X13 asserts the GIL is off for a whole run and tests the shared caches under threads |
| The bit-equal harness keeps Milestone I's summation order and hides a better design | Order kept only where identity is claimed |
| The skeleton becomes a second product | It holds only what the reference assemblies need; the migration plan decides what is carried over |
| Assembly ease judged by those who built it | The style comparison and P3 use workers who built nothing |

5n. (2026-12-09) Kernels for assets are used where they are clearly faster than modelx calculations; calls to kernels are native. Recorded as the decision rule in NATIVE-EXECUTION-ANALYSIS.md section B3a.
