# Milestone II plan, version 8: target architecture of the asset, portfolio and optimisation libraries

Version 8, 2026-12-09. Replaces version 7 (`PLAN-M2-v7.md`, kept for its axis definitions, which
this version cites and does not repeat). Version 8 is written after phase P0 and most of P1: it
states what is settled, what each remaining choice still needs, and the work to the end of the
milestone. Evidence is in `experiments/m2/` (index: `README.md`; learnings L1 to L22:
`LEARNINGS.md`; reviews: `REVIEWS.md`); the run-time table is `experiments/m2/RUNTIME-BUDGET.md`.

## 0. Owner directions (binding)

1. Goal: fast, flexible, transparent libraries that are easy to assemble for different purposes,
   working in live modelx, exported Python and compiled models. ABS and the Bermuda balance sheet
   are examples of an irregular asset and of a hard assembly, not targets. Default optimiser and
   rebalancing choices are not important; the optimiser must let users define various problems
   intuitively (PuLP syntax unless it costs performance).
2. Deliverable: clear choices made for each component, with complete justification
   (alternatives, pros and cons, experiments, choice).
3. Calculations stay granular (per instrument). Aggregation only limits what is exported;
   aggregated reporting is the fast path, detail is available on request and may be slower.
4. modelx and modelx-cython may be changed, including memory management. Solver architecture and
   interface is a choice of this milestone. C compiler, prebuilt binaries and free-threaded
   Python must work.
5. Added during P1:
   a. Instrument valuations should be reused across runs on a path (Bermuda trials), and
      instruments created at earlier decisions reused in place of a new set at each decision;
      seasoned instruments can be part of a fixed reinvestment universe.
   b. Establish how far batched calls are needed when compiled models call kernels natively.
   c. Simple rebalancing sells as well as buys, preserving fixed proportions; it should take no
      noticeable time, and its time must not grow disproportionately with the number of
      candidates.
   e. Funding between decisions (selling when cash is short) uses the same simple
      fixed-proportions operation as simple rebalancing, for every policy, and takes no
      noticeable time. Milestone I's priority funding sale remains only as an option for
      showing identity with the captured runs.
   f. With the simple policy, work at decisions and the rest of the monthly loop take no
      noticeable time: a repeated run on a path is table look-ups and a few vector operations
      per month. Analytics a policy or an output does not ask for are not computed.
   d. Run time is to be reported as a breakdown of one whole run into meaningful parts, each
      with what can and will be done; parts 5 (path and market) and 6 (load) are in scope; the
      number of instruments in the monthly loop is to be reduced.
6. Process: the orchestrator plans, assigns, reviews and gives feedback; at most two workers at
   once, not waiting on each other; a structured record of experiments and learnings; one
   independent review at the final gate; token economy over elapsed time; nothing upstream, no
   pull requests.

## 1. What the milestone delivers

1. `decisions/M2-architecture.md`: for every component of section 3, the choice, the
   alternatives with pros and cons, the experiments with their figures and result files, the
   limits of the evidence, and what was only designed and not built.
2. `experiments/m2/RUNTIME-BUDGET.md`: one run in six parts, Milestone I against the chosen
   architecture, measured, for three policies (simple rebalancing, rule, optimiser), first run on
   a path and repeated run on a path.
3. A working skeleton in `devnotes/alm/m2/` (step function, native kernels, instrument table,
   outputs, simple rebalancing) and `devnotes/alm/m2opt/` (problem layer, solver protocol,
   numerical solves), with the reference assemblies of section 5 that Gate 1 selects.
4. Platform proposals for modelx and modelx-cython (branch `claude/lifelib-asset-alm-library-s3l80l`
   of each fork), each adopt, reject or defer with evidence, and a migration plan from
   Milestone I.

## 2. Targets

- T-1 Results: the chosen architecture reproduces Milestone I bit for bit on the captured runs
  where it uses the same instruments and trades; variants that change the candidate set or the
  policy are checked by the accounting identities (cash, value, book value roll-forward).
- T-2 Run time (one path, 600 months, about 5,000 instruments at opening, 49 decisions,
  compiled, one core; Milestone I 14 s): first run on a path at most 3 s with simple
  rebalancing and at most 5 s with the rule or the optimiser (solver time reported separately);
  each further run on the same path at most 1 s and 3 s. These are the figures to beat or to
  explain part by part; a part that misses is reported with its floor and the reason.
- T-3 Simple rebalancing: under 2 % of the run's monthly-loop time in total, linear or better in
  rows held and in candidates, book size bounded over the horizon.
  A repeated run on a path with the simple policy: at most 0.3 s in total, of which decisions,
  funding and the rest of the loop under 0.15 s (to be tested in `p1/f8`; this tightens the 1 s
  of T-2). For rule and optimiser the policy's own analytics and solves are reported as a
  separate residual.
  Funding between decisions meets the same test: under 2 % of the monthly loop, linear in
  rows held (`p1/f8`).
- T-4 Memory flat in months for the default aggregated output; detail on request reconciles.
- T-5 Three runtimes: the same assembly runs live, exported and compiled with equal results;
  live and exported are for prototyping (their time is reported, not targeted).
- T-6 Assembly: the simplest useful assembly (R1) is a page of user code; an optimisation
  problem is stated in PuLP syntax without workarounds.

## 3. Components: state and what closes each choice

"Leaning" is the orchestrator's reading of the evidence so far and is not a decision; decisions
are made at the gates. Alternatives are defined in `PLAN-M2-v7.md` section 6.

| # | Component | Alternatives | Evidence so far | Leaning | Still needed to decide |
|---|---|---|---|---|---|
| 1 | Monthly calculation and where the loop sits | A2s loop in one function; A2c a Cell per month; A2w a Cell per month with a retention window | Step function bit-equal on 8 captures (L15). Loop 2.07 s against 2.72 (L16); with the native entry 1.41 / 0.80 s (`p1/f2`). A2c grows 83 MB; A2w flat, re-reads exact, decisions in their own Cell (L11, L20) | Step function as the contract; A2s as the fast host; A2w where users want months as Cells | Loop cost of A2w against A2s with the native entry; live modelx host; other paths (F5) |
| 2 | Instruments, valuation and the candidate set | Cohort per decision (today); fixed universe per path with shared per-unit tables; candidate set: new issues, seasoned, tenor-matched | Universe bit-equal, 5 runs 2.25 against 3.40 s (L19); 8 Bermuda trials: valuation 3.31 to 1.70 s but trials only 33.3 to 32.2 s because the funding rule dominates (`p1/f3`). Block and month-table valuation do not pay; zero-unit skip 0.82x / 0.51x (L18). 80 % of candidates never bought; seasoned candidates make rule decisions 5x dearer (L19) | Fixed universe per path; runs hold units and lots; candidate set a user choice, tenor-matched top-up as the default for simple rebalancing | Decision-time analytics moved to the table (F6); rows held and loop time under each candidate set for rule and optimiser; memory of the table over nine paths; lots and book-value accounting shown end to end |
| 3 | Kernel technology and calls | Cython pure-Python mode with array entries (today); native entries with `.pxd`; other technology (Numba) | Native call per instrument 209 ns against 210 per cohort; Python entry costs 20 % (L17); native entry built, compiled host equals Python host (`p1/f2`) | Cython; native entries; arrays kept as the interface for live and exported | X13: kernels on free-threaded Python with 4 threads; prebuilt binaries (wheel build on a clean machine, no compiler present); one kernel in Numba only if X13 leaves a reason |
| 4 | Outputs, retention, checkpoints | Reducers in the loop with detail by re-run from a checkpoint (B3); keep everything | Class-level output 0.13 s (10 % rule passes, 0.10 s misses); memory flat; restart bit-equal; checkpoint 10 to 13 MB, 78 % receipts tables; strategy object and solver basis do not pickle (L9, L22, `p1/x03`, `p1/x15`) | B3 | Output specification as the user writes it; checkpoint without receipts tables; policies picklable or re-created by name; detail for one year reconciled (R1d) |
| 5 | Simple rebalancing | Fixed proportions buying every candidate; fixed proportions that sells and buys, tops up holdings | First version 1.6 ms and grew the book to 24 to 30k rows (L21). Reworked to owner direction 5c: 24 user lines, 1.05 ms per decision (48 to 57 ns per held row + 0.5 ms for a new issue), rows at most 5,044, loop 1.22 s against the rule's 8.28 (`p1/f4`) | The reworked version | Scaling table to 50k rows and 10k candidates read against T-3; the 0.5 ms new-issue cost; owner's view on concentration (the book falls to 1 or 2 issues per class after the opening book runs off) |
| 6 | Optimisation problem layer | D1 existing layer with PuLP syntax extended to quadratic and integer; D3 CVXPY; D4 other | Prior decisions X-OPT3/4/5; `m2opt` has the quadratic word and the seven problems stated | D1 | X4 results: lines of user code, build time against H6, equality with independent formulations |
| 7 | Solver back-end protocol | S1 to S4 (v7 section 6 S) | Six adapters; raw results for adapters by class, warm start across decisions, checkpoint and resume; fixes found (HiGHS thread retry, basis as arrays on demand, conflicting rows reported) (`p1/x16`, in progress) | A thin protocol with native warm state and arrays on demand | X16 record and review; protocol overhead against 5 %; MIQP route |
| 8 | Numerical solves (funding search, fixed points) | N1 to N3 | Least-feasible search: N2 chosen by the worker; fixed point: Anderson, with a stop rule on the error in x (fix proposed, not run) (`p1/x10`, `p1/x12`); stand-in functions only | N2 | Review of both records; the stop-rule fix run; re-check on the real Bermuda trial sequence of `p1/f3`; trial count against Milestone I's 69 |
| 9 | Hard assemblies and parallel runs | G1 runs as Spaces; G2 runs as functions; threads or processes | Milestone I: 2.5x best on 4 threads with a model-wide lock. A trial is dominated by the funding rule (2.2 s of about 4 s, `p1/f3`) | G2 on the step function | X8/X9: nine-path nested solve on the step with the shared table, threads (free-threaded) against processes, memory per worker; the funding rule's cost removed or explained |
| 10 | What is compiled, and liabilities | J1 whole model; J2 compiled block as component; J3 liabilities as arrays; J4 liabilities stepped | PC2 passes on a toy: block stepped from loop, live and exported hosts, equal values, under 1 us (L12). Rebuild dominated by trace and translate (L14) | J2/J3: kernels and liabilities compiled as blocks, the assembly itself not compiled | X14: fixed liabilities as arrays against a participating product stepped monthly; edit-to-run time of each option |
| 11 | Platform changes | PC1 retention window; PC2 component; PC3 clear on Reference change; PC5 incremental compile | PC1, PC2, PC3 pass on toys; PC3 not for compiled models; PC5 measured, reuse defect open (L11 to L14) | Adopt PC2; PC1 if component 1 keeps A2w; PC3 if a scenario loop on an export is chosen; defer PC5 | Code review of each adopted change; PC1 live; PC3 compiled; decision recorded per change |
| 12 | Assembly style and policies | E1 to E3 (v7 section 6 E); policies as plain functions or Cells | None: the three-style comparison (v7 X12) was not run; policies are plain functions in the harness | — | X12s: R1 and one variant written in each style on the real skeleton by workers who did not build it; policies as functions against Cells (cost, inspectability) |
| 13 | Irregular assets | Supplier contract (F) | Milestone I ABS only | Supplier contract on the step: a supplier gives rows of cash flows and values per month | X5: a second irregular asset of a different nature on the step, no core edit |
| 14 | Path-level work and load | Today's path Cells and per-instrument binding; contexts on demand, array binding | Fitted only: 0.16 s fixed + 0.38 ms a month + 909 contexts; load 0.2 s + 18 us per instrument | — | F7 breakdown and floor |
| 15 | Collateral, derivatives, cash | As Milestone I inside the step | 19 of 19 items reproduce; threshold and minimum transfer on a fixture only (`p1/x02`) | Keep | Threshold and minimum transfer on a captured run; reserved fields listed as designed, not built |

## 4. Run-time convergence

The table in `experiments/m2/RUNTIME-BUDGET.md` is the single statement of run time. Rules:
- every expected figure is replaced by a measurement before Gate 2 or marked "estimate" with the
  reason it could not be measured;
- the six parts are reported for three policies, first and repeated run on a path, on three
  paths;
- a part above its share of T-2 gets one named action and one owner, or a recorded reason why it
  stays;
- solver time is a seventh line once component 7 is measured on real decisions.

Largest open amounts, in order: decision-time analytics for rule and optimiser (5.8 s in
Milestone I, F6); the funding rule inside Bermuda trials (about 2.2 s per trial, `p1/f3`); kernel
arithmetic (about 1.3 s, floor known from `p1/f1`); path and load (1.1 s, F7).

## 5. Reference assemblies (examples; Gate 1 selects which are built)

R1 bonds and swaps, liability cash flows, simple rebalancing, aggregated output; R1d with detail
for a chosen year; R2 with an optimisation at each decision; R3 with an irregular asset; R4 a
nested solve over paths; R5 written by an independent worker from the documentation.

## 6. Remaining work

| Phase | Work | Closes components | Worker |
|---|---|---|---|
| P1 finish (running) | A3: F5 other paths; F6 decision-time analytics on the instrument table, whole-run budget for three policies, rows held under each candidate set; F7 path and load. C: X16 record, X4 gap test | 1, 2, 5, 14; 6, 7 | A3 (this machine), C (cloud) |
| Review | Orchestrator reviews A3 and C against raw results, merges, updates the record and the run-time table; label map of section 8 applied | — | orchestrator |
| **Gate 1** | Decisions written in `decisions/M2-architecture.md` for components 1 to 8, 11 and 14, each with its justification; open items listed. The owner reads: the step function, simple rebalancing, the seven problems, the run-time table | — | orchestrator, owner |
| P2a | Skeleton on the chosen options: instrument table with lots, native kernels, outputs and checkpoints, policies by name; R1, R1d, R2 run live, exported and compiled with equal results (T-5); run-time table measured | 1 to 5, 10 | one worker, this machine |
| P2b | Numerical solves on real trials; R4 nine paths: threads against processes, memory per worker (X8/X9); kernels on free-threaded Python and a prebuilt wheel on a clean machine (X13); liabilities as arrays against stepped (X14) | 3, 8, 9, 10 | one worker; X13 wheel on a cloud machine |
| P3 | By workers who built nothing: X12s three assembly styles on R1 and a variant; X5 second irregular asset (R3); R5 from documentation with peak memory over 1,000 scenarios; change scenarios against Milestone I | 12, 13, T-6 | short-lived workers, one or two at a time |
| Platform review | Code review of each adopted platform change; PC1 live and PC3 compiled only if chosen | 11 | one reviewer |
| **Gate 2** | `decisions/M2-architecture.md` complete; run-time table final; migration plan; one independent review of the whole; owner's decision | all | independent reviewer |

Order and independence: P2a and P2b start together after Gate 1 and touch different directories
(`m2/` against `m2opt/` and `experiments/m2/p2/`); P3 starts when P2a's skeleton passes T-5;
the platform review can run at any time after Gate 1.

## 7. Decision rules

- A choice is made on the measured figures against the targets of section 2 and on what the user
  writes and can inspect; where two options are within 10 % on time, the simpler one for the user
  wins.
- A choice may rest on a toy only if the record says so and names what must be re-checked on the
  real step.
- Nothing is chosen on a single path: every timing used at Gate 2 is on three paths.
- A variant that changes results (candidate set, policy) is never compared by identity; it is
  compared by the accounting identities and reported with what differs.
- No strategy is tuned to meet a target.

## 8. Labels

Workers used some experiment numbers differently from version 7. The record keeps the folder
names; this table is the map.

| Folder | Content | Version 7 label |
|---|---|---|
| `p1/x06` | Fixed proportions, first version | X10 |
| `p1/f4` | Fixed proportions reworked (sells, tops up) | X10 |
| `p1/x15` | Checkpoint and restart | X6 |
| `p1/x10` | Least-feasible scalar search (numerical solves) | part of S-num |
| `p1/x12` | Fixed point and the numerical-solve interface | part of S-num |
| not run | Assembly styles by three workers | X12, here X12s |
| not run | Policies as functions against Cells | X15 |

## 9. Risks

| Risk | Mitigation |
|---|---|
| The largest part of run time (decision-time analytics) has no measured answer yet | F6 before Gate 1; if the table does not remove it, the part is reported with its floor and the rule's own analytics are named as the cost of that policy |
| Evidence is on one path and one book size | F5; three paths required at Gate 2; scaling tables to 20k to 50k rows |
| Platform changes pass on toys and fail on real models; one silent wrong number already occurred with PC3 | Fork suites, the bind regression test, and a code review before adoption; PC3 only if needed |
| The cloud worker and local workers diverge on one branch | Disjoint directories; merge before every push; the orchestrator merges and reviews |
| A bit-equal harness hides a slower design because Milestone I's summation order is kept | Order kept only where identity is claimed; variants compared by identities |
| The skeleton becomes a second product | It contains only what the reference assemblies need; migration plan decides what is carried into the libraries |
| Assembly ease is judged by those who built it | P3 uses workers who built nothing |
