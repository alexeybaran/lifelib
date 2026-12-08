# Milestone II plan: selecting the target architecture (v7)

Status: v7 (2026-12-08), **approved by the owner to proceed** after a final critique
(`reviews/CRITIQUE-M2-plan-v6.md`), whose findings and two further owner directions are worked in
(§12, §13). Execution log: `experiments/m2/STATUS.md`.
Earlier versions are in the git history (v1 c57f3d3d, v2 adf80c68, v3 44c6ac5d, v4 cff740ba);
v5 d0dd3f6c; critiques: `reviews/CRITIQUE-M2-plan.md` (v1), `-v3.md`, `-v5.md`. Nothing in this
document is superseded by a later section.

## 0. The owner's direction (binding)

2026-12-08:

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

Clarifications the same day:

> The deliverable of the milestone will be clear choices made together with complete
> justification.

> My point about aggregated focus was just a way to limit amount of data exported: calculations
> should still be granular.

> Also modelx and modelx-cython libraries can be changed as part of your recommendations. It may
> include memory management proposals.

> Solver architecture and interface is another choice to be included in the milestone.

Standing: the milestone selects the architecture of the asset, portfolio and optimisation
libraries; goals are high performance, flexibility, transparency; say which components are static
and which need iterative prototyping and how that is supported; think through live modelx,
exported Python and compiled models; list alternatives, hypotheses, experiments. An earlier
decision stands for the optimiser: "use pulp syntax unless it has performance implications".
Token economy over elapsed time; no strategy tuning; nothing upstream.

How v5 reads this:

1. **The product is libraries that are easy to assemble.** Bermuda, ABS, the Milestone I rule and
   its mandate examples are examples and stress tests, not targets.
2. **Calculation is granular: every instrument, every month.** v4's lead option (treating a
   group of instruments as one composite instrument) is withdrawn: it changes the level of
   calculation, which is not what was asked.
3. **"Aggregated" is about output.** By default a run keeps and exports only aggregated figures;
   the granular arrays it computes on the way are reduced and dropped. Asking for detail means
   asking the same calculation to keep more, which costs memory and time in proportion.
4. **Default rebalancing is fixed proportions**; the optimiser is judged by how plainly varied
   problems can be stated.
5. **Compiled kernels, wheels and free-threaded Python are available**; no pure-numpy fallback is
   required.

## 1. What the milestone produces

1. **Choices made, with complete justification** (`decisions/M2-architecture.md`), organised by
   component (§4) plus the cross-cutting choices (§6). For each, in plain language and one layout:
   the choice, stated first and without hedging; the alternatives considered; pros and cons of
   each; the experiments done and what they measured; why the choice wins and why each alternative
   loses on that evidence. No component is left "to be decided" or as a shortlist: where evidence
   is short, another experiment is run. Anything outside the milestone's reach is listed
   separately with the reason.
2. **A walking skeleton of the libraries** and **four small reference assemblies** built from
   them (§7), run in live modelx, exported Python and compiled form.
3. **A fifth assembly built by a worker who did not build the libraries**, from documentation
   only.
4. **A migration plan**: what of Milestone I moves into the libraries, what becomes an example,
   what is retired.
5. **An experiment log** (`experiments/m2/`), committed as results appear.

## 1a. Scope, area by area

Three columns throughout. **Designed for**: the architecture chosen in this milestone must be
able to hold it without redesign, and the decision record says how. **Built in the skeleton**:
actually implemented and run in this milestone, as evidence. **Not in this milestone**: neither
designed in detail nor built. "Exists" means Milestone I has it and the skeleton reuses it.

| Area | Designed for | Built in the skeleton | Not in this milestone |
|---|---|---|---|
| **Assets** | Any instrument that is a set of dated cash flows per unit, in any currency: fixed, floating, zero-coupon, amortising, index-linked. Instruments with optionality or behaviour (callable bonds, prepayable mortgages, ABS) and assets without contractual flows (equity, property, funds) through the irregular-asset contract. Instruments bought during a run. Credit cost as haircuts on receipts and sales, by rating and holding period | Fixed bonds and floating-rate notes (exists). ABS tranches from loan-level deals through the supplier contract (exists). One second irregular asset of a different kind: a prepayable mortgage pool (new, X5) | Stochastic default and rating migration; book-value and amortised-cost accounting (a column is reserved); tax; any new regular instrument family beyond the one added as a change scenario |
| **Derivatives** | Linear derivatives as dated flows: interest-rate swaps, cross-currency swaps, FX forwards; packages (a bond with its swap); any number of netting sets. Options (swaptions, caps, floors) through the irregular-asset contract. Derivatives entered or unwound by a strategy | Interest-rate swaps, cross-currency swaps, FX forwards, packages (all exist) | Options; futures and their exchange margining; initial margin models; counterparty credit adjustments |
| **Collateral** | Per netting set: agreement currency, threshold, minimum transfer amount, settlement lag, eligible collateral with haircuts, re-use. Cash and non-cash collateral; posted assets encumbered (cannot be sold); margin calls as part of the monthly step and its carried state | Cash variation margin per netting set, fully collateralised, monthly, in the agreement's currency (exists); a stress buffer for margin (exists). Threshold and minimum transfer amount are **new** (Milestone I only reserves the fields: `portfoliolib/csa.py`), built in X2 against a hand-built fixture. Non-cash collateral is a design check: a field-level walk-through of the carried state, not a build | Initial margin; intra-month margining; collateral optimisation (which asset to post) |
| **Cash** | One cash account per currency; interest at the path's cash rate; FX conversion at the path's rates with a cost; a cash floor and buffers as policies; a shortfall flag when cash would go negative; optional borrowing or repo as a policy | Multi-currency cash, interest, FX conversion, floor, shortfall flag (exist) | Borrowing facilities and repo; intra-month liquidity |
| **Portfolio actions** | Each month, per instrument and per lot: receive coupons and redemptions; settle derivative flows; meet margin calls; pay liability cash flows; then policies in a stated order (sweep, sell to fund a shortfall, reinvest surplus). At decision dates: rebalance or optimise. Trades: buy from a candidate list, sell pro rata or in a priority order, convert currency, enter or unwind derivatives; transaction costs; lot identity kept. A run can start from any month and any position | All monthly identities on one stacked book; policies as replaceable functions: funding sale pro rata and by priority, reinvestment to target proportions, cash floor, haircut schedules; **fixed-proportions rebalancing** at decision dates; costs; starting from a scaled opening position; issuer, rating and sector limits and allocation buckets as run data (exist: `portfoliolib/saa.py`); merging of lots bought at different dates when rules allow (exists), so rows do not grow without bound under monthly reinvestment | The Milestone I rule's logic inside the core (it becomes an example strategy); tax-lot or accounting-driven sale rules; intra-month trading |
| **Optimiser** | A problem stated in PuLP syntax over named portfolio measures: value, expected cash flow by time bucket, key-rate sensitivity, weight by any grouping, turnover, cost, margin need. Decision variables at instrument level: units bought, sold, converted, derivatives entered. Called through the same strategy slot as fixed proportions. Explains its result: binding constraints and their shadow prices | Linear problems (exists, to be brought into the core). The gap test of seven problems, which decides whether quadratic, integer and two-period problems are supported and through which solver | Stochastic or robust optimisation over many scenarios at once; non-convex problems; tuning what any example problem decides |
| **Bermuda EBS** | Used as the example of a hard assembly. The core must supply what it needs and nothing specific to it: a run from a scaled opening position; data shared by all runs on a path; repeated runs with different starting assets; haircut schedules as run data; a generic search for the least starting assets that never borrow; a maximum over paths | Reference assembly R4: the scenario-based best estimate over the nine prescribed paths, built only from the libraries, with fixed proportions or an optimiser as the inner strategy. Agreement with Milestone I's figures is checked where the two overlap (runs without decisions) | Anything new in the framework: risk margin, capital requirement, spread adjustment to market value, limited-basis asset caps, long-term investment credit, verification of the rule statements against the regulations; speeding up the solve; Solvency II |

### Interaction between components

| From → to | What crosses | How often | Notes |
|---|---|---|---|
| scenario → market | curves, FX rates, fixings, spreads for each path, as arrays | once per path | no behaviour in the scenario set |
| market → instruments, irregular assets | a market context for a path and month (and for each shock) | per month; per shock at decisions | the same context object for both |
| instruments → portfolio step | per instrument: value, receipts due this month, risk if asked | per month, one call for all rows | computed in kernels |
| irregular assets → portfolio step | the same per-instrument figures as rows, plus expected views at decision dates if the asset has them | per month | the portfolio cannot tell a regular row from a supplied one |
| liabilities → portfolio step | cash flows due this month; liability value and sensitivities at decision dates | per month; per decision | one-way by default; for liabilities that react to assets the step hands back the earned or credited rate each month (option J4) |
| portfolio step: identities → policies | aggregated and per-row results of the month (cash by currency, margin by netting set, shortfall) | per month | policies are plain functions in a stated order |
| policies → strategy | at decision dates only: current holdings, the candidate list, the measures the strategy asks for | per decision | inputs are computed only when requested |
| strategy → portfolio step | a trade plan (buys, sells, FX, derivatives), checked before it is applied | per decision | the same slot holds fixed proportions, an optimiser, or a user's strategy |
| optimiser ↔ strategy | the strategy states a problem over measures; the optimiser returns trades and the binding constraints | per decision | the optimiser never reads the model directly |
| portfolio step → next month | the carried state: lots, pledged amounts, cash, collateral, instruments bought, last decision | per month | the only thing that passes between months; a saved copy is a checkpoint |
| portfolio step → outputs | the figures the assembly declared, reduced from the per-instrument rows | per month | aggregated by default; detail on request |
| solve → runs | a starting position (scaled or carried from another run), a path, an output request | per run | drives nested and repeated runs; reads only their outputs |
| market → liabilities | base and shocked market contexts for liability valuation and sensitivities | per decision or close | |
| market → portfolio step | FX rates and cash accrual rates of the month | per month | |
| liabilities → strategy | expected liability cash flows and sensitivities as of the decision date | per decision | through the step's request, never realised future values |
| instruments → strategy measures | expected cash flows and risk per instrument as of the decision date | per decision, on request | |
| candidate universe → strategy | instruments available to buy at this date on this path, struck on the month's market | per decision; per month for reinvestment | a block of its own |
| run specification → everything in a run | the calendar, decision dates, collateral agreements, haircut schedules, limits, output request | once per run | the calendar has one owner |
| assembly | wires the blocks, chooses instruments, policies, strategy, outputs, the outer loop | once | the only file a user writes for a new purpose |

Rules that hold across all interactions: a block reads another only through what is listed here;
kernels hold no state; nothing a strategy sees may contain realised future values; every figure
exported can be traced to the per-instrument rows it was reduced from.

## 2. Evidence the plan starts from

Measured on the Milestone I build (`perf/REPORT.md`, `RESULTS-M1.md`, `decisions/D-M0-wave1.md`):

| Fact | Bearing |
|---|---|
| The portfolio side runs at the same speed compiled and uncompiled (8.61 s vs 8.56 s); compiling pays only where Cells are numerous and scalar (liabilities 35.5 s → 0.9 s) | Compile only where it pays |
| A Cell evaluation costs about 2.9 µs live, 0.5 µs exported, 14–91 ns compiled (scalar Cells) | The hot path must be few Cells per run, or compiled |
| Monthly work is about 12,000 per-cohort calls per run. Valuation is about 89 % arithmetic (289 ns per instrument per call); receipts, collateral, haircut calls are mostly fixed overhead (2–10 µs per call) | Granular arithmetic is not the problem; many small calls are. One call per month over all instruments keeps the granularity and removes the overhead |
| Reading back 600 monthly report rows costs 3.4 s because each row revalues the book | Output must be produced by the calculation as it runs, not by recomputation |
| Keeping every month's arrays dominated the compiled monthly cost in an earlier experiment (page faults); a retained trial is about 450 MB | What is kept decides both memory and speed; this is where "aggregated output" pays |
| Work at decisions is over half of a run, most of it preparing inputs for an elaborate rule; ladders are computed about 3.2 times per cohort per decision | Inputs should be computed only when a strategy asks for them |
| Scalar Cells per instrument were rejected for standard assets (3.4–8.4x slower than a kernel) | Not re-tested |
| Kernels in Cython pure-Python mode serve all three runtimes from one binary; live = exported bit-equal, compiled within 9.1e-13 | Kernel mechanism proven |
| Milestone I already follows "unit economics, then the portfolio": cohorts, per-unit values, run-owned decision cohorts | The structure is kept; its granularity of *calls* is what changes |
| `core/model/cells_run.py` is the most-changed file (38 commits, nine owner policy decisions) | Monthly policies are iterative; accounting identities are static |
| A compiled rebuild is 238–273 s; any Cell change is a full rebuild | A rebuild per assembly is not "easy to assemble" |
| Optimiser: a bake-off of modelling layers was done (own layer about 60x faster to build than PuLP at this size), a friction log from eight worked mandates exists, and a PuLP-compatible layer was built on the owner's decision (merged at 2d50a1b, not yet in the core). The layer supports linear problems only | Not repeated; the gap is quadratic and integer problems |
| The modelx fork documents: live models cannot run on threads; exported shared Spaces take one model-wide lock; a compiled package binds only to its own model | Threads and mixing compiled with uncompiled blocks cannot be assumed |
| Nested solves on Spaces under free-threaded Python reached 2.5x at best and 1.85x median on 4 workers, with memory growing with workers and several conditions under which runs go serial (experiment X-LEVELS) | Scaling thresholds come from measurement; conditions are stated wherever threads are claimed |

P0 adds a table of every prior experiment that already answers a question below.

## 3. The goals, made measurable

**Ease of assembly and flexibility**
- G-1 Each reference assembly is a short file whose lines are choices a user recognises
  (instruments, proportions, scenarios, outputs).
- G-2 Swapping one block (strategy, an asset type, the outputs, the outer loop) touches only the
  assembly file: no library edit, and no rebuild unless a compiled Cell block itself changed.
- G-3 A worker who built none of it assembles R5 from the documentation; recorded: tokens, wrong
  turns, library changes needed (target: none).
- G-4 Change scenarios from this project's own history (a new monthly policy, a haircut schedule
  change, a new buffer definition, quarterly decisions, a new instrument family), each carried
  out on the skeleton and on Milestone I's code by a worker that built neither.

**Transparency**
- T-1 Calculation is per instrument per month in every mode. Any aggregated output equals the sum
  of the granular figures it reduces, because it is produced by reducing them in the same pass.
  A detail run and an aggregated run of the same inputs agree on every common figure to 1e-12 of
  the gross terms summed, with zero different decisions.
- T-2 Kernels are pure functions; state lives in Cells or in objects Cells hold.
- T-3 Live = exported bit-equal; compiled within the same tolerance as T-1. One tolerance, fixed
  now, for every option.
- T-4 A strategy's result can be explained: for fixed proportions, target and trade; for an
  optimisation, the problem as stated, the binding constraints and their shadow prices.
- T-5 A run can be reproduced from its recorded trades.
- T-6 Judgement (strategies, assumptions, framework rules, monthly policies) is in formulas or
  short Python; kernels hold only mechanical arithmetic.

**Performance**
- No numeric targets yet; P0 produces a component budget for R1 with aggregated output and
  thresholds are fixed from it before P1 starts.
- Shape of the requirement: with aggregated output, a run costs the granular arithmetic once, in
  a small number of calls, with memory that does not grow with the number of months. Each further
  level of detail requested costs in proportion to what is kept or exported, and nothing else.

## 4. The libraries and what kind of thing each is

| Library | Content | Class | Home |
|---|---|---|---|
| scenario | scenario sets as arrays; generators | Static per generator | arrays, off the hot path |
| market | curves, contexts, fixings, shocks | Static | kernel (exists) |
| instruments | contracts → dated flows; valuation, receipts and analytic risk per instrument | Static | kernel (exists) |
| irregular assets | anything that is not a set of dated flows; delivers the same per-instrument figures through a contract; built inside however suits it (scalar Cells, own kernel, external engine). ABS is the example | Contract static; inside iterative | supplier contract |
| portfolio: identities | holdings; receipts, cash roll, value, margin and collateral netting, applying trades — per instrument (per lot where rules need it) | Static | kernel over one stacked book |
| portfolio: policies | buffer, floor, sweep, funding sale, reinvestment, haircut schedule, encumbrance | **Iterative** | short Python or Cells |
| rebalancing | fixed proportions (default); other simple rules | Simple by design | Python |
| optimisation | problem statement in PuLP syntax over portfolio measures; solver back ends | Layer static; problems **iterative** | Python |
| solve | root finding, outer loops, maps over scenarios, parallel execution | Static | Python |
| outputs | what a run keeps and exports: aggregated by default, detail on request | Mechanism static; content **iterative** | output specification + reducers |
| liabilities | lifelib models | Static mechanics, user products | modelx Cells, compiled |
| assemblies | a Bermuda EBS model, an ABS portfolio, an allocation study … | **Iterative**; examples | one short file each |

**How iterative work is supported**
- Policy, strategy, problem, output and assembly code is plain Python or Cells outside compiled
  blocks, so changing it needs no rebuild (depends on axis J).
- Every kernel has a small pure-numpy reference used in tests.
- Every assembly has a small fixture that runs live in seconds.
- Hot policy code that has stabilised can move into a kernel through a recorded-inputs harness
  (bit-equal uncompiled, then compiled). A path, not a requirement.
- What would make this fail: assemblies whose Cells must be compiled to be usable; policies
  written against a state layout that then changes.

## 5. The three runtimes

| | Live modelx | Exported Python | Compiled |
|---|---|---|---|
| Role in the target | assembling, inspecting, prototyping; full-size runs when the hot path is kernel calls | distribution without modelx; threads | blocks of numerous scalar Cells (liabilities, Cell-modelled irregular assets) |
| Cost per Cell | about 2.9 µs | about 0.5 µs | 14–91 ns |
| Threads | not supported | supported, with a model-wide lock on shared Spaces | supported under conditions (refused when a formula reads its parent; serial when a child Space's formula binds References) |

Requirements:
1. One source for Cells, kernels, policies in all three; kernels one binary.
2. T-3 equality.
3. A run evaluates few Cells per month, so the three runtimes differ little on the asset side.
4. The output specification behaves identically in all three (same reducers, same results).
5. Mixing a compiled block with uncompiled asset and portfolio Cells is wanted (axis J) but is
   not available today; settled by a spike in P0, with a fallback.
6. Dynamic structure (paths, runs, trials with real-valued indices) works without declaring in
   advance what an outer loop will ask for.
7. Parallel execution must not depend on live modelx being thread-safe.

## 6. Cross-cutting choices: alternatives

Lead candidate, stated as a claim to test: **the step contract of axis A with the loop placement
that X1 selects (A2w if platform change PC1 proves sound, else A2s), B2 with B3, C1, D1 or D3 as the gap test decides, E by X12, F1, I1, and J2, J3
or J4 by S0 and X14.**

### A. How the granular monthly calculation is organised (the central choice)

Common to every option but A1: a **step contract**

    step(carry, month inputs, policies, strategy) -> (carry, emitted)

- `carry` is an explicit record of everything one month hands to the next: holdings by lot with
  origin and purchase month, encumbrance, cash, collateral and margin-call state, the books
  including merged lots and instruments struck during the run, the last decision, and named
  policy and strategy state (reinvestment template, allocation weights, solver basis). Nothing else may pass between
  months.
- `emitted` is what the output specification asks for from that month (axis B).
- The step computes every instrument row in one call to the identity kernels, applies policies,
  and reduces rows to `emitted`.

A checkpoint is a saved `carry`; a re-run starts from one. The choice is **where the month loop
lives**:

| | Option | Pros | Cons |
|---|---|---|---|
| A1 | Per-cohort Cells and library calls (Milestone I). Not rebuilt: represented by the measured component model, which reproduces runs to within 7 % | exists; each cohort-month is a Cell | about 12,000 small calls and 62,000 Cell evaluations per run |
| A2c | **Months as Cells**: `Run.state(t)` returns `step(Run.state(t-1), …)` | each month's carry is a Cell a user can open; modelx-native | modelx keeps every month's Cell value and has no eviction, so memory grows with months (estimated about 150 MB per run at W1 size; a trial measured 31.5 MiB of holdings vectors alone); flat memory would need a modelx feature that was specified earlier and never built |
| A2s | **Months in a loop inside one function**: `Run.result()` iterates `step` and returns the emitted outputs and requested checkpoints; any month's carry is available by re-running from the nearest checkpoint, exposed as a Cell `Run.state(t)` computed on demand | memory flat in months; identical in live, exported, compiled; trivially parallel; no dependence on modelx thread safety | the month chain is not a chain of Cells; inspection goes through checkpoints and re-runs |
| A2w | **Months as Cells with a retention window** (needs platform change PC1, axis K): a recursive Cell keeps the latest month and declared checkpoints; older months are recomputed on read | modelx-native inspection *and* flat memory; re-run from a checkpoint is built into modelx | a modelx and compiler change to build and maintain; decisions must sit in a Cell that is always kept, or a recomputed month re-solves and differs by about 1e-9 |
| A3 | Either of the above plus per-path tables of per-unit figures shared by runs on a path | saves valuation when many runs share a path | memory; instruments bought during a run are not per-path; no gain for a single run |
| A4 | Groups of instruments as one composite instrument | fewest rows | not granular; excluded by the owner's direction |

A2s is the old "engine outside modelx" made honest: the engine is a plain, readable step function
and modelx holds inputs, checkpoints, outputs and on-demand views. Whether that is transparent
enough, against A2c's memory and threading costs, is what X1 measures and the owner sees at
Gate 1.

### B. Outputs: what a run keeps and exports

| | Option | Pros | Cons |
|---|---|---|---|
| B1 | Keep everything every month (Milestone I) | any figure available afterwards | memory and page-fault cost in every run; slowest |
| B2 | **Output specification**: the assembly declares the outputs it wants (default: aggregated monthly totals by currency and class). The step computes granular rows, reduces them with a fixed set of reducers (sum, weighted mean, maximum, count; ratios and durations defined as ratios of sums) and drops the rows. Levels: portfolio, class, cohort, instrument; any subset of months. Always kept: the trade record and checkpoints of the carry at chosen months | fast path keeps little; detail is the same calculation keeping more; sums reconcile by construction | outputs are declared before the run; undeclared detail needs a re-run; non-additive figures reconcile only through their defining sums |
| B3 | Detail after the fact by re-running from the nearest checkpoint with a wider specification, **replaying the recorded trades** and not re-deciding them | no need to foresee what will be asked; exact, because a re-solved optimisation can differ from the original by about 1e-9 | a re-run costs time; checkpoints cost memory in proportion to their number |
| B4 | Detail streamed to disk (columnar files) as the run proceeds | very large detail without memory | file dependency; slower |
| B5 | Lazy view Cells recomputing a requested figure from kept state | modelx-native | needs state kept (B1) or the B3 machinery underneath |

B2 and B3 combine: B2 for foreseen outputs, B3 for unforeseen ones. Two rules from how modelx
works: the output specification is fixed when a run is created (it is part of the run's
arguments, not a Reference changed afterwards, because exported models do not clear values when a
Reference changes); and what a strategy needs at a decision (ladders, risk) is requested by the
strategy through the step, separately from the output specification. Comparable designs
considered: output selection with re-run in actuarial projection systems; carry-and-emit scans;
checkpoint and restart; observers called by the loop.

### C. Rebalancing without optimisation

| | Option | Pros | Cons |
|---|---|---|---|
| C1 | **Fixed proportions**: target weights by any grouping key; trade to target pro rata within a group; optional no-trade band and cash floor | closed form; a few lines to state | no judgement about which instrument |
| C2 | A short ordered list of user functions (sell to fund, reinvest to target, hedge to a duration) | a little more control | more to explain |
| C3 | The Milestone I rule | handles many cases | 1,236 lines; moved to examples |

### D. Optimisation: how a problem is stated

| | Option | Pros | Cons |
|---|---|---|---|
| D1 | The existing layer with PuLP syntax (owner's decision), extended to quadratic and integer problems through HiGHS | familiar syntax; fast model building; already built for linear problems | quadratic and integer support to be written and proven |
| D2 | CVXPY in its place | mature; broad problem classes; free-threaded build exists | heavier; slower model building per decision; a second syntax |
| D3 | D1 by default with CVXPY as an optional back end | widest | two things to maintain and explain |
| D4 | D1 with a second solver behind it for what HiGHS cannot do | one syntax | another dependency; which solver is itself a choice |

Known limits (checked by the reviewer on HiGHS 1.16): HiGHS solves quadratic problems but not
quadratic problems with integer variables, and PuLP's syntax has no quadratic terms, so any
quadratic statement is this project's own extension of it.

Decided by a gap test (X4), not a new bake-off, run through the back-end protocol of axis S: seven problems (cash-flow matching; key-rate
matching with limits; maximum yield under rating and concentration limits; minimum turnover to
restore limits; tracking a strategic allocation with a quadratic penalty; a lot-size or
cardinality problem needing integers; a two-period problem where this year's trade anticipates
next year's cash need) stated in D1-extended and in CVXPY, with a friction log,
build and solve time per decision, and several solves on threads. Measures use expected cash
flows, never realised future ones.

### E. Assembly

| | Option | Pros | Cons |
|---|---|---|---|
| E1 | modelx Spaces as blocks, composed by inheritance and references (lifelib style) | familiar to lifelib users | intricate when many blocks combine |
| E2 | Builder functions: each library offers `add_…(model, …)`; an assembly is a short script | explicit; what `core/model/build.py` does today | a convention to learn |
| E3 | A configuration file read by one builder | least code | least flexible |

### F. Irregular assets (ABS is the example)

| | Option | Pros | Cons |
|---|---|---|---|
| F1 | Supplier contract: the asset delivers rows with the same per-instrument figures as a regular instrument (and expected views at decision dates if it has them); its inside is its own business | any internal architecture; the portfolio does not know the difference | the contract must be general enough |
| F2 | Irregular assets as Spaces the portfolio knows about | direct | coupling; every new asset touches the portfolio |

### G. Hard assemblies (Bermuda is the example)

| | Option | Pros | Cons |
|---|---|---|---|
| G1 | The core offers a run that can start anywhere, scaling of an opening portfolio, per-path data shared by runs on a path, explicit release, and a generic solve library (root finding, maps over paths and trial values, parallel execution); a framework is an assembly | frameworks stay outside the core | the core's offer must be general enough |
| G2 | The solve library drives runs as plain function calls outside modelx Spaces (a run is a function of its inputs; modelx holds inputs and results) | simplest parallelism; no dynamic Spaces | trials are not inspectable as Spaces |
| G3 | Threads, or worker processes | measured, not assumed | |

Already measured (experiment X-LEVELS, `decisions/D-M0-wave1.md`) for nested solves on Spaces
under free-threaded Python, and not to be repeated: 2.5x at best and 1.85x median on 4 workers;
memory growing with workers (836 → 3,164 MB); runs silently serial when a child Space's formula
binds References; a relative Reference resolving differently live and exported; compiled runs
refusing 4 workers when a formula reads its parent. Under A2s a run is a function call and none of
these apply; that is measured in X9.

### I. Kernel technology

I1 Cython pure-Python mode (today); I2 `.pyx`; I3 C or C++ for the hottest loops; I4 Numba.
Criteria: speed; one-source debugging; behaviour on free-threaded Python.

### J. What is compiled

| | Option | Pros | Cons |
|---|---|---|---|
| J1 | The whole assembled model (Milestone I) | one artefact | a 4-minute rebuild per assembly or Cell change |
| J2 | Only blocks of numerous scalar Cells, as reusable components inside an uncompiled assembly | assemblies change freely | not available in modelx today; may need compiler work |
| J3 | Compiled blocks run separately and hand over arrays (liabilities as cash-flow arrays) | works today; simplest | two steps; liabilities cannot react to the asset side within a run |
| J4 | Liabilities as a step component: a compiled block with its own `step` that exchanges a small state with the asset step each month (credited rate in, cash flows and reserves out) | handles liabilities that react to assets (crediting from book yield, bonuses, management actions) | a second contract to define; per-month call into a compiled block |

### K. Platform changes to modelx and modelx-cython (allowed by the owner)

Each is a candidate recommendation. Those marked *prototype* are tried in this milestone on fork
branches, because the architecture choice depends on them; the rest are assessed and recommended
or not. Sizes are the reviewer's rough estimates from reading the code.

| | Change | What it enables | Size and risk | In this milestone |
|---|---|---|---|---|
| PC1 | Retention window for a recursive Cell: keep the latest value and declared checkpoints, recompute evicted values on read | flat memory with months as Cells (A2w) | exported about 50 lines; compiled 200–400; live modelx harder (dependency graph) | *prototype* in exported and compiled; live assessed |
| PC2 | A compiled package usable as a component of a live or exported model, inputs bound from a mapping | compile only where it pays (J2); liabilities as a step component (J4) | 100–300 lines | *prototype* |
| PC3 | Exported models clear dependent values when a Reference changes | correctness of PC2 and of changing run data | about 50 lines | *prototype* with PC2 |
| PC5 | Safe incremental compile (exists on the compiler fork at 4b79c6b, unsafe as reviewed) | short rebuilds; weakens the case against compiling everything (J1) | fix known: reuse must account for changed imported declarations | *measure* rebuild time; fix recommended |
| PC4 | Finer locking of shared Spaces in exported models | thread scaling | medium | only if X9 shows lock contention |
| PC6 | Thread-safe live modelx | parallel runs in live models | large | recommend or not, from evidence |
| PC7 | Direct typed kernel calls from compiled Cells; typed state records | call cost about 10 ns | exists unadopted (aa2867b) | only if X1 shows call cost matters |

Every adopted platform change must leave the forks' own test suites passing and is written up as
a proposal with its evidence; nothing goes upstream.

### S. Solver architecture and interface

Two things carry the name; both get a choice.

**S-opt: between the problem statement and an optimisation solver.** Today `mandate/lp.py` calls
HiGHS directly; `mandate/solve.py` reports duals and binding rows by name, relaxations and runaway
columns; `mandate/session.py` reuses a model between decisions (matches a cold solve to about
1e-9).

| | Option | Pros | Cons |
|---|---|---|---|
| S1 | HiGHS hard-wired, extended to quadratic problems | least code | no quadratic problems with integers; one solver |
| S2 | A neutral back-end protocol: the layer produces a standard form (objective, constraint matrices, bounds, integrality, names) and receives a result record (status, values, duals, binding rows, diagnosis); adapters for HiGHS and one solver that handles quadratic problems with integers | solvers pluggable; reporting uniform; the protocol is the documented interface | adapters to write and test |
| S3 | Delegate to CVXPY's solver interface | many solvers at once | model-building cost per decision; a second syntax leaks in |
| S4 | Solvers as executables in subprocesses | isolates crashes and licences | slow per decision; awkward on threads |

Decided by X16 (per adapter: determinism of repeated solves, behaviour on threads, whether it
releases the interpreter lock, status and infeasibility reporting) and by the gap test X4 run
through the protocol on two back ends.

**S-num: numerical solves around the model.** Today `solverlib/core.py` has Brent, certified
bisection and affine roots; `frameworks/bermuda/solve.py` adds bracketing, narrowing,
certification and a monotonicity check. Missing: maps over paths and trial values, parallel
execution, fixed-point iteration.

| | Option | Pros | Cons |
|---|---|---|---|
| N1 | Keep the pieces; add maps and fixed points as plain functions over a "run this" callable | small; no model knowledge | each framework still writes its own bracket logic |
| N2 | A least-feasible search as a library function with pluggable first guess, slope and certification | frameworks state the problem, not the search | must stay generic |
| N3 | Parallel search: several trial values per round on threads (k-section) | about 2.3x fewer rounds on 4 threads than bisection | more trials in total; needs cheap parallel runs |

Decided in P2 within X8 (nested example) and X14 (fixed point for liabilities that react).

## 7. Reference assemblies (examples; none is a target)

| | Assembly | Exercises |
|---|---|---|
| R1 | Bonds and swaps, liabilities' cash flows, fixed proportions, aggregated monthly output | the default path; the budget; assembly size |
| R1d | R1 with instrument-level output for a chosen year | axis B; reconciliation |
| R2 | R1 with an optimisation at each decision | axis D |
| R3 | R1 with an irregular asset (ABS deals) | axis F; a compiled Cell block beside an uncompiled portfolio |
| R4 | A nested solve over paths on R1 or R2 (Bermuda-style required assets) | axis G; A3; parallel execution |
| R5 | By an independent worker from documentation: an allocation study over many scenarios with a quadratic tracking objective and aggregated output | G-3; scale |

## 8. Hypotheses, experiments, and how each choice will be justified

Thresholds marked (P0) are fixed from the component budget before P1 starts.

| # | Hypothesis | Experiment | Passes if | Decides |
|---|---|---|---|---|
| S0 | A compiled block can sit inside a live and an exported assembly | P0 spike on a toy model | works, or the needed change is identified and sized | J, the role of each runtime |
| H1 | The step contract reproduces Milestone I's granular results; its monthly loop is several times cheaper than Milestone I's; with the loop in a function memory is flat in months, with months as Cells it is not | X1: the step on the real W1 instruments and one path, valuation included, run both ways (A2c, A2s) in live, exported and compiled form; time of the monthly loop, whole-run time, peak memory at 120, 300 and 600 months, and scaling in instruments (1,000 to 20,000) | results equal to T-1; monthly loop ≥ 3x cheaper than the component model of Milestone I; memory as hypothesised | A, and with it B, G, J |
| H2 | Every monthly rule in Milestone I can be stated on the stacked book | X2: inventory from the code (priority funding sale, gross stressed buffer, reinvestment struck on the month's market, order-dependent receipts haircut, netting, encumbrance, holding-period haircuts), each implemented on the harness | each reproduces Milestone I's figures | A |
| H3 | Aggregated output costs clearly less than full detail, and each level costs in proportion | X3: X1 harness with output at portfolio, class, cohort and instrument level, in memory and streamed; time and peak memory at each | default aggregated output adds ≤ 10 % to the step's monthly loop and ≤ 0.10 s per 600-month run; memory flat in months; detail sums equal aggregates to T-1 | B |
| H4 | Detail after the fact can be had by re-running from a checkpoint with recorded trades | X6 (in P1, on the X1 harness): re-run a period containing a funding sale, a reinvestment and an optimised decision; compare with a full detail run | equal to T-1; cost about one period's share of a run | B3, the carry definition |
| H5 | Per-path tables pay only when runs share a path | X7: R4-style repeated runs with and without A3; time and memory | adopted only if a nine-path nested example needs ≥ 15 % less CPU with ≤ 150 MB more per worker | A3 |
| H6 | The existing optimiser layer extends to quadratic and integer problems and states all six problems plainly | X4 gap test | all seven stated without workarounds; linear build ≤ 10 ms per decision at about 5,000 held and 1,000 candidates, quadratic and integer builds ≤ 2x that, build always below solve time; otherwise D3 or D4 | D |
| H7 | Fixed proportions is closed form and negligible in cost | X10 | under 1 ms per decision at W1 size; passes the existing plan checks | C |
| H8 | Builder functions are the easiest assembly style | X12, **before the skeleton fixes a style**: three workers, one style each (E1, E2, E3), write R1 and one variant on stub libraries | fewest lines, tokens and wrong turns; variant cost | E |
| H9 | The supplier contract is general | X5: a second irregular asset of a different nature (a prepayable mortgage pool with path-dependent behaviour, modelled with a small kernel where ABS uses Cells) | no core edit; R3-style run reconciles | F |
| H10 | A nested solve is a short assembly; runs as functions (G2) parallelise better than runs as Spaces (G1) | X8, X9: R4 both ways; threads and processes; scaling and memory | G2 is chosen if it scales ≥ 1.3x better on 4 threads or keeps memory from multiplying with workers, and any trial can still be opened as a Space on request; otherwise G1 | G, S-num |
| H11 | Existing kernels behave on free-threaded Python; no other technology is worth a switch | X13: kernels alone on a free-threaded build with 4 threads; one kernel in Numba | ≥ 3.5x on 4 threads for the kernels alone; Numba not ≥ 1.5x faster | I |
| H12 | Liabilities that react to assets need a per-month exchange; arrays from a separate run suffice otherwise | X14: R1 with fixed liabilities (J1, J3) and a toy participating product whose credited rate follows the asset yield (J1, J4, and J3 with a fixed-point loop); rebuild cost, run time, what the user loses | J3 for fixed liabilities if within 5 % of J1's run time; for reacting liabilities J4 if it reproduces J1 to tolerance at under 2x its run time, else J1 | J, liabilities |
| H13 | Monthly policies are best as plain functions passed to the run, not Cells | X15: both on the X1 harness; cost per month, what a change needs, inspectability | plain functions unless Cells cost under 5 % more per run and a policy's intermediate values cannot otherwise be inspected | portfolio policies |
| H15 | A retention window keeps memory flat with months as Cells and re-reads of evicted months are exact | PC1 on a toy recursion, then inside X1 | memory flat from 120 to 600 months; evicted re-reads bit-equal exported and within tolerance compiled; fork suites pass | A2w, K |
| H16 | A compiled block works as a component of a live and an exported model | PC2 + PC3 on a toy liability block stepped monthly | equal to the block compiled whole; changed inputs give fresh values | J, K |
| H17 | A back-end protocol costs little and makes solvers interchangeable | X16, X4 through the protocol on two back ends | all seven problems on at least one back end; protocol overhead under 5 % of solve time; repeated solves identical | S-opt, D |
| H18 | Valuation, the largest part of the monthly loop, can be cut several times without touching policies | X17 on the X1 harness: block valuation of per-unit values, month discount table, zero-unit rows skipped, value on demand | each measured against 1.04 s per run; results equal to T-1 | instruments, A3, outputs |
| H14 | The libraries are easy to assemble | X11: R5 by an independent worker; change scenarios on both code bases | no library change for R5; no scenario materially harder than on Milestone I | the whole |

Evidence class per component (how each firm choice is justified):

| Component | Justified by |
|---|---|
| Step contract, loop placement (A), outputs (B) | X1–X3, X6, X7 |
| Rebalancing | owner's direction + X10 |
| Optimisation | prior evidence + X4 |
| Assembly | X12, X11 |
| Irregular assets | X5 |
| Solve, parallelism | prior evidence (X-LEVELS) + X8, X9 |
| Kernels | prior evidence + X13 |
| What is compiled; liabilities | S0, X14 |
| Portfolio policies | X15 |
| Instruments, market | prior evidence (existing kernels, measured); the record states it |
| Scenario | argument put to the owner at Gate 1: plain arrays with labels, generators outside the hot path |

Not in this milestone, and why: speeding up the Bermuda solve or the ABS loan kernel (examples);
making the Milestone I rule fast (an example now); a block kernel (would freeze monthly
policies); scalar-Cell assets (rejected by earlier measurement); a new optimiser bake-off (done).

## 9. How choices are made

- Per component, a table of options against §3's measures, filled from the experiments.
- Fixed in advance: the tolerance of T-1 and T-3, and the speed rule. The speed rule was restated
  after P0 (`experiments/m2/p0/RECORD.md`): Milestone I's monthly loop costs 2.72 s (rule run) and
  2.39 s (optimiser run); the same kernel calls with no model around them cost 1.36 s and 0.95 s,
  of which valuation is 1.04 s on the rule run, so 3x on the whole loop is out of reach with
  today's valuation kernel whatever the architecture. The rule is therefore in two parts.
  **(a) Architecture:** the part of the monthly loop outside the kernels must be at least 3x
  cheaper (≤ 0.45 s on the rule run, ≤ 0.48 s on the optimiser run), with kernel time per
  instrument-month no worse and no more rows valued. **(b) Valuation (X17, independent of loop
  placement):** per-unit values computed for a block of months in one call, a per-month
  discount table, skipping rows with zero units, and valuing only in months where an output or a
  policy needs a value; each measured against the 1.04 s. Whole-run time is reported alongside; an option fails outright if it breaks T-1, T-2 or T-3, or if
  changing an assembly forces a rebuild of anything but a compiled Cell block.
- Flexibility is decided by G-3 and G-4 carried out on both code bases.
- I make each choice and write its justification; the owner accepts or sends it back at two gates.

## 10. Work plan

| Phase | Content | Workers |
|---|---|---|
| P0 | **A1** prior-evidence table (every "exists" in §1a cites file and function; solver inventory). **A2** specification of X1: carry fields mapped to every recursive Cell of Milestone I (`qty`, `enc`, `cash`, `coll`, `books`, `last_decision`), inputs to capture, comparator runs (W1 rule and optimiser runs on the Milestone I build), the list of Milestone I components that count as the monthly loop for the 3x rule, tolerance, timing protocol (minimum of 3), thresholds, and a one-page solver back-end protocol. **A3** capture: the two comparator runs once, saving trade log, per-unit values, liability payments and monthly closing state; passes when the existing replay reproduces the run from the capture. **B1** platform spike on fork branches: PC1, PC2 with PC3, PC5 rebuild time | A and B |
| P1, worker A | (1) step with identities only, captured plans replayed: cash, units, collateral equal for 600 months of both runs; (2) X2 item by item (reinvestment, pro-rata sale, priority sale, holding-period haircuts, encumbrance, gross buffer, receipts-haircut rule, merging, limits; then threshold and minimum transfer on a fixture), recording which need lot identity; (3) X1 with A2c, A2w if B1 passed, A2s, in three runtimes: time, memory at 120/300/600 months, rows over time, scaling from 1,000 to 20,000 instruments; (4) X3, X6, X15 | A |
| P1, worker B | (1) X16 solver adapters; (2) X4 gap test through the protocol; (3) X10 fixed proportions including purchases at maturity and limits; (4) X12 assembly styles, one short-lived worker per style, one at a time | B |
| **Gate 1** | Choices made and written up for: the step contract and loop placement, outputs, optimiser layer and solver interface, assembly style, what is compiled, and each platform change (adopt, reject or defer, with evidence). The owner reads the step function, R1 in the chosen style, and the seven stated problems | — |
| P2 | Skeleton for R1, R1d, R2, R3, R4, live and exported; compiled where a block needs it. X7, X8, X9, X13, X14; numerical solve library | 1–2 |
| P3 | X5; X11 (R5 with peak memory over 1,000 scenarios; change scenarios), by workers who built nothing | 2 |
| **Gate 2** | Every component: choice and complete justification, including "designed for" items shown by a field-level walk-through; platform proposals; migration plan; one independent review | 1 reviewer |

Rules: at most two workers at once; one review of the result, at Gate 2; interim results
committed as they appear; Milestone I's code is not modified (the skeleton is built beside it, in
`devnotes/alm/m2/`); platform changes are made on fork branches and keep the forks' suites
passing; no strategy behaviour tuned; no pull requests, nothing upstream.

## 11. Risks

1. **A month as a Cell cannot be at once granular, flat in memory, inspectable, parallel and
   identical in three runtimes** with modelx as it is. The plan no longer assumes it can: X1
   measures both loop placements and the owner sees the trade at Gate 1.
1a. **The step may gain less than expected**, because valuation is real arithmetic and stays. X1
   includes it; the 3x rule on the monthly loop decides.
2. **Output declared in advance may not match how users work.** If people usually want detail
   after seeing a result, B3 carries the load and its re-run cost matters more. X6.
3. **Mixing compiled and uncompiled blocks may need compiler work.** Fallback J3. S0 first.
4. **Extending the optimiser layer to quadratic and integer problems may be larger than a gap.**
   Then D3. X4.
5. **Examples can still shape the libraries.** R5 and X5 are the guard.
6. **"Easy" and "plain" are judged by agents, not users.** The owner's own reading of R1 and of
   the six stated problems is asked for at Gate 1.

## 12. What the critique of v5 changed

| Finding | Change in v6 |
|---|---|
| A state Cell per month cannot keep memory flat: modelx keeps every month and has no eviction | Axis A rebuilt around an explicit step contract, with two loop placements (months as Cells; months in a loop inside one function) measured against each other in X1 |
| The 2x rule against an optimised Milestone I depended on what the timing counted, and that comparator did not exist | Comparator is the measured component model; the rule is 3x on the monthly loop; whole-run time and scaling in instruments are reported |
| Holdings at decision dates cannot reproduce a run; re-solved optimisations differ by about 1e-9 | An explicit carry; checkpoints of it; re-runs replay recorded trades; X6 moved to P1 on a period with a funding sale, a reinvestment and an optimised decision |
| The outputs library ignored how modelx computes | Output specification fixed at run creation; fixed reducers; strategy inputs requested separately; comparable designs listed |
| "Runs as functions" was the engine-outside-modelx option under another name; earlier thread measurements were ignored | Stated openly as A2s; the earlier measurements are cited and not repeated; S0 reduced to the mixing question |
| Liabilities that react to assets were untestable under the fallback | J4 (liabilities as a step component) added; X14 uses a toy participating product |
| HiGHS cannot solve quadratic problems with integers; PuLP syntax has no quadratic terms; multi-period problems missing | Stated; D4 added; a seventh, two-period problem added to the gap test |
| Order biased two choices; a circular threshold; scale memory unmeasured; P2 uncosted | X12 before the skeleton with one worker per style; X13's threshold fixed; R5 measures memory over 1,000 scenarios; P2 builds compiled form once |
| Minor: fixed proportions did not say what is bought when bonds mature | C1's definition, to be written in X10: proceeds are reinvested to target weights in each group's current candidates, pro rata |

## 14. What P0 (worker A) changed

Reviewed in `experiments/m2/REVIEWS.md`; evidence in `experiments/m2/p0/`.

| Finding | Change |
|---|---|
| The 3x rule on the whole monthly loop cannot be met with today's valuation kernel | Speed rule restated in two parts (§9); X17 and H18 added |
| The optimiser run reuses the solver's basis between decisions; that state lives outside Cells and cannot be pickled | The carry stores the basis as arrays, or a restart from a checkpoint solves cold; re-runs replay recorded trades in any case |
| With the step making its own optimiser decisions, a 1e-16 input difference can change the solution by about 1e-9 | T-1 holds at 1e-12 for the rule run and for the optimiser run with captured plans replayed; the optimiser run deciding for itself is compared against a recapture in exact (cold) mode |
| Month order: the code sweeps foreign cash after variation margin (the docstring says before) | The step follows the code (`p0/X1-SPEC.md` §2) |
| Scope corrections | The linear optimiser engine is already in the core; only the PuLP-syntax layer is outside it. Limits and allocation buckets are strategy parameters. Reinvestment between decisions goes to the weights measured after the latest decision and is off by default. Merging covers regular instruments only, not supplied rows. The least-feasible search is in the core; the Bermuda search and the driver over paths are in the framework. Per-path tables already exist for the opening book. More collateral fields are reserved than listed (eligibility, haircuts, settlement lag, re-use) |
| Thresholds | The "(P0)" placeholders of §8 are filled (H3, H5, H6) |
| Budget | Reference assembly R1 with aggregated output: about 3.5 s per run against 13.93 s, of which the monthly loop 1.55 s (three lines are estimates) |

## 13. What the final critique and the last two owner directions changed (v7)

| Source | Change |
|---|---|
| Critique: collateral threshold and minimum transfer do not exist in Milestone I | §1a corrected; they are built new in X2 on a fixture; non-cash collateral is a design check |
| Critique: limits with allocation buckets, and merging of lots, were dropped from scope | Added to §1a; X1 measures rows over time |
| Critique: five interactions missing; carry lacked policy and strategy state | Interaction table and carry definition completed; candidate universe and run specification named as blocks |
| Critique: X1 was ambiguous | P0 item A2 pins comparator, capture, carry fields, component list and protocol before code |
| Critique: three experiments passed if merely "measured" | Decision rules written for H10, H12, H13 |
| Critique: leftovers from v5 | Unsourced scaling figure replaced by the measured one; thread conditions stated; "no-output floor" defined |
| Owner: modelx and modelx-cython may be changed | Axis K; option A2w (months as Cells with a retention window); spike B1 in P0; H15, H16 |
| Owner: solver architecture and interface is a choice | Axis S (optimisation back-end protocol; numerical solve library); X16; H17 |

## 15. What the platform spike (worker B) and later owner directions changed

| Finding or direction | Change |
|---|---|
| PC1 passes for exported and compiled models | Option A2w is measured in X1, with its conditions: object-valued carry, decisions in their own Cell, checkpoint interval chosen from the carry's size |
| PC2 passes | J2 and J4 stay open; the step call costs under 1 us |
| PC3 passes for exports; not for compiled models | Adopt for exports if a scenario loop on an export is chosen; the compiled gap is recorded |
| PC5: trace and translate dominate a rebuild | The edit cycle of a compiled model is a criterion for axis J: blocks compiled separately against the whole model |
| Owner: reuse instrument valuations across runs on a path; reuse earlier instruments in place of new ones at each decision | X17 extended: (v) a fixed instrument universe per path with a shared table of per-unit values, runs holding only units and purchase lots, including repeated runs on one path (the Bermuda trial case); (vi) the candidate set as a selection from the universe: new issues only (identity), new issues plus seasoned instruments at market price, new issues only where no seasoned instrument fits |
| Owner: are batched calls needed when compiled models call kernels natively? | X1 extended: the same valuation as an array call, a native call per cohort-month and a native call per instrument-month in the compiled runtime, and at the same granularity live and exported; call overhead reported separately from shared work |
