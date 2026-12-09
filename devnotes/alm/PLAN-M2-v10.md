# Milestone II plan, version 10: architecture choices for the asset, portfolio and optimisation libraries, and the evidence that closes them

Version 10, 2026-12-09. Replaces version 9 (`PLAN-M2-v9.md`). Built on the fully native DV01 SEC
model. `NATIVE-EXECUTION-ANALYSIS.md` (revision 2) governs where it differs from v9 sections 3
to 6. Evidence: records `experiments/m2/s0a`, `n1`, `n2`, `n3`, the earlier `p0`, `p1`, `pc*`
records, `LEARNINGS.md` (L1 to L48) and `reviews/CRITIQUE-native-plan.md`.

What changed from v9:
- The plan is organised around **architecture choices** (section 3), not phases.
- The run is compiled modelx Cells calling kernels natively (directions 5j, 5m, 5n). The step
  function is now a reference only.
- Stages 0a, 1, 3 and the Bermuda solve are done (records S0a, N1, N3, N2). Their figures replace
  v9's estimates.
- v9's reference assemblies R1 to R5 are replaced by one reference linked model (section 1). R5
  is replaced by a many-scenario throughput test (W2). Documentation for outsiders is proposed for
  Milestone III.

## Labels used in this plan

| Label | Meaning |
|---|---|
| Form K | Per-instrument state held in kernel rows; modelx Cells per month (scalars) call the kernel natively (record N1) |
| Form C | Per-instrument state as modelx Cells per instrument-month, the DV01 pattern (record N1) |
| K2 | Form K with the run's opening amount as the item key, so a Bermuda trial is one item (record N2) |
| Native call | A call from a compiled Cell to a top-level cpdef kernel function through `native_kernels`, with no Python in between |
| Reference book | Milestone I's benchmark book "W1" (about 5,000 instruments at opening; 600 months; 49 decisions). Renamed here because W1 now names a work package |
| 100- and 1,000-instrument books | Stratified samples of the reference book (the 100 sample is f6's; the 1,000 sample does not exist yet) |
| Rule run, optimiser run | Milestone I runs 0 and 2 of the reference book; captured on paths 0, 1 and 2 (`p0`, `p1/f5`) |
| The 8 captures | The eight captured Milestone I runs the step reproduces bit for bit (L15) |
| Path 0 | Milestone I's deterministic forward path. The only path where the two market sources agree (record N3) |
| First run, repeat | First run on a path (fills the per-path tables); a further run on the same path |
| "Path given" | The process has loaded the compiled model and the capture's path data before timing starts (record N2) |
| quiet-run | The timing lock `/home/user/alm_build/quiet-run`; timed runs pinned to core 3 |
| Parts 1 to 9 | The nine parts of a whole run (section 6) |
| Records S0a, N1, N2, N3 | `experiments/m2/s0a`, `n1`, `n2`, `n3`. Not v9's option names N1 to N3 (numerical solves, assembly), which this plan no longer uses |
| W1 to W12 | Work packages (section 4) |
| #1 to #28 | Rows of the choice register (section 3) |
| D1 to D7 | Owner decisions (section 5) |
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
- o. The stripped-down DV01 is also cut to shorten **build** time, not only run time (native
  analysis stage 0a).
- p. "Make a detailed plan for the milestone ... The goal is still to have well informed
  architecture choices." This plan is therefore a plan for evidence, not for building the product.

## 1. What the milestone delivers

1. **Architecture decision document** `decisions/M2-architecture.md`. One entry per register row
   (section 3): the choice, the options with pros and cons, the figures and result files, the
   limits of the evidence, what was designed and not built. Written by the orchestrator.
2. **A reference linked ALM model.** The cut-down DV01 liabilities (`dv01_sec_lite`) and the
   asset model, both compiled modelx Cells, kernels called natively, assembled with plain modelx.
   It reproduces Milestone I's runs: bit-equal when fed the captured liabilities; with the SEC
   liabilities, the difference is stated (two market sources, about 2 ulp on path 0; record N3).
   It is a reference, not the product.
3. **A run-time table by parts** (`experiments/m2/RUNTIME-BUDGET.md`, rebuilt): a whole run in
   the nine parts of section 6, at 100, 1,000 and 5,000 instruments, for the simple, rule and
   optimiser policies, first run and repeat, and the Bermuda solve.
4. **Platform changes** for modelx and modelx-cython: each with its size, measured effect,
   fallback without it, and a proposal to adopt, reject or defer.
5. **Milestone III scope**: what is left to build, from the open and provisional rows, the owner
   decisions and the design notes.

## 2. Established so far

All figures from the records named. "M" measured (raw file in the record); "I" inferred.

| # | Fact | Source | M/I | Limit |
|---|---|---|---|---|
| E1 | Liability prototyping build 757.9 s to 52.8 s: `dv01_sec_lite` (495 to 243 Cells, no Actual), valuation month −1, one shock, clang −O0. Translation is 31.7 s of the 52.8 | S0a | M | Single builds vary ±5 to 8 s; month −1 only |
| E2 | Results bit-equal at every C optimisation level, gcc and clang, on every output kept | S0a | M | — |
| E3 | Liability run 0.022 to 0.032 s optimised, 0.041 to 0.055 s at clang −O0 (7 and 14 policies); module load about 0.3 s per process | S0a | M | — |
| E4 | Build ranges are fixed by the sample: a build traced on the 7 twins fails on the 14 shipped policies | S0a | M | — |
| E5 | Lock on locked-Space misses: 1 to 3 % of instructions, about 6 % with the `with` overhead; wall time within noise | S0a | M (6 % I) | Small run only; 3.1 % on the full model's collect |
| E6 | Form K bit-equal to the f8 reference live, exported and compiled, at 100 and 5,000, first run, repeat and 8 Bermuda trials | N1 | M | See N1 limits below |
| E7 | Form K repeat 3.9 ms (100) and 63 ms (5,000); first 0.160 and 0.684 s. f8 Python host repeat 0.218 s | N1, f8 | M | — |
| E8 | Form K faster than form C in every asset part, 1.8x (decision, funding) to 34x (book update), repeat at 5,000: valuation 7.9 vs 91 ms, receipts and margin 21.8 vs 207, book update 15.5 vs 331, decision and funding 17.0 vs 30.7 | N1 | M | **Form C not at its best**: 156 ns per Cell evaluation against 15 to 20 ns on the toy, about 9,000 Python calls per month at 5,000. Fully native form C estimated about 0.1 s per repeat at 5,000 (L41) |
| E9 | Form C equal to form K to rounding only (value max rel 3.1e-14 at 5,000): it sums in index order, not cohort order | N1 | M | — |
| E10 | Memory at 5,000: item 0.40 MB (K) vs 157.6 MB (C); path table 106.2 MB; kernel book 28.5 MB per run | N1 | M | — |
| E11 | Kernel-book hazards: a shared book gives wrong later months silently; a Reference change after a compiled run leaves the item stale; export read without `attach` segfaulted; book not picklable | N1 (L43) | M | Fixed by N2 guards, except pickling |
| E12 | c2 (20 lines) removes the per-call module-dict lookup: Python self share 3.3 % to 0.21 % (K, 100) | N1 | M | — |
| E13 | Form K live / exported at 5,000: first 1.00 / 0.794 s, repeat 0.39 / 0.091 s | N1 | M | — |
| E14 | N1 coverage: one cohort per decision, no merges, no growing registry, 2 currencies, 3 netting sets, run-0 settings only | N1 | — | Basis of W1 |
| E15 | Bermuda simple-policy solve at 5,000: 1.360 s to **0.861 s** on one core (set-up 0.229, fill 0.367, solve 0.263), **0.646 s** with a 4-thread fill; at 100: 0.266 s. f10: 3.01 s. Same solved amount and trial digests as f10 | N2 | M | **Path given: path load excluded** (see conflict K1) |
| E16 | Free-threaded 3.14t (GIL off) works and is bit-equal; no further gain (0.647 vs 0.654 s, 4 threads) | N2 | M | Kernels and K2 only; not the linked model |
| E17 | Zero Python calls per month in months 1 to 599, at 100 and 5,000; one float boxing per region | N2 | M | Simple policy only |
| E18 | Guards: a shared book raises; a missing path table raises; every entry checks owner, `None` and month; compiled calls stay native | N2 | M | Out-of-range indices from direct Python calls not guarded |
| E19 | f10's solved amount is accurate to its own 1-unit step: least feasible amount 545878.55175, 9.4e-7 relative below f10's. A secant to 1e-7 needs 8 trials; dropping the verification trial keeps f10's digits with 7 | N2 | M | — |
| E20 | The table fill values exactly the row-months the runs read (0 unused); contexts still built in Python (0.073 s, 601 calls) | N2 | M | — |
| E21 | One-way liability link: `liab(t)` is a typed array read, 0 Python calls per month; per path 600 Python element reads (0.16 ms) | N3 | M | One path per process |
| E22 | Liability plus link 19 to 22 ms per path (optimised), 25 to 40 ms (clang −O0); 9 to 15 µs on a repeat | N3 | M | Base curve only |
| E23 | Linked run, 14 policies, optimised: 5,000 first 611 ms, repeat 55.4 ms; 100 first 162 ms, repeat 3.77 ms | N3 | M | Excludes path arrays (0.87 to 1.0 s) and loads |
| E24 | Builds: liability once 50.5 s (clang −O0) or 130.1 s (−O3); asset after an edit 12.1 s or 25.4 s; liability files unchanged | N3 | M | One build each |
| E25 | Two market sources agree to 2 ulp on path 0 only. Linked results are valid as path-0 results only. On G2++ path 1 the policies' projection differs from the link's vector by up to 16.5 % a month | N3 | M | — |
| E26 | Max RSS 797 to 805 MB at 5,000; the liability package adds 23 to 31 MB | N3 | M | — |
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
- **K1 Path load.** L47 gives "about 0.9 s" to load the path from the capture. Record N2 lists
  the untimed "path given" steps as PathData 0.15 to 0.18 s plus pools about 0.3 s. Record N3
  gives N1's path arrays as 0.87 to 1.0 s, a set-up N2 partly made native. W2 measures it.
- **K2 Context memo fill.** v9 #14 says 0.26 s per path (`p1/f1`); L33 says 0.09 s a run, not
  0.26. This plan uses L33. N2's 0.073 s is a different thing: building the 601 contexts.
- **K3 T-3.** v9 section 2 and #5 say T-3 fails by a 0.5 ms new-issue constant. f8 (later) says
  T-3 is met and the constant is gone. This plan uses f8.
- **K4 Solver record.** v9 #7 says the `p1/x16` record is not written; L24 cites it.
- **K5 Market source.** Native analysis stage 1 says the source is "decided in stage 1". It was
  not decided: N3 analysed it and recommends; the owner has not decided (D1).
- **K6 Lock.** The native analysis header calls the lock "the largest Python cost left in DV01".
  S0a measured 1 to 3 % (6 % with `with`) on the small run, wall within noise. Both can hold at
  different sizes. This plan treats the lock as low priority (#21).
- **K7 Form C.** The native analysis inferred 0.26 s per repeat at 5,000; N1 measured 0.939 s as
  built; L41 estimates 0.1 s fully native. W6 measures.
- **K8 Memory window.** v9 #1 relies on the retention window A2w. The window works only on dict
  caches of live and exported models (native analysis A5); compiled dense caches have none.
- **K9 Three paths.** v9 asks for gate timings on three paths; linked runs are valid on path 0
  only (E25). Section 7 resolves this.
- **K10 Old budget.** `RUNTIME-BUDGET.md` (six parts, load 0.4 s, path 0.7 s "no change
  planned") is superseded; W5 rebuilds it.

## 3. Architecture choice register

Status: **Decided**; **Provisional** (evidence pending); **Open**. "v9 #n" is v9's component n.

| # | Choice | Options | Evidence in hand | Status | Closed by | Decides | Gate |
|---|---|---|---|---|---|---|---|
| 1 | Months of the projection (v9 #1) | Compiled modelx Cells per month calling kernels natively; step in one function; Cells per month in live or exported only | Direction 5j. Whole simple run as compiled Cells with 0 Python calls per month (E17, E21). Step stays the bit-equal reference (E27) | Decided (direction); rule and optimiser runs not yet in this form | W3, W5 | owner (given) | 1 |
| 2 | Where per-instrument state lives, per asset part (v9 #2; new) | Form K or form C, part by part: valuation, receipts and margin, book update and trade cash, decision and funding | E8, E9, E10. Rule 5n: kernel only where "clearly faster" | Provisional: form K for all four parts. The ratio may be overstated (form C not at its best) | W6 (fair comparison), W1 (form K on the real state) | orchestrator applies 5n; owner confirms the threshold (D3) | 1 |
| 3 | Kernel contract (new) | Top-level cpdef functions taking the book; methods on a typed Reference (c6, not planned) | Only top-level cpdef functions are lowered (critique finding 3). Guards and native calls (E18). Hazards (E11). Hidden mutable state: `NBook.cur` cursor, `MarketContext` memo (native analysis B3a) | Provisional: top-level cpdef functions with a `.pxd`; every entry checks owner, `None` and month range; one book per item, sharing raises; nothing mutable shared between items except read-only path tables; kernels marked free-threading compatible | W1 (real state), W2 (shared tables under threads), W10 (a user writes one) | orchestrator | 1 |
| 4 | Kernel technology (v9 #3) | Cython with `.pxd`; Numba; array entries | Native call per instrument 209 ns = per cohort 210 ns (L17): no batching needed for call cost (direction 5b). N1 | Decided: Cython, native entries through `native_kernels` | — (packaging in #19) | orchestrator | 1 |
| 5 | Reset between runs, paths and trials (new) | New ItemSpace item per run, path and trial; clear and recompute; reuse with reset | A compiled model has no invalidation (native analysis A4, E11). Trials as items work (E15) | Decided for runs and trials (forced by the compiler). Path as an item not built | W2 | orchestrator | 1 |
| 6 | Valuation, per-path table, candidate set (v9 #2) | Value per run; per-path table filled once, on one or several threads; candidates: new issues, tenor-matched, seasoned | Fill values exactly what is read (E20). f8: repeat 0.218 vs 0.699 s with a 53 MB table. Path table 106.2 MB (E10). Seasoned candidates 5x dearer (L19). E31 | Provisional: per-path table filled ahead, threads where available; candidates new issues (rule, optimiser) and tenor-matched top-up (simple) | W1 (table with merges and registry growth), W2 (memory over several paths), W3 (analytics table natively) | orchestrator | 1; memory 2 |
| 7 | Simple rebalancing and funding (v9 #5, #16) | Fixed proportions and pro-rata funding; Milestone I's per-row funding | E29, E30. Native decision + funding 17.0 ms per repeat at 5,000 (E8) | Decided: fixed proportions with top-up; pro-rata funding the default of every policy. Priority sale kept as an option | W1 (priority sale, haircut clocks natively) | owner (5c, 5e) | 1 |
| 8 | Other between-decision rules (v9 #16): sweep, buffer, haircut schedule, encumbrance, monthly reinvestment, merging | Cells calling kernels; plain Python functions | Policies as Cells cost 16 µs live, 4.5 µs exported per call (L28, stubs). Haircut table 3.5x faster (f8). f2's compiled host fell back to Python for haircuts. Seven of X1-SPEC's 20 rules need lot identity | Open | W1 (state rules), W3 (reinvestment, buffer) | orchestrator | 1 |
| 9 | Rule and optimiser policies in the native model (v9 #16; native stage 4) | A decision Cell with Python inside at 49 months, inputs assembled natively; the whole policy native; policy outside the model | Input assembly is about 0.6 s of Python per run today (0.26 + 0.34, f6). E31 | Open. Proposal: inputs native; rule logic and solver call Python; solver basis held as arrays | W3 | orchestrator | 1 |
| 10 | Optimiser problem layer (v9 #6) | PuLP syntax extended; CVXPY; other | E32. CVXPY needs 60 to 130 ms per LP decision before solving (L23) | Provisional: PuLP syntax plus `lpSumSquares` | W3 (the 49 real decisions) | orchestrator | 1 |
| 11 | Solver protocol (v9 #7) | Thin protocol with routing and optional verification; direct calls | E33 | Provisional: thin protocol, native warm state, arrays on demand, verification optional | W3 (real decisions), W4 (basis in checkpoints) | orchestrator | 1 |
| 12 | Bermuda solve tolerance and numerical solves (v9 #8; new) | f10's digits (1 unit); a true 1e-7 solve | E19. Stand-in solves: least-feasible search 6.9 vs 9.8 trials (L26) | Open: owner decision D2 | W5 (both variants timed) | owner | 1 |
| 13 | Trials of a nested solve (v9 #9) | Trials as items `Run[b]`; runs as functions | E15 | Decided: trials as items, solver in Python over them (8 calls) | — | orchestrator | 1 |
| 14 | Liability link (v9 #10; native element 7) | Collect plus typed read (one-way); native calls into items (c3); arrays | E21, E22 | Provisional: one-way collect read. Link per path as an item not built | W2 | orchestrator | 1 |
| 15 | Liabilities reacting to assets (new) | Month-by-month coupling: liability Spaces in the asset package with items kept alive; native per-month gather (c3, M); cross-package `.pxd` (M) | N3 limits: a collect cannot do it; cross-item calls in Python about 100 ns each (8,400 a run at 14 policies, 630,000 at 1,050); Valuation items 1.5 MB each | Open: design note and sizing spike only | W9 | owner (Milestone III scope, D5) | 2 |
| 16 | Single market source (new; native element 11) | MarketContext (asset side) feeds DV01's Market Cells, as Milestone I's adapter did (size S to M); DV01's ESG feeds MarketContext (size L) | E25; N3 analysis | Owner decision D1 pending. Recommendation: the asset-side MarketContext as the source, deferred until stochastic paths are needed | W8 (note; prototype only if the owner asks) | owner | 1 |
| 17 | Market and scenario input (v9 #17) | As Milestone I | None | Scope proposal: design note only | W8 | owner | 1 (scope) |
| 18 | Path set-up, market and load (v9 #14) | Path as an item; native contexts; load from capture | E15, E20; conflict K1 | Open | W2 | orchestrator | 1 |
| 19 | Build and packaging (v9 #10, #11; new) | Liability package built once and reused; prototyping (clang −O0) vs optimised (−O3) builds; prebuilt kernel wheels with versioned `.pxd`; translation time; split translation units | E1, E2, E24. Prebuilt models are not possible as things stand: sizes depend on the book, `native_kernels` ties a model to the kernel's `.pxd`, the build stamp includes the interpreter (native analysis Part C) | Provisional: separate packages, liability once; prototype at clang −O0, time at −O3. Open: wheels, translation time | W7 | orchestrator; owner adopts changes (D6) | 2 |
| 20 | Parallelism and many scenarios (v9 #9, #20) | Threads with GIL released; free-threaded Python; processes | E15, E16, E37 | Open | W2 | orchestrator | 2 |
| 21 | Lock on locked-Space misses (c7) | C-level lock; no lock when single-threaded; keep | E5; 7,512 lock calls per path in the liability collect (N3) | Provisional: low priority; decided with #20 | W7 | orchestrator | 2 |
| 22 | Outputs, detail on request, memory, checkpoints (v9 #4; native elements 8, 10) | Aggregate month Cells; detail Cells reading kernel rows; lazily allocated dense caches (c4) or hash caches; checkpoint by saved state | Detail reads 0.2 to 0.4 µs each (N1). E10, E36; kernel book not picklable | Provisional: aggregates as month Cells. Open: detail, memory, checkpoints | W4 | orchestrator | 1 provisional; 2 |
| 23 | Platform changes (v9 #11) | c2 (made), c4, c5, c7, c8, collect buffer view, typed array References, typed `abs`, translation time, free-threaded compile, PC5 defect, wheels; PC1, PC3 for exports; c3 and cross-package `.pxd` for #15 | E12, E5, E21, E34 | Open: measure and size each | W7 | owner adopts (D6) | 2 |
| 24 | Assembly on the real library blocks (v9 #12) | Plain modelx (5i) | E35. N2 and N3 assembled their models with plain modelx | Decided in principle (5i, 5l). Remaining: confirm on the real model, including inheritance when compiled | W11 | owner (given) | 2 |
| 25 | A user adds a regular instrument type (v9 #18) | Kernel contract with a compiler; numpy fallback; both | Milestone I has numpy references for each kernel | Provisional: both | W10 | orchestrator | 2 |
| 26 | Irregular assets (v9 #13) | Supplier contract | Milestone I ABS only | Provisional | W10 | orchestrator | 2 |
| 27 | Collateral, derivatives, cash (v9 #15) | As Milestone I; CSA threshold and minimum transfer reserved | 19 of 19 items reproduce (v9); N1 covers 2 currencies, 3 netting sets | Provisional: keep | W1 (more currencies), W10 (threshold and minimum transfer on a fixture) | orchestrator | 2 |
| 28 | Credit events and accounting basis (v9 #19) | Lots, book value, realised gains built; defaults, downgrades, amortised cost as a design walk-through | Lots at market price (`p1/x17`) | Scope proposal (D4) | W1 (lot identity in the state), W4 (book value, realised gains if in scope); walk-through by the orchestrator | owner | 1 (scope) |

## 4. Work packages

Each package names the register rows it closes. Proof is bit-equality in normal runs unless said.

| W | Closes | Deliverable | Proof | Measures and target | Size; depends on; compiler change |
|---|---|---|---|---|---|
| **W1 Real book state in the kernel. ASSIGNED AND RUNNING** | #2, #3, #6, #7, #8, #27, #28 | Form K kernel book with cohort merges; a registry growing at each decision and reinvestment month (about 9 cohorts a month); more than two currencies; books of 24 to 30k rows; haircut holding-period clocks; encumbrance; FX (valuation, sweep, trade FX); priority funding sale over lots | Bit-equal to the M2 step on the 8 captures and on the Milestone I rule run; each figure says whether plans are replayed or decided | Time by part at 100 and 5,000 and on the largest book, against E7 and E8; Python calls per month (zero, constant in book size); memory. Target: native by the section 7 test | L (dynamic row count is new kernel code); none; none expected |
| **W2 Path as an item; many scenarios** | #5, #6 (memory), #14, #18, #20, #21 (input) | Path held by an ItemSpace item (path tables, contexts, liability link per path); native path and market set-up (contexts 0.073 s and pool receipts today); path load from the capture, timed and split (closes K1); several paths in one process; throughput and peak memory over many path items with threads (GIL released, and 3.14t) against processes; shared path tables under threads | Each path's run in a shared process bit-equal to the same path alone (N2, N3 runs); 3.14t bit-equal | Parts 7 and 8 at 100, 1,000, 5,000; memory per path and per worker; throughput at 1, 2, 4 workers over 1,000 path items made by repeating the captured paths (throughput only, not an allocation study); Bermuda with path load included. Targets: part 7 ≤ 0.4 s, part 8 ≤ 0.3 s (v9 T-2) | M; none (owns path set-up modules; W1 owns the kernel book file); optional collect buffer view (S) |
| **W3 Rule and optimiser policies in the native model** | #1 (confirm), #6 (analytics table), #8, #9, #10, #11 | Decision Cell at 49 months: inputs and analytics assembled by compiled Cells from kernel rows; rule logic and solver call in Python; basis held as arrays; the optimiser run's 49 real decisions stated in `m2opt` and solved through the protocol. Liability figures the rule reads (value, key rates, ladder) from the captured arrays: the lite model has the base curve and one parallel shock only | Bit-equal to the Milestone I rule and optimiser runs, decided by the policy (optimiser in exact mode or with the basis carried, L25) | Time by part, decision split into input assembly, the policy's own time, solver; zero Python calls per month outside decision months, counted per decision month. Targets: no Python in input assembly (0.6 s today); first run ≤ 5 s excluding solver (v9 T-2) | M to L; W1; c8 (sample coverage of decision Cells, recursion limit; S) |
| **W4 Outputs, detail, memory, checkpoints** | #11 (basis), #22, #28 | Aggregate month Cells by default; detail Cells reading kernel rows for months asked for; RSS and retained blocks over 600 months; checkpoint of a month's state (kernel rows, cash, collateral, decision state, basis as arrays) and restart into a new item; book value and realised gains if D4 keeps them | Aggregates equal to the step's emitted reductions; detail equal to kernel rows; restart bit-equal to an uninterrupted run, replayed and decided | Parts 5 and 9; checkpoint size (target from v9: at most 5 MB + the held book); memory per path at 100, 1,000, 5,000 (v9 T-4: output memory flat in months) | M; W1, W3; c4 only if detail caches need lazy allocation (M), else hash caches |
| **W5 Whole-run time table by parts** | Deliverable 3; #1, #12 | `RUNTIME-BUDGET.md` rebuilt on the nine parts, by named timers summing to wall time within 3 %; native model at 100, 1,000 (new sample) and 5,000; simple, rule, optimiser; first run and repeat; Bermuda (both D2 variants); three paths for asset runs; Milestone I regrouped once and frozen | Every timed configuration is one already proven in W1 to W4 | Section 6 | M; Gate 1 edition after W1 to W3, Gate 2 edition after W4 and W7; none |
| **W6 Fair comparison of form C** (bounded) | #2 | Form C made fully native for **one** part: book update and trade cash (form C's largest part at 5,000, 331 ms per repeat, 21x). N1's remedies: `abs` rewritten, sentinel −1 results replaced or `noexcept`, boolean Cells declared `int`, arrays through typed Cells. Other parts unchanged. Re-estimate the other parts from the measured cost per Cell evaluation | Equal to form K to rounding, cause stated (E9); zero Python calls per month, constant in N | ns per Cell evaluation and part time at 100 and 5,000, first run and repeat. No target: the ratio is the result | M; none; typed `abs` inference only if the formula rewrite fails (S) |
| **W7 Platform changes measured and sized** | #19, #21, #23 | For each: c7 lock; translation time (31.7 of 52.8 s); collect buffer view (S, N3); typed array References (L42); typed `abs`; free-threaded compile of a whole compiled model on 3.14t; PC5 incremental-build defect; kernel wheels with a versioned `.pxd`, installed without a compiler, a model compiled against them; c5; c4; c8; status of PC1 and PC3 (exports). Implement only size S changes; size the rest | DV01 test constant 1213.0078861005604 bit-equal; fork test suites; N1, N2, N3 checks pass | Seconds saved or Python calls removed per change; size; fallback | M overall; wheels after W1 settles the kernel `.pxd`; yes |
| **W8 Single market source: design note** | #16, #17 | Note by the orchestrator: the two directions (N3), the DV01-to-marketlib shock mapping, what a path object holds, how scenario sets and curves enter, what stochastic linked runs need (lite model with Actual: 397 Cells, 142.2 s at gcc −O0; per-month Market items 0.96 MB each). Prototype only if the owner asks | — | — | S (document); none; none |
| **W9 Reacting liabilities: design note and sizing spike** | #15 | A small coupled case: liability items kept alive month by month, per-month reads in Python against a native gather; build impact of liability Spaces in the asset package against a cross-package `.pxd`; c3 and the cross-package change sized, not built | With the reaction switched off, the coupled case equals the one-way run | Time per month and memory per policy; sizes | S to M; none; sized only |
| **W10 Extensibility** (worker who built nothing) | #25, #26, #27 | A regular instrument type added both ways (kernel under the #3 contract; numpy fallback without a compiler); a second irregular asset with no core edit; CSA threshold and minimum transfer on a fixture | Kernel and fallback equal (bit-equal where the arithmetic is the same, else difference and cause); core files unchanged | Time per instrument-month both ways; user lines; wrong turns | M; W1, W11; none |
| **W11 Assembly on the real blocks** | #24 | The reference linked model assembled with plain modelx from the real blocks; inheritance through export into the compiled model; a copied Space holding a kernel book raises (guard) | Live, exported and compiled equal to each other and to N3's linked run | User lines; concepts used | S to M; none; none expected |
| **W12 Architecture document and gate** | all | `decisions/M2-architecture.md`, final run-time table, platform list, Milestone III scope; one independent review | — | — | orchestrator; one reviewer; all |

Changes to the orchestrator's outline, and why:
- W5 runs twice (Gate 1 and Gate 2 editions) with the same harness: Gate 1 needs a table before
  outputs and platform changes exist.
- W8 is written by the orchestrator and also covers market and scenario input (#17): one note,
  no worker slot (token economy).
- CSA threshold and minimum transfer go to W10, as a reserved field exercised on a fixture.
- W3 reads the rule's liability figures from the captured arrays: the lite model has no key-rate
  shocks, and the single market source is not decided.
- W6 is bounded to the book-update part, the largest form C part, where N1 named the remedies.

## 5. Sequencing, gates and owner decisions

Two slots. Slot A runs the timing-heavy packages on this machine. Slot B runs packages whose
measurements are short or that need no timing. All CPU-heavy jobs of both slots go under
quiet-run, so neither waits on the other except for the lock's short timed windows.

| Step | Slot A | Slot B | Needs |
|---|---|---|---|
| 1 | W1 (running) | W6 | — |
| 2 | W1 (continues) | W2 | W6 reviewed |
| 3 | W3 | W11, then W9 | W1 merged (for W3) |
| 4 | W5, Gate 1 edition | W2 (rest), W8 by the orchestrator | W1, W2 path part, W3 |
| **Gate 1** | Decisions written for #1 to #14, #16 to #18; #22 provisional; scope of #17 and #28. The owner reads the run-time table, the form K / form C comparison, the policies in the native model, the market-source note | | W1, W2 (path part), W3, W5, W6, W8 |
| 5 | W4 | W7 | Gate 1 |
| 6 | W5, Gate 2 edition | W10 | W4, W7 (for W5); W1, W11 (for W10) |
| **Gate 2** | W12: document complete; independent reviewer in slot B | | all |

File ownership is stated in each brief: W1 owns the kernel book; W2 owns path set-up and the link
modules; the orchestrator merges. A reviewer counts as a worker.

Owner decisions:

| D | Decision | Blocks | Default if the owner does not decide |
|---|---|---|---|
| D1 | Single market source (#16) | Linked runs on paths other than 0; many-scenario linked runs | Design note only (W8). Linked runs on path 0, labelled "deterministic forward path"; runs on paths 1 and 2 use captured liabilities |
| D2 | Bermuda tolerance (#12): f10's reference digits or a true 1e-7 | The definition of the Bermuda row in W5 | Proof against f10's digits (verification trial dropped, 7 trials); the 1e-7 secant timed beside it |
| D3 | What "clearly faster" means (#2) | The Gate 1 decision on #2 | Proposed: faster by more than the noise band of the reference configuration, at both 100 and 5,000, on the repeat; first run reported. Within the band the modelx-Cells form wins |
| D4 | Scope of credit events, accounting basis and market input (#17, #28) | W4's accounting outputs | Lot identity as W1 carries it; book value and realised gains not built; walk-through only |
| D5 | Reacting liabilities in Milestone III (#15) | Milestone III scope only | Outside Milestone II; proposed for Milestone III with W9's sizes |
| D6 | Adoption of each platform change (#19, #23) | Gate 2 | Only c2 kept (made, tested); each other change deferred with its fallback |
| D7 | Concentration in simple rebalancing: 1 or 2 issues per class after run-off, or a minimum issue count (from v9) | Nothing | Current behaviour |

## 6. Run-time targets and the converging table

Reference: one path, 600 months, reference book, 49 decisions, one core, simple policy unless
said. Targets are v9's T-2 for 5,000 instruments; targets for 100 and 1,000 are set once W5
measures the fixed costs. "Native" means the compiled Cells of records N1 to N3.

| Part | Current figure (source) | Target, simple first / repeat; rule and optimiser | Closed by |
|---|---|---|---|
| 1 Decisions (49) | Native decision + funding 10.0 ms first, 17.0 ms repeat (N1). Rule: 1.60 s per repeat with the table, rule itself 0.77 s; optimiser 3.20 s (E31, Python host); Milestone I about 6 s (v9) | 0.03 / 0.03; rule and optimiser reported as the policy's own cost, input assembly with no Python | W3 |
| 2 Monthly kernels | Native at 5,000: valuation 649 ms first (table fill; N2 fill 0.367 s one thread, 0.109 s four), 7.9 ms repeat; receipts and margin 12.9 / 21.8 ms; book update 9.1 / 15.5 ms (N1) | 0.9 / 0.15; rule and optimiser as measured | W1, W5 |
| 3 Loop outside kernels | Native month layer plus unattributed runtime 2.9 ms first, 0.8 ms repeat at 5,000 (sum of two N1 rows: 0.33 + 2.6, 0.56 + 0.22) | 0.10 / 0.10; 0.15 | W1, W3 |
| 4 Funding | Inside part 1's native figure, not split (N1); Python host 0.023 s per repeat (f8) | 0.02 / 0.02; 0.05 | W1 (split), W5 |
| 5 Outputs | Native aggregates not timed apart; Python reducer 0.001 s (f8) | 0.10 / 0.05; 0.10 | W4 |
| 6 Liabilities | 19 to 22 ms per path optimised, 9 to 15 µs repeat (N3). Sensitivities not built (Milestone I 0.63 s) | 0.2 / 0; 0.85 with sensitivities | W2 (per path), W3 (what the rule reads) |
| 7 Path and market | Set-up 0.229 s at 5,000, of which contexts 0.073 s in Python (N2); Python host 0.50 to 0.65 s (f8) | 0.4 / 0; 0.5 | W2 |
| 8 Load | Liability package and tables 0.21 to 0.24 s; asset package 2 ms (N3); path from capture: conflict K1; interpreter start and imports not measured | 0.3 / 0; 0.3 | W2 |
| 9 Checkpoints | Not measured in native form; kernel book not picklable. Python host 10 to 13 MB (L22) | Reported | W4 |
| Solver | Optimiser LP 2.3 s per run (E31); one integer problem 21 s per solve on HiGHS (v9 #7) | Reported per problem class | W3 |
| **Total, simple** | 5,000: first 0.611 s, repeat 55.4 ms; 100: 0.162 s, 3.77 ms (N3, linked, excluding path arrays and loads) | about 2.0 / at most 0.3 (5,000) | W5 |
| **Total, rule and optimiser** | Native: not measured. Milestone I rule run 14 s | First run at most 5 s excluding solver, or explained part by part | W3, W5 |
| **Bermuda simple-policy solve** | 0.861 s one core, 0.646 s four-thread fill; 100: 0.266 s; path given (N2) | Under 1 s (5k); path load reported beside | W2, W5 |
| Build, liability once | 50.5 s clang −O0; 130.1 s −O3 (N3) | Prototyping under 60 s (S0a target) | W7 |
| Build, asset after an edit | 12.1 s clang −O0; 25.4 s −O3 (N3) | Not set; reported | W7 |
| Memory | Max RSS 797 to 805 MB at 5,000 (N3); path table 106.2 MB, kernel book 28.5 MB per run (N1) | Output memory flat in months; run memory bounded by the held book and path tables (v9 T-4) | W2, W4 |

T-3 (simple rebalancing and funding per decision and per funding month) is met (f8) and is
re-checked on the native kernel in W1.

## 7. Rules for proof, measurement, records and labels

Proof:
- Results bit-equal to the named reference in normal runs; never checked under valgrind, which
  changes floating-point results.
- A variant that changes results is compared by the accounting identities (cash, value, book
  value roll-forward) and reported with what differs and why.
- Live, exported and compiled runs equal (form K is bit-equal in all three, E6).
- Every figure says whether plans were replayed or decided by the policy.
- No strategy and no candidate set is tuned to meet a target.

"No Python in the monthly loop":
- Callgrind on the monthly region at 100 and 5,000 instruments.
- Pass: zero calls per month to `PyObject_Call*`, `PyNumber_*`, `PyFloat_FromDouble`,
  `PyLong_From*`, `_PyEval_EvalFrameDefault` and lock functions; the count does not grow with the
  book. Per-run and per-path calls are listed apart (as N2 and N3 did). A percentage is not a
  pass.

Timing:
- quiet-run, pinned to core 3; 5 fresh processes per configuration, configurations in turn;
  median and range (min to max); CPU time; load average at start recorded.
- The noise band is the spread of the reference configuration; differences inside it are ties.
  Within the band the simpler option for the user wins, and for #2 the modelx-Cells form wins.
- Gate timings of asset runs on three paths (0, 1, 2) with captured liabilities; linked runs on
  path 0 only until D1 is decided (resolves K9).
- Build figures are single builds unless said; differences under the ±5 to 8 s build noise (S0a)
  are not claimed.
- Each part is defined by named timers; parts sum to wall time within 3 %; anything not
  attributed is its own line.

State and parallelism:
- A new item for every run, path and trial in every Space that holds run state; no reuse with
  reset.
- Free-threaded check on each package that adds a kernel or a model: build and run on 3.14t with
  1 and 4 threads, GIL asserted off, bit-equal; kernels carry the `freethreading_compatible`
  directive.

Records:
- One record per package from `experiments/m2/TEMPLATE-RECORD.md`; raw results in its
  `results/`; every figure marked measured or inferred; failures and abandoned attempts kept.
- A choice may rest on a toy only if the record says so and names the re-check.
- Build outputs live outside the repository; each record carries the commands to rebuild them.

## 8. Risks and what is outside the milestone

| Risk | Mitigation |
|---|---|
| Form K's advantage or exactness does not survive the real state (growing registry, merges, 24 to 30k rows; ddot blocking and cohort set order fix the bits) | W1 measures part by part; a part that loses falls back to form C by rule 5n |
| The form K / form C ratio is overstated because form C was not at its best | W6 |
| Linked results look valid on stochastic paths when the two market sources differ (up to 16.5 % a month on path 1) | Linked runs labelled path 0 until D1; W8 |
| Path load (about 0.5 to 1.0 s, K1) sits outside every Bermuda and run figure | W2 times it as part 8 |
| Kernel state shared between items or threads (cursor, context memo) races silently | Contract #3, guards (E18), W2 tests under threads |
| A compiled model cannot be cleared; stale reads are silent | New item per run, path, trial; guards; W11 checks copies |
| Build ranges fixed by the sample; a larger book fails at run time (E4) | Declared ranges with a stated maximum; W1 runs the largest book |
| One incompatible extension (solvers, generated modules) defeats free-threaded runs | W2 and W7 check the import list of a whole run on 3.14t |
| Rule and optimiser decisions stay the largest part and cannot be native | Reported as the policy's own cost, split from input assembly (W3) |
| Timing noise with two workers on one machine | quiet-run for all CPU-heavy jobs; load recorded; gate figures rerun alone if the band is wider than the effect |
| Users would depend on forked modelx and modelx-cython | Each platform change carries its fallback; the document says what works on released versions |
| Evidence on paths that do not last (`/root/alm_build`, ephemeral container) | Scripts and raw results in the repository; captures regenerable by script |
| The reference model grows into a product | It holds only what the register needs; Milestone III scope decides what is carried over |

Outside Milestone II:
- Building the single market source (unless the owner asks), stochastic linked runs, and DV01
  liability sensitivities inside decisions.
- Building liabilities that react to assets (W9 sizes it only).
- Credit events beyond lot identity, unless D4 says otherwise.
- User documentation for outsiders and an outsider's allocation study (v9 R5): proposed for
  Milestone III.
- Windows and macOS builds: not testable here; the document proposes a build matrix for the owner.
- Tuning of strategies or candidate sets; ABS and Bermuda as targets in themselves.
- Anything upstream; pull requests; pushes by workers.
