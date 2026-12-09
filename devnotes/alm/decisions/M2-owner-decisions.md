# Milestone II: owner decisions

Written 2026-12-09. It restates decisions D1 to D10 of `../PLAN-M2.md` (section 5) as they stand
after the owner's decisions of 2026-12-09 (the last section of `../PLAN-M2.md`) and the
clarifications in `../NEEDS.md`. It adds the decisions that the records since plan version 11
have raised (D11 to D15). Each entry gives:
- the options;
- the recommendation;
- what the decision blocks.

## Summary

| Decision | Subject | State |
|---|---|---|
| D1 | Single market source (#16, #17) | **Decided** 2026-12-09: one market layer that belongs to neither side. Not built (`M2-market-layer.md`) |
| D2 | Solve tolerance (#12) | **Superseded in part**: the solve runs to its stated tolerance. The figure is still to be stated (proposal 1e-7 relative) |
| D3 | What "clearly faster" means (#2) | **Decided**: measured on the kernel together with its call from the compiled model (27.8 against 487 ms); the kernel form is chosen |
| D4 | Scope of credit events and accounting (#28) | **Decided**: book value and realised gains built in this milestone; defaults and downgrades a written design for the next |
| D5 | Reacting liabilities (#15) | Open. Recommendation: Milestone III, after the W9 spike |
| D6 | Adoption of each platform change (#19, #23) | Open. Recommendation: adopt the seven changes the workloads use; keep PC1, PC2 and PC3 experimental |
| D7 | Concentration in simple rebalancing | Open; blocks nothing. Recommendation: keep current behaviour |
| D8 | Numerical contract (#29) | **Superseded in part**: plain order checked to tolerance; Milestone I's order as a test mode. The tolerance per quantity is still to be stated (proposal 1e-10 relative) |
| D9 | Scope of "Bermuda under 1 s" | **Superseded** by direction 5q (performance is batches of valuations) |
| D10 | The outsider test | Open. Recommendation: a small outsider test in W10; user documentation in Milestone III |
| **D11** (new) | Default parallel mode: free-threaded threads or processes (#20) | Recommendation: processes by default; free-threaded threads supported and tested |
| **D12** (new) | Liabilities at forward dates, and nesting at scale | Recommendation: re-project in force at forward dates in Milestone III; measure full nesting before choosing a proxy |
| **D13** (new) | The reference batch and its target | Recommendation: WL-A with the regulator's stress list at 5,000 instruments and 1,050 policies, with a stated target per batch |
| **D14** (new) | Accounting basis of book value: lot relief and FX basis (#28) | Recommendation: each lot at its own price under the existing sale logic; FX at purchase |
| **D15** (new) | Sequencing against the open platform question (`../NEEDS.md`, "What is open") | Recommendation: platform-independent work first |

**The owner's next calls**, in order of what they unblock:
1. D13: defines what "fast enough" is measured on.
2. D12: decides whether WL-B and WL-C are correct at forward dates.
3. D11 and D6: decide what users install.
4. D14: needed before the book-value build.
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
- **It blocks.** Linked runs on any path other than path 0, and WL-C with liabilities. Until it
  is built, linked results are valid on path 0 only: the two sources differ by up to 16.5 % a
  month on G2++ path 1 [M, `n3`].

### D2 Solve tolerance (#12): superseded in part

- **Owner's ruling**: "The solve runs to its stated tolerance" (with D8).
- **Options for the figure.**
  - f10's rule (1 unit, about 1.8e-6 relative). f10's answer is 9.4e-7 off the least feasible
    amount [M, `n2`].
  - A 1e-7 relative solve: 8 trials by secant [M, `n2`].
  - Either with a warm start from the base: 91 → 76 trials over 11 valuations; batch B
    3.65 → 3.30 s; x moves by up to 1.9e-6 relative [M, `w15` §3].
- **Recommendation.** 1e-7 relative on the funding amount, with a warm start allowed. A warm start
  with f10's rule would move results by more than 1e-7, which is why the figure matters.
- **It blocks.** Making the warm start the default; the definition of the solve row in the
  run-time budget. Nothing else.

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

- **Owner's words**: "Agreed with the recommendation."
- **Decision.** Book value and realised gains are built in this milestone; lots already carry
  purchase price. Defaults and downgrades are a written design for the next milestone.
- **It blocks.** W4's accounting outputs. The build needs D14 (lot relief and FX basis) confirmed. Design and size
  are in `M2-remaining-work.md`.

### D8 Numerical contract (#29): superseded in part

- **Owner's ruling.** "A library-defined plain summation order checked to tolerance is
  sufficient; emulation of Milestone I's arithmetic order remains only as a test mode." This
  follows the clarification that reproducing a past run means "to within a tolerance ... Exact
  bits are not the requirement" (`../NEEDS.md`).
- **Still to state: the tolerance per quantity.**
  - Recommendation [I]: 1e-10 relative on balance-sheet quantities and accounting identities,
    and the solve tolerance (D2) on the best-estimate liability.
  - Basis: the plain order differs from Milestone I's by at most 2.3e-14 in value [M, `w1`], and
    by up to 1.7e-11 in the funding need [M, `w6`].
- **It blocks.** Re-running the workloads under plain order (they ran under Milestone I's order
  with OpenBLAS present), and prebuilt binaries on machines without NumPy's bundled OpenBLAS. The
  plain fallback exists (lifelib 9aa24b94).

### D9 What "Bermuda under 1 s" includes: superseded

- Superseded by direction 5q: performance is batches of valuations, end to end.
- The figures that replace it are in `../experiments/m2/RUNTIME-BUDGET.md`. For example, a WL-A
  batch of 6 valuations at 5,000 takes 3.50 s, and a base valuation about 0.66 s once the book is held
  (1.258 s less the book's 0.598 s) [M, `w15` summary].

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
| c2, zero pages, incremental fix, indexed-array warning, self-reference release, deterministic collect, ABI check | **Adopt** | Used by every Milestone II workload; measured effects; tests in the fork suite (555 passed) |
| PC1 retention window, PC2 component, PC3 clear on Reference set | **Keep experimental** | Not used by the workloads. PC3 becomes needed if exported models are re-run with changed inputs; PC2 if D5 goes the component route |
| c7 lock removal | **Reject** | No effect in wall time [M, `w7` §5] |
| Sized changes (clear, translation, buffer view, typed References, c3, cross-package `.pxd`, c5, c8) | **Defer** | Each has a working fallback |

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
- **Options** [M, `w15` §4, at 4 workers on a shared machine, so lower bounds]:

| Option | Valuations/s at 4 | Memory | Install | Notes |
|---|---|---|---|---|
| Processes, standard CPython 3.13 | 5.00 | About 402 MB shared + 353 MB per worker (W14 code) [M, `w14`] | Standard wheels | Works today everywhere a wheel exists |
| Free-threaded threads, 3.14t | **5.92** | 1,365 MB for the whole process | `cp314t` wheels of every dependency; the `freethreading_compatible` directive in every kernel | Shares the book and the tables without copies; results equal to serial |
| Free-threaded processes | 4.48 | — | As threads | No advantage measured |

- **Recommendation.** Processes by default, forked after the shared set-up. Free-threaded
  threads are supported and tested as the faster option where every dependency has a 3.14t build
  (row #20). Revisit when 3.14t wheels are common for the
  dependencies (NumPy, SciPy, the LP solver).
  - The gap is 18 % at 4 cores [I, `w15` "Extrapolation"]. Deployability is one of the owner's
    selection criteria (`../NEEDS.md`).
- **It blocks.** The batch runner's interface, and which wheels are built.

### D12 Liabilities at forward dates, and nesting at scale

Two questions:
1. Whether forward valuations (WL-B, WL-C) re-project the liabilities in force at v, or keep
   W14's simplification of base flows from month v (`w14` item 4).
2. For many outer scenarios, whether to nest in full or to fit a proxy.

- **Options for (1).**
  - Re-project at v: the liability state at v from `Actual`'s roll-forward. The lite model's
    liteA has 397 Cells and builds in 142.2 s [M, `s0a`].
  - Keep base flows, labelled as such.
- **Options for (2)** [I, `w15` "Extrapolation"]:
  - full nesting: 330,000 valuations take 25 h on 1 core, 73 min on 32;
  - a proxy fitted to a sample of nested valuations (not built, not sized).
- **Recommendation.**
  - (1) Re-project in Milestone III. Without it, WL-B and WL-C liabilities at forward dates do
    not reflect the path.
  - (2) Measure full nesting on 32 cores first. Choose a proxy only if the measured figure misses
    the owner's target (D13).
- **It blocks.** The correctness of WL-B and WL-C at forward dates, and the Milestone III scope.

### D13 The reference batch and its target

- **Question.** Which batch "fast enough" is judged on, and the target.
  - Today's batches use 14 liability policies, the simple policy and four stand-in stresses.
  - None is the owner's real case.
- **Options.**
  - WL-A at 5,000 instruments with the regulator's stress list and 1,050 policies (the lite
    liability collect at 1,050 takes 0.181 s [M, `w7` §5]).
  - The same with a rule policy.
  - A strategy-exploration batch (the owner's fourth workload, `../NEEDS.md`), not yet defined.
- **Recommendation.**
  - WL-A at 5,000 instruments and 1,050 policies, with the regulator's stress list, as the
    reference.
  - A target per batch stated by the owner, for example "under 10 s on 4 cores".
  - The owner supplies the stress list (sizes, compounding, key tenors). `w14` item 5 says the
    current stresses are unverified.
- **It blocks.** Any claim that the library meets its performance need, and the stress
  definitions of the market layer (`M2-market-layer.md`, Q3).

### D14 Accounting basis of book value (#28)

- **Question.** Book value needs a price per lot, a rule for which lots a sale relieves, and a
  currency basis. The native book already keeps each row's origin through merges, since a merge
  keeps the nonzero rows of its parts [R, `w1` W1a]. Sales already take units row by row, pro
  rata or by priority over lots [R, `w1` W1b].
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
