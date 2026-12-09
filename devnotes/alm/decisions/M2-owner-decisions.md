# Milestone II: owner decisions

Written 2026-12-09. It restates decisions D1 to D10 of `../PLAN-M2.md` (section 5) as they stand
after the owner's decisions of 2026-12-09 (the last section of `../PLAN-M2.md`, including
"Further owner decisions, 2026-12-09") and the clarifications in `../NEEDS.md`. It adds the
decisions that the records since plan version 11 have raised (D11 to D15), and lists the
register rows recommended for the owner to confirm. Each entry gives:
- the options;
- the recommendation;
- what the decision blocks.

Where the owner agreed with a recommendation, the recommendation's words are the orchestrator's
and are quoted as the basis; the owner's own words are quoted as the owner's.

## Summary

| Decision | Subject | State |
|---|---|---|
| D1 | Single market source (#16, #17) | **Decided** 2026-12-09: one market layer that belongs to neither side. Not built (`M2-market-layer.md`) |
| D2 | Solve tolerance (#12) | **Decided** 2026-12-09: the owner agreed; the best-estimate funding solve runs to 1e-7 relative |
| D3 | What "clearly faster" means (#2) | **Decided**: measured on the kernel together with its call from the compiled model (27.8 against 487 ms); the kernel form is chosen |
| D4 | Scope of credit events and accounting (#28) | **Decided**, and confirmed: book value and realised gains built in this milestone; defaults and downgrades a written design for the next. Nothing is built natively yet |
| D5 | Reacting liabilities (#15) | Open. Recommendation: Milestone III, after the W9 spike |
| D6 | Adoption of each platform change (#19, #23) | Open. Recommendation: adopt the seven changes the workloads use, and the PLAT-1 changes the reference model depends on; keep PC1, PC2 and PC3 experimental |
| D7 | Concentration in simple rebalancing | Open; blocks nothing. Recommendation: keep current behaviour |
| D8 | Numerical contract (#29) | **Decided** 2026-12-09: the owner agreed; plain library order, results checked to a stated tolerance, Milestone I's order a test mode only. The tolerance per quantity is still to be stated (proposal 1e-10 relative) and the workloads re-run under it |
| D9 | Scope of "Bermuda under 1 s" | **Superseded** by direction 5q (performance is batches of valuations) |
| D10 | The outsider test | Open. Recommendation: a small outsider test in W10; user documentation in Milestone III |
| **D11** (new) | Default parallel mode: free-threaded threads or processes (#20) | Recommendation: processes by default; free-threaded threads supported and tested |
| **D12** (new) | Liabilities at forward dates, and nesting at scale | Recommendation: re-project in force at forward dates in Milestone III; measure full nesting before choosing a proxy |
| **D13** (new) | The reference batch and its target | **Answered** 2026-12-09: "No target, evaluate results". No pass mark is set; the reference batch is still to be defined |
| **D14** (new) | Accounting basis of book value: lot relief and FX basis (#28) | Recommendation: each lot at its own price under the existing sale logic; FX at purchase |
| **D15** (new) | Sequencing against the open platform question (`../NEEDS.md`, "What is open") | Recommendation: platform-independent work first |

**The owner's next calls**, in order of what they unblock:
1. D12: decides whether WL-B and WL-C are correct at forward dates.
2. D14: needed before the book-value build.
3. D11 and D6: decide what users install.
4. The register rows recommended for confirmation (last section), in particular #7, whose
   condition "no noticeable time" is not met.
5. D15: orders Milestone III.

D5, D7 and D10 can wait.

Record names such as `w15` mean `../experiments/m2/w15/RECORD.md`. **[M]** measured,
**[I]** inferred.

## Decided or superseded

### D1 Single market source (#16, #17): decided

- **Owner's words**: "align market source and definitions. Judge yourself which generic approach
  is best long term."
- **Choice made** (orchestrator, recorded in `../PLAN-M2.md`). One market layer:
  - scenario arrays;
  - one market object per scenario;
  - shocks defined once;
  - assets reading it through kernels, liabilities through thin Market Cells;
  - the DV01 ESG kept as one supplier of arrays and for its test.
- **Options that were weighed.** Asset market feeding DV01's Market Cells (S to M); DV01's ESG
  feeding the asset market (L); the neutral layer (chosen).
- **Still to do.** The design note is `M2-market-layer.md`. The build is seven pieces, each S or
  M; WL-C re-run with liabilities on stochastic paths is the last of them.
- **It blocks.** Linked runs on any path other than path 0, and any liability projection in WL-C.
  The two market sources differ by up to 16.5 % a month on G2++ path 1 [M, `n3`], so no linked
  run has been made off path 0; WL-C today carries captured liability flows and projects no
  liabilities at all.

### D2 Solve tolerance (#12): decided

- **Owner's answer** ("Further owner decisions, 2026-12-09"): "Agreed".
- **The recommendation agreed to** (orchestrator's words): the best-estimate funding solve runs to
  1e-7 relative. A warm start of the bracket is admissible under it, since exact bits are not
  required; that consequence was not itself put to the owner.
- **Evidence behind it.**
  - f10's rule (1 currency unit) is about 1.8e-6 relative at the base BEL (x ≈ 545,900) but
    1.1e-5 at the forward valuations at v = 120 (x ≈ 90,000 to 92,800) [I, from `w15`
    `summary.json`]. f10's answer is 9.4e-7 off the least feasible amount [M, `n2`].
  - A 1e-7 relative solve: 8 trials by secant [M, `n2`].
  - A warm start from the base: 91 → 76 trials over 11 valuations, x moves by up to 1.85e-6
    relative [M, `w15` §3]. A batch-time gain is not established: WL-A 3.50 s cold against
    3.53 s warm (5 runs each, load 1.57 to 1.69 and 1.24 to 1.30), no gain; WL-B 3.65 s cold
    (5 runs, load 1.76 to 1.81) against 3.30 s warm (3 runs, load 1.18 to 1.22), not like for
    like.
- **Consequence.** The workloads ran with f10's rule, cold, so the 1e-7 solve with warm start is
  to be adopted in the batch runner and the workloads re-run (`M2-remaining-work.md`, R4).

### D3 What "clearly faster" means (#2): decided

- **Owner's words**: "Kernel including integrated call to it from the model."
- **Result.**
  - Kernel 27.8 ms against Cells per instrument 487 ms per run at 5,000, 17.5x
    [M, `w6`].
  - On a whole single process it is 1.55x (1.190 against 1.848 s), which the plan's first
    proposal would have used.
- **Decision.** The kernel form holds per-instrument asset state. Formula-backed per-instrument
  Cells on request (48.2 ms) are the transparency route.
- **It unblocked.** Row #2. Still to build: K+ detail Cells on the base model
  (`M2-remaining-work.md`).

### D4 Credit events and accounting (#28): decided

- **Owner's words**: "Agreed with recommendation." Confirmed again ("Agreed") in "Further owner
  decisions, 2026-12-09".
- **The recommendation it answers** (put to the owner in the session on 2026-12-09, quoted in
  `../PLAN-M2.md`, last section): "Build book value and realised gains, because your stated
  objective includes earnings and because seasoned purchases are already in scope. Leave
  defaults and downgrades as a written design for the next milestone." It replaced the plan's
  earlier default (section 5: lot identity only, not built).
- **Decision.** Book value and realised gains are built in this milestone. Defaults and
  downgrades are a written design for the next milestone.
- **What exists.** Nothing is built natively. The kernel-held book carries lot identity (cohort
  ids, each row's origin, encumbrance) but **no purchase price**: a per-row purchase-price field
  must be added. The Python prototype kept lots at purchase price; the native book does not yet.
- **It blocks.** W4's accounting outputs. The build needs D14 (lot relief and FX basis)
  confirmed. Design and size are in `M2-remaining-work.md`.

### D8 Numerical contract (#29): decided

- **Owner's answer** ("Further owner decisions, 2026-12-09"): "Agreed with recommendation".
- **The recommendation agreed to** (orchestrator's words): the library defines its own plain
  summation order; results are checked to a stated tolerance; Milestone I's exact order is kept
  only as a test mode.
- **The owner's earlier clarification**, given as a platform-selection criterion: reproducing a
  past run means "to within a tolerance ... Exact bits are not the requirement" (`../NEEDS.md`).
- **Consequences.** The workloads were measured under Milestone I's order, so a re-run under the
  plain order is remaining work (`M2-remaining-work.md`, R4); and the tolerance per quantity is
  still to be stated.
- **Still to state: the tolerance per quantity.**
  - Proposal [I], for the owner to confirm: 1e-10 relative on balance-sheet quantities and
    accounting identities, and the solve tolerance (1e-7 relative, D2) on the best-estimate
    liability.
  - Basis: the plain order differs from Milestone I's by at most 2.3e-14 in value [M, `w1`], and
    by up to 1.7e-11 in the funding need [M, `w6`].
- **What it unblocks.** Prebuilt binaries on machines without NumPy's bundled OpenBLAS (the
  plain fallback exists, lifelib 9aa24b94). Bit-equality across worker counts under the plain
  order is expected but not measured: every parallel run was under Milestone I's order.

### D9 What "Bermuda under 1 s" includes: superseded

- Superseded by direction 5q: performance is batches of valuations, end to end.
- The figures that replace it are in `../experiments/m2/RUNTIME-BUDGET.md`. For example, a WL-A
  batch of 6 valuations at 5,000 takes 3.50 s [M, `w15` summary], and a base valuation about
  0.66 s once the book is held [I: 1.258 s less the book's 0.598 s, both M].

## Still open

### D5 Reacting liabilities (#15)

- **Question.** Whether liabilities that react to assets month by month (for example crediting
  linked to asset yield) are in Milestone III.
- **Options.**
  - Liability Spaces inside the asset package, with items kept alive.
  - A native per-month gather (c3, M).
  - A cross-package `.pxd` (M).
  - A compiled liability block stepped as a component (PC2, made: 0.83 to 0.85 µs per step call
    on a toy [M, `pc2`]).
- **Recommendation.** Milestone III. Run the W9 spike first (S to M): 14 policies kept alive with
  the crediting rate read from the asset month. It gives time per month and memory per policy.
- **It blocks.** Milestone III scope only. The owner lists this as open in `../NEEDS.md`.

### D6 Adoption of each platform change (#19, #23)

- **Question.** Which fork changes the library depends on. Users would install the forks until
  the changes are upstream.
- **Options and recommendation** (details in `M2-platform-changes.md`):

| Change | Recommendation | Why |
|---|---|---|
| PLAT-1 changes made before Milestone II: `native_kernels` (aa2867b), the parallel build (25392e7), `final_spaces` (eb7a971), `bind` (8386340), `--incremental` (4b79c6b) and the error and runtime fixes (dbca747, e10f164, af2cbe3) | **Adopt** those the reference model depends on: at least `native_kernels`, on which every compiled call to a kernel rests, and the compiler they sit in | The compiled reference model cannot be built or run without them; none is upstream (`M2-platform-changes.md` §5) |
| c2, zero pages, incremental fix, indexed-array warning, self-reference release, deterministic collect, ABI check | **Adopt** | Used by every Milestone II workload; measured effects; tests in the fork suite (555 passed) |
| PC1 retention window, PC2 component, PC3 clear on Reference set | **Keep experimental** | Not used by the workloads. PC3 becomes needed if exported models are re-run with changed inputs; PC2 if D5 goes the component route |
| c7 lock removal | **Reject** | No effect in wall time [M, `w7` §5] |
| Sized changes (clear, translation, buffer view, typed References, c3, cross-package `.pxd`, c5, c8) | **Defer** | Each has a working fallback |

- **What runs on released versions.** On released modelx and modelx-cython nothing has been run.
  The nearest measured case is live or exported modelx with kernel wheels (46.6 and 302 ms per
  run at 5,000 against 32.0 ms compiled [M, `w7` §1c]), and that ran on the fork's modelx 0.33.0
  wheel. Compiled models need the fork: `native_kernels` and the changes above.
- **It blocks.** Gate 2, packaging (#19), and upstream proposals.

### D7 Concentration in simple rebalancing

- **Question.** After run-off, buy 1 or 2 issues per class, or keep a minimum issue count.
- **Recommendation.** Keep current behaviour until a rule or optimiser policy is in the native
  model (W3), where concentration is a constraint of the policy.
- **It blocks.** Nothing.

### D10 The outsider test

- **Question.** Whether a small test by someone who built nothing (adding an instrument type,
  W10) stays in Milestone II, or moves with user documentation to Milestone III.
- **Recommendation.** Keep the small outsider test in W10, which is not done. Move user
  documentation for outsiders and the outsider's allocation study to Milestone III.
- **It blocks.** W10's scope only.

## New decisions

### D11 Default parallel mode (#20)

- **Question.** How a batch uses several cores by default.
- **Options** [M, `w15` §4, `par_summary.json`; W15 code for every row; 24 valuations of WL-A
  kinds at 4 workers, book and liability set-up excluded; shared machine; medians of 3 with
  [min, max]]:

| Option | Valuations/s at 4 | Memory at 4 workers | Install | Notes |
|---|---|---|---|---|
| Processes, standard CPython 3.13 | 5.00 [4.36, 5.56] | About 401 MB shared + about 194 MB per worker, about 1,180 MB [I] | Standard wheels | Works today everywhere a wheel exists |
| Free-threaded threads, 3.14t | **5.92** [5.82, 6.23] | 1,365 MB for the whole process | `cp314t` wheels of every dependency; the `freethreading_compatible` directive in every kernel; the path-table guard (#3), not yet built | Shares the book and the tables without copies; results equal to serial |
| Free-threaded processes | 4.48 [4.07, 5.49] | About 442 MB shared + about 200 MB per worker | As threads | No advantage measured |

- **Recommendation.** Processes by default, forked after the shared set-up. Free-threaded
  threads are supported and tested as the faster option where every dependency has a 3.14t build
  and once the path-table guard exists (rows #3, #20). Revisit when 3.14t wheels are common for
  the dependencies (NumPy, SciPy, the LP solver).
  - Free-threaded threads are about 15 to 18 % faster at 4 cores: 15.5 % from the measured rates
    (5.00 against 5.92/s), 18 % from the efficiency ratio (0.65 against 0.79) [I, `w15`
    "Extrapolation"]. Memory is about 1,180 MB for processes against 1,365 MB for threads [I].
    Deployability is one of the owner's selection criteria (`../NEEDS.md`).
- **It blocks.** The batch runner's interface, and which wheels are built.

### D12 Liabilities at forward dates, and nesting at scale

Two questions:
1. Whether forward valuations (WL-B, WL-C) re-project the liabilities in force at v, or keep
   W14's simplification of base flows from month v (`w14` item 4).
2. For many outer scenarios, whether to nest in full or to fit a proxy.

- **Options for (1).**
  - Re-project at v: the liability state at v from `Actual`'s roll-forward. The lite model's
    liteA has 397 Cells and builds in 142.2 s at gcc −O0 [M, `s0a`].
  - Keep base flows, labelled as such.
- **Options for (2)** [I, `w15` "Extrapolation", efficiency band 0.57 to 0.79; assets only, **no
  liability projection**, since the outers come from WL-C and the forward valuations from WL-B]:
  - full nesting: 330,000 valuations take 25 h on 1 core, 60 to 83 min on 32. A liability
    projection per outer and per forward valuation would add about 1.2 s per outer at 14
    policies and about 9.4 s at 1,050, before any in-force re-projection [I,
    `../experiments/m2/RUNTIME-BUDGET.md` §5];
  - a proxy fitted to a sample of nested valuations (not built, not sized).
- **Recommendation.**
  - (1) Re-project in Milestone III. Without it, WL-B and WL-C liabilities at forward dates do
    not reflect the path.
  - (2) Measure full nesting, with liabilities, on 32 cores first. There is no performance target
    (D13, "No target, evaluate results"), so the owner evaluates the measured figure before a
    proxy is considered.
- **It blocks.** The correctness of WL-B and WL-C at forward dates, and the Milestone III scope.

### D13 The reference batch and its target: answered

- **Question put.** Which batch performance is judged on, and the target.
- **Owner's answer** ("Further owner decisions, 2026-12-09"): "No target, evaluate results".
  No pass mark is set for batch performance. The documents report results as they are, for the
  owner to evaluate; no figure is presented as meeting or missing a requirement.
- **What remains.** The batches to report results on are still to be defined:
  - today's batches use 14 liability policies, the simple policy and four stand-in stresses;
    none is the owner's real case;
  - candidates: WL-A at 5,000 instruments with the regulator's stress list and 1,050 policies
    (the lite liability collect at 1,050 takes 0.181 s [M, `w7` §5]); the same with a rule
    policy; a strategy-exploration batch (the owner's fourth workload, `../NEEDS.md`);
  - the regulator's stress list (sizes, compounding, key tenors), which the owner supplies.
    `w14` item 5 says the current stresses are unverified.
- **It blocks.** The stress definitions of the market layer (`M2-market-layer.md`, Q3).

### D14 Accounting basis of book value (#28)

- **Question.** Book value needs a price per lot, a rule for which lots a sale relieves, and a
  currency basis. The native book holds no price per lot today; a per-row field must be added.
  It already keeps each row's origin through merges, since a merge keeps the nonzero rows of its
  parts [R, `w1` W1a]. Sales already take units row by row, pro rata or by priority over lots
  [R, `w1` W1b].
- **Options.**
  - (a) **Lot relief**:
    - each lot relieved at its own price paid, in whatever units the existing sale and maturity
      logic takes from it, as the Python prototype did (roll-forward identity to 2.4e-15
      [M, `p1/x17`]);
    - or a weighted-average price per instrument, which changes realised gains;
    - or first-in-first-out, which would need a new sale allocation.
  - (b) **Currency of book value** for lots outside the reporting currency:
    - FX at purchase, kept per lot, with the FX part of a realised gain reported apart;
    - or FX at the current rate.
- **Recommendation.**
  - (a) each lot at its own price under the existing sale logic. It needs no new allocation rule.
  - (b) FX at purchase, per lot.
  - Owner to confirm both against the accounting basis meant; amortised cost is part of the
    next milestone's design (D4).
- **It blocks.** The book-value build (`M2-remaining-work.md`). The per-lot price itself does
  not wait: it is needed under every option.

### D15 Sequencing against the open platform question

- **Question.** The owner keeps the platform open to reconsideration (`../NEEDS.md`, "What is
  open"). Which Milestone III work goes first.
- **Options.**
  - Platform-independent work first: the market layer's array contract and shocks, the stress
    list, book value and realised gains as a specification with tests, and the design notes.
  - Work specific to the current stack first: K+ detail on the base model, compiled liability
    reading layer, wheels.
- **Recommendation.** Platform-independent work first, while the platform question is open. Each
  item in `M2-remaining-work.md` is marked one or the other.
- **It blocks.** The order of Milestone III.

## Register rows recommended for the owner to confirm

Rows of `M2-architecture.md` with status "Recommended, owner to confirm" (13 of 36; 14 are
Decided and 9 Open). The evidence column says how far the evidence reaches. All workload
evidence is for the simple policy deciding natively, with 14 liability policies, on one shared
4-core Linux machine, under Milestone I's arithmetic order.

| Row | Recommendation | Evidence and its reach | Smallest step to close |
|---|---|---|---|
| #3 Kernel contract | Top-level `cpdef` entries, guards, ABI stamp | Measured on the base model; no guard on the shared path table, which would race under free-threaded threads; no outside author (W10) | Per-path busy flag and a two-thread test on 3.14t; W10 |
| #4 Kernel technology | Cython with `.pxd` | Wheels for this machine's glibc only; macOS and Windows untested | manylinux wheels run in another distribution without a compiler |
| #6 Value table | Per-scenario table filled ahead | First run against repeat, not table against no table; fails the 200 MB rule at 30k rows | WL-A with the fill against lazy valuation; leg values dropped at 30k rows |
| #7 Simple rebalancing and funding | Fixed proportions with top-up; pro-rata funding | Rule as directed (5c, 5e), but "no noticeable time" **not met**: 12.95 of 32.9 ms a trial | Skip zero-unit rows and scan once in the funding pass (R5) |
| #10 Optimiser layer | Extended PuLP syntax | **Synthetic data only** (Python host) | The 49 real decisions (W3) |
| #11 Solver protocol | Thin protocol with routing and verification | **Synthetic data only** (Python host); SCIP holds the GIL | The 49 real decisions (W3); SCIP on 3.14t |
| #19 Build and packaging | Liability built once; wheels per interpreter | Measured on this machine | With D6 |
| #20 Parallelism | Whole valuations on workers (D11) | 4 cores only, shared machine | The W15 campaign on 16 or more idle cores |
| #21 Lock change (c7) | Reject | Single-worker evidence only | The lock removal on 4 free-threaded threads |
| #23 Platform changes | As D6 | Fork suite; workloads | With D6 |
| #27 Collateral | Milestone I's design, generalised | 2 currencies, 3 netting sets exercised | A third currency and a CSA threshold (W10) |
| #34 No C compiler | Prebuilt wheels; exported or live where formulas change | Fork modelx wheel; this machine | With #4 |
| #36 Revaluation under a shock at a node | W14's derived scenario and forward start | Simple policy; parallel shifts; no liability stress forward | With D12 |
