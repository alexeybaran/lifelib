# Milestone II plan: selecting the target architecture (v4)

Status: DRAFT v4 (2026-12-08). v3 was critiqued independently (`reviews/CRITIQUE-M2-plan-v3.md`);
its accepted findings are worked into axes A and D below and into §13, which **supersedes §8 and
§10 where they differ**. Nothing in the plan has been started.
v1 and v2 are in the git history (c57f3d3d, adf80c68); the first critique is
`reviews/CRITIQUE-M2-plan.md` and its accepted findings are carried into this version (§12).

## 0. The owner's direction (binding; v3 is rewritten around it)

2026-12-08, after v2:

> ABS is an example of irregular asset, potentially mixing different architectures. Bermuda EBS
> is an example of very challenging model architecture. None of these are target by itself: the
> target is to build flexible, transparent, fast libraries, which are easy to assemble for
> different purposes.
> Default optimizer and rebalancing choices aren't important. Again, these are just examples. The
> goal is flexibility of optimizer to define various optimization problems in intuitive way.
> Without optimization rebalancing should be simple and fast: e.g. maintain fixed proportions.
> Performance should be best, when reporting aggregated figures. There should be a way to get
> detailed numbers, if needed (likely slower).
> C compiler, prebuilt binaries and free-threaded Python work.

Earlier, still binding: the milestone *selects* an architecture for the asset, portfolio and
optimisation libraries; goals are high performance, flexibility and transparency; say which
components are static and which need iterative prototyping and how that is supported; think
through live modelx, exported Python and compiled models; list alternatives, hypotheses and
experiments. Token economy over elapsed time; no repeated review rounds; no strategy tuning;
nothing upstream.

What this changes against v1/v2:

1. **The product is a set of libraries and the ease of assembling them**, not a faster Bermuda
   run. Bermuda, ABS, the 1,236-line rule and the mandate optimiser are *examples*: they stay as
   regression material and as stress tests of the architecture, and nothing is optimised for
   their own sake.
2. **The default strategy is trivial**: keep fixed proportions. The elaborate rule leaves the
   core and becomes an example strategy. Its cost stops being an architectural concern.
3. **The optimiser's job is expressiveness**: a user states an optimisation problem in an
   intuitive form. Which problem is the default does not matter.
4. **Aggregate-first performance**: the fast path computes what aggregated reports need and no
   more. Detail is a separate, slower way to get the same run's numbers, and must reconcile.
5. **Toolchain is free**: compiled kernels, wheels and free-threaded Python are acceptable, so no
   numpy fallback is required and threads can replace worker processes.

## 1. What the milestone produces

1. **An architecture outline** (`decisions/M2-architecture.md`), the milestone's main deliverable
   (owner, 2026-12-08), organised **by component** (the libraries of §4: scenario, market,
   instruments, irregular assets, portfolio identities, portfolio policies, rebalancing,
   optimisation, solve, report, liabilities, assembly; plus the cross-cutting choices: fast-path
   computation, detail and retention, kernels, what is compiled). For each component, in plain
   language and the same layout: **the choice made**, stated first and without hedging; the
   alternatives considered; pros and cons of each; the experiments done and what they measured;
   the complete justification for the choice (why it wins and why each alternative loses, on
   the evidence). The milestone is not finished while any component is left as "to be decided"
   or as a shortlist: a choice that the evidence cannot yet support gets another experiment, not
   a caveat. Anything genuinely outside the milestone's reach is listed separately with the
   reason.
2. **A walking skeleton of the libraries** and **four small reference assemblies** built from
   them (§7), each running in live modelx, exported Python and compiled form, with the checks of
   §3 measured.
3. **A fifth assembly built by a worker who did not build the libraries**, from the
   documentation only: the test of "easy to assemble".
4. **A migration plan** for the following milestone: what of Milestone I's code moves into the
   libraries, what becomes an example, what is retired.
5. **An experiment log** (`experiments/m2/`), each experiment committed as soon as it has results.

## 2. Evidence the plan starts from

Measured on the Milestone I build (`perf/REPORT.md`, `RESULTS-M1.md`), corrected by the first
critique:

| Fact | Bearing on the architecture |
|---|---|
| The portfolio side runs at the same speed compiled and uncompiled (8.61 s vs 8.56 s); its time is in library calls. Compiling pays only where Cells are numerous and scalar: liabilities 35.5 s → 0.9 s | Compile only where it pays; the asset and portfolio libraries need not be compiled Cells at all |
| A Cell evaluation costs about 2.9 µs live, 0.5 µs exported, 14–54 ns compiled (scalar Cells) | The fast path must be a few hundred Cells per run, or compiled |
| Monthly work is about 12,000 cohort-month calls per run. Valuation is about 89 % arithmetic (289 ns per instrument per call); receipts, collateral and haircut calls are mostly fixed overhead | Valuation needs to be done once per path and shared; the rest needs fewer, larger calls |
| Work at decisions is over half of a run, and most of it prepares inputs for an elaborate rule (ladders computed about 3.2 times per cohort per decision, unit tables, candidate valuation) | With a simple default strategy most of this is not needed by default; inputs should be computed only when a strategy asks |
| Reading back 600 monthly report rows costs 3.4 s because each row revalues the book | Reports must read what the run already computed |
| Scalar Cells per instrument were rejected for standard assets in the first milestone (3.4–8.4x slower than a kernel) | Not re-tested |
| Kernels written as Cython in pure-Python mode already serve all three runtimes from one binary; live = exported bit-equal, compiled within 9.1e-13 | The kernel mechanism is proven |
| Retaining every month's arrays dominated the compiled monthly cost in an earlier experiment; a retained trial costs about 450 MB | What is retained, and for how long, is an architectural axis |
| `core/model/cells_run.py` is the most-changed file (38 commits, nine owner policy decisions) | Monthly **policies** are iterative; only the accounting **identities** are static |
| A compiled model rebuild is 238–273 s; any Cell change needs a full rebuild; the trace sample must cover every Cell | An architecture that needs a rebuild per assembly is not "easy to assemble" |
| Compiled trial spaces with a real-valued index, created and released, work today | Nested solves are feasible in all three runtimes |

P0 (§10) adds a table of every prior experiment that already answers a question below, so nothing
is tested twice.

## 3. The goals, made measurable

**Flexibility and ease of assembly**
- G-1 Each reference assembly is a short file: target under 100 lines of assembly code for R1,
  with every other line being a choice the user would recognise (instruments, proportions,
  scenarios, report).
- G-2 Swapping one block (strategy, an asset type, the report, the outer loop) touches only the
  assembly file. No library edit, and no rebuild unless a compiled Cell block changed.
- G-3 A worker who did not build the libraries assembles R5 from the documentation; recorded:
  tokens, wrong turns, library changes it needed (target: none).
- G-4 Change scenarios taken from this project's own history (a new monthly policy, a haircut
  schedule change, a new buffer definition, quarterly decisions, a new instrument family), each
  carried out on the skeleton **and** on Milestone I's code by a worker that built neither.

**Transparency**
- T-1 Any aggregated figure can be decomposed on demand into the per-instrument (or per-cohort)
  figures that sum to it, to 1e-12 relative, with zero cost when not requested.
- T-2 Kernels are pure functions; all state is held by Cells or objects that Cells hold.
- T-3 Live = exported bit-equal; compiled within 1e-12 relative; zero flipped decisions. One
  tolerance, fixed now, for every option.
- T-4 A strategy's output can be explained: for fixed proportions, the target and the trade; for
  an optimisation, the problem as stated, the binding constraints and their shadow prices.
- T-5 An independent replay of a run from its recorded trades reproduces its aggregates.
- T-6 Judgement (strategies, assumptions, framework rules, monthly policies) is in formulas or
  short Python; kernels hold only mechanical arithmetic.

**Performance**
- No numeric targets are set here. v1's were shown to be below the floor of components no
  experiment touched. P0 produces a **component budget** for R1 (the aggregate-first minimal
  assembly) and for a many-scenario run of it; targets are the budget's column sums.
- The shape of the requirement: an aggregated run should cost (a) per-path work that does not
  depend on the strategy, done once and shared, plus (b) per-month work on aggregates that is
  small and independent of the number of instruments where the accounting allows. Detail mode may
  cost more, in proportion to what is asked.

## 4. The libraries and what kind of thing each is

"Static" = settled arithmetic or contract; kernel candidates. "Iterative" = judgement, differs by
user or regulator; must stay easy to change.

| Library | Content | Class | Home |
|---|---|---|---|
| scenario | scenario sets as arrays; generators | Static per generator | arrays, off the hot path |
| market | curves, contexts, fixings, shocks | Static | kernel (exists) |
| instruments | contracts → dated flows; valuation and analytic risk per unit; **unit economics per path** (per unit of each instrument: value, receipts, risk by month) | Static | kernel (exists) + per-path tables |
| irregular assets | anything not a set of dated flows; supplies the same per-unit tables through a contract, built however it likes inside (scalar Cells, own kernel, external engine). ABS is the example | Contract static; inside iterative | supplier contract |
| portfolio: identities | holdings; receipts, cash roll, value, margin and collateral netting, applying trades | Static | kernel or matrix algebra on holdings x unit tables |
| portfolio: policies | buffer, floor, sweep, funding sale, reinvestment, haircut schedule, encumbrance rules | **Iterative** | short Python or Cells, operating on aggregates |
| rebalancing | fixed proportions (default); other simple rules | Simple by design | Python, closed form |
| optimisation | a problem-definition layer over portfolio "measures"; solver back ends | Layer static once chosen; problems **iterative** | Python |
| solve | root finding, outer loops, scenario maps, parallel execution | Static | Python |
| report | aggregated tables (fast path); detail views (on demand) | Aggregates static; views **iterative** | Cells over run state |
| liabilities | lifelib models | Static mechanics, user products | modelx Cells, compiled |
| assemblies | Bermuda EBS, an ABS portfolio, an SAA study … | **Iterative**; examples, not core | a short model file each |

**How iterative work is supported**
- Policy, strategy, problem and assembly code is plain Python or Cells outside any compiled
  block, so changing it needs no rebuild (this holds only if §6 axis J comes out as proposed).
- Every kernel has a small pure-numpy reference used in tests.
- A small fixture (seconds to run, live) exists for every assembly.
- Hot policy code that has stabilised can be moved into a kernel through a recorded-inputs
  harness (golden plans, bit-equal uncompiled then compiled). This is a path, not a requirement.
- What would make this fail: policy logic that needs per-instrument state every month (it then
  cannot work on aggregates); assemblies whose Cells must be compiled to be usable.

## 5. The three runtimes

| | Live modelx | Exported Python | Compiled |
|---|---|---|---|
| Role in the target | assembling, inspecting, prototyping, **and running at full size** when the hot path is library calls | distribution without modelx | blocks of numerous scalar Cells (liabilities; Cell-modelled irregular assets) |
| Cost per Cell | about 2.9 µs | about 0.5 µs | 14–54 ns |

Requirements on the architecture:
1. One source for Cells, kernels and policies in all three; kernels one binary.
2. T-3 equality.
3. An aggregated run evaluates few Cells (hundreds per path), so live, exported and compiled
   differ by milliseconds on the asset side.
4. Run state is a record of arrays: returned by a live Cell, held by an exported object, an
   object-typed value in a compiled Cell, shareable between threads without copying.
5. **Mixing**: an assembly may combine a compiled block (liabilities, an ABS deal) with
   uncompiled asset and portfolio Cells. Whether a compiled package can be used as a component
   of a live or exported model, and how its inputs are bound, is not established (H7).
6. Dynamic structure (paths, runs, trials with real-valued indices) must work without declaring
   in advance what the outer loop will ask for.
7. Detail views are Cells or functions evaluated only when read; they must not force retention
   in the fast path (axis B, axis H).

## 6. Alternatives, by axis

The lead candidate, stated as a claim to test: **A4 (cohort level) with A3 as the detail level,
B2 with holdings kept at decision dates, C1 default, D1 extended (the existing layer plus
quadratic and integer problems), E2, F1, G1, H2, I1, and J2 or J3 depending on the P0 spike.**

### A. How fine-grained the monthly state is (the main choice)

Milestone I already follows "unit economics, then the portfolio" (`ARCHITECTURE.md` §3): cohorts,
per-unit values, decision cohorts owned by the run. Its cost is about 12,000 small per-cohort
calls plus per-instrument valuation each month. The real choice is the level at which a month is
computed.

| | Level | Sketch | Pros | Cons |
|---|---|---|---|---|
| A1 | Per cohort, per instrument inside each call (Milestone I, with its cheap fixes: "A1+") | baseline | exists; every figure available | many small calls; per-instrument arithmetic every month |
| A2 | Per instrument, one stacked book, one call per month | `core/STRUCTURAL-DESIGN.md` without the block kernel | removes call overhead; lot identity available | still per-instrument arithmetic every month |
| A3 | Per instrument on per-path tables (v3's lead) | holdings x table columns | valuation done once per path | still per-instrument work every month; tables help only when several runs share a path; risk tables about 400 MB at W1 size; purchases during a run make tables depend on the run |
| A4 | **Per cohort as one composite instrument** (class x vintage) | a cohort bought together and traded pro rata keeps its internal mix, so one unit of the cohort has fixed per-unit value, receipts and risk by month; the month works on a few hundred cohort rows, not thousands of instruments | exact (not an approximation) whenever trades within a cohort are pro rata, which fixed proportions are; holding-period haircuts come free because a cohort has one purchase date; detail = cohort units x its instruments' per-unit figures | not exact once a strategy picks instruments inside a cohort (an optimiser, a priority sale): that cohort must then be opened to instrument level (A2/A3) |
| A5 | Engine outside modelx | | fastest | transparency; considered only if all above fail |

The architecture therefore needs **two levels with an exact bridge**: cohort level by default,
instrument level for the cohorts a strategy opens, and a rule for when a cohort is opened.

Items in Milestone I that need more than cohort units, each to be resolved in X2 (list from the
code, second critique M2): funding sale in priority order (per-instrument ordering); the gross
stressed buffer (per-instrument); reinvestment into instruments struck on the month's market with
issuer room from current holdings (tables depend on the run); the receipts haircut taking the
last package's rate (order-dependent); margin netting per netting set; encumbrance;
instrument-level optimisation.

### B. How detail is obtained

| | Option | Notes |
|---|---|---|
| B1 | Retain full state every month; views read it | simplest views; pays memory and time in the fast path |
| B2 | Retain only aggregates and the trade record; **detail views recompute** the requested month or instrument from `q` and the per-path tables | zero fast-path cost; detail cost proportional to the request |
| B3 | A detail *mode*: re-run with retention switched on (replay from the recorded trades, `core/model/replay.py`) | exact by construction if replay is exact; doubles run time when used |
| B4 | Retention levels chosen per run (none / aggregates / cohorts / instruments) | most flexible; more surface |

### C. Rebalancing without optimisation

| | Option | Notes |
|---|---|---|
| C1 | **Fixed proportions**: target weights by asset class (or any grouping key); trade to target pro rata within a class; optional no-trade band and cash floor | closed form; default |
| C2 | A short ordered list of simple steps (sell to fund, reinvest to target, hedge to a duration) written by the user as Python functions over aggregates | for users who need a little more |
| C3 | The Milestone I rule | moved to examples; not core |

### D. Optimisation: how a problem is stated

Already decided and built in the first milestone, and not to be repeated: a bake-off of modelling
layers (X-OPT3: an own layer recommended; about 60x faster to build than PuLP at this size); a
friction log from eight worked mandates (X-OPT4); and the owner's decision "use pulp syntax
unless it has performance implications", delivered as a PuLP-compatible layer (X-OPT5, merged at
2d50a1b, not yet part of the core). See `decisions/D-M0-wave1.md`. The existing layer is in effect
a measures layer already, but supports **linear problems only**.

| | Option | Pros | Cons |
|---|---|---|---|
| D1 | Keep the existing layer with PuLP syntax; extend it to quadratic and integer problems through the same solver (HiGHS) | honours the standing decision; fast builds; users already know the syntax | quadratic and integer support has to be written and proven |
| D2 | Replace it with CVXPY (the one outside library with native quadratic support and a free-threaded build) | mature; broad problem classes | heavier; slower model building per decision; a second syntax |
| D3 | Both: PuLP syntax by default, CVXPY as an optional back end for problems D1 cannot state | widest | two things to maintain and explain |

Decided by a **gap test**, not a new bake-off (X4): state six problems (cash-flow matching;
key-rate matching with limits; maximum yield under rating and concentration limits; minimum
turnover to restore limits; tracking a strategic allocation with a quadratic penalty; a
lot-size or cardinality problem needing integers) in D1-extended and in CVXPY; keep a friction
log (what could not be said, what was awkward, what the error messages were); measure build and
solve time per decision and behaviour with several solves on threads. Measures must use expected
cash flows, never realised future ones.

### E. Assembly: how a user puts blocks together

| | Option | Notes |
|---|---|---|
| E1 | modelx Spaces as blocks, composed by inheritance and references, lifelib style | most familiar to lifelib users; composition by inheritance gets intricate |
| E2 | Builder functions: each library offers `add_...(model, ...)` that creates its Spaces and wires references from a small spec; an assembly is a short script | what `core/model/build.py` does today, generalised |
| E3 | A declarative configuration file interpreted by one builder | least code for the user; least flexible |

### F. Irregular assets (ABS is the example)

| | Option | Notes |
|---|---|---|
| F1 | A supplier contract: the asset delivers the same per-unit tables as a regular instrument (and, if it needs them, expected-view tables at decision nodes); the inside is its own business | exists in outline (`INTERFACES.md` §2, "rows supplied by a Cell-modelled asset") |
| F2 | Irregular assets as first-class Spaces the portfolio knows about | more coupling |

Generality is tested with a second irregular asset of a different nature (H5).

### G. Hard assemblies (Bermuda is the example)

| | Option | Notes |
|---|---|---|
| G1 | The core offers: a run that can start anywhere, scaling of an opening portfolio, per-path data shared by all runs on the path, explicit release, and a generic `solve` library (root finding and maps over paths and trial values, on threads). A framework is an assembly using these | |
| G2 | Framework-specific Spaces inside the core | rejected by the owner's earlier requirement that frameworks sit outside the core |

### H. State retention and lifetimes

| | Option |
|---|---|
| H1 | Everything retained for the life of the run (today) |
| H2 | Per-path tables live as long as the path; a run retains aggregates and its trade record; month state is transient unless a retention level asks for it |
| H3 | Streaming: nothing retained; reports accumulate as the run proceeds |

### I. Kernel technology (toolchain now unconstrained)

I1 Cython in pure-Python mode (today); I2 `.pyx`; I3 C or C++ for the few hottest loops;
I4 Numba. With a compiler allowed, the criteria are speed, one-source debugging, and behaviour
under free-threaded Python.

### J. What is compiled, and packaging

| | Option | Notes |
|---|---|---|
| J1 | The whole assembled model compiled (today) | a 4-minute rebuild per assembly or Cell change |
| J2 | Compile only blocks of numerous scalar Cells (liabilities; Cell-modelled irregular assets) as reusable components; asset, portfolio, strategy and report run uncompiled | needs the mixing of §5 point 5 to work |
| J3 | Nothing compiled except kernels; liabilities supplied as cash-flow arrays from a separate run | simplest; loses the single model |

## 7. Reference assemblies (examples that exercise the architecture; none is a target)

| | Assembly | Exercises |
|---|---|---|
| R1 | Bonds and swaps, liabilities' cash flows, **fixed proportions**, aggregated monthly report | the default path; the performance budget; assembly size |
| R2 | R1 with an optimisation at each decision, stated in the problem layer | axis D |
| R3 | R1 with an irregular asset (ABS deals) | axis F; mixing a compiled Cell block with uncompiled portfolio |
| R4 | A nested solve over paths on R1 or R2 (Bermuda-style required assets) | axis G; shared per-path data; threads |
| R5 | Built by an independent worker from the documentation: a strategic-allocation study over many scenarios with a quadratic tracking objective and an aggregated report | G-3; aggregate-first at scale |

Milestone I's Bermuda and ABS results remain the regression reference where the assemblies
overlap them.

## 8. Hypotheses and experiments

Each states its pass threshold in advance; thresholds marked (budget) are filled by P0.

| # | Hypothesis | Experiment | Passes if | Decides |
|---|---|---|---|---|
| H1 | Aggregate-first reproduces a Milestone I run's monthly aggregates and is several times faster than A1+ and A2 on R1 | X1: on the real W1 instruments and one path, build the per-path tables (valuation included in the timing), run holdings x tables with fixed proportions and with no decisions; compare the no-decision aggregates with Milestone I's no-decision run; time A1+, A2 (stacked, per-instrument each month) and A3 on the same inputs | aggregates equal to 1e-12; A3 ≥ 2x faster than the better of A1+ and A2 at the (budget) | axis A |
| H2 | The non-linear items (margin netting, holding-period haircuts, encumbrance, lot-specific sales, purchases during the run) can be handled without leaving the aggregate path for everything | X2: implement each on the X1 harness; record which need lot identity and what that costs | each handled; the fast path stays within 1.5x of X1 | A3 viable or falls back to A2 |
| H3 | Table memory is acceptable: per-path tables for the opening book and for candidates bought during the run fit a stated bound, with candidates built lazily | X3: measure on W1 (5,000 instruments, 600 months, about 1,000 candidates per decision) | within the (budget) memory; no table built that no run reads | A3, H |
| H4 | A measures layer states the six problems more plainly than the existing mandate layer and than raw modelling libraries, at acceptable build and solve cost | X4: write the six problems in D1, D3 and two D2 libraries; an independent reader ranks them blind for clarity; record lines, build time, solve time, explanation of binding constraints, behaviour on free-threaded Python | D3 ranked first or second by the reader; per-decision build under the (budget) | axis D |
| H5 | The supplier contract is general: a second irregular asset of a different nature plugs in with no core change | X5: a callable or prepayable mortgage pool with path-dependent behaviour, modelled a different way from the ABS (for example a small kernel, where ABS uses Cells) | no core edit; R3-style run reconciles | axis F |
| H6 | Detail on demand reconciles and costs nothing when off | X6: per-instrument and per-cohort views for a requested month under B2, and a full detail run under B3; compare with aggregates and with Milestone I's Cells | equal to 1e-12; fast path timing unchanged with views unread | axis B, T-1 |
| H7 | A compiled block can serve as a component of a live or exported assembly, so assemblies do not need a rebuild | X7: compiled liabilities package + live R1; then exported R1; inputs bound at load; check equality and call cost | works without compiler changes, or the needed change is small and identified | axis J, §5 point 5 |
| H8 | A nested solve is a short assembly over R1 and its trials share all per-path work | X8: R4; count lines; time a trial as a fraction of a first run on the path | trial cost excludes table building; assembly under a stated size | axis G |
| H9 | Threads on free-threaded Python scale across paths and scenarios without duplicating per-path tables | X9: R1 over many scenarios, and R4, on 4 threads | ≥ 3.4x on 4 cores; memory not multiplied by threads | G, H, solve library |
| H10 | Fixed proportions is closed form and negligible in cost | X10: implement C1; check plans against the existing plan checks | under 1 ms per decision at W1 size; passes plan checks | axis C |
| H11 | The libraries are easy to assemble | X11: R5 by an independent worker from documentation (G-3); change scenarios on both code bases (G-4) | no library change needed for R5; no scenario materially harder than on Milestone I | the decision itself |

Dropped from v1 and why: block kernel (freezes monthly policies); scalar-Cell assets (already
rejected by measurement); persistent solver model (exists, measured no gain); making the
Milestone I rule fast (it is an example now); roll-forward first guess and trial certification
for the Bermuda solve (example-specific; they belong to the Bermuda example and can be done
there later); the loan kernel's speed (inside an irregular asset; its own business under F1);
one compiled package for everything (replaced by J2).

## 9. How the decision is made

- Per axis, a table of options against the measures of §3, filled from the experiments.
- Fixed in advance: T-3's tolerance; "A3 must beat the better of A1+ and A2 by 2x on R1 or it is
  not worth its complexity"; an option fails outright if it breaks T-1, T-2 or T-3, or if an
  assembly change forces a rebuild of anything but a compiled Cell block.
- Flexibility is decided by G-3 and G-4 carried out on both code bases, not by argument.
- The owner decides at two gates; I recommend with the tables.

## 10. Work plan

| Phase | Content | Workers |
|---|---|---|
| P0 Desk | Prior-evidence table; component budget for R1 and a many-scenario R1; the list of every non-linear item in Milestone I's monthly chain (input to X2); the list of Cells Milestone I's examples read (input to X6) | 1 |
| P1 Core experiments | X1, X2, X3 (one harness, one worker); X4 (optimiser bake-off, separate worker); X10 | 2 at most |
| **Gate 1** | Axis A and D decided or narrowed to two; budget confirmed or revised | — |
| P2 Skeleton | Libraries to the chosen shape, enough for R1–R4; X6, X7, X8, X9; three runtimes | 1–2 |
| P3 Generality | X5 (second irregular asset); X11 (R5 by an independent worker; change scenarios) | 2, neither built the libraries |
| **Gate 2** | Decision record; migration plan; one independent review | 1 reviewer |

Rules: at most two workers at once; one review, at Gate 2; interim results committed as they
appear; Milestone I's code is not modified (the skeleton is built beside it); no strategy
behaviour is tuned; no pull requests, nothing upstream.

Out of scope: migrating Milestone I; speeding up the Bermuda or ABS examples for their own sake;
Solvency II; documentation for the upstream proposal beyond what R5's worker needs.

## 11. Risks and open points

1. **Aggregate-first may not survive the non-linear items.** If most policies need lot identity,
   A3 collapses into A2 and the gain is smaller. X2 is early for this reason.
2. **Table memory and build time** for instruments bought during the run could exceed the
   saving. X3.
3. **Mixing compiled and uncompiled blocks** may need compiler work. If it does, J2 falls back
   to J1 for assemblies with liabilities in Cells, and "easy to assemble" is weakened. X7.
4. **A measures layer is a new thing to design.** The existing mandate layer or a standard
   library may simply be better; X4 is a bake-off, not a confirmation.
5. **Examples can still steer the design.** With Bermuda and ABS as the only hard cases, the
   libraries may fit them and nothing else; R5 and X5 are the guard.
6. **"Intuitive" and "easy" are judged by agents, not users.** The independent-worker tests are
   a proxy; the owner's own reading of R1 and of the six stated problems is the real test and is
   asked for at Gate 1.

## 12. Findings of the first critique carried into v3

Targets replaced by a budget (its M1); prior evidence not re-tested (M2); no look-ahead: expected
ladders are not taken from realised receipts (M3); identities separated from policies, block
kernel dropped (M4); retention is an axis (M5); an optimised status quo is the comparator and
flexibility is measured on both code bases (M6); compile and trace costs drive axis J (M7);
valuation is inside every timing (M8); fewer experiments, owner's answers first (M9); live Cell
cost and one fixed tolerance (its minor findings).

---------------------------------------------------------------------------------------------

## 13. Changes after the second critique (supersedes §8 and §10 where they differ)

Accepted in substance. I checked two of its claims myself: the earlier optimiser work and the
owner's PuLP decision exist as stated (`decisions/D-M0-wave1.md`, commit 2d50a1b), and v3's lead
option was per-instrument work on tables, not aggregate work. I did not check its memory and
timing estimates (it marks them as estimated) or its reading of modelx's threading limits beyond
the quotations it gives.

### 13.1 What changes

| Finding | Change |
|---|---|
| v3's "aggregate-first" still did per-instrument work each month; the cohort level is exact under fixed proportions and was never tested | Axis A redefined by level; A4 (cohort as a composite instrument) is the lead; two levels with an exact bridge |
| The list of items needing more than quantities was incomplete | Completed from the code under axis A; X2 resolves each |
| Milestone I already implements the unit-economics structure | Stated; the plan no longer claims a return to it |
| Optimiser work already done and decided was ignored | Axis D rewritten around it; X4 is a gap test |
| Detail cannot reconcile to a purely relative 1e-12 where aggregates net to near zero; detail without stored holdings needs a replay from the start | T-1 tolerance is 1e-12 of the **gross** terms summed; holdings are kept at decision dates so any month is reachable within one decision period; the detail path must call the same kernels as the fast path |
| Using a compiled package as a component of a live model, and threads on live modelx, rest on features the modelx fork documents as missing (live models cannot run threads; exported shared Spaces take one model-wide lock) | A **spike in P0** settles both before anything depends on them. J3 (liabilities delivered as arrays from a separate run) becomes a measured option. Thread scaling threshold is set from measurement (earlier runs reached 2.7–3.3x on 4 threads), and threads are compared with processes |
| Under "a firm choice for every component", about half the components had no alternatives or no experiment | Every component gets an **evidence class** now (13.2) and five cheap experiments are added (13.3) |
| Minor: compiled Cell cost was also measured at about 91 ns; thresholds left as "(budget)"; H1 worded unfairly to A1+ and A2 | §2 figure read as 14–91 ns; thresholds are fixed in P0 before P1 starts; X1 times all levels on identical inputs with valuation included |

### 13.2 Evidence class per component (how each firm choice will be justified)

| Component | Choice justified by | Experiment |
|---|---|---|
| Monthly state level (axis A) | experiment | X1, X2, X3 |
| Detail and retention (B, H) | experiment | X6 |
| Rebalancing default (C) | owner's direction + experiment | X10 |
| Optimisation layer and problem classes (D) | prior evidence + gap test | X4 |
| Assembly style (E) | experiment | X12 (new) |
| Irregular assets (F) | experiment | X5 |
| Solve and parallelism (G) | experiment | X8, X9 (threads against processes) |
| Kernels (I) | prior evidence + experiment | X13 (new) |
| What is compiled (J) | experiment | P0 spike, X7 |
| Report | experiment | X14 (new) |
| Portfolio policies (form: Cells or plain functions) | experiment | X15 (new) |
| Instruments, market | prior evidence (existing kernels, measured) | none; the outline states the evidence |
| Scenario | argument, for the owner's acceptance at Gate 1: scenario sets are plain arrays with labels, generators are outside the hot path | none |
| Liabilities | experiment | X7 (as Cells in the same model against arrays from a separate run) |

### 13.3 Added experiments (each small)

| # | Question | Experiment |
|---|---|---|
| X12 | Which assembly style is easiest | the same worker writes R1 three ways (Space inheritance, builder functions, configuration file); lines, wrong turns, what a variant costs |
| X13 | Kernel technology under free-threaded Python | the existing kernels on a free-threaded build with 4 threads; one kernel in Numba for comparison |
| X14 | Report as an accumulator filled during the run, or as Cells read afterwards | both in the X1 harness; time and memory |
| X15 | Monthly policies as Cells or as plain functions passed to the run | both in the X1 harness; cost per month, readability, what a change needs |
| X9 (extended) | threads or processes | same workload both ways; scaling and memory |

### 13.4 Revised order

| Phase | Content |
|---|---|
| P0 | Prior-evidence table; component budget and thresholds; the code inventory for X2 and X6; **spike: a compiled block inside a live and an exported model, and 4 threads on each runtime** |
| P1 | X1–X3 with A4 and A2/A3 on one harness, with X14 and X15; X4 gap test; X10 |
| Gate 1 | Monthly state level, optimisation layer, what is compiled: chosen, with the outline sections written |
| P2 | Skeleton for R1–R4; X6, X7, X8, X9, X13 |
| P3 | X5, X12, X11 (R5 and change scenarios by workers who built nothing) |
| Gate 2 | The outline complete: a choice and its justification for every component; migration plan; one independent review |
