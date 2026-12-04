# lifelib ALM — research and delivery plan

**Status:** v0.3, 2026-12-01 — wave 1 complete and reviewed (see [`decisions/D-M0-wave1.md`](decisions/D-M0-wave1.md)); revised after the independent review
([`reviews/CRITIQUE-v0.1.md`](reviews/CRITIQUE-v0.1.md)). Companion: [`ARCHITECTURE.md`](ARCHITECTURE.md).

## 1. How this plan works

* A choice (C1..C18) is closed by a **decision record** `decisions/Dnn-*.md`: options, evidence,
  decision, and what would reopen it.
* Evidence comes from **experiments** (`experiments/<id>/` with code, raw results and
  `REPORT.md`) and **research notes** (`research/<id>.md`).
* **Baseline first.** Wave 1 runs on the unmodified branches. A platform change (modelx,
  modelx-cython) is built only for a gap that a wave-1 experiment measured.
* The orchestrator reviews each report independently: re-runs the headline number alone on a
  quiet machine, reads generated code behind any "native" claim, checks parity against an
  independent oracle, and returns the work if a claim is not supported.

### Experiment protocol

1. Two shared environments, read-only for experiments: `/home/user/.venv-alm` (CPython 3.13,
   GIL) and `/home/user/.venv-alm-ft` (free-threaded CPython 3.14.6, GIL off). Cython 3.3.
   The machine has 4 cores and 15 GB. An experiment that edits modelx or modelx-cython uses its
   own worktree and venv.
2. Single-thread timings: fresh process, warm-up reported separately, min and median of >= 7
   repeats, `taskset -c 0`. Multi-worker timings: 3.14t, unpinned, 1/2/4 workers, same repeats.
   Other agents share the machine: record `uptime` load with each number.
3. Always absolute times with the workload size: instruments, **active** instruments by month,
   flows, months, calls. Books are **sustained** (reinvested) unless the run-off case is the subject.
4. Memory: peak RSS of a fresh process, and objects retained after the run.
5. Parity: same-binary runtimes bit-equal; across runtimes 1e-12 relative for single-thread
   sums; multi-worker sums 1e-7 relative (summation order). Kernels against an independent
   oracle (closed form, QuantLib, or a separately written naive loop).
6. "Native" needs a generated-C audit of the hot function.
7. Report what failed and what was not run.

## 2. Target workloads and budgets (proposed; owner to confirm)

| ID | Workload | Size | Budget |
|---|---|---|---|
| W1 | Outer projection, one scenario | 10,000 catalog instruments, ~5,000 active throughout, 600 months, annual decisions, value/risk at decision dates only, 10,000 policies | assets + portfolio <= 5 s on one thread; liabilities reported separately; <= 1 GB |
| W2 | Risk snapshot at one date | 10,000 instruments x (base + 5 key rates + spread + FX) | <= 25 ms |
| W3 | BEL at t0 (SBA) | 9 paths x funding solve, 5,000 active instruments, 600 months | <= 10 s; <= 1 GB |
| W4 | Stochastic outer run | 100 scenarios, W1 size | <= 15 min on 4 workers; <= 4 GB |
| W5 | Future EBS | BEL + RM + BSCR at 30 annual points on 100 scenarios | method and budget set by X-COST |
| W6 | ABS | 10,000 loans, 360 months, 2-5 tranches, 30 valuation dates | <= 1 s per valuation date |

### 2.1 Scale: what is known, and what is not

Brute-force W5 is `100 scenarios x 30 points x 9 paths x trials x ~480 months`:

| Quantity | Optimistic | Pessimistic | Source |
|---|---|---|---|
| inner month, 5,000 active bonds | 0.1 ms | 0.9 ms | prior prototypes (run-off vs scaled to an active book); **to be measured** |
| trials per path | 2 (homogeneous strategy) | 40 (bisection, prior V6) | to be measured in X-SBA |
| asset side, one thread | ~0.7 h | ~130 h | product of the above |
| liability valuation per policy | 0.15 ms | 0.24 ms | dv01 baseline, depends on remaining months; **to be re-measured here** |
| liability side, 27,000 book projections, 1,050 / 10,000 policies | 1.2 h / 11 h | 1.9 h / 18 h | product |
| BSCR at each point, projected capital in the risk margin | x (1 + number of stressed BELs) | — | R1 |

Conclusion: **future EBS by full nesting is out of reach on both sides** unless trials per path
fall to ~2 *and* liabilities are reused or compressed; BSCR stresses multiply whatever remains.
A proxy for BEL/RM/BSCR at `(s, v)`, fitted on a pilot of fully nested points, is therefore a
primary option (C17), and the nested machinery must at least be fast and bounded at **one**
point (W3), because the pilot needs it.

## 3. Hypotheses

| ID | Hypothesis | Experiment | Decision it drives / threshold |
|---|---|---|---|
| H1 | Per-instrument scalar Cells through compiled collect cost little enough to be the pass-1 representation for standard assets | X-UNIT | C1: adopt for a family if pass 1 for W1 is <= 1 s on one thread (20% of the W1 budget); otherwise batch kernel |
| H2 | The instrument-major pass 1 + matrix-driven portfolio beats per-month array Cells in time and peak RSS | X-UNIT, X-SKEL | C1/C5: both measured at W1 size |
| H3 | The Python boundary between compiled Cells and kernels is < 5% of a W3 inner trial | X-COST | C3: if true, the typed external interface is deferred |
| H4 | Compiling the portfolio Cell layer changes inner-trial time by < 1.3x versus export when kernels are native | X-SKEL | whether the asset-side Cell layer needs typed records/arrays at all |
| H5 | For a certified strategy, feasibility is monotone in funding and bisection returns a `b` within `tol` of the least feasible grid point on linear, kinked and lot-size cases | X-SBA | C13, C18 |
| H6 | For a positively homogeneous strategy the requirement is found in <= 3 trials | X-SBA | C18; W3 and W5 budgets |
| H7 | With plain collect, one-element-domain trials and explicit clears, peak RSS of a W3-shaped run is bounded by shared path data + one trial, independent of the number of trials | X-SBA | C4: if false, scopes on items are built (P-SCOPE) |
| H8 | On this machine, compiled collect scales >= 2.5x from 1 to 4 workers on 3.14t for dv01 and for an asset pass 1 | X-COST | C11; W4 |
| H9 | Full nesting for W5 exceeds any acceptable budget even at measured best-case unit costs | X-COST | C17: proxy track starts in wave 2 |
| H10 | The skeleton meets W1 scaled down with accounting identities exact and the time split published | X-SKEL | M1 gate |
| H11 | Scalar loan Cells through collect are within 3x of vector Cells for 10,000 heterogeneous loans | X-ABS | C6 |
| H12 | The annual decision (evaluate a candidate pool of 10,000, assemble, solve, select a subset of <= 100) fits in 2 s of the W1 budget per run, and unselected candidates leave nothing retained | X-OPT | C8 |
| H13 | Legs + packages reproduce QuantLib IRS / FX forward / XCCY values to 1e-10 per unit, with CSA discounting | X-DERIV | C9, C15 |
| H14 | A proxy fitted on <= 5% of points reproduces nested BEL at held-out points within 0.5% | X-PROXY | C17 |

| H15 | One solver interface serves both the funding case (few expensive roots, residual = a portfolio run-off) and premium calibration (thousands of cheap roots per model point, group and book-level residuals), runs live / exported / compiled, and releases its iterates | X-SBA, X-PREM | C13: if the cases pull apart, two entry points over one core |

## 4. Choices, alternatives and deciding evidence

| # | Choice | Alternatives | Decided by | Due |
|---|---|---|---|---|
| C1 | Pass-1 representation | batch kernel; scalar Cells via collect; per-month array Cells; by family | X-UNIT | M0 |
| C2 | Kernel form | typed records + functions; engine objects | X-UNIT, X-COST | M0 |
| C3 | Kernel reach | Python calls; typed cimport | X-COST | M0 |
| C4 | Scope lifetimes | collect + clears; scopes on items; fold; process per scenario | X-SBA, X-SKEL | M0 |
| C5 | Recursion state | retain and release with scope; checkpoints; window | X-SKEL | M0 |
| C6 | Loans | scalar via collect; vector Cells | X-ABS | M5 |
| C7 | Evolving universe — **required by the owner**: instruments are created over time and mature. The choice is only how | run-time cohorts per creation date; pre-enumerated candidates where terms are path-determined; reinvestment buckets | X-SKEL (cohorts created at run time, dead-row cost), X-OPT | M1/M4 |
| C8 | Rebalancing. The optimiser is offered more candidates than it buys; only the selected subset becomes the new cohort | LP on units (sparse by construction); MILP or round-and-repair for cardinality, lot sizes, minimum tickets; QP; rules | X-OPT (candidate pool 10x-100x the purchases; cost of evaluating unselected candidates) | M4 |
| C9 | Derivatives | legs + packages; dedicated books | X-DERIV | M3 |
| C10 | Collateral | cash VM per netting set; none | X-DERIV | M4 |
| C11 | Scenario dimension | ItemSpace + parallel collect; array axis | X-COST, X-SKEL | M1 |
| C12 | Packaging | wheel + templates; sources per model | P-EXT or D-note | M2 |
| C13 | Solver | generic function; modelx construct | X-SBA and X-PREM, reconciled | M0 |
| C14 | Liability coupling | one-way; two-way | R1, X-SBA | M6a |
| C15 | Dates | exact dates + monthly steps; integer months | X-DERIV | M3 |
| C16 | Accounting basis | market value; + amortised cost | R1 | M6a |
| C17 | Future EBS | proxy on nested pilot; full nesting | X-COST, X-PROXY | M0 / M6c |
| C18 | SBA inner strategy | certified; homogeneous; general | R1, X-SBA | M6a |

## 5. Work packages

### Wave 1 — evidence on the unmodified baseline (gate M0)

* **X-COST — calibration and cost model.** Re-measure dv01 (direct, collect, 1/2/4 workers) on
  this machine under 3.13 and 3.14t. Micro-benchmarks: µs per policy-month, per bond flow in a
  batch kernel on an active book, per collect item, per Python call from a compiled Cell into a
  Cython extension (function, method, record attribute, memoryview hand-off). A parametric cost
  model (a script, not prose) for W1-W5 with regulatory multipliers left as parameters. H3, H8, H9.
* **X-UNIT — pass-1 representation.** Fixed-rate bonds, sustained book, 100 / 5,000 / 20,000
  instruments, 600 months: receipts matrix, values and 14-shock risk at 50 dates, computed by
  (a) batch kernel (Python-authored Cython), (b) scalar `Bond[i]` Space through compiled
  collect, (c) per-month array Cells; live / exported / compiled; 1 and 4 workers; RSS. H1, H2.
* **X-SBA — t0 funding slice and solver.** On the baseline: prescribed paths, a simple bond
  book, synthetic liability flows, an inner portfolio run-off as a disposable collect item, the
  no-borrowing predicate, certified and homogeneous strategies, `solverlib`; trials per path,
  time per trial, retained objects and RSS; plus premium calibration on an existing lifelib
  SEC model through `collect(args)`. H5, H6, H7.
* **X-PREM — solver interface checked on premium calibration** (requested by the owner as a
  separate check, so the interface is not shaped only by the funding case). On a real lifelib
  premium-paying model: one root per model point (thousands of cheap, independent roots, affine
  and non-affine, margin and IRR targets), one root per rating cell (residual summed over a
  group), one book-level root; where the unknown lives (Space parameter, input Reference, Cells
  parameter, affine shortcut) and what each leaves cached; which call shapes survive
  compilation (a Cell containing a lambda is not compiled natively); whether a per-point solve
  can sit inside a collect item. H15. The solver interface (C13) is decided only after X-SBA and
  X-PREM are reconciled.
* **X-SKEL — walking skeleton.** One model on the baseline: `Scenarios` (deterministic + one
  G2++ path), `Market`, `Assets` (fixed bonds, simplest pass 1), `Portfolio` recursion with
  identity Cells, `Liabilities` adapted from `dv01_sec`, annual key-rate rule rebalance with
  reinvestment candidates. Live / exported / compiled, W1 scaled, time split, RSS. H4, H10.
* **R1 — Bermuda EBS requirements** from primary sources: SBA mechanics, eligible assets,
  reinvestment and disinvestment, default/downgrade and transaction costs, lapse and expense
  treatment, fungibility, the standard approach, risk margin, BSCR modules that touch assets,
  recent changes; each statement tagged *verified (source, paragraph)* or *unverified*; and
  what each rule requires of the calculation graph.

### Wave 2 — conditional on wave 1

* **P-SCOPE** (if H7 fails or C6 needs it): collect/evaluate on Spaces inside items, domains
  that depend on arguments, inherited declarations, scope-owned shared caches; modelx + compiler.
* **P-EXT** (if H3 fails): generic typed external interface in modelx-cython.
* **X-DERIV**: floaters, swap and FX legs, packages, CSA discounting, fixings; QuantLib oracle;
  collateral account. H13.
* **X-PROXY** (if H9 holds): proxy BEL at `(s, v)` on a pilot of nested points. H14.
* **X-SCEN**: `ScenarioSet` schema, G2++ adapter, basis and spread treatment, conditional and
  prescribed derived sets, credit cost inputs.

### Wave 3

* **X-ABS** loans and waterfall (H11); **X-OPT** mandate optimiser on tradable units, sustained
  book (H12); **X-BEL** SBA on a mixed portfolio with real liabilities; **X-RM** risk margin and
  BSCR method; **X-EBS** future points with the method chosen in C17.

## 6. Milestones

| Milestone | Outcome | Exit gate (measurable) |
|---|---|---|
| **M0 Evidence on the baseline** | D-records for C1-C5, C13, C17; R1; architecture v1.0 | H1-H9 each have a measured answer reproduced by the orchestrator; R1 lists every rule the design uses with its tag |
| **M1 Walking skeleton hardened** | bonds + MYGA liabilities + annual rule rebalance, three runtimes | identities exact to 1e-9 of balance; trade replay test; W1 at full size within budget or the overrun explained by a measured split; RSS within budget |
| **M2 Platform (only measured gaps)** | at most P-SCOPE and P-EXT, each a separate branch with tests and docs | upstream test suites green; no finance semantics; API reviewed by the owner before merge |
| **M3 Market, scenarios, instruments v1** | scenariolib schema + adapters; floaters; swap/FX legs; multi-currency accounts; shocks | H13; no-look-ahead test; W2 |
| **M4 Management actions** | mandate optimiser, packages, overlays, cash VM collateral | H12; replay of every plan; W1 with LP |
| **M5 ABS** | loan Cells, waterfall, conditional valuation, in-portfolio | H11; W6 |
| **M6a BEL at t0** | SBA on mixed assets with real liabilities | every rule used is *verified* in R1; W3 |
| **M6b Risk margin and BSCR** | method note + implementation at t0 | reconciles to a hand calculation on a toy book |
| **M6c Future points** | chosen method (proxy or nesting) on W5 | H14 or measured nested budget |
| **M7 Library release** | lifelib `alm` library, docs, tests, premium-calibration example | lifelib conventions; CI green |

Critical path: R1 -> SBA predicate and strategy class (C18) -> X-SBA -> scope mechanism (C4) ->
W5 method (C17). Second chain: scenario data model -> legs and packages -> collateral.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Platform patches diverge from what upstream accepts | build only measured gaps; small, generic, separately tested; owner reviews the API |
| Run-off benchmarks flatter kernels | sustained books; active counts reported |
| Regulatory method wrong in detail | R1 before M6a; tags; no regulatory claim without a source |
| Future EBS infeasible | proxy track from wave 2; W3 fast at one point for the pilot |
| Shared 4-core machine distorts timings | protocol; orchestrator re-runs headline numbers alone |
| Retention needs a new modelx invariant | prefer scope release over eviction; decide from measured RSS |

## 8. Upstream asset library (added 2026-12-01)

fumitoh has started `lifelib-dev/lifelib-assets` (`BondPortfolio`: fixed-rate and zero-coupon
bonds, QuantLib-faithful conventions, every formula a Cell, bit-exact against a pure-Python
QuantLib port; its own figure is ~21 µs per bond valuation compiled) with a companion
modelx-cython branch, and `lifelib-dev/lifelib-economic` for scenarios. **X-UPSTREAM** measures
it on this machine, compares it like for like with a batch kernel on its own prepared cash
flows, checks it against our use cases, and recommends where to align and where to deviate.
Decision record `D-UPSTREAM` is due with M0; the default is to align unless evidence says otherwise.

## 9. Wave 1 outcome and wave 2 (added 2026-12-01)

Wave 1 is complete: six experiments and R1, each re-run by the orchestrator alone on the idle
machine. Results, decisions and the platform defect list are in
[`decisions/D-M0-wave1.md`](decisions/D-M0-wave1.md) and
[`decisions/D-UPSTREAM-lifelib-assets.md`](decisions/D-UPSTREAM-lifelib-assets.md).
M0's gate is met except for the owner's confirmation of the decisions and of the budgets.

Lessons for how the work is run: experiments that report timings must not share a machine
(wave 1 ran at load 8 on 4 cores until a lock was added); every experiment ships a `rerun.sh`
and the orchestrator's quiet re-run is the number of record.

### Wave 2 work packages

| ID | Package | Why now (evidence) | Timing-sensitive |
|---|---|---|---|
| **P-FIX** | Fix the small platform defects 1-6 and 9-10 of D-M0 in modelx / modelx-cython, each with a regression test; investigate 11 | each blocked or silently corrupted an experiment; two were hit twice | no |
| **P-SCOPE** | Design note, then prototype: results owned by a private collect item and released with it; collect over a domain passed as an argument (possibly empty); per-key release; declaration copied and inherited | D4: four experiments hit the same limits | no (design), yes (overhead) |
| **X-MKT** | `scenariolib` schema and a vector `MarketContext`; G2++ adapter; prescribed SBA paths from the curve at a date; key-rate, spread and FX shocks; multi-curve roles | X-SKEL: building curves from scalar Cells is the largest asset-side cost (~1/3 of W1); R1: path construction | partly |
| **X-LIAB** | Cut the cost of liability sensitivities at decision dates (key-rate count, discount-only where flows do not react, compression, reuse across trials and stresses) | D-M0: ~590 s per scenario for 10,000 policies; 85% of nested workloads | yes |
| **X-DERIV** | Floaters, swap and FX legs as legs + packages on BondPortfolio-style prepared flows; CSA discounting; fixings; collateral account; QuantLib / pureql oracle | H13; D-UPSTREAM alignment | partly |
| **X-PROXY** | Proxy for BEL / capital at future points on a pilot of nested points | D17 | yes |
| **X-ABS**, **X-OPT** | as planned (wave 3 unless capacity allows) | H11, H12 | yes |

Order: P-FIX and P-SCOPE (design) first, in parallel, since nothing in them depends on
timings; X-MKT next because X-DERIV and X-PROXY build on it; X-LIAB in parallel with X-MKT.
Timing-sensitive packages run one at a time on this machine or in separate sessions.

### Questions for the owner

1. Budgets in §2, and the acceptable run time for future EBS (the cost model used 24 h on 4 workers as a placeholder).
2. Confirm D-UPSTREAM (align on contracts, conventions and tests; deviate on the valuation engine) and whether to open the conversation with fumitoh now.
3. Separate cloud sessions for timing-heavy experiments, or one at a time here.
4. How many key rates the liability side really needs at each decision date (13 curves is the largest single cost).
5. R1's eight open regulatory questions (R1 §11), in particular whether proportional scaling of the portfolio is an accepted way to assign opening assets.

### Owner's answers, 2026-12-01

Alignment with lifelib-assets is required and the discussion with fumitoh starts now; agents
may work in separate cloud sessions; five key-rate shocks; proportional scaling for SBA opening
assets. Recorded in `decisions/D-M0-wave1.md`. Budgets (§2) and the acceptable future-EBS run
time are still open.

## 10. The end product is a proposal for fumitoh (owner's direction, 2026-12-01)

* The **whole architecture** is what will be proposed to fumitoh, after the research work is
  finished; the owner and the orchestrator will write the proposal together then.
* The proposal is structured around **asset, derivative, cash and portfolio interactions**:
  instruments and their unit economics, the market they are valued on, cash and collateral
  accounts, portfolio state, actions and the evolving universe, and how liabilities connect.
* **Bermuda EBS (BEL, risk margin, capital) is a use case that the architecture must serve,
  not the organising principle** of the proposal. Regulatory material stays in its own layer
  and its own documents.
* `upstream/DISCUSSION-lifelib-assets.md` is an input to that proposal. **Nothing is sent to
  fumitoh until the proposal is written and the owner approves it.**

Consequences for the remaining work: every experiment report separates what is generic to the
asset / derivative / cash / portfolio core from what is specific to a regulatory use; the
architecture document is reorganised at the end so that the core stands on its own, with the
solver, scopes and the regulatory layer as consumers of it.

## 11. Wave 3 (started 2026-12-02)

Wave 2 so far: P-FIX merged; X-DERIV and X-MKT reviewed and merged; P-SCOPE designed and
prototyped (direction accepted by the owner, independent code review in progress, compiler
side not built); X-LIAB still running. Decisions and the owner's answers are in
`decisions/D-M0-wave1.md`.

Wave 3 follows the owner's direction (§10) that the proposal is about asset, derivative, cash
and portfolio interactions:

| ID | Package | Where | Purpose |
|---|---|---|---|
| **X-INT** | Integrate market, leg kernels, cohorts, packages, collateral, portfolio and liabilities into one package set and one model | separate session | find what does not fit together; produce the block interfaces as built — the evidence that the proposal works as one thing |
| **X-OPT** | Mandate optimiser and portfolio actions on tradable units, with candidate pools larger than purchases | separate session | C7, C8, H12 |
| **X-ABS** | Loans and waterfall in Cells; an ABS tranche joining the standard asset machinery | separate session | C6, H11, W6; the generic interface for any Cell-modelled asset |
| **R-SCOPE** | Independent adversarial review of the P-SCOPE prototype, including the compiler hazard | this session | merge gate for P-SCOPE |

After wave 3: compiler support for scoped calls (if the review passes); X-PROXY and the
regulatory layer on top of the integrated core; then the architecture document is reorganised
around the core and the proposal for fumitoh is written with the owner.

### Owner's direction on regulatory frameworks, 2026-12-02

EBS stays the primary example, but it is one framework among several (VM-22, Solvency II —
lifelib has an older `solvency2` library). Other frameworks will be separate model builds; one
model need not support all of them. Requirement: the asset, derivative and portfolio components
are modular so that such builds are assembled from them. Recorded in `ARCHITECTURE.md` §4.6a
(framework-neutral interface between the core and a regulatory layer). Added work: X-INT
reports its interfaces in framework-neutral terms; a later research note (R2) sets out what
VM-22 and Solvency II would need from that interface, as a test of its neutrality, before any
second framework is built.

## 12. Milestone "Core v1" (started 2026-12-02; sequencing superseded by §13)

All experiments of waves 1-4 are reviewed and merged; the reviewed modelx changes (release of
a child item, parent reference, nested collect) are merged into the modelx working branch.
The next milestone turns the integrated prototype (`experiments/x-int`) into a coherent core
that implements every decision in `decisions/D-M0-wave1.md` and can carry a regulatory layer.

Staging location: `devnotes/alm/core/` (`almcore/` packages, `model/`, `tests/`,
`INTERFACES.md`). It moves to its final place when the proposal to fumitoh is agreed.

| Work package | Content | Where |
|---|---|---|
| **CORE-1** | A projection is a parameterised Space started from any node with the opening portfolio and the strategy passed in; runs aggregate across scenarios through collect; names on books resolved when a book is attached to a scenario set; margin buffer from named combined stresses; spread grading as the default forward view; `Market[s, v, shock]`; both valuation modes (everything monthly, or selective); haircuts on receipts and sale proceeds and eligibility / limit hooks as generic mechanisms; cohort merging; the decision as a child Space with cached pool, value and risk, released after use; liability compression as an option; strategy returns a trade plan through one interface (rule and optimiser behind it); compiled; W1 at full size | separate session |
| **ABS-2** | Loan library: a generic amortisation engine taking prepayment and default rates as inputs, the standard behavioural formulas kept in the library with coefficients passed in, user-supplied rates as the alternative; waterfall, triggers, state hand-off and valuation in Cells; tranches as rows of `Assets`; shocks inside the kernel loop; no residual tranche | separate session |
| **X-OPT3** | Optimisation-layer alternatives and the cost of an own layer, up to 10,000 candidates | separate session (running) |
| **FW-1** (after CORE-1) | The Bermuda funding solve rebuilt as a framework layer on the core through the five framework-neutral calls, with child Spaces and release of finished trials | after CORE-1 |

Exit gate: every decision in the decision record is implemented or explicitly deferred with a
reason; identities, replay, oracle parity and live == exported == compiled hold; the five
framework-neutral calls are offered by the core; W1 measured at full size with the time split;
the orchestrator has re-run the tests and headline numbers.

## 13. Revised plan to a complete prototype (2026-12-02, supersedes the sequencing in §12)

### 13.1 What "complete prototype" means

One modelx model, compiled, in which the building blocks interact and are checked:

1. market scenarios and contexts (rates per currency, FX, basis, spreads; shocks);
2. assets and derivatives as legs (fixed and floating bonds, IRS, FX forwards and swaps,
   cross-currency swaps), valued and risk-measured by the leg kernel;
3. ABS with loan-level modelling, entering the portfolio as tranche rows;
4. cash, collateral and the portfolio recursion with an evolving universe of cohorts;
5. strategies behind one interface: the rule, the optimiser (mandate), or a mix per decision;
6. liabilities from a lifelib product model, with key-rate sensitivities;
7. one regulatory layer built outside the core (Bermuda EBS: BEL by funding solve over the
   nine paths, then risk margin and capital at future points) and premium calibration with
   the solver;
8. documentation, a worked end-to-end example, and the proposal for fumitoh organised around
   asset, derivative, cash and portfolio interactions.

### 13.2 Where we are

| Block | State | Evidence |
|---|---|---|
| Market, scenarios, shocks | built, reviewed, merged | X-MKT, X-INT; QuantLib parity |
| Leg kernel (bonds, floaters, derivatives) | built, reviewed, merged | X-DERIV; 4.5 ns per flow-view measured against loans |
| Optimiser layer `almopt`, three inner-loop strategies, exact / fast | built, reviewed, merged | X-OPT4 |
| Solver (`root`, `least_feasible`, affine), premium calibration check | built, reviewed, merged | X-PREM, solverlib |
| modelx: child release, nested collect, parent reference | built, independently reviewed, merged on the working branch | p-child |
| ABS loan kernel, waterfall, per-loan output | merged; exact optimisations merged; sharing between loans reported, not yet re-run; project-once in progress | ABS-2 |
| Core v1 (portfolio, collateral, cohorts, strategies, liabilities, aggregation) | built, **accepted and merged 2026-12-03** at 62db253 after eight independent checks and the orchestrator's rebuild (large-benchmark trading rows and input fingerprint identical on two machines; exported = compiled). Follow-up batch of minors open on the CORE-1 branch | `reviews/REVIEW-core1-eighth.txt`, `reviews/quiet-rerun/core1-62db253.txt`, `decisions/D-M0-wave1.md` |
| ABS on the core's market context; tranche valuation by the leg kernel | not started | — |
| Regulatory layer on the core (funding solve; risk margin and capital at future points) | not started (earlier prototypes X-SBA, X-LEVELS are scratch) | — |
| Compiler: declared ranges, spec validation, generated-code size, compiled workers | partly known gaps, not started | CORE-1 repro scripts |
| Second framework, documentation, proposal | not started | — |

### 13.3 Lessons that change how the rest is run

* **Identities and a replay that share inputs with the model do not catch accounting
  errors.** From now on every work package that touches accounting is merged only after (a) an
  independent adversarial review by a separate agent, (b) the orchestrator's re-run, and
  (c) each fix shown by a test that fails on the previous commit.
* **Estimates are not measurements.** Comparisons across components are measured like for
  like in one process before they are reported as fact (the bond / loan estimate was off 5x).
* **Trace on a designed small sample; ranges declared at compilation** (owner's direction).
  Compile time and compiler memory are part of every exit gate.
* **One large compile at a time on the review machine**; child sessions build on their own
  machines.
* A session that receives a late scope change may already have built the old scope: scope
  changes are sent with priority and acknowledged before work continues.

### 13.4 Milestones

Each milestone has a hypothesis that can fail, the work packages, and an exit gate. A and B
run now; C and D start when A is accepted; E needs C and D; F and G close.

**A. Core v1 accepted** (done 2026-12-03, merged at 62db253; minors from the eighth check follow)
* Hypothesis: the level layout `Path → Run → Decision` with released children carries the
  corrected accounting without loss of speed (W1 compiled stays within 10% of 11.3 s).
* Work: review findings 1-9 fixed with failing-before tests; the replay recomputes margin
  and collateral from leg values; one cash-floor definition; per-path state released with
  the path; supplied rows carry expected receipts as of each node; the rule made
  currency-neutral; X-OPT4's `almopt` adopted as the only mandate package; designed trace
  sample and declared ranges.
* Gate: second adversarial review finds no blocker or major; orchestrator re-run including
  live == exported == compiled on the full horizon from the small-sample build; memory flat
  in the number of paths; trace and compile time reported.

**B. ABS kernel closed out** (in progress, ABS-2 session)
* Hypothesis: with exact sharing between loans and project-once for view-independent flows,
  a valuation date for 10,000 loans costs ≤ 0.2 s on one thread and stays bit-equal.
* Work: sharing (reported: 0.42 → 0.15 s), project-once, final report.
* Gate: orchestrator rebuild and re-run; oracle parity; unrounded-coupon pool not slower.

**C. ABS on the core** (ABS-3, new session, after A; depends on B)
* Hypothesis: ABS tranches can be held, bought as candidates, valued and hedged in the core
  through the supplied-rows contract alone, with no ABS-specific code in the portfolio.
* Work: the ABS model reads the core's market context and shocks (its own rate model is
  dropped); tranche flows valued by the leg kernel; expected receipts and value as of each
  node (no look-ahead with rate-dependent prepayment); tranches as opening holdings and as
  candidates for both strategies; a swap hedging a tranche shows offsetting key-rate risk;
  reserved route for balance-linked swaps documented, not built.
* Gate: no-look-ahead test on a path-dependent pool; identities and independent replay with
  ABS in the book; W1 with 10% of assets in ABS, time split reported.

**D. Regulatory layer 1 and premium calibration** (after A; two packages)
* FW-1, funding solve: BEL as the largest required opening assets over the nine prescribed
  paths, each solved separately with `least_feasible`, trials as released child Spaces, the
  three inner-loop strategies selectable. Hypothesis: nine paths at W1 size solve in under
  two minutes on four workers with the rule in the inner loop, and the result is independent
  of the trial order (no state leaks between trials). Built only through the five
  framework-neutral calls; nothing Bermuda-specific enters the core.
* FW-2, future points: BEL, risk margin and capital at future nodes. Hypothesis to test
  first, cheaply: a nested funding solve at each future node is affordable for annual nodes
  on the outer path once trials reuse path-level market and liability caches; if not, a
  proxy (X-PROXY) is specified. The owner decides between them on the measured cost.
* PREM-1: premium calibration on the core with `root` (pricing target as a function of the
  premium), the case checked separately in X-PREM.
* Gate: the BEL of a book with known answer (cash-flow-matched, no reinvestment risk) is
  reproduced; monotonicity and status reporting of the solver exercised; adversarial review.

**E. Platform items the prototype needs** (PLAT-1, modelx-cython and modelx; starts when
CORE-1 delivers its reproducers; parallel to C and D)
* Declared ranges with a clear error when a run leaves them; an error for a spec entry
  naming an unknown Space; generated-code size and compile memory (0.9M lines for a small
  model); compiled models on free-threaded workers (today parallel runs use the exported
  model); helper inlining across modules (ABS found ~10%); derived Spaces inheriting child
  Spaces (removes the `derive_run` workaround).
* Hypothesis: W1 compiles from a small sample in under five minutes and under 4 GB, and
  compiled workers scale at least as well as exported ones (2.4x on four).
* Gate: reproducers pass; modelx and modelx-cython test suites pass; independent review.
  These become upstream pull requests only when the owner asks.

**F. Neutrality check and end-to-end run** (after C, D, E)
* A second framework as a thin layer on the same five calls, with no change to the core:
  research note R2 on what VM-22 and Solvency II need from them, then one small
  implemented example (proposed: Solvency II best estimate plus interest-rate stress SCR).
* End-to-end reference run: liabilities, bonds, derivatives and ABS; rule and optimiser;
  nine-path BEL; future-point capital; scenarios on workers. Time and memory table by block.
* Final independent review of the whole prototype.

**G. Documentation and the proposal** (with the owner)
* Architecture rewritten around asset, derivative, cash and portfolio interactions (the
  framework material becomes an example); user guide with the worked example; where each
  part would live in lifelib; what is proposed to align with lifelib-assets and where and
  why it deviates. Nothing is sent to fumitoh until the owner approves the text.

### 13.5 Order and dependencies

```
now:      A (core fixes) ───────────────┐          B (ABS kernel) ──┐
then:     D (FW-1 → FW-2, PREM-1) ◄─────┤   C (ABS on core) ◄───────┤   E (platform) starts on A's reproducers
then:     F (second framework, end-to-end run, final review) ◄── C, D, E
last:     G (documentation, proposal with the owner)
```

### 13.6 Risks

| Risk | Mitigation |
|---|---|
| Further accounting errors surface late | adversarial review and independent replay at every gate; books with known answers in D |
| Compile size and time grow with the model | E; small trace sample; model layout reviewed for generated size |
| Liabilities dominate run time at scale | compression option exists; liability closes on demand is a later item |
| Future-point capital too expensive nested | measured first in FW-2; proxy as the fallback |
| Thread scaling stays near 2.4x on four | compiled workers in E; per-path state owned by the path (A) |
| Review throughput (one review machine, hour-long rebuilds) | one rebuild per session report where possible; sessions build on their own machines |

### 13.7 Decisions needed from the owner

1. Is capital at future points (FW-2) inside the prototype, or is BEL by funding solve plus a
   measured cost of the nested approach enough for the proposal?
2. Second framework example in F: Solvency II (proposed), VM-22, or a research note only.
3. Buffer policy between decisions (margin calls may draw on the stress buffer, liability
   payments may not): confirm or change.
4. End-to-end run size and target time (proposed: W1 size, 10% ABS, nine paths, four
   workers; no fixed budget, report the split).
5. Whether the tabulated prepayment option (about 2e-7 error, further ~1.5x) is wanted.

### 13.8 Owner's decisions on §13.7 (2026-12-02)

1. **No capital at future points in the prototype** (simplicity). FW-2 is dropped from
   milestone D; the regulatory layer is BEL by funding solve over the nine paths, plus
   premium calibration. X-PROXY stays out.
2. **Second framework: a small Solvency II example** (best estimate plus interest-rate
   stress) in milestone F.
3. Buffer policy between decisions: explanation requested; open.
4. **End-to-end run agreed**: reference size, 10% of assets in ABS, nine paths, four
   workers; no fixed budget, the split is reported.
5. Tabulated prepayment option: explanation requested; open (orchestrator's recommendation:
   leave it out — sharing between loans already removes most of what it would save).

Owner, 2026-12-02 (later): item 3 — **buffer policy B**: the buffer set at a decision is
ordinary cash between decisions (margin calls and liability payments) and is rebuilt at the
next decision; the reserved-for-margin and no-buffer variants stay as settings. New
requirement for milestone A: **simple monthly reinvestment with a target cash allocation,
using the SAA from the optimisation step** — the optimiser decision stores the post-trade
allocation by bucket and the cash target; in other months cash above target is invested in
SAA proportions from a small monthly candidate pool, cash below the floor is raised by the
funding rule. Assigned to CORE-1. Item 5 (tabulated prepayment): not answered; left out.

Owner, 2026-12-02 (later still): **the cash buffer is sized as the net expected asset and
liability cash flows plus derivatives margin over the following 12 months** (expectations as
of the node; horizon a parameter). It replaces the stress-based sizing as the default (kept
as a setting / add-on) and is the target cash allocation of the monthly reinvestment rule,
recomputed on a rolling window (orchestrator's reading; a 'peak cumulative outflow' variant
is a setting). Assigned to CORE-1.

Owner's correction, 2026-12-02: the derivatives-margin part of the buffer is the **shocked**
impact (the margin call under the named stresses), not the expected margin. Buffer = net
expected liability payments less asset receipts over 12 months (derivative settlements
included as cash flows), floored at zero, **plus** the stressed margin call. Sent to CORE-1.

Owner's refinement, 2026-12-02: **cash flows and margin movements offset**, and the margin
already settled at the decision date does not count — only **how the margin changes over
time and under stress**. Buffer(v) = max(0, −[Σ over 12 months of expected receipts less
liability payments (derivative settlements included) + (stressed derivative value at the
horizon on the forward view − value today)]), worst over the named stresses and the
unstressed case; 'peak within the window' as a setting. One net number, floored once. Sent
to CORE-1 (replaces the two earlier formulations).

Owner's simplification, 2026-12-02: the derivative value is forecast **at month 12 only** (no
interim grid; the 'peak' variant is dropped), and a constant **operating cash of 2%** (of
asset value; parameter) is added. Final definition sent to CORE-1:
buffer(v) = 2% × assets(v) + max(0, −min over {unstressed, named stresses} of
[Σ 12 months of expected receipts less liability payments + stressed derivative value at
month 12 − derivative value today]).

Owner's final simplification of the buffer, 2026-12-02 (replaces the definitions above):
buffer(v) = 2% × assets(v) + max(0, −[12 months of expected **asset** receipts less
**liability** payments + the change in derivative value under an **instantaneous stress at
the reporting date**, worst named stress]). Derivative cash flows are not used; no forward
derivative valuation. Sent to CORE-1.

Owner's confirmations on the buffer, 2026-12-02 (amend the final definition above):
(i) the **2% operating cash is of the overall portfolio including cash** (total portfolio
value at v, not the positions' market value excluding cash); (ii) **derivative gains under
the stress contribute positively** — they offset a cash-flow shortfall; the stressed change
is not floored at zero. Hence
buffer(v) = 2% × portfolio(v) + max(0, −[12 months of expected asset receipts less liability
payments + the worst (most negative, possibly positive) change in derivative value under an
instantaneous named stress at v]). One floor only, on the bracket. Sent to CORE-1.

Owner, 2026-12-02: the sales **turnover cap does not apply to monthly reinvestment** of
received cash (kept as a setting). Agreed as proposed.

Owner, 2026-12-02: **"Use pulp syntax unless it has performance implications"** for the
mandate optimiser. The `A` placeholder and the other own constructs give way to PuLP's names
and idioms (`LpProblem`, `LpVariable.dicts`, `prob +=`, `lpSum`, `lpDot`, `value`, `.pi`);
extensions only where the literal PuLP form is an element-by-element loop that costs time,
each justified by a measurement; the engine (blocks, pricing, warm sessions, named duals) is
kept. Work package **X-OPT5** (session_019ikg7LnsaVMBkGK4qMvaxQ, branch
`claude/alm-xopt5-s3l80l`, directory `experiments/x-opt5/`); acceptance: total decision time
within 5% of the current surface, bit-equal plans, the same source text running under real
PuLP wherever the syntax is common. The core adopts the result after milestone A.

Owner on X-OPT5, 2026-12-03: (1) about 0.5 ms per decision accepted as the price of the PuLP
surface; (2) **PuLP 4's spelling** is the documented one (`prob.add_variable_dicts`, …);
classic spelling keeps working; (3) `Index` is renamed **`Table`**, the engine's `Model` and
`A` become private; (4) an infeasible mandate returns Infeasible with the relaxed plan left in
the variables. Sent to the X-OPT5 session.

Owner, 2026-12-03: **turnover cap at decisions is one-sided** — sales are capped at the
turnover limit; purchases are capped at the limit plus the cash held above the floor at the
decision (CORE-1's `turnover_basis='net'`, the default; 'traded' remains a setting).

Owner, 2026-12-03 (replaces the one-sided cap above): **turnover is the matched part of
simultaneous sales and purchases** — "20$ sales with 15$ purchases means $15 turnover", i.e.
turnover = min(sales, purchases), and that is what the cap limits. Net selling to raise cash
and net investing of cash are not turnover. **Derivatives carry a cost in the optimisation**
(a transaction cost in cash and a running usage charge in the objective, parameters), in
place of clipping purchased derivatives' stressed gains. Sent to CORE-1.

Owner, 2026-12-03 (final on turnover and trading costs; replaces the turnover entries above):
- **No turnover cap.** Trading is restrained by a **bid-offer penalty in the objective** on
  everything traded, in both directions, for bonds and derivatives alike ("all trading incurs
  penalty"); its level comes from the instruments' bid-offer, with a multiplier for
  sensitivity. Turnover (matched part, min(sales, purchases)) is reported, not capped; the
  decision stays one linear programme.
- **Derivative bid-offer is not a cash fee**: "It will result in margin posting and terms of
  derivative" — entry at off-mid terms, day-one value −cost, variation margin posted.
- No separate charge on derivative notional held.

Owner, 2026-12-03, on CORE-1 at b11b219: (1) bid-offer levels kept as proposed (GOV 2 bp;
AA/A/BBB 10/15/25 bp; FRN 15 bp; IRS 0.2 bp × DV01; FX forward 3 bp of notional; XCCY 0.5 bp
of notional per remaining year); (2) derivatives inside packages — investigated at the owner's
request: a package is a bond bought for cash plus a derivative whose dealer margin is in its
terms (asset-swap spread, forward points, basis), so packaged derivatives are treated as
standalone ones (off-mid terms, day-one value, margin; no cash fee); (3) "key rates are cheap
to match with rate swaps" — the rule closes key-rate gaps with swaps, not bond sales.

### 13.9 Status 2026-12-03

* A done: CORE-1 merged at 62db253 (record in `decisions/D-M0-wave1.md`). The CORE-1 session
  continues with the minor findings of the eighth check on its branch (one full cycle, then
  a rebuild here before merging).
* C started: session ABS-3, branch `claude/alm-abs3-s3l80l`, work in `devnotes/alm/abs3/`.
* D started: session FW-1 (funding solve and PREM-1), branch `claude/alm-fw1-s3l80l`, work in
  `devnotes/alm/core/frameworks/`. FW-2 stays dropped (§13.8).
* X-OPT5 (`almopt.pulp`): independent adversarial review started; adoption by the core only
  after it and after the CORE-1 follow-up batch.
* E (platform) not started: to be briefed from CORE-1's reproducers (`core/repro/`).
* Owner decisions pending, with the W1 table in D-M0-wave1.md: reinvestment target,
  reinvestment source, gains on newly bought derivatives in infeasible decisions.
* Owner's direction 2026-12-03: no fine-tuning of investment strategies; the prototype must be
  flexible enough to implement different ones (record in D-M0-wave1.md). Reinvestment
  defaults decided (source 'hybrid', target 'next_decision'); the other pending strategy
  questions are closed as settings. Added to F: a small user-written strategy implemented
  against the Strategy interface with no change to the core, as the test of flexibility.

### 13.10 Status 2026-12-03, evening

* **E started** on the owner's go-ahead ("Start compiler work"): PLAT-1, branch
  `claude/alm-plat1-s3l80l` in modelx-cython (and modelx). Order: build cost (code per Cell,
  one class for identical Spaces, unreachable Cells, parallel and incremental builds, trace);
  compile small / run large with bound inputs and range errors; exported stale Reference;
  compiled models on free-threaded workers; derived Spaces inheriting children; helper inlining.
  Target: W1 compiles in under 5 minutes and 4 GB.
* **Owner's decisions for D**: optimiser is the default inner strategy, rule allowed; no
  replayed-decision proxy; control 'scale' by default, 'cash' allowed; full D&D cost, no phase-in;
  speed-ups proceed except more workers.
* **FW-1 627ed12**: independent review fit with conditions; my rebuild reproduces the rule BEL
  631,476.9921 (75 trials). Major: `scenariolib.derived.shifted` leaves the cash rate unshifted
  on derived paths (core; sent to CORE-1 as C1). Speed-ups S1-S4 sent to CORE-1.
* **CORE-1 721f2d7** (ninth-check fixes): under review and rebuild.

### 13.11 Reassessment, 2026-12-03 night: integrate first

**What went wrong.** Since the core was merged at `62db253`, three sessions have each changed
the core on their own branches (core 11 commits ahead, Bermuda 21, ABS 17), and nothing has
been merged: every gate ended "fit with conditions" and I asked for another round instead of
merging and tracking the conditions. The owner has no single branch that runs end to end.

**Changes to how the rest is run.**
- A head is merged when no result-affecting defect is open. Minors go to a tracked list in the
  report; they do not cause another round.
- One gate per head (my rebuild + one independent review), not a numbered series.
- Only the core session changes the core. Other sessions' core changes are handed to it once.
- Work that does not serve the next milestone is deferred, not run in parallel.

**Milestone I — integrated prototype (next).** One branch, one command (`rerun.sh`):
1. builds the one compiled model from the small sample (target under 5 minutes, under 4 GB);
2. core tests, live = exported = compiled;
3. W1 projection (600 months, 5,000 instruments, 1,000 policies) with rule and LP strategies;
4. ABS tranches from loan-level deals held, sold and bought by the same strategies;
5. Bermuda SBA best estimate over nine paths, rule and LP inner strategy;
6. a short example script: a user-written strategy plugged in without touching the core;
7. a one-page results sheet: build time, trial time, BEL, known limitations, open minors.
Inputs: core head with MAJOR-1 + C1 + the Bermuda and ABS core changes; ABS-3 rebased;
FW-1 rebased with the nine-path W1 tables; compiler pinned at PLAT-1's f + d with corrections.

**Milestone II — speed.** Structural change of the monthly step (compiled array kernels over a
stacked book, direct kernel calls from compiled Cells). Targets: trial <= 1.5 s rule,
<= 3 s LP; nine paths on 4 workers under 2 minutes. Starts when the core head for I is
delivered; lands on the integrated branch with the same `rerun.sh` showing before / after.

**Milestone III — Solvency II example** (small; shows the regulatory layer is not Bermuda-shaped).

**Milestone IV — documentation and the proposal for fumitoh**, with the owner. Includes the
modelx changes (stale Reference in exported models; derived Spaces inheriting child Spaces).

**Deferred until after II** (PLAT-1): incremental builds beyond marking experimental, one class
for Actual / Valuation, pruning unreachable Cells, compiled models on free-threaded workers,
helper inlining. Dropped unless asked: `almopt.pulp` adoption in the core.

### 13.12 Milestone I delivered, 2026-12-04

Integrated branch at `f7f104a`; results and limitations in `RESULTS-M1.md`; one command
`rerun.sh`. Work stopped here on the owner's instruction. Milestones II-IV of §13.11 are not
started.
