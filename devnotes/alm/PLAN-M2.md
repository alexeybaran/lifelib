# Milestone II plan, version 11: architecture choices for the asset, portfolio and optimisation libraries, and the evidence that closes them

Version 11, 2026-12-09. Replaces version 10 (edited in place). Built on the fully native DV01 SEC
model. `NATIVE-EXECUTION-ANALYSIS.md` (revision 2) governs where it differs from v9 sections 3
to 6. Evidence: records `experiments/m2/s0a`, `n1`, `n2`, `n3`, the earlier `p0`, `p1`, `pc*`
records, `LEARNINGS.md` (L1 to L48), `reviews/CRITIQUE-native-plan.md` and
`reviews/CRITIQUE-M2-plan-v10.md` (with the orchestrator's dispositions at its end).

What changed from version 10 (critique finding in brackets):
- New row #29, **numerical contract**: Milestone I's order exactly (a) or a library-defined
  plain-loop order (b); owner decision D8; recommendation (b). [B1]
- Row 2 has three options: K, C and K+ (K with formula-backed detail Cells). W6 is a full fair
  comparison: all of form C native, one quiet campaign, live, exported and compiled, whole-run
  wall, a scorecard. Row 2 stays open until W6 reports; W1's head start on form K is a stated
  bias. [B2]
- D3 proposes a threshold: 2x on the repeat at 5,000 and 5 % of first-run wall. [M1]
- Row 9 and W3: the rule policy also as compiled Cells, not only a Python callable. [M2]
- Bermuda target reported "path given" and from a fresh process; owner decision D9; conflict K1
  restated as a difference of scope. [M3]
- Part times come from counters in a timing build, never apportioned; the "no Python" list is
  wider. [M4, M5]
- Eight new rows (#29 to #36); new package W13 (design notes); options added to #20. [M6]
- Table of earlier findings and their status; section 6 targets reset after Gate 1. [M7]
- Rows 4 and 5 are Provisional. [M8]
- W0 merges the three model lines; W1 split into W1a and W1b; W2 and W7 sized L; W5 owns the
  1,000-instrument sample; gate failure rules; four-core jobs scheduled. [M9]
- Minor: E8 marked apportioned, 21x on the repeat; repeat targets sum; old K4 removed (the
  record exists) and K5 to K10 renumbered; K2 corrected; no free-threading directive yet; D2 reframed; D4 states its narrowing; D10. [m1-m9]

From v9 (`PLAN-M2-v9.md`), v10 had: organised the plan around architecture choices, not phases;
made the run compiled modelx Cells calling kernels natively (the step a reference only); replaced
estimates with records S0a, N1, N2, N3; replaced R1 to R5 with one reference linked model.

## Labels used in this plan

| Label | Meaning |
|---|---|
| Form K | Per-instrument state held in kernel rows; modelx Cells per month (scalars) call the kernel natively (record N1) |
| Form C | Per-instrument state as modelx Cells per instrument-month, the DV01 pattern (record N1) |
| Form K+ | Form K plus per-instrument detail Cells backed by formulas, evaluated on request and checked against kernel rows (new; W6) |
| K2 | Form K with the run's opening amount as the item key, so a Bermuda trial is one item (record N2) |
| Contract (a), (b) | Numerical contract (#29): (a) Milestone I's summation order reproduced; (b) a library-defined order with plain C loops |
| Native call | A call from a compiled Cell to a top-level cpdef kernel function through `native_kernels`, with no Python in between |
| Reference book | Milestone I's benchmark book "W1" (about 5,000 instruments at opening; 600 months; 49 decisions). Renamed here because W1 now names a work package |
| 100- and 1,000-instrument books | Stratified samples of the reference book (the 100 sample is f6's; the 1,000 sample is made by W5) |
| Rule run, optimiser run | Milestone I runs 0 and 2 of the reference book; captured on paths 0, 1 and 2 (`p0`, `p1/f5`) |
| The 8 captures | The eight captured Milestone I runs the step reproduces bit for bit (L15) |
| Path 0 | Milestone I's deterministic forward path. The only path where the two market sources agree (record N3) |
| First run, repeat | First run on a path (fills the per-path tables); a further run on the same path |
| "Path given" | The process has imported everything and loaded the compiled model, the capture's PathData and its pools before timing starts (record N2) |
| Fresh process | Timed from process start: interpreter, imports, model, path load, set-up and run |
| quiet-run | The timing lock `/home/user/alm_build/quiet-run`; timed runs pinned to core 3 |
| Parts 1 to 9 | The nine parts of a whole run (section 6) |
| Records S0a, N1, N2, N3 | `experiments/m2/s0a`, `n1`, `n2`, `n3`. Not v9's option names N1 to N3, which this plan no longer uses |
| W0 to W13 | Work packages (section 4); W1 is split into W1a and W1b |
| #1 to #36 | Rows of the choice register (section 3); #1 to #28 keep v10's numbers |
| D1 to D10 | Owner decisions (section 5) |
| c2 ... c8, PC1 ... PC5 | Compiler and platform changes as named in `NATIVE-EXECUTION-ANALYSIS.md` and v9 |
| Size S, M, L | Code size: under 50 lines, 50 to 400, over 400 (native analysis Part B) |

## 0. Owner directions (binding)

From v9 section 0, quoted compactly:
1. Goal: fast, flexible, transparent libraries, easy to assemble for different purposes, working
   in live modelx, exported Python and compiled models. ABS and the Bermuda balance sheet are
   examples, not targets. Default optimiser and rebalancing choices are not important. Users
   define optimisation problems intuitively (PuLP syntax unless it costs performance).
2. Deliverable: clear choices for each component, with complete justification.
3. Calculations stay granular. Aggregation only limits what is exported; detail on request.
4. modelx and modelx-cython may be changed, including memory management. Solver architecture and
   interface is a choice of this milestone. C compiler, prebuilt binaries and free-threaded
   Python must work.
5. Given during the milestone:
   - a. Reuse instrument valuations across runs on a path; reuse instruments of earlier
     decisions; seasoned instruments can be part of a fixed reinvestment universe.
   - b. Establish how far batched calls are needed when compiled models call kernels natively.
   - c. Simple rebalancing sells and buys, preserving fixed proportions; no noticeable time; time
     not disproportionate in the number of candidates.
   - d. Run time is reported as a breakdown of one whole run into meaningful parts, each with what
     can and will be done; path, market and load are in scope; fewer instruments in the loop.
   - e. Funding between decisions uses the same fixed-proportions operation, for every policy, and
     takes no noticeable time.
   - f. With the simple policy, work at decisions and the rest of the monthly loop take no
     noticeable time; analytics nobody asks for are not computed.
   - g. No self-made interface to construct models; builder functions and configuration layers
     are not the user interface.
   - i. A model is assembled with the normal modelx commands only: importing a module as a Space,
     `new_space` and copying a Space, native modules held in References. The library ships
     importable modules, not template model files.
   - j. Transparency is through modelx Cell values. Compiled with modelx-cython, calls from
     compiled Cells to kernels (and between Cells) are native and avoid Python. User policies are
     Cells or compiled kernels; a Python callable is for prototyping.
   - k. The simple-policy Bermuda solve on one path takes under 1 second.
   - l. Assembly is settled as plain modelx (5i); no further work beyond building that way.
   - m. Build on the existing fully native execution of the DV01 SEC model. The DV01 example is
     stripped down so liabilities do not dominate run time in asset prototyping.
   - h. Benchmarks are also run with smaller books, 100 instruments as the starting point.
   - n. "Kernels for assets should be used, if they are clearly faster than modelx calcs. Calls to
     kernels should be native."
6. Process: the orchestrator plans, assigns, reviews and gives feedback; at most two workers at
   once (a reviewer counts as one), never waiting on each other; a structured record; one
   independent review at the final gate; token economy over elapsed time; nothing upstream, no
   pull requests, no pushes from workers.

Given after v9 (2026-12-09):
- q. Real applications, not artificial savings: many valuations fast (SCR scenarios at one date, forward EBS, outer scenarios); best integrated end-to-end performance. See section 0a.
- o. The stripped-down DV01 is also cut to shorten **build** time, not only run time (native
  analysis stage 0a).
- p. "Make a detailed plan for the milestone ... The goal is still to have well informed
  architecture choices." This plan is therefore a plan for evidence, not for building the product.

## 0a. Workloads that define performance (owner direction 5q, 2026-12-09; governs sections 4 to 6 where they differ)

Owner: "Focus on real world applications rather than artificial saves. The goal is to run fast
many valuations: SCR scenarios for one date, forward EBS projection (BEL and SCR scenarios at
future dates), multiple outer loop scenarios. Libraries should be designed to deliver best
integrated end-to-end performance."

What this changes:
- The unit of performance is no longer one run on one path. It is a **batch of valuations**, each
  a projection (with its BEL solve where the framework asks for one), measured end to end:
  wall time and peak memory for the whole batch on this machine, and valuations per second.
- Savings that exist only because of this project's test set-up are not targets: reading
  Milestone I capture files, the fresh-process figure of a single run, the "path given" Bermuda
  figure. They are reported once and left.
- Every architecture choice is judged by what it does to the batch: what is shared between
  valuations (instrument data, cash-flow schedules, tables that do not depend on the scenario),
  what must be recomputed per valuation (curves, values, state), marginal time and memory of one
  more valuation in a process, and scaling over cores.

| Workload | What it is (`ARCHITECTURE.md` use cases) | Batch | To define in W14 |
|---|---|---|---|
| WL-A SCR at one date | BEL at t0 under the base scenario and under each capital stress (UC4: scenario-based BEL by funding trials, then BSCR) | 1 + number of stresses valuations, each a BEL solve of several trials of a 600-month projection | The stress list actually needed; which stresses change the market only, the liabilities only, or both; what trials and stresses share |
| WL-B Forward EBS | BEL and SCR at future dates inside an outer projection (UC5) | future dates × (1 + stresses) valuations, each starting from the outer state at that date | Start from an outer state at month v; horizon of each inner valuation; whether full nesting is affordable or a proxy is needed (C17 of Milestone I), from measured cost |
| WL-C Outer scenarios | Many outer ALM projections (UC1), each possibly carrying WL-B | scenarios × (1 + WL-B) | Scenario input as arrays from a generator, not capture files; memory per scenario; threads against processes |

Consequences for the packages:
- **W14 (new, top priority after W0):** define the three workloads concretely on the base model
  with the liability side, build the smallest honest version of each, and measure the batch end
  to end with a breakdown by what is per batch, per scenario, per valuation and per trial. It
  reports where the time and memory go and which architecture choices move them.
- **W2** becomes the scaling half of the same question: path and scenario as items, sharing of
  scenario-independent data across items, marginal cost of one more valuation, threads against
  processes, free-threaded Python. Its "path load from capture" item is dropped.
- **W5** (run-time table) is rebuilt around the three workloads; the single-run table by parts
  is kept as the explanation of one valuation, not as the target.
- **W3, W4, W7, W9** keep their content; each reports its effect on a batch (W9, liabilities
  under a stress or reacting to assets, matters directly for WL-A).
- **Row #2 and D3** ("clearly faster"): the comparison is restated on the batch. For a batch the
  fixed costs are paid once and the run is paid per valuation, so the measured ratio on the run
  (17.5x at 5,000, L53) is the relevant one unless W14 shows otherwise.
- **D9** (what "Bermuda under 1 s" includes) is superseded: the figure that matters is BEL solves
  per second in a batch.

## 1. What the milestone delivers

1. **Architecture decision document** `decisions/M2-architecture.md`. One entry per register row
   (section 3): the choice, the options with pros and cons, the figures and result files, the
   limits of the evidence, what was designed and not built. Written by the orchestrator. Its
   skeleton (16 components) and `experiments/m2/STATUS.md` (still citing v7) are brought in line
   with this plan by the orchestrator.
2. **A reference linked ALM model.** The cut-down DV01 liabilities (`dv01_sec_lite`) and the
   asset model, both compiled modelx Cells, kernels called natively, assembled with plain modelx.
   It reproduces Milestone I's runs under the numerical contract in force (#29): under (a),
   bit-equal when fed the captured liabilities; with the SEC liabilities, the difference is
   stated (two market sources, about 2 ulp on path 0; record N3). It is a reference, not the
   product.
3. **A run-time table by parts** (`experiments/m2/RUNTIME-BUDGET.md`, rebuilt): a whole run in
   the nine parts of section 6, at 100, 1,000 and 5,000 instruments, for the simple, rule and
   optimiser policies, first run and repeat, and the Bermuda solve (path given and fresh process).
4. **Platform changes** for modelx and modelx-cython: each with its size, measured effect,
   fallback without it, and a proposal to adopt, reject or defer.
5. **Milestone III scope**: what is left to build, from the open and provisional rows, the owner
   decisions and the design notes.

## 2. Established so far

All figures from the records named. "M" measured (raw file in the record); "I" inferred; "A"
apportioned: a part's share of instructions (callgrind Ir) times a measured median wall time.

| # | Fact | Source | M/I/A | Limit |
|---|---|---|---|---|
| E1 | Liability prototyping build 757.9 s to 52.8 s: `dv01_sec_lite` (495 to 243 Cells, no Actual), valuation month −1, one shock, clang −O0. Translation is 31.7 s of the 52.8 | S0a | M | Single builds vary ±5 to 8 s; month −1 only |
| E2 | Results bit-equal at every C optimisation level, gcc and clang, on every output kept | S0a | M | One machine |
| E3 | Liability run 0.022 to 0.032 s optimised, 0.041 to 0.055 s at clang −O0 (7 and 14 policies); module load about 0.3 s per process | S0a | M | — |
| E4 | Build ranges are fixed by the sample: a build traced on the 7 twins fails on the 14 shipped policies | S0a | M | — |
| E5 | Lock on locked-Space misses: 1 to 3 % of instructions, about 6 % with the `with` overhead; wall time within noise | S0a | M (6 % I) | Small run only; 3.1 % on the full model's collect |
| E6 | Form K bit-equal to the f8 reference live, exported and compiled, at 100 and 5,000, first run, repeat and 8 Bermuda trials | N1 | M | Contract (a); see E14 |
| E7 | Form K repeat 3.9 ms (100) and 63 ms (5,000); first 0.160 and 0.684 s. f8 Python host repeat 0.218 s | N1, f8 | M | Load average 3.4 to 4.1 during N1's campaign |
| E8 | Form K faster than form C in every asset part, repeat at 5,000: 1.8x (decision, funding) to 21x (book update; 34x on the first run). Valuation 7.9 vs 91 ms, receipts and margin 21.8 vs 207, book update 15.5 vs 331, decision and funding 17.0 vs 30.7 | N1 `parts.json` | A | **Not direct timings**: decision and funding is 61.6 M instructions in both first run and repeat, shown as 10.0 and 17.0 ms. C's split approximate (inlining). **Form C not at its best**: 156 ns per Cell evaluation against 15 to 20 ns on the toy, about 9,000 Python calls per month at 5,000 (L41). Fully native form C estimated about 0.1 s per repeat at 5,000 (L41, I) |
| E9 | Form C equal to form K to rounding only (value max rel 3.1e-14 at 5,000): it sums in index order, not cohort order, and cannot reproduce that order without becoming form K | N1 | M | Under contract (a) only (#29) |
| E10 | Memory at 5,000: item 0.40 MB (K) vs 157.6 MB (C); path table 106.2 MB; kernel book 28.5 MB per run | N1 | M | — |
| E11 | Kernel-book hazards: a shared book gives wrong later months silently; a Reference change after a compiled run leaves the item stale; export read without `attach` segfaulted; book not picklable | N1 (L43) | M | Fixed by N2 guards, except pickling |
| E12 | c2 (20 lines) removes the per-call module-dict lookup: Python self share 3.3 % to 0.21 % (K, 100) | N1 | M | — |
| E13 | Form K live / exported at 5,000: first 1.00 / 0.794 s, repeat 0.39 / 0.091 s. Form C live at 100: 20.4 / 21.3 s, RSS 3.9 GB (K: 0.43 / 0.25 s) | N1 | M | Form C live at 5,000 not run |
| E14 | N1 coverage: one cohort per decision, no merges, no growing registry, 2 currencies, 3 netting sets, run-0 settings only | N1 | — | Basis of W1 |
| E15 | Bermuda simple-policy solve at 5,000: 1.360 s to **0.861 s** on one core (set-up 0.229, fill 0.367, solve 0.263), **0.646 s** with a 4-thread fill; at 100: 0.266 s. f10: 3.01 s. Same solved amount and trial digests as f10 | N2 | M | **Path given**: PathData 0.15 to 0.18 s, pools about 0.3 s and module load untimed (D9) |
| E16 | Free-threaded 3.14t (GIL off) works and is bit-equal; no further gain (0.647 vs 0.654 s, 4 threads) | N2 | M | Kernels and K2 only; run with `-X gil=0`: no free-threading directive in the kernels |
| E17 | Zero Python calls per month in months 1 to 599, at 100 and 5,000; one float boxing per region | N2 | M | Simple policy only |
| E18 | Guards: a shared book raises; a missing path table raises; every entry checks owner, `None` and month; compiled calls stay native | N2 | M | Out-of-range indices from direct Python calls not guarded |
| E19 | f10's solved amount is accurate to its own 1-unit step: least feasible amount 545878.55175, 9.4e-7 relative below f10's. A secant to 1e-7 needs 8 trials; dropping the verification trial keeps f10's digits with 7 | N2 | M | — |
| E20 | The table fill values exactly the row-months the runs read (0 unused); contexts still built in Python (0.073 s, 601 calls); context memos not allocated | N2 | M | — |
| E21 | One-way liability link: `liab(t)` is a typed array read, 0 Python calls per month; per path 600 Python element reads (0.16 ms) | N3 | M | One path per process |
| E22 | Liability plus link 19 to 22 ms per path (optimised), 25 to 40 ms (clang −O0); 9 to 15 µs on a repeat | N3 | M | Base curve only |
| E23 | Linked run, 14 policies, optimised: 5,000 first 611 ms, repeat 55.4 ms (range 50.3 to 67.3); 100 first 162 ms, repeat 3.77 ms | N3 | M | Excludes path arrays (0.87 to 1.0 s) and loads |
| E24 | Builds: liability once 50.5 s (clang −O0) or 130.1 s (−O3); asset after an edit 12.1 s or 25.4 s; liability files unchanged | N3 | M | One build each |
| E25 | Two market sources agree to 2 ulp on path 0 only. Linked results are valid as path-0 results only. On G2++ path 1 the policies' projection differs from the link's vector by up to 16.5 % a month | N3 | M | — |
| E26 | Max RSS 797 to 805 MB at 5,000; the liability package adds 23 to 31 MB. Load per process: liability package and tables 0.21 to 0.24 s | N3 | M | — |
| E27 | Step bit-equal to Milestone I on the 8 captures, plans replayed and decided, only with Milestone I's summation order; also on paths 1 and 2 | L15, L36 | M | — |
| E28 | Valuation kernel 11.4 ns per live cash flow; 32.6 live flows per held instrument-month | L33 | M | — |
| E29 | Simple rebalancing (fixed proportions): T-3 met from 1k to 50k rows and 100 to 10k candidates; decision constant about 0.14 ms; funding month about 24 ns per row + 40 µs | f8 | M | Python host |
| E30 | Fixed-proportions funding: Bermuda rule sequence 39.3 to 26.6 s, funding 15.7 to 0.98 s (3.7 % of a trial; 2 % target not met) | L34 | M | Python host |
| E31 | Decision-time analytics table: rule decisions on a repeat 5.11 to 1.60 s (rule itself 0.77 s); optimiser 7.15 to 3.20 s (its LP 2.3 s); first run about 6 % less | L35 | M | Python host |
| E32 | Optimiser layer: seven problems in PuLP syntax plus `lpSumSquares`, 9 to 26 user lines, equal to CVXPY to 7e-15; build 5 to 10 ms | L23 | M | Synthetic data |
| E33 | Solver protocol ties with direct HiGHS (4.5 % without, 8.1 % with verification, one process); routes QP to Clarabel, integer to SCIP; verification caught two wrong "optimal" answers; basis checkpoint 7 kB, resume exact, cold restart off by 6.8e-8 | L24, L25 | M | Not on real decisions |
| E34 | Platform spike: PC1 retention window (dict caches of live and exported only); PC2 compiled block stepped for under 1 µs; PC3 stale-export fix +3 to 5 %; rebuild dominated by trace and translate | L11 to L14, L32 | M | Toys |
| E35 | Plain-modelx assembly works on stubs, live and exported. Compiled models take inheritance only through export, which flattens it | L29 to L31 | M (L30 read) | Not on real blocks |
| E36 | Checkpoint restart bit-equal on the Python host; 10 to 13 MB, 78 % receipts tables | L22 | M | Kernel book not picklable (E11) |
| E37 | Milestone I: rule run 14 s (13.93 measured); Spaces on free-threaded Python 2.5x best, 1.85x median on 4 workers, 836 to 3,164 MB | v9 T-2, #9 | M | — |

Where the sources disagree (not resolved silently):
- **K1 Path load: a difference of scope.** L47: about 0.9 s to load the path from the capture.
  N2's untimed "path given" steps: PathData 0.15 to 0.18 s plus pools about 0.3 s. N3's 0.87 to
  1.0 s is `ref.setup` plus N1's `path_arrays` (`n3/run3.py:53-56`): set-up and load together,
  parts 7 and 8 at once. N2's set-up (0.229 s) replaces part of it natively and is not to be
  added to it. W2 defines parts 7 and 8 by named steps and times each.
- **K2 Context memo fill.** v9 #14 says 0.26 s per path (`p1/f1`); L33 says 0.09 s a run. Both
  are the Python host. In the native model the memo does not arise: N2 allocates no context
  memos (E20). N2's 0.073 s is a different thing: building the 601 contexts.
- **K3 T-3.** v9 section 2 and #5 say T-3 fails by a 0.5 ms new-issue constant. f8 (later) says
  T-3 is met and the constant is gone. This plan uses f8.
- **K4 Market source.** Native analysis stage 1 says the source is "decided in stage 1". It was
  not decided: N3 analysed it and recommends; the owner has not decided (D1).
- **K5 Lock.** The native analysis header calls the lock "the largest Python cost left in DV01".
  S0a measured 1 to 3 % (6 % with `with`) on the small run, wall within noise. Both can hold at
  different sizes. This plan treats the lock as low priority (#21).
- **K6 Form C.** The native analysis inferred 0.26 s per repeat at 5,000; N1 measured 0.939 s as
  built; L41 estimates 0.1 s fully native. W6 measures.
- **K7 Memory window.** v9 #1 relies on the retention window A2w. The window works only on dict
  caches of live and exported models (native analysis A5); compiled dense caches have none.
- **K8 Three paths.** v9 asks for gate timings on three paths; linked runs are valid on path 0
  only (E25). Section 7 resolves this.
- **K9 Old budget.** `RUNTIME-BUDGET.md` (six parts, load 0.4 s, path 0.7 s "no change
  planned") is superseded; W5 rebuilds it.

Earlier findings and their status:

| Finding | Status in this plan |
|---|---|
| v9 row 2 adoption rule for the per-path table (v8 finding 7) | Restated in #6: adopted if a repeated run on a path costs at least 30 % less in total at no more than 200 MB per path |
| Native-plan critique finding 13 (DV01 pattern the default; form K only on measured need and owner decision) and native analysis B3a (every part measured in both forms) | Restored: #2 is open with options K, C, K+; W6 measures both forms whole; D3 is the owner's threshold |
| v8 finding 5 (targets trivial or unreachable) | Section 6 targets are reset after the Gate 1 edition of W5 from measured native figures. Part 8 (0.3 s) is flagged probably out of reach (section 6) |
| v10 critique m8 (`STATUS.md` cites v7; decision skeleton has 16 components) | Brought in line by the orchestrator (section 1) |

## 3. Architecture choice register

Status: **Decided**; **Provisional** (evidence pending); **Open**. "v9 #n" is v9's component n.

| # | Choice | Options | Evidence in hand | Status | Closed by | Decides | Gate |
|---|---|---|---|---|---|---|---|
| 1 | Months of the projection (v9 #1) | Compiled modelx Cells per month calling kernels natively; step in one function; Cells per month in live or exported only | Direction 5j. Whole simple run as compiled Cells with 0 Python calls per month (E17, E21). Step stays the bit-equal reference (E27) | Decided (direction); rule and optimiser runs not yet in this form | W3, W5 | owner (given) | 1 |
| 2 | Where per-instrument state lives (v9 #2; new) | **K**: state in kernel rows, Cells per month. **C**: state as Cells per instrument-month. **K+**: K plus formula-backed per-instrument detail Cells on request, so every figure a user asks for has a formula and precedents. A choice part by part is limited: book update, decision and funding share the units state; only per-unit quantities (valuation, receipts per unit) split off | E8 (apportioned; C not at its best), E9, E10, E13 (C live at 100: 20.4 s, 3.9 GB). Under contract (a) form C can never be bit-equal (#29). Rule 5n | Open. W1 builds form K on the real state before W6 reports: a known bias, accepted because K and K+ need W1's result in any case | W6 (fair comparison, scorecard), W1a (K on the real state) | owner sets the threshold (D3); orchestrator applies it | 1, not closed before W6 reports |
| 3 | Kernel contract (new) | Top-level cpdef functions taking the book; methods on a typed Reference (c6, not planned) | Only top-level cpdef functions are lowered (critique finding 3). Guards and native calls (E18). Hazards (E11). Hidden mutable state: `NBook.cur` cursor, `MarketContext` memo (native analysis B3a) | Provisional: top-level cpdef functions with a `.pxd`; every entry checks owner, `None` and month range; one book per item, sharing raises; nothing mutable shared between items except read-only path tables; kernels to carry the free-threading directive (none does yet; E16 ran with `-X gil=0`) | W1a (real state), W2 (shared tables under threads), W7 (directive), W10 (a user writes one) | orchestrator | 1 |
| 4 | Kernel technology (v9 #3) | Cython with `.pxd`; Numba; array entries | Native call per instrument 209 ns = per cohort 210 ns (L17): no batching needed for call cost (direction 5b). N1 | Provisional: Cython, native entries through `native_kernels`. Depends on prebuilt kernel wheels being proven (W7); the OpenBLAS lookup by path is Linux-only (#29) | W7 | orchestrator | 2 |
| 5 | Reset between runs, paths and trials (new) | New ItemSpace item per run, path and trial; clear and recompute; reuse with reset; a compiler change giving compiled models a clear operation (sized in W7) | A compiled model has no invalidation (native analysis A4, E11). Trials as items work (E15) | Provisional: new item per run and trial. Path as an item not built | W2, W7 (clear operation sized) | orchestrator | 1 provisional; 2 |
| 6 | Valuation, per-path table, candidate set (v9 #2) | Value per run; per-path table filled once, on one or several threads; candidates: new issues, tenor-matched, seasoned | Fill values exactly what is read (E20). f8: repeat 0.218 vs 0.699 s with a 53 MB table. Path table 106.2 MB (E10). Seasoned candidates 5x dearer (L19). E31. Adoption rule (v9, kept): at least 30 % less per repeat at no more than 200 MB per path | Provisional: per-path table filled ahead, threads where available; candidates new issues (rule, optimiser) and tenor-matched top-up (simple) | W1a (table with merges and registry growth), W2 (native repeat with and without the table; memory over several paths), W3 (analytics table natively) | orchestrator | 1; memory 2 |
| 7 | Simple rebalancing and funding (v9 #5, #16) | Fixed proportions and pro-rata funding; Milestone I's per-row funding | E29, E30. Native decision + funding 17.0 ms per repeat at 5,000 (E8, A) | Decided: fixed proportions with top-up; pro-rata funding the default of every policy. Priority sale kept as an option | W1b (priority sale, haircut clocks natively) | owner (5c, 5e) | 1 |
| 8 | Other between-decision rules (v9 #16): sweep, buffer, haircut schedule, encumbrance, monthly reinvestment, merging | Cells calling kernels; plain Python functions (prototyping only, 5j) | Policies as Cells cost 16 µs live, 4.5 µs exported per call (L28, stubs). Haircut table 3.5x faster (f8). f2's compiled host fell back to Python for haircuts. Seven of X1-SPEC's 20 rules need lot identity | Open | W1b (state rules), W3 (reinvestment, buffer) | orchestrator | 1 |
| 9 | Rule and optimiser policies in the native model (v9 #16; native stage 4) | Rule: a Python callable inside a decision Cell (prototyping, 5j); the rule as compiled Cells; the rule as a compiled kernel; policy outside the model. Optimiser: problem assembly native or in Python; the solver call stays a Python library call | Input assembly is about 0.6 s of Python per run today (0.26 + 0.34, f6). E31 | Open. Proposal: inputs native; the rule as compiled Cells (5j), the Python callable kept for prototyping; solver basis held as arrays | W3 (rule both ways; optimiser assembly both ways) | orchestrator | 1 |
| 10 | Optimiser problem layer (v9 #6) | PuLP syntax extended; CVXPY; other | E32. CVXPY needs 60 to 130 ms per LP decision before solving (L23) | Provisional: PuLP syntax plus `lpSumSquares` | W3 (the 49 real decisions) | orchestrator | 1 |
| 11 | Solver protocol (v9 #7) | Thin protocol with routing and optional verification; direct calls | E33 | Provisional: thin protocol, native warm state, arrays on demand, verification optional | W3 (real decisions), W4 (basis in checkpoints) | orchestrator | 1 |
| 12 | Bermuda solve tolerance and numerical solves (v9 #8; new) | f10's stopping rule (1 unit); a true 1e-7 solve. Trials are proven bit-equal at given amounts either way | E19. Stand-in solves: least-feasible search 6.9 vs 9.8 trials (L26) | Proposal: the 1e-7 solve (D2) | W5 (both timed) | owner confirms (D2) | 1 |
| 13 | Trials of a nested solve (v9 #9) | Trials as items `Run[b]`; runs as functions | E15 | Decided: trials as items, solver in Python over them (8 calls) | — | orchestrator | 1 |
| 14 | Liability link (v9 #10; native element 7) | Collect plus typed read (one-way); native calls into items (c3); arrays | E21, E22 | Provisional: one-way collect read. Link per path as an item not built | W0 (one base model), W2 | orchestrator | 1 |
| 15 | Liabilities reacting to assets (new) | Month-by-month coupling: liability Spaces in the asset package with items kept alive; native per-month gather (c3, M); cross-package `.pxd` (M) | N3 limits: a collect cannot do it; cross-item calls in Python about 100 ns each (8,400 a run at 14 policies, 630,000 at 1,050); Valuation items 1.5 MB each | Open: design note and sizing spike only | W9 | owner (Milestone III scope, D5) | 2 |
| 16 | Single market source (new; native element 11) | MarketContext (asset side) feeds DV01's Market Cells, as Milestone I's adapter did (size S to M); DV01's ESG feeds MarketContext (size L) | E25; N3 analysis | Owner decision D1 pending. Recommendation: the asset-side MarketContext as the source, deferred until stochastic paths are needed | W8 (note; prototype only if the owner asks) | owner | 1 |
| 17 | Market and scenario input (v9 #17) | As Milestone I | None | Scope proposal: design note only | W8 | owner | 1 (scope) |
| 18 | Path set-up, market and load (v9 #14) | Path as an item; native contexts; load from capture | E15, E20; conflict K1; D9 | Open | W2 | orchestrator | 1 |
| 19 | Build and packaging (v9 #10, #11; new) | Liability package built once and reused; prototyping (clang −O0) vs optimised (−O3) builds; prebuilt kernel wheels with versioned `.pxd`; translation time; split translation units | E1, E2, E24. Prebuilt models are not possible as things stand: sizes depend on the book, `native_kernels` ties a model to the kernel's `.pxd`, the build stamp includes the interpreter (native analysis Part C) | Provisional: separate packages, liability once; prototype at clang −O0, time at −O3. Open: wheels, translation time | W7 | orchestrator; owner adopts changes (D6) | 2 |
| 20 | Parallelism and many scenarios (v9 #9, #20) | Threads with GIL released; free-threaded Python; processes; a scenario axis inside the kernels (`ARCHITECTURE.md` C11); DV01-style native collect over path items | E15, E16, E37 | Open | W2 (the last two sized, not built) | orchestrator | 2 |
| 21 | Lock on locked-Space misses (c7) | C-level lock; no lock when single-threaded; keep | E5; 7,512 lock calls per path in the liability collect (N3) | Provisional: low priority; decided with #20 | W7 | orchestrator | 2 |
| 22 | Outputs, detail on request, memory, checkpoints (v9 #4; native elements 8, 10) | Aggregate month Cells; detail Cells reading kernel rows; formula-backed detail Cells (K+); lazily allocated dense caches (c4) or hash caches; checkpoint by saved state | Detail reads 0.2 to 0.4 µs each (N1). E10, E36; kernel book not picklable | Provisional: aggregates as month Cells. Open: detail (with #2), memory, checkpoints | W4, W6 (K+) | orchestrator | 1 provisional; 2 |
| 23 | Platform changes (v9 #11) | c2 (made), c4, c5, c7, c8, collect buffer view, typed array References, typed `abs`, translation time, free-threaded compile, PC5 defect, wheels, a clear operation (#5); PC1, PC3 for exports; c3 and cross-package `.pxd` for #15 | E12, E5, E21, E34 | Open: measure and size each | W7 | owner adopts (D6) | 2 |
| 24 | Assembly on the real library blocks (v9 #12) | Plain modelx (5i) | E35. N2 and N3 assembled their models with plain modelx | Decided in principle (5i, 5l). Remaining: confirm on the real model, including inheritance when compiled | W11 | owner (given) | 2 |
| 25 | A user adds a regular instrument type (v9 #18) | Kernel contract with a compiler; numpy fallback; both | Milestone I has numpy references for each kernel | Provisional: both | W10 | orchestrator | 2 |
| 26 | Irregular assets (v9 #13) | Supplier contract | Milestone I ABS only | Provisional | W10 | orchestrator | 2 |
| 27 | Collateral, derivatives, cash (v9 #15) | As Milestone I; CSA threshold and minimum transfer reserved | 19 of 19 items reproduce (v9); N1 covers 2 currencies, 3 netting sets | Provisional: keep | W1b (more currencies), W10 (threshold and minimum transfer on a fixture) | orchestrator | 2 |
| 28 | Credit events and accounting basis (v9 #19) | Lots, book value, realised gains built; defaults, downgrades, amortised cost as a design walk-through | Lots at market price (`p1/x17`) | Scope proposal (D4) | W1b (lot identity in the state), W4 (book value, realised gains if in scope); walk-through by the orchestrator | owner | 1 (scope) |
| 29 | Numerical contract: which summation order and arithmetic the library guarantees (new) | (a) Milestone I's order reproduced exactly: CPython 3.13 set-order emulation, NumPy's bundled OpenBLAS `ddot` found by path (Linux pip layout only), a `MarketContext` vtable slot called by position (`m2/native/nkern/kbook.pyx:18-84`). (b) A library-defined order, plain C loops, no BLAS, no set emulation; compared with Milestone I by tolerance and the accounting identities; bit-reproducible against its own reference on every platform | E27 (the step is bit-equal only with Milestone I's order); E9; E2 (one machine). Whether OpenBLAS's choice of kernel by CPU keeps the bits elsewhere is not established. (a) conflicts with direction 4 (prebuilt binaries, cross-platform). Under (a) form C can never be bit-equal, so (a) biases #2 | Open: D8. Recommendation: (b) for the library; (a) kept only as a test mode in this milestone | W6 (both forms under (b)), W7 ((b) mode of the real kernel, timed against (a)) | owner (D8) | 1 |
| 30 | Public interface a user sees (new) | Shipped Space and Cell names; item keys (K2 keys items by a float amount, `Run[float(b)]`; W2 adds a path); which References a user sets | None | Open: design note | W13 | orchestrator | 2 |
| 31 | Item lifecycle and memory release (new) | Delete items after use; reuse with reset (excluded by #5 today); a compiler change adding delete or clear (#5) | Kernel book 28.5 MB per run, path table 106.2 MB per path (E10). W2's 1,000 path items need release. Whether compiled items can be deleted is not established | Open | W2 (cheap spike: delete compiled items, memory returned), W13 | orchestrator | 2 |
| 32 | Time grid other than monthly (new) | Monthly only, stated; step length as data in the kernels; one build per grid | `DPM = 365.25 / 12` fixed in the kernel (`kbook.pyx:57`); integer months (`ARCHITECTURE.md` C15) | Open: design note | W13 | orchestrator | 2 |
| 33 | Instrument and position data model (new) | Milestone I's rows, legs and cohorts as the kernels hold them; a published, versioned table schema | N1's PathTab row attributes (built for the run, not designed for users) | Open: design note | W13 | orchestrator | 2 |
| 34 | Operation with no C compiler (new) | Prebuilt kernel wheels with an exported-Python model; live modelx with prebuilt kernels; numpy fallback (#25); each with its speed | E13: form K at 5,000 repeats in 0.39 s live, 0.091 s exported, against 0.063 s compiled (E7). No wheel built | Open | W7 (wheel installed without a compiler), W10 (fallback timed) | orchestrator | 2 |
| 35 | Testing, debugging and versioning of compiled models (new) | Testing: captures as fixtures, CI without valgrind. Debugging: `noexcept` kernels with guards; a checked debug build. Versioning: `.pxd` ABI version, vtable slot checked at load, builds per interpreter | `noexcept` kernels segfaulted in N1 (export without `attach`) and N2 (`buy_x` before a fix); guards (E18); the vtable slot is checked when a PathTab is made; the build stamp includes the interpreter | Open: design note | W13 | orchestrator | 2 |
| 36 | Revaluation under a shock at a node (new; `ARCHITECTURE.md:452-459`, interface item 3) | A trial-like item on a shocked context; a kernel entry valuing the book at a node under a shocked context; liabilities through DV01's shocks | None in Milestone II | Open: design note | W13 | orchestrator | 2 |

## 4. Work packages

Each package names the register rows it closes. Proof is bit-equality in normal runs under
contract (a) unless said (#29, D8).

| W | Closes | Deliverable | Proof | Measures and target | Size; depends on; compiler change |
|---|---|---|---|---|---|
| **W0 One base model** | #14, base of #24 | N1's form K (`m2/nform_k.py`, `nalm.py`), N2's K2 (`nform_k2.py`, `nalm2.py`: trial-keyed items, guards, native set-up) and N3's liability link (`nform_kl.py`, `nlink.py`) are separate lines in `m2/`. W0 merges them into one model on W1's kernel; W2, W3 and W4 build on it | Every N1, N2 and N3 check passes on the merged model (runs, 8 Bermuda trials, linked run) | Check that N2's and N3's figures hold within their bands | M; W1 merged; none |
| **W1a Real book state in the kernel: registry and merges. ASSIGNED AND RUNNING** | #2 (K side), #3, #6 | Form K kernel book with cohort merges; a registry growing at each decision and reinvestment month (about 9 cohorts a month); books of 24 to 30k rows | Bit-equal to the M2 step on the 8 captures and on the Milestone I rule run; each figure says whether plans are replayed or decided | Time by part at 100 and 5,000 and on the largest book, against E7 and E8; Python calls per month (zero, constant in book size); memory. Target: native by the section 7 test | L (dynamic row count is new kernel code); none; none expected |
| **W1b Real book state: currencies and rules** (same worker continues; the running brief holds W1a and W1b) | #7, #8, #27, #28 | More than two currencies; FX (valuation, sweep, trade FX); haircut holding-period clocks; encumbrance; priority funding sale over lots | As W1a | As W1a; T-3 re-checked on the native kernel | M; W1a; none expected |
| **W2 Path as an item; many scenarios** | #5, #6 (memory), #14, #18, #20, #21 (input), #31 (spike) | Path held by an ItemSpace item (path tables, contexts, liability link per path); native path and market set-up (contexts 0.073 s and pool receipts today); parts 7 and 8 defined by named steps and timed (closes K1); Bermuda from a fresh process (D9); several paths in one process; native repeat with and without the per-path table (#6 adoption rule); throughput and peak memory over many path items with threads (GIL released, and 3.14t) against processes; shared path tables under threads; spike: delete compiled items and check memory is returned (#31); scenario axis in kernels and native collect over path items sized (#20) | Each path's run in a shared process bit-equal to the same path alone (N2, N3 runs); 3.14t bit-equal | Parts 7 and 8 at 100, 1,000, 5,000; memory per path and per worker; throughput at 1, 2, 4 workers over 1,000 path items made by repeating the captured paths (throughput only, not an allocation study); Bermuda path given and fresh process. Targets: part 7 ≤ 0.4 s, part 8 ≤ 0.3 s (v9 T-2; see section 6) | L; W0; edits to `kbook.pyx` (PathTab, fill, contexts live there) only after W1 merges; optional collect buffer view (S) |
| **W3 Rule and optimiser policies in the native model** | #1 (confirm), #6 (analytics table), #8, #9, #10, #11 | Decision Cell at 49 months: inputs and analytics assembled by compiled Cells from kernel rows. The Milestone I rule built **both ways**: a Python callable inside the decision Cell, and compiled Cells (or a kernel) for its logic. The optimiser run's 49 real decisions stated in `m2opt` and solved through the protocol; problem assembly native and in Python; the solver call a Python library call; basis held as arrays. Liability figures the rule reads (value, key rates, ladder) from the captured arrays: the lite model has the base curve and one parallel shock only | Bit-equal to the Milestone I rule and optimiser runs, decided by the policy (optimiser in exact mode or with the basis carried, L25), each way | Time by part, decision split into input assembly, the policy's own time (both ways), problem assembly (both ways), solver; zero Python calls per month outside decision months, counted per decision month. Targets: no Python in input assembly (0.6 s today); first run ≤ 5 s excluding solver (v9 T-2) | L; W0, W1; c8 (sample coverage of decision Cells, recursion limit; S) |
| **W4 Outputs, detail, memory, checkpoints** | #11 (basis), #22, #28 | Aggregate month Cells by default; detail Cells reading kernel rows for months asked for; RSS and retained blocks over 600 months; checkpoint of a month's state (kernel rows, cash, collateral, decision state, basis as arrays) and restart into a new item; book value and realised gains if D4 keeps them | Aggregates equal to the step's emitted reductions; detail equal to kernel rows; restart bit-equal to an uninterrupted run, replayed and decided | Parts 5 and 9; checkpoint size (target from v9: at most 5 MB + the held book); memory per path at 100, 1,000, 5,000 (v9 T-4: output memory flat in months) | M; W0, W3; c4 only if detail caches need lazy allocation (M), else hash caches |
| **W5 Whole-run time table by parts** | Deliverable 3; #1, #12 | The 1,000-instrument sample first (f6's stratified method; handed to W2 and W4). `RUNTIME-BUDGET.md` rebuilt on the nine parts. **Method**: per-part counters compiled into a timing build of kernels and Cells (overhead measured and reported); the wall total from an untimed build; parts that cannot be separated reported merged, never apportioned; parts 6 to 9 by named timers around steps. Native model at 100, 1,000 and 5,000; simple, rule, optimiser; first run and repeat; Bermuda path given and fresh process, both D2 variants; three paths for asset runs; Milestone I regrouped once and frozen | Every timed configuration is one already proven in W1 to W4 | Section 6 | M; Gate 1 edition after W1 to W3 and W6, Gate 2 edition after W4 and W7; a timing-build switch (S) |
| **W6 Fair comparison of forms K, C and K+** | #2, #22 (K+), #29 (both forms under (b)) | **The whole of form C made native**: N1's remedies everywhere (`abs` rewritten, sentinel −1 results replaced or `noexcept`, boolean Cells declared `int`, arrays through typed Cells); no evaluation of unheld slots (a sparse index). Form C is built once per book size: stated plainly, and declared maximum ranges tried so one build serves several sizes. Form K+ detail Cells. K and C timed in **one quiet campaign** (machine otherwise idle, load average recorded): compiled, exported and live, at 100 and 5,000, first run and repeat, whole run with path and load included. Part times measured by counters in a timing build, or stated as instruction shares and labelled so. A **scorecard** beside speed: transparency (what has a formula and precedents), memory, live-modelx usability, rebuild needs, lines of kernel code against formula code, exactness under each contract | All forms against a common plain reference of W6's own under contract (b): bit-equal where the order is the same, else the difference and its cause; against Milestone I by tolerance and the accounting identities. K+ detail equal to kernel rows. Zero Python calls per month, constant in N | Whole-run wall by form, size, runtime, first run and repeat; ns per Cell evaluation; scorecard. No target: D3 applies | L; none (own copies of N1's forms and kernel; edits no W1 file); typed `abs` inference only if the formula rewrite fails (S) |
| **W7 Platform changes measured and sized** | #4, #5 (clear sized), #19, #21, #23, #29 ((b) mode), #34 (wheels) | For each: c7 lock; translation time (31.7 of 52.8 s); collect buffer view (S, N3); typed array References (L42); typed `abs`; free-threaded compile of a whole compiled model on 3.14t and the kernels' free-threading directive; PC5 incremental-build defect; kernel wheels with a versioned `.pxd`, installed without a compiler, a model compiled against them and an exported model run on them; a contract (b) mode of the W1 kernel, timed against (a); a clear or delete operation for compiled models (sized); c5; c4; c8; status of PC1 and PC3 (exports). Implement only size S changes; size the rest | DV01 test constant 1213.0078861005604 bit-equal; fork test suites; N1, N2, N3 checks pass; (b) mode against Milestone I by tolerance and identities | Seconds saved or Python calls removed per change; size; fallback | L; wheels and (b) mode after W1 settles the kernel `.pxd`; yes |
| **W8 Single market source: design note** | #16, #17 | Note by the orchestrator: the two directions (N3), the DV01-to-marketlib shock mapping, what a path object holds, how scenario sets and curves enter, what stochastic linked runs need (lite model with Actual: 397 Cells, 142.2 s at gcc −O0; per-month Market items 0.96 MB each). Prototype only if the owner asks | — | — | S (document); none; none |
| **W9 Reacting liabilities: design note and sizing spike** | #15 | A small coupled case: liability items kept alive month by month, per-month reads in Python against a native gather; build impact of liability Spaces in the asset package against a cross-package `.pxd`; c3 and the cross-package change sized, not built | With the reaction switched off, the coupled case equals the one-way run | Time per month and memory per policy; sizes | S to M; none; sized only |
| **W10 Extensibility and a small outsider test** (worker who built nothing; D10) | #25, #26, #27, #34 (fallback) | A regular instrument type added both ways (kernel under the #3 contract; numpy fallback without a compiler); a second irregular asset with no core edit; CSA threshold and minimum transfer on a fixture | Kernel and fallback equal (bit-equal where the arithmetic is the same, else difference and cause); core files unchanged | Time per instrument-month both ways; user lines; wrong turns | M; W1, W11; none |
| **W11 Assembly on the real blocks** | #24 | The reference linked model assembled with plain modelx from the real blocks; inheritance through export into the compiled model; a copied Space holding a kernel book raises (guard) | Live, exported and compiled equal to each other and to N3's linked run | User lines; concepts used | S to M; W0; none expected |
| **W12 Architecture document and gate** | all | `decisions/M2-architecture.md`, final run-time table, platform list, Milestone III scope; one independent review | — | — | orchestrator; one reviewer; all |
| **W13 Design notes for interface, data model, time grid, testing and versioning** | #30, #31 (with W2), #32, #33, #35, #36 | Notes by the orchestrator, each with options, evidence (mostly none), what would close it and who decides. Spikes only where named: item deletion in W2, no compiler in W7 and W10 | — | — | S (document); W2 spike for #31; none |

Changes to the orchestrator's outline, and why:
- W5 runs twice (Gate 1 and Gate 2 editions) with the same harness: Gate 1 needs a table before
  outputs and platform changes exist.
- W8 and W13 are written by the orchestrator: no worker slot (token economy).
- CSA threshold and minimum transfer go to W10, as a reserved field exercised on a fixture.
- W3 reads the rule's liability figures from the captured arrays: the lite model has no key-rate
  shocks, and the single market source is not decided.
- W1 is one running brief; W1a and W1b are its two merges, so W0 and W3 can be planned on them.

## 5. Sequencing, gates and owner decisions

Two slots. Slot A runs the timing-heavy packages on this machine. Slot B runs packages whose
measurements are short or that need no timing, and W6 first. All CPU-heavy jobs of both slots go
under quiet-run. Jobs that need all four cores (4-thread fills, 4-worker throughput, −O3 builds)
run only while the other slot is not timing. W6's quiet campaign runs with the machine otherwise
idle: slot A writes, reviews or waits on the lock during it.

| Step | Slot A | Slot B | Needs |
|---|---|---|---|
| 1 | W1a (running) | W6 | — |
| 2 | W1b (same worker continues) | W6 (continues; quiet campaign) | — |
| 3 | W5's 1,000-instrument sample (S), then W0 | W6 (rest), then W9 | W1 merged (for W0) |
| 4 | W3 | W2 | W0 |
| 5 | W5, Gate 1 edition | W2 (rest); W8 by the orchestrator | W1, W2 path part, W3, W6 |
| **Gate 1** | Decisions written for #1, #3, #5 to #14, #16 to #18, #29; #2 only on W6's report; #22 provisional; scope of #17 and #28. The owner reads the run-time table, the W6 comparison and scorecard, the policies in the native model, the market-source note, and decides D2, D3, D8, D9 | | W0, W1, W2 (path part), W3, W5, W6, W8 |
| 6 | W4 | W7 | Gate 1 |
| 7 | W5, Gate 2 edition | W11, then W10; W13 by the orchestrator | W4, W7 (for W5); W0 (for W11); W1, W11 (for W10); W2 (for W13's #31) |
| **Gate 2** | W12: document complete; independent reviewer in slot B | | all |

If a proof fails or a target is missed at a gate:

| Gate | What happens |
|---|---|
| 1 | The row stays Open; the document names the fallback option from the row (#2: the form D3 selects, else form C; #9: the Python callable, labelled prototyping; #29: contract (a) as a test mode only); the owner is told in the gate report; packages that do not depend on the row go on |
| 2 | The same; the row goes into the Milestone III scope with its fallback and the evidence in hand |

File ownership is stated in each brief: W1 owns `kbook.pyx` until it merges, then W2 may edit
it; W0 owns the merged model modules; W2 owns path set-up and the link modules; W6 works on its
own copies; the orchestrator merges. A reviewer counts as a worker.

Owner decisions:

| D | Decision | Blocks | Default if the owner does not decide |
|---|---|---|---|
| D1 | Single market source (#16) | Linked runs on paths other than 0; many-scenario linked runs | Design note only (W8). Linked runs on path 0, labelled "deterministic forward path"; runs on paths 1 and 2 use captured liabilities |
| D2 | Bermuda solve tolerance (#12). Trials are proven bit-equal at given amounts (amount and digest per trial) either way; the choice is the solve's stopping rule. Recommendation: a true 1e-7 solve (f10's answer is 9.4e-7 relative off, E19) | The definition of the Bermuda row in W5 | The 1e-7 solve (8 trials), with f10's digits (7 trials, no verification) reported beside it |
| D3 | What "clearly faster" means (#2). Proposal: the kernel form wins only if, in the W6 campaign, the whole run (path and load included) is at least 2x faster on the repeat at 5,000 instruments **and** saves at least 5 % of first-run wall time; otherwise modelx Cells. The W6 scorecard is shown beside it. The owner confirms or changes the numbers | The Gate 1 decision on #2 | The proposal as written |
| D4 | Scope of credit events, accounting basis and market input (#17, #28) | W4's accounting outputs | Lot identity as W1 carries it; book value and realised gains not built; walk-through only. This narrows v9 #19, which proposed book value and realised gains built (needed by seasoned purchases); the owner can restore it |
| D5 | Reacting liabilities in Milestone III (#15) | Milestone III scope only | Outside Milestone II; proposed for Milestone III with W9's sizes |
| D6 | Adoption of each platform change (#19, #23) | Gate 2 | Only c2 kept (made, tested); each other change deferred with its fallback |
| D7 | Concentration in simple rebalancing: 1 or 2 issues per class after run-off, or a minimum issue count (from v9) | Nothing | Current behaviour |
| D8 | Numerical contract (#29): (a) Milestone I's order exactly, or (b) a library-defined plain-loop order. Recommendation: (b) for the library, (a) kept only as a test mode in this milestone | The proof standard of every package; #2 | Proofs through Gate 1 continue against (a) where already built; W6 runs both forms under (b) with a common plain reference of its own; Gate 1 presents both |
| D9 | What "Bermuda under 1 s" (5k) means: path given, or from a fresh process with path load | The Bermuda row of W5 | Path given reported as met (0.861 s, N2); W2 works on bringing the fresh-process figure under 1 s |
| D10 | Moving the outsider test (v9 R5) to Milestone III | W10's scope | A small outsider test stays in W10, as v9 had it; user documentation for outsiders and an outsider's allocation study proposed for Milestone III |

## 6. Run-time targets and the converging table

Reference: one path, 600 months, reference book, 49 decisions, one core, simple policy unless
said. Targets are v9's T-2 for 5,000 instruments. They are **reset after the Gate 1 edition of
W5** from measured native figures: native figures are 10 to 100x below the targets of parts 2 to
4, so those targets decide nothing (v8 finding 5). Part 8's 0.3 s is probably out of reach: the
liability package and tables alone take 0.21 to 0.24 s (N3), before interpreter start, imports
and the path from the capture (PathData 0.15 to 0.18 s, pools about 0.3 s; N2). Targets for 100
and 1,000 are set once W5 measures the fixed costs. "Native" means the compiled Cells of records
N1 to N3. "(A)": apportioned (section 2).

Parts 7 and 8 by named steps (W2 confirms): part 7, path and market set-up: attach, contexts,
receipts, PathTab, References (N2's timed set-up). Part 8, load: interpreter start and imports,
the compiled modules, the liability package and tables, PathData and pools from the capture.

| Part | Current figure (source) | Target, simple first / repeat; rule and optimiser | Closed by |
|---|---|---|---|
| 1 Decisions (49) | Native decision + funding 10.0 ms first, 17.0 ms repeat (N1, A: the same instructions). Rule: 1.60 s per repeat with the table, rule itself 0.77 s; optimiser 3.20 s (E31, Python host); Milestone I about 6 s (v9) | 0.03 / 0.03; rule and optimiser reported as the policy's own cost, input assembly with no Python | W3 |
| 2 Monthly kernels | Native at 5,000: valuation 649 ms first (table fill; N2 fill 0.367 s one thread, 0.109 s four), 7.9 ms repeat; receipts and margin 12.9 / 21.8 ms; book update 9.1 / 15.5 ms (N1, A) | 0.9 / 0.15; rule and optimiser as measured | W1, W5 |
| 3 Loop outside kernels | Native month layer plus unattributed runtime 2.9 ms first, 0.8 ms repeat at 5,000 (sum of two N1 rows: 0.33 + 2.6, 0.56 + 0.22; A) | 0.10 / 0.10; 0.15 | W1, W3 |
| 4 Funding | Inside part 1's native figure, not split (N1); Python host 0.023 s per repeat (f8) | 0.02 / 0.02; 0.05 | W1 (split), W5 |
| 5 Outputs | Native aggregates not timed apart; Python reducer 0.001 s (f8) | 0.10 / 0.05; 0.10 | W4 |
| 6 Liabilities | 19 to 22 ms per path optimised, 9 to 15 µs repeat (N3). Sensitivities not built (Milestone I 0.63 s) | 0.2 / 0; 0.85 with sensitivities | W2 (per path), W3 (what the rule reads) |
| 7 Path and market | Set-up 0.229 s at 5,000, of which contexts 0.073 s in Python (N2); Python host 0.50 to 0.65 s (f8) | 0.4 / 0; 0.5 | W2 |
| 8 Load | Liability package and tables 0.21 to 0.24 s; asset package 2 ms (N3); PathData 0.15 to 0.18 s and pools about 0.3 s, untimed (N2); interpreter start and imports not measured | 0.3 / 0; 0.3 (probably out of reach; reset after Gate 1) | W2 |
| 9 Checkpoints | Not measured in native form; kernel book not picklable. Python host 10 to 13 MB (L22) | Reported | W4 |
| Solver | Optimiser LP 2.3 s per run (E31); one integer problem 21 s per solve on HiGHS (v9 #7) | Reported per problem class | W3 |
| **Total, simple** | 5,000: first 0.611 s, repeat 55.4 ms; 100: 0.162 s, 3.77 ms (N3, linked, excluding path arrays and loads) | about 2.0 / at most 0.35 (5,000; the sum of the part targets: v9's 0.3 was below its own parts' sum) | W5 |
| **Total, rule and optimiser** | Native: not measured. Milestone I rule run 14 s | First run at most 5 s excluding solver, or explained part by part | W3, W5 |
| **Bermuda simple-policy solve** | Path given: 0.861 s one core, 0.646 s four-thread fill; 100: 0.266 s (N2). Fresh process with path load: not measured; about 1.3 to 1.6 s (I, critique v10 M3) | Under 1 s (5,000), in the meaning D9 gives; both figures reported | W2, W5 |
| Build, liability once | 50.5 s clang −O0; 130.1 s −O3 (N3) | Prototyping under 60 s (S0a target) | W7 |
| Build, asset after an edit | 12.1 s clang −O0; 25.4 s −O3 (N3) | Not set; reported | W7 |
| Memory | Max RSS 797 to 805 MB at 5,000 (N3); path table 106.2 MB, kernel book 28.5 MB per run (N1) | Output memory flat in months; run memory bounded by the held book and path tables (v9 T-4) | W2, W4 |

T-3 (simple rebalancing and funding per decision and per funding month) is met (f8) and is
re-checked on the native kernel in W1b.

## 7. Rules for proof, measurement, records and labels

Proof:
- Under contract (a): results bit-equal to the named reference in normal runs. Under (b):
  bit-equal to the library's own plain reference, and checked against Milestone I by a stated
  tolerance per quantity and the accounting identities. Never checked under valgrind, which
  changes floating-point results.
- A variant that changes results is compared by the accounting identities (cash, value, book
  value roll-forward) and reported with what differs and why.
- Live, exported and compiled runs equal (form K is bit-equal in all three, E6).
- Every figure says whether plans were replayed or decided by the policy.
- No strategy and no candidate set is tuned to meet a target.

"No Python in the monthly loop":
- Callgrind on the monthly region at 100 and 5,000 instruments.
- Pass: zero calls per month to `PyObject_Call*`, `PyNumber_*`, `PyFloat_FromDouble`,
  `PyLong_From*`, `PyTuple_New`, `PyDict_*`, `_Py_dict_lookup`, `PyErr_Occurred`, attribute
  lookups (`_Py_module_getattro`, `PyObject_GetAttr*`), buffer acquisition
  (`PyObject_GetBuffer`), `_PyEval_EvalFrameDefault` and lock functions; any other libpython
  function seen is listed and justified; the count does not grow with the book. Per-run and
  per-path calls are listed apart (as N2 and N3 did). A percentage is not a pass.

Timing:
- quiet-run, pinned to core 3; 5 fresh processes per configuration, configurations in turn;
  median and range (min to max); CPU time; load average at start recorded. A comparison that
  decides a row (W6) runs in one campaign with the machine otherwise idle.
- The noise band is the spread of the reference configuration; differences inside it are ties.
  Within the band the simpler option for the user wins; for #2, D3 applies.
- Gate timings of asset runs on three paths (0, 1, 2) with captured liabilities; linked runs on
  path 0 only until D1 is decided (resolves K8).
- Build figures are single builds unless said; differences under the ±5 to 8 s build noise (S0a)
  are not claimed.
- Parts inside the native monthly loop are measured by per-part counters compiled into a timing
  build (overhead measured and reported); the wall total comes from an untimed build; parts
  outside the loop by named timers around steps. The timing build's parts sum to its own wall
  within 3 %; anything not attributed is its own line. Parts that cannot be separated are
  reported merged. Instruction shares may be shown only labelled "apportioned".

State and parallelism:
- A new item for every run, path and trial in every Space that holds run state; no reuse with
  reset (until #5 and #31 close otherwise).
- Free-threaded check on each package that adds a kernel or a model: build and run on 3.14t with
  1 and 4 threads, GIL asserted off, bit-equal. Kernels are to carry the
  `freethreading_compatible` directive; none does yet (E16 ran with `-X gil=0`); W7 adds it.

Records:
- One record per package from `experiments/m2/TEMPLATE-RECORD.md`; raw results in its
  `results/`; every figure marked measured, inferred or apportioned; failures and abandoned
  attempts kept.
- A choice may rest on a toy only if the record says so and names the re-check.
- Build outputs live outside the repository; each record carries the commands to rebuild them.

## 8. Risks and what is outside the milestone

| Risk | Mitigation |
|---|---|
| Contract (a) ties the library to Linux pip NumPy, CPython's set order and a vtable position; prebuilt binaries and other platforms fail or lose bit-equality; OpenBLAS may pick another kernel on another CPU | #29 and D8; (b) recommended; W7 builds a (b) mode and a wheel |
| Row 2 is settled in practice before it is compared: W1 builds form K for every part, and (a) rules out form C's exactness | W6 compares all forms under (b) in one campaign; #2 not closed before W6 reports; D3 set by the owner |
| Form K's advantage or exactness does not survive the real state (growing registry, merges, 24 to 30k rows; ddot blocking and cohort set order fix the bits) | W1a measures part by part; a loss is reported to the owner with the D3 test |
| Form C live at 5,000 may not run (live C at 100: 3.9 GB) | W6 reports it as a scorecard result, with the largest size that runs |
| Linked results look valid on stochastic paths when the two market sources differ (up to 16.5 % a month on path 1) | Linked runs labelled path 0 until D1; W8 |
| Path load (PathData, pools, module load) sits outside every Bermuda and run figure | Parts 7 and 8 by named steps (W2); fresh-process Bermuda reported (D9) |
| Compiled items cannot be deleted; memory over many path items is not released | Spike in W2 (#31); a clear or delete operation sized in W7 |
| Kernel state shared between items or threads (cursor, context memo) races silently | Contract #3, guards (E18), W2 tests under threads |
| A compiled model cannot be cleared; stale reads are silent | New item per run, path, trial; guards; W11 checks copies |
| Build ranges fixed by the sample; a larger book fails at run time (E4) | Declared ranges with a stated maximum; W1a runs the largest book; W6 tries maximum ranges for form C |
| One incompatible extension (solvers, generated modules) defeats free-threaded runs | W2 and W7 check the import list of a whole run on 3.14t |
| Rule and optimiser decisions stay the largest part and cannot be native | Reported as the policy's own cost, split from input assembly, both ways (W3) |
| Timing noise with two workers on one machine | quiet-run for all CPU-heavy jobs; four-core jobs only while the other slot is not timing; load recorded; gate figures rerun alone if the band is wider than the effect |
| W1 is on the critical path of W0, W3, W4, W5, W10 and Gate 1 | Split into W1a and W1b; W6 and W9 fill slot B meanwhile |
| Users would depend on forked modelx and modelx-cython | Each platform change carries its fallback; the document says what works on released versions |
| Evidence on paths that do not last (`/root/alm_build`, ephemeral container) | Scripts and raw results in the repository; captures regenerable by script |
| The reference model grows into a product | It holds only what the register needs; Milestone III scope decides what is carried over |

Outside Milestone II:
- Building the single market source (unless the owner asks), stochastic linked runs, and DV01
  liability sensitivities inside decisions.
- Building liabilities that react to assets (W9 sizes it only).
- Credit events beyond lot identity, unless D4 says otherwise.
- User documentation for outsiders and an outsider's allocation study (v9 R5): proposed for
  Milestone III (D10); a small outsider test stays in W10.
- Building anything for #30 to #33, #35, #36 beyond W13's notes and the named spikes.
- Windows and macOS builds: not testable here; the document proposes a build matrix for the owner.
- Tuning of strategies or candidate sets; ABS and Bermuda as targets in themselves.
- Anything upstream; pull requests; pushes by workers.

## Owner decisions taken on 2026-12-09 (after version 11; these govern)

| Decision | Owner's answer | What follows |
|---|---|---|
| D3, what "clearly faster" is measured on (#2) | "Kernel including integrated call to it from the model." The comparison is the projection as run from the compiled model: the kernel together with its native call from the Cells | Measured: 27.8 ms against 487 ms per run at 5,000 instruments (W6, L53). The kernel form is chosen for per-instrument asset state. Formula-backed per-instrument Cells on request (48.2 ms) are kept as the transparency route |
| D1, single market source (#16, #17) | "Align market source and definitions. Judge yourself which generic approach is best long term." | Orchestrator's choice: one market layer that belongs to neither side. Scenario input arrives as plain arrays (curves, spreads, FX, fixings by month). One market object per scenario is built from them; shocks and stresses are defined once, on that layer. Assets read it through kernels; liability models read it through their Market Cells, which become a thin reading layer over the same object. The DV01 model keeps its own generator only as one supplier of scenario arrays and for its existing test configuration. Reasons: both sides then see the same curve by construction on every path; stresses mean the same thing for assets and liabilities; scenario generators stay replaceable; W15 already builds the asset market natively from arrays, and Milestone I already fed liabilities from the asset-side market through an adapter. To do: a design note, then the liability Market Cells reading the shared object, with the outer-scenario workload re-run with liabilities on stochastic paths |
| D4, scope of credit events and accounting (#28) | "Agreed with recommendation". The recommendation put to the owner in the session on 2026-12-09, which this answers, was: "Build book value and realised gains, because your stated objective includes earnings and because seasoned purchases are already in scope. Leave defaults and downgrades as a written design for the next milestone." (It replaced the earlier default in section 5 of this plan, which was not to build them.) | Book value and realised gains are built in this milestone (the kernel-held book needs a purchase-price field per row; none exists natively yet). Defaults and downgrades are a written design for the next milestone |
| D2, D8 | NOT decided by the owner. The owner's clarification (reproducibility means re-running an older model to within a tolerance, not exact bits) was given as a criterion for platform selection | Orchestrator's recommendation, for the owner to confirm: a library-defined plain summation order checked to tolerance; emulation of Milestone I's arithmetic order only as a test mode; the solve run to a stated tolerance. Until confirmed, rows #29 and #12 are Recommended, not Decided |
| D9 | Superseded by direction 5q (performance is batches of valuations) | — |

### Further owner decisions, 2026-12-09 (later the same day; these govern)

| Decision | Owner's answer | What follows |
|---|---|---|
| D8, numerical contract (#29) | "Agreed with recommendation". The recommendation put to the owner: the library defines its own plain summation order, results are checked to a stated tolerance, and Milestone I's exact arithmetic order is kept only as a test mode | #29 Decided |
| D2, solve tolerance (#12) | "Agreed". The recommendation: the best-estimate funding solve runs to 1e-7 relative | #12 Decided |
| D4, book value (#28) | "Agreed", confirming: build book value and realised gains in this milestone; defaults and downgrades as a written design | #28 Decided, confirmed |
| D13, reference batch and target | "No target, evaluate results" | No pass mark is set for batch performance; results are reported and evaluated as they are |
| Platform pilot: switching-cost handicap | "Agreed: no handicap" | Totals compared as they are; migration cost stated separately |
| Platform pilot: weights after removing deployability | "Ok" | C1 17, C2 17, C3 12, C4 20, C5 6, C7 12, C8 16 |
| Platform pilot: task M (standalone MYGA conversion) | "Not counted or reported" | A rehearsal for the agents only; the evaluator neither scores nor reports it |
