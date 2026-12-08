# Milestone II plan: selecting the target architecture

Status: DRAFT for independent critique (2026-12-08). Nothing in this plan has been started.
Scope set by the owner: *"Next milestone should focus on selecting target architecture for the
asset, portfolio and optimization libraries. The goal is high performance, flexibility and
transparency. Assess which components are more static, which ones require iterative prototyping
and how it will be facilitated. Think through the way target architecture will work for live
modelx, exported Python and compiled models. List alternatives available, hypotheses and
experiments required to verify them."*

The milestone **selects** an architecture on evidence. It does not migrate the code base to it
(that is the following milestone) and it does not change what any strategy decides.

Read with: `RESULTS-M1.md` (what exists), `perf/REPORT.md` (where time goes, measured),
`core/STRUCTURAL-DESIGN.md` (one candidate design, unbuilt), `core/INTERFACES.md` (interfaces
as built), `ARCHITECTURE.md` (the earlier target architecture), `core/frameworks/bermuda/REPORT.md`
(funding solve).

---------------------------------------------------------------------------------------------

## 1. What the milestone must produce

1. **A decision record** (`decisions/M2-architecture.md`): for each architectural axis in §5 the
   option chosen, the options rejected, and the measurement that decided it.
2. **A walking skeleton** of the chosen architecture inside the real model: one path, one run,
   600 months, W1 size, the existing rule unchanged in behaviour, running in all three runtimes
   (live modelx, exported Python, compiled) with the equality checks of §3.3 passing and the
   timings of §3.1 measured. A skeleton, not a migration: only the monthly chain and the decision
   inputs go through the new structure; everything else is left as it is.
3. **A migration plan** for the following milestone, with steps, order and expected numbers.
4. **An experiment log** (`experiments/m2/`): one folder per experiment of §7, each with the
   script, raw results and a half-page finding, committed as soon as it exists.

Exit condition: the owner can read the decision record and say yes or no to the migration.

## 2. Evidence the plan starts from (measured, Milestone I build)

| Fact | Source |
|---|---|
| A funding trial is 5.5 s; 69 trials per Bermuda best estimate; 110.5 s on 4 workers | `RESULTS-M1.md`, `perf/REPORT.md` §3 |
| Inside a trial: work at the 49 decisions 55 %, monthly per-cohort work 24 %, Cell code 12 % | `perf/REPORT.md` §3 |
| The monthly work is about 12,000 cohort-month calls of 4–10 µs fixed cost each; the arithmetic is a small part | `perf/REPORT.md` §1 |
| Compiling the model speeds the liabilities 40x (35.5 s to 0.9 s, 65 M Cell evaluations, about 14 ns each) and the portfolio not at all (8.61 s vs 8.56 s) | `perf/REPORT.md` |
| Reading back 600 monthly report rows costs 3.4 s because each row revalues the book | `perf/REPORT.md` §1 |
| The rule costs 8–12 ms per decision; it is 1,236 lines of interpreted Python with about 100 loops, booking one trade at a time (not profiled inside) | `core/almcore/mandate/rules.py`; unit bench |
| With ABS, the loan kernel is 32.7 s of 59.5 s: 1.19 billion loan-months at about 27 ns; supplier Cells 7.2 s for 80 M evaluations (54 ns each) | `perf/REPORT.md` |
| Two kernels already exist as Cython in pure-Python mode (`assetlib/legkern.py`, `marketlib/context.py` + `.pxd`), built by `core/build_ext.py`; the same binary is called from live, exported and compiled models, and live = exported bit-equal, compiled within 9.1e-13 | `RESULTS-M1.md` |
| Three separately compiled packages (core, Bermuda, ABS), 238–273 s and about 1 GB each | `RESULTS-M1.md` |
| With the present solver a first guess within 0.01 % still takes 5 trials (7 from today's start); replay on stored residual curves of two paths, optimiser only | this session, 2026-12-04 |
| The 17 s (15 %) of a Bermuda run outside the trials is not broken down | `perf/REPORT.md` §6 |

Not known, and material: the cost split inside the rule; the cost split inside the loan kernel;
how a user without a C compiler would run any of this; whether per-path required assets must be
reported (decides whether non-binding paths can be certified with one trial).

## 3. The three goals, made measurable

### 3.1 Performance (targets are hypotheses to test, not commitments)

| Calculation | Milestone I | Target | Stretch |
|---|---|---|---|
| Funding trial (rule), one core | 5.5 s | 1.35 s | 1.0 s (rule's bookkeeping made cheap) |
| Bermuda best estimate, 4 workers | 110.5 s | 15 s | 11 s |
| Single projection, one core | 13.9 s | 3.5 s | 2.0 s |
| Projection with ABS, one core | 59.5 s | 10 s | 6.5 s (4 threads on the loan kernel) |
| Compile, per package | 238–273 s | not worse | one package for all three |
| Peak memory per worker | 1.7–1.8 GB | not worse | |

Also measured for every alternative: the uncompiled (live and exported) times, because a
prototype is run that way.

### 3.2 Flexibility (measured by doing the change, not by argument)

Five change scenarios, each carried out on the walking skeleton and, for comparison, estimated
on the Milestone I code:

- F-a add an instrument family (for example an inflation-linked bond);
- F-b add a step to the rule (for example a concentration limit by issuer);
- F-c write a new user strategy from the documented interface;
- F-d add a second regulatory framework's trial definition (a stub of Solvency II matching adjustment);
- F-e change the decision frequency from annual to quarterly.

Recorded for each: files and lines touched, whether a rebuild is needed and how long it takes,
time from edit to first full-size result, and whether the change can be developed and debugged
entirely in live modelx.

### 3.3 Transparency

- T-1 **Every reported number is traceable**: from a monthly report row a user can reach, by
  reading Cells in live modelx, the holdings, unit values, receipts and trades that produced it.
- T-2 **No hidden state**: a kernel is a function of its arguments; all state lives in Cells
  (or in objects held by Cells) and can be inspected and compared.
- T-3 **Three runtimes agree**: live = exported bit-equal; compiled within a stated tolerance,
  with every difference explained (summation order, fused operations).
- T-4 **Decisions are explainable**: for each trade the rule records which step made it and
  why (the rule has cause labels today; they must survive).
- T-5 **Independent replay stays independent** (`core/model/replay.py` recomputes a run from
  plans and unit tables without the run's own state).
- T-6 **Readable by an actuary**: the logic that carries judgement (strategy, framework rules,
  assumptions) is in formulas or short Python a reviewer can read; only mechanical arithmetic is
  in kernels.

## 4. Which components are static and which need iterative prototyping

"Static" = the semantics are settled, defined by contracts or accounting identities, and unlikely
to change with a new user or framework. "Iterative" = carries judgement, differs by user or
regulator, or is still unverified.

| Component | Today | Class | Why | Proposed home |
|---|---|---|---|---|
| Calendar, schedules, day counts | `assetlib/sched.py` | Static | contract conventions | typed kernel or precomputed tables |
| Leg cash flows, discounting, analytic risk | `assetlib/legkern.py` (compiled) | Static | arithmetic of dated flows | typed kernel (exists) |
| Curves, interpolation, market context, shocks | `marketlib/` (context compiled) | Static | arithmetic | typed kernel (exists) |
| Scenario generation | `scenariolib/` | Static per generator; set of generators grows | inputs to everything | arrays; outside the hot path |
| Monthly accounting: receipts, cash roll, margin and collateral, haircuts, trade application | `portfoliolib/` + Run Cells, per cohort | Static | accounting identities | typed kernel over one stacked book (new) |
| Book representation (holdings, cohorts) | per-cohort books, `assetlib/books.py` | Static once chosen; the central choice of this milestone | | §5 axis C |
| Decision inputs: unit tables, ladders, candidate tables | `portfoliolib/decision.py` | Semi-static: mechanics fixed, content (what a strategy may see) evolves | | tables from the stacked book; schema versioned |
| Plan checks, trade plan | `portfoliolib/plancheck.py`, `tradeplan.py` | Static | interface contract | Python (called 49–650 times) |
| The built-in rule | `mandate/rules.py` | **Iterative** in logic; static in its bookkeeping primitives | eight rounds of behaviour fixes so far | logic in Python or annotated Python; primitives in a kernel (§5 axis D) |
| Optimiser strategy (LP) | `mandate/lp.py`, `solve.py`, `expr.py` | **Iterative** in objective and constraints; static in assembly | | Python assembling a persistent solver model |
| Mandate definition (limits, text, expressions) | `mandate/xmandate.py`, `text.py`, `expr.py` | **Iterative**, user-specific | | data + small interpreted layer |
| User strategies | `examples/user_strategy.py` | **Iterative** by definition | | Python against a stable interface |
| Instrument universe, reinvestment candidates | `model/universe.py` | **Iterative** | assumptions | data + Python |
| Liabilities | lifelib-style Cells | Static mechanics, user-specific products | lifelib's home ground | modelx Cells, compiled |
| Loan projection | `abs3/abslib` kernel | Static arithmetic; **iterative** behavioural assumptions (prepayment, default) | | kernel with assumption tables as inputs |
| Deal waterfalls | scalar Cells per month and tranche | **Iterative**: every deal structure differs | | Cells (transparent), or a small waterfall kernel fed by a deal description |
| Regulatory framework (Bermuda; later Solvency II) | `frameworks/bermuda/` | **Iterative**: rule statements unverified, will be revised | | Python + Cells outside the core |
| Funding solve | `frameworks/bermuda/solve.py`, `solverlib` | Root-finding static; starting guess and trial economy **iterative** | | Python |
| Reports, read-back | Run Cells (`month_row`) | **Iterative** (every user wants different columns) | | lazy view Cells over stored state |

### 4.1 How iterative prototyping is facilitated (proposal, to be tested by §3.2)

A three-tier rule, with a defined path between tiers:

- **Tier 1, kernels**: typed, loop-style, Cython in pure-Python mode. Stateless. One source file
  that also runs uncompiled (slowly) for debugging. Changed rarely; each has a reference
  implementation in plain numpy and a test that the two agree.
- **Tier 2, model Cells**: orchestration and everything a user should be able to read month by
  month. Coarse on the hot path (one state Cell per month), fine-grained as lazy views off it.
- **Tier 3, policy code**: strategies, frameworks, assumptions. Plain Python against a small set
  of fast primitives exposed by Tier 1 (for example a `Book` with incremental `sell`, `buy`,
  `unsell` that keeps cash, ladder, key-rate position and margin up to date in O(changed rows)).
  A prototype is written here first.

**Graduation path** for a piece of Tier 3 logic that has stabilised and is hot: (1) capture its
inputs and outputs on the reference runs as golden files; (2) rewrite it loop-style with
annotations; (3) check bit-equal plans uncompiled, then compiled; (4) move it to Tier 1. The
golden-file harness is the facility; without it graduation is not safe.

**Fast iteration loop**: a small fixture model (seconds to build and run, already exists for the
tests) on which every tier runs uncompiled; a single kernel module rebuilds in seconds; the full
compiled model is rebuilt only when Cell structure changes (minutes), never for a Tier 3 change.

Hypotheses behind this are H5, H8, H9 and H20 in §6.

## 5. The three runtimes

| | Live modelx | Exported Python | Compiled (modelx-cython) |
|---|---|---|---|
| What it is | dynamic model; Cells cached; spaces created on demand | generated plain Python classes; no modelx needed | generated typed Cython; declared ranges; inputs bound at load |
| Used for | building, inspecting, debugging, prototyping | distribution without modelx; mid speed | production runs |
| Cost of one Cell evaluation | highest (not measured in this project) | about 0.5 µs (liabilities: 35.5 s / 65 M) | about 14 ns for scalar Cells; about 10 µs when the Cell's work is a library call |
| What it cannot do | run full size in reasonable time when Cells are fine-grained | — | change structure without recompiling; untyped objects are slow paths |

What the target architecture has to guarantee in all three:

1. **One source.** Cells, kernels and policy code are the same files in all three runtimes.
   Kernels are one binary (or one uncompiled module) shared by all three.
2. **Same values.** §3.3 T-3.
3. **Cost per Cell evaluation must not matter.** If the hot path is about 600 state Cells per
   run plus a few thousand view Cells, the three runtimes differ by milliseconds, and the live
   model runs at full size at nearly compiled speed. If the hot path is tens of thousands of
   Cells (today: about 62,000 per run) the runtimes differ by seconds; if it is millions
   (liabilities, ABS waterfalls) only the compiled runtime is usable at full size.
4. **State objects cross the boundary cleanly.** A month's state is a record of arrays. It has
   to be: returned by a Cell in live modelx; held in an exported class attribute; typed as an
   object (or, better, as typed fields) in a compiled Cell; picklable if workers are processes;
   safely shared if workers are threads.
5. **Kernel calls.** From live and exported: an ordinary Python call (about 0.1 µs plus
   argument handling). From compiled: the same today; a direct C-level call (about 10 ns) exists
   in a later, unadopted compiler change (`native_kernels`, modelx-cython aa2867b). It matters
   only if kernels are called per instrument or per cohort-month, which the architecture should
   avoid anyway.
6. **Dynamic structure.** Live modelx creates item spaces on demand (`Path[s].Run[r]`,
   `Trial[b, k]`); the compiled model needs declared ranges and releases trials explicitly.
   The architecture must not need a new space per trial value if trial counts or values are
   unknown in advance (they are: `b` is a float found by the solver).
7. **A user without a C compiler.** lifelib libraries are copied to the user's folder as source.
   Either kernels ship as wheels for the common platforms, or every kernel has a numpy fallback
   fast enough to be useful, or both. This is an adoption constraint for the upstream proposal and
   is undecided.

## 6. Alternatives, by axis

A complete architecture is one option per axis. The lead candidate, **stated here as a hypothesis
to attack and not as a conclusion**, is A2 → A3, B1 with numpy fallback, C2, D2 graduating to
D3 step by step, E2 + E3, F2 + F4, G2.

### Axis A. Where the time-stepping lives (the main choice)

| | Option | Expected performance | Flexibility | Transparency | Three runtimes |
|---|---|---|---|---|---|
| A1 | **Status quo**: per-cohort, per-month Cells calling library functions | baseline | high | high: every cohort-month is a Cell | equal speed in all three (library-bound) |
| A2 | **Coarse state Cell + kernels**: one `Run.state(t)` per month computed by 3–5 kernels over a stacked book; per-cohort Cells become lazy views (`core/STRUCTURAL-DESIGN.md`) | trial about 1.3 s | high if the state schema is stable | high if views reproduce today's Cells | nearly equal speed in all three; live usable at full size |
| A3 | **Block kernel**: one kernel call projects a whole inter-decision block (12 months) for all cohorts; Cells exist at decisions and blocks; monthly detail read from stored block arrays by views | better than A2 by the remaining per-month overhead | lower: anything that happens inside a block (funding sale, margin call, haircut clock, monthly trades) has to be in the kernel | medium: monthly values are stored outputs, not formulas | as A2 |
| A4 | **Engine outside modelx**: a compiled projection engine with strategy callbacks; modelx holds inputs, liabilities and reports | best | lowest for anything in the engine; strategies via callbacks | low: the model is a wrapper | trivially equal; little reason to compile the model |
| A5 | **Everything as scalar Cells, compiled**: per-instrument (or per-leg) scalar Cells collected by modelx-cython, as the liabilities and the ABS waterfalls are today; no hand-written kernels | unknown; 14–54 ns per evaluation suggests valuations of 5,000 instruments x 600 months x a few Cells is seconds, not milliseconds | highest: everything is a formula | highest | compiled only at full size; exported 30–40x slower, live slower still |

Notes. A2 and A3 are not exclusive: A2 first, A3 for the parts of the month that never interact
with a decision. A5 is the opposite philosophy to A2–A4 (make the compiler the engine instead of
writing kernels); it is the natural lifelib style and must be tested, not dismissed.

### Axis B. Kernel technology

| | Option | For | Against |
|---|---|---|---|
| B1 | Cython, pure-Python mode (`.py` + `.pxd`) — used today | one source runs uncompiled; same toolchain as modelx-cython; free-threading flag already set | uncompiled loop-style code is very slow; needs a C compiler or wheels |
| B2 | Cython `.pyx` | full Cython features | does not run uncompiled |
| B3 | Numba | no build step for the user; JIT on first call | heavy dependency; first-call latency; interplay with a compiled model and with free-threaded Python unverified |
| B4 | C, C++ or Rust extension | fastest, SIMD | least readable; separate toolchain; not prototypable |
| B5 | numpy only, on the stacked book | no build; readable; no compiler for the user | per-call overhead remains (a few µs per array operation); temporaries |
| B6 | Let modelx-cython compile library "spaces" (kernels written as Cells) | one compiler for everything | needs compiler work; unproven |

### Axis C. Book and state representation

| | Option | Notes |
|---|---|---|
| C1 | Per-cohort books (today) | natural for cohorts; the cause of the 12,000 small calls |
| C2 | One stacked structure of arrays, append-only, with a cohort index column | merge = re-index; rows never re-sorted |
| C3 | C2 with fixed capacity allocated from declared ranges | no reallocation; friendliest to compiled and no-GIL code; capacity must be bounded up front |
| C4 | Columnar frame (pandas or Arrow) | inspection for free; per-call overhead and dependency |

Sub-choices: unit tables per (path, cohort, block) shared across trials for the opening cohort;
whether encumbrance, haircut clocks and netting sets are columns or side tables.

### Axis D. Strategy and optimisation

| | Option | Notes |
|---|---|---|
| D1 | Today: Python rule and Python LP assembly behind one interface | 8–12 ms and about 26 ms per decision |
| D2 | Same rule logic in Python, on a typed `Book` of incremental primitives | targets the per-trade array updates; logic untouched, plans must be bit-equal |
| D3 | Rule steps rewritten loop-style with annotations and compiled, one step at a time | the graduation path of §4.1 applied to the rule |
| D4 | Declarative rule: an ordered list of steps and parameters interpreted by a compiled engine (the mandate layer already has text and expression forms: `mandate/text.py`, `expr.py`, `xmandate.py`) | most transparent to a reviewer; least flexible for a step nobody foresaw |
| D5 | Persistent solver model for the LP: build once per run, update coefficients per decision, reuse the basis between consecutive decisions of the same run | targets 6.7 ms build + 19.7 ms solve; this reuses within one run and is not the "warm start from a previous valuation" the owner declined |

Constraint on every option: the strategy interface (`INTERFACES.md` §4, §4a) stays a Python
interface, so a user strategy needs no compiler.

### Axis E. Outer solve and parallelism (framework layer, outside the core)

| | Option | Notes |
|---|---|---|
| E1 | Today: start from the risk-free liability value, bracket, Brent, closing trial | 7.7 trials per path |
| E2 | First guess and slope from a cash-flow roll-forward per path; base path solved first and its answer/guess ratio applied to the others | owner's direction of 2026-12-04; about 4 trials per path estimated |
| E3 | Solve one path fully; certify the others with one trial each at the running maximum | needs the owner's decision on per-path reporting; depends on monotonic feasibility |
| E4 | Reuse within a path: everything before the first decision is the same for every trial up to scale; checkpoint it | `Run` can already start anywhere (`INTERFACES.md` §6) |
| E5 | Several trial values in one pass (a trial axis in the kernels) | speculative: trials diverge at decisions |
| E6 | Threads on free-threaded Python with no-GIL kernels instead of worker processes | removes 1.7 GB per worker and the per-worker load; kernels are already flagged compatible |

### Axis F. ABS

| | Option | Notes |
|---|---|---|
| F1 | Today: loan-level projection for the realised path and for every view at every node | 1.19 billion loan-months |
| F2 | Faster kernel: layout, branch removal, vector instructions, threads | not profiled yet |
| F3 | Loan-level on the realised path; grouped loans in forward views | a modelling change; owner's decision |
| F4 | Reuse between views and nodes: a forward view under deterministic assumptions is largely the tail of the previous node's view | to be checked against the view definitions; could cut the count several times with no modelling change |
| F5 | Waterfall as one kernel call per view instead of scalar Cells per month and tranche | 7.2 s; costs the waterfall's transparency (conflicts with A5's philosophy) |

### Axis G. Packaging

| | Option |
|---|---|
| G1 | Three compiled packages (today) |
| G2 | One compiled package containing core, frameworks and ABS, with unused spaces costing nothing at run time |
| G3 | Core compiled once; frameworks and ABS as pure Python on top (possible only if their Cells are off the hot path) |

Plus, for all: kernels distributed as wheels, built from source, or with numpy fallbacks (§5 point 7).

## 7. Hypotheses and the experiments that test them

Each experiment is time-boxed, runs outside the model where possible (a **replay harness**: the
inputs and outputs of one W1 run and one trial captured to disk once, then replayed through
candidate code), states its pass threshold in advance, and commits its raw results before its
finding is written.

| # | Hypothesis | Experiment | Passes if | Decides |
|---|---|---|---|---|
| H0 | The unexplained parts are small enough to plan around | X0: profile inside the rule (49 captured decisions), inside the loan kernel, and the 17 s outside Bermuda trials | each is attributed to within 15 % | baseline for H8, H16, H19 |
| H1 | A stacked book with one monthly step cuts monthly work from 2.3 s to 0.4 s per run | X1: harness replays a W1 run through stacked k1–k3 (numpy first); totals vs recorded month rows | ≤ 0.4 s; differences ≤ 1e-12 relative and explained | A1 vs A2 |
| H2 | A block kernel gains at least 2x more on the monthly part and removes most Cell overhead (0.63 s → 0.1 s) | X2: extend X1 to 12-month blocks; list what inside a block had to move into the kernel | ≥ 2x over X1, and the list is acceptable against T-1, T-6 | A2 vs A3 |
| H3 | Scalar Cells compiled reach the same order of time as kernels for asset valuation | X3: micro-model, 5,000 bonds x 600 months as per-instrument Cells; time live, exported, compiled | compiled within 3x of the kernel; records live and exported times | A5 in or out |
| H4 | Lazy view Cells reproduce every Cell value read today, at no cost unless read | X4: list every Cell read by the Bermuda layer (`CORE_USES.md`), the tests and `month_row`; build five representative views on the harness | values equal to tolerance; zero time when unread; read-back of 600 rows ≤ 0.1 s | A2/A3 transparency |
| H5 | A numpy fallback is within 3x of the compiled kernel on the stacked monthly step; uncompiled loop-style code is at least 50x slower | X5: k1–k3 four ways (numpy; pure-mode Cython compiled; the same file uncompiled; Numba) | measured | axis B, §5 point 7 |
| H6 | A record-of-arrays state works identically from live, exported and compiled Cells, pickles, and costs under 1 ms per run in call overhead | X6: three-space toy model with `state(t)` returning the record; three runtimes; process and thread workers; trial spaces created and released | bit-equal live = exported; compiled within tolerance; no compiler change required | A2 feasibility; whether `native_kernels` is needed |
| H7 | Fixed capacity is not needed: appending cohorts costs under 1 % of a run | X7: in the harness, append vs preallocate | measured | C2 vs C3 |
| H8 | Incremental `Book` primitives make the unchanged rule at least 5x faster with bit-equal plans | X8: after X0's profile, implement the top three primitives; re-decide the 49 W1 decisions and a trial's decisions | ≥ 5x; every plan bit-equal | D1 vs D2 |
| H9 | One rule step rewritten loop-style and compiled is at least 20x faster on that step and is still readable | X9: rewrite `shortfall_sales`; independent reader rates readability against the original | ≥ 20x; bit-equal; reader's verdict recorded | D2 vs D3 |
| H10 | Ladders and unit tables taken from stacked block receipts equal today's and cost ≤ 0.2 s per run (today 2.5 s) | X10: in the harness | equal to 1e-12; ≤ 0.2 s | decision inputs design |
| H11 | Candidate valuation batched per decision falls from 1.5 s to 0.4 s per run | X11: in the harness | ≤ 0.4 s | single-projection target |
| H12 | A roll-forward first guess is within 0.5 % (optimiser) and 5 % (rule) of the answer on all nine paths, and with its slope the solve takes ≤ 4 trials per path | X12: (a) compute the guess from stored path arrays against the eighteen known answers, no trials; (b) solver replay on stored residual curves; (c) one real nine-path run | (a) and (b) pass before (c) is run | E1 vs E2 |
| H13 | Feasibility is monotonic in the starting assets on every path, so one trial certifies a non-binding path | X13: scan stored trials; add a scan at ±1 %, ±5 % on two paths | no violation | E3 (with the owner's reporting decision) |
| H14 | A trial axis in the kernels is not worth it | X14: desk analysis only | — | E5 dropped or kept |
| H15 | Threads on free-threaded Python with no-GIL kernels scale ≥ 3.4x on 4 cores and remove per-worker memory | X15: harness monthly step and one real trial under threads | ≥ 3.4x; RSS not multiplied by workers | E6 |
| H16 | The loan kernel can reach ≤ 5 ns per loan-month on one core | X16: profile, then layout and branch changes on a copy | ≤ 5 ns; results bit-equal or differences explained | F1 vs F2 |
| H17 | Forward views share tails, cutting loan-months at least 3x with no modelling change | X17: read the view definitions; if they allow it, prototype and compare | ≥ 3x; values equal | F4 |
| H18 | One compiled package for core, Bermuda and ABS compiles in ≤ 300 s with no run-time penalty | X18 | measured | G1 vs G2 |
| H19 | The work outside the trials can fall from 17 s to 5 s | X19: after X0, remove or share what repeats per worker | ≤ 5 s | Bermuda target |
| H20 | The chosen architecture is at least as easy to change as today's | X20: the five change scenarios of §3.2 on the walking skeleton | none materially harder; any that is, recorded with the reason | the decision itself |

## 8. How the decision is made

- One scoring table per axis: options against performance (measured), flexibility (X20, lines and
  rebuild times), transparency (T-1 to T-6, pass or fail with the evidence), and behaviour in each
  of the three runtimes (measured).
- **Kill rules** stated before measuring: an option is dropped if it fails T-2 or T-3; if it
  cannot run the small fixture uncompiled in under a minute (no prototyping loop); or if a user
  strategy would need a compiler.
- Performance alone does not select: between two options within 30 % of each other the more
  transparent one wins.
- The owner decides at two gates (§9); I recommend, with the table.

## 9. Work plan

| Phase | Content | Output | Agents |
|---|---|---|---|
| P0 Baseline | Freeze the Milestone I build as the reference; build the replay harness (capture one W1 run and one trial); X0 profiles | harness + three profiles | 1 |
| P1 Cheap experiments | X1, X3, X5, X6, X7, X10, X11 (architecture core); X12a, X12b, X13 (solve); X16 profile part, X17 reading part (ABS) | findings, each committed on completion | 2 in parallel at most |
| **Gate 1** | Shortlist: at most two complete architectures; owner's decisions on per-path reporting, the no-compiler user, and priorities among Bermuda / single projection / ABS | one-page shortlist | — |
| P2 Walking skeleton | The shortlisted architecture(s) inside the real model: stacked state, monthly step, views, decision inputs from blocks; three runtimes; X2, X4, X15, X18 | skeleton + timings + equality report | 1–2 |
| P3 Strategy and solve | X8, X9 (rule), D5 measurement, X12c (real nine-path run with the new start), X19 | measurements | 1 |
| P4 Flexibility | X20, the five change scenarios | effort table | 1 |
| **Gate 2** | Decision record, migration plan; one independent review of the record and the skeleton | owner's yes or no | 1 reviewer |

Working rules (from the owner's standing instructions): token economy over elapsed time, so at
most two workers at once; one independent review, at Gate 2; every experiment commits interim
results as it goes; no strategy behaviour changes (every plan bit-equal to Milestone I unless a
summation-order difference is documented); nothing upstream; no pull requests.

Out of scope: migrating the whole code base; Solvency II beyond the stub in F-d; tuning what the
rule or the optimiser decide; documentation for the upstream proposal; the compiler's unadopted
changes, unless X6 shows one is required.

## 10. Risks and open questions

1. **Transparency of a coarse state Cell.** If views cannot reproduce today's per-cohort Cells
   cheaply, A2 trades away what makes a modelx model worth having. X4 is the test; A5 is the
   alternative that keeps it.
2. **The no-compiler user** (§5 point 7) may rule out loop-style kernels without wheels, which
   would push the choice toward B5 or A5.
3. **Summation order.** A stacked book sums in a different order from per-cohort books; results
   move in the last digits. Bit-equality with Milestone I is then replaced by a documented
   tolerance, and decisions near a threshold could flip. X1 must count flipped decisions, not only
   value differences.
4. **Dynamic trials in a compiled model.** Trial values are floats found at run time; the
   present design creates and releases trial spaces. Any architecture must be checked against
   that (X6).
5. **The targets are estimates.** The 1.35 s trial is an addition of per-row guesses (shown in
   the run-time breakdown page); P1 exists to replace them with measurements.
6. **Questions for the owner**: must required assets be reported for every path; is a C compiler
   (or installing wheels) acceptable for users; is free-threaded Python an acceptable production
   target; which of the three calculations matters most.
