# Milestone II: remaining work and a proposed Milestone III

Written 2026-12-09. It lists the work packages of `../PLAN-M2.md` (section 4) that are not done,
and the work that the owner decisions of 2026-12-09 add. Each package gives:
- its purpose;
- its size;
- its dependencies;
- whether it is **platform-independent** (it survives a change of platform: specifications,
  conventions, tests, design notes) or **specific to the current stack** (modelx,
  modelx-cython, Cython kernels).

The last section proposes the Milestone III scope.

## Summary

- **Done in Milestone II**: N1 to N3, S0a, W0, W1, W6, W7, W14, W15 and this document set.
  - W8 (the market note) is done as `M2-market-layer.md`.
  - W2 (path as an item, many scenarios) and W5 (run-time table) are done in substance by W0,
    W14 and W15, and by `../experiments/m2/RUNTIME-BUDGET.md`. W5's nine-part method is
    superseded by the batch measure (direction 5q).
- **To close Milestone II (proposed)**, about M to L in all, mostly platform-independent:
  1. the market-layer build (decided, D1);
  2. book value and realised gains (decided, D4);
  3. K+ detail on the base model (follows D3);
  4. the workloads re-run under plain order and the 1e-7 solve, with tolerances stated (D2 and
     D8, decided 2026-12-09: every workload was measured under Milestone I's order);
  5. the cut of decisions-and-funding time (R5), since owner directions 5e and 5f are not met;
  6. the path-table guard before any free-threaded deployment (R9), and the small experiments
     that would close the Recommended rows (R10);
  7. the design notes (W13) and the defaults-and-downgrades design;
  8. the independent final review.
- **Proposed for Milestone III**:
  - rule and optimiser policies in the native model (W3, L);
  - outputs and checkpoints (W4);
  - liabilities re-projected in force at forward dates (D12);
  - reacting liabilities (D5);
  - extensibility and the outsider test (W10);
  - assembly on the real blocks (W11);
  - the owner's fourth workload, strategy exploration;
  - scaling beyond 4 cores.
- **The biggest unknowns.**
  - No rule or optimiser policy runs natively yet, so every batch figure is for the simple policy.
  - The liability side has run at 14 policies only. At 1,050 policies the lite collect takes
    0.181 s [M, `w7` §5], about 8x the 0.023 s at 14 [I].
  - WL-C, and every extrapolation to 9,000 or more valuations, contains no liability projection
    (captured flows; liability package not loaded).
  - There is no performance target (D13: "No target, evaluate results"); results are reported
    for the owner to evaluate.

Sizes as in W7: **S** up to about 60 lines, **M** about 60 to 300, **L** more. Record names such
as `w15` mean `../experiments/m2/w15/RECORD.md`. Marks: **[M]** measured, **[R]** read from code
or records, **[I]** inferred.

## 1. Packages to close Milestone II

| # | Package | Purpose | Size | Depends on | Platform |
|---|---|---|---|---|---|
| R1 | **Market layer build** (L1 to L7 of `M2-market-layer.md`) | One market for both sides; shocks once; WL-C with liabilities on stochastic paths | M to L (seven pieces, each S or M) | D1 (decided); the stress list (D13) for L6 | L1, L2 and L4 independent; L3's formulas independent with a current-stack array read; L5 to L7 current stack |
| R2 | **Book value and realised gains** (section 3) | Accounting outputs the owner kept in scope | M (kernel 150 to 250 lines, Cells about 30, tests about 150) [I] | D4 (decided); D14 confirmed; plain order (D8) for the tests | Specification and tests independent; kernel current stack |
| R3 | **K+ detail on the base model** | Detail Cells backed by formulas (`units`, `trade`, `value_d`, `receipt`) on the W0/W15 model, as on W6's: the transparency route of D3 | S to M, a few hundred lines | D3 (decided) | Current stack |
| R4 | **Plain order and tolerances** | Re-run WL-A, WL-B and WL-C under contract (b) without OpenBLAS, since every workload was measured under Milestone I's order; state the tolerance per quantity (proposal 1e-10 relative on balance-sheet quantities and identities, 1e-7 on the BEL); adopt the 1e-7 solve with warm start, and time warm against cold in one campaign at the same load | S (scripts exist: `check_noblas.py`, `warm_vs_cold`) | D2 and D8 (decided 2026-12-09); the per-quantity tolerance confirmed by the owner | Tolerances independent; runs current stack |
| R5 | **Cut decisions and funding in a trial** | A median 12.95 of 32.9 ms per trial at 5,000, 3.4 to 27.8 ms by trial [M, `w15`]; owner directions 5e and 5f ("no noticeable time") not met. Cause [R, `kreal.pyx`]: `_k_fund2` walks every row of every held cohort, zero-unit rows included, twice when s > 0, in every funding month. Work: skip zero-unit rows (a per-cohort list of held rows) and scan once (keep the first pass's eligible rows for the second); record funding months and rows scanned per trial; check bit-equality under contract (b) (under (a), removing zero products could change OpenBLAS blocking) | S [I]: about 20 to 60 kernel lines. Expected gain [I]: decisions and funding from about 13 to about 5 to 8 ms a trial, 0.04 to 0.06 s a valuation (one pass instead of two removes up to half of the funding pass; the lapse trials, with fewer rows held, take 3.4 to 5.8 ms). Not measured | R4 (plain order) for the bit check | Current stack |
| R6 | **W13 design notes**: public interface (#30), time grid (#32), data model (#33), testing and versioning (#35) | Options, evidence, what would close each, who decides | S each (documents) | — | Independent |
| R7 | **Defaults and downgrades design** (section 4) | The written design D4 asks for, for the next milestone | S (document) | R2's lot design; R1's spread roles | Independent |
| R8 | **Independent final review** (W12) | One reviewer reads the decision documents and spot-checks figures against raw files | S to M | R1 to R7, R9, R10, or the subset the owner closes | Independent |
| R9 | **Path-table guard** (#3) | The path table holds mutable cursors and a scratch memo, safe today only under the GIL. A per-path busy flag in the kernel, and a test on 3.14t in which two threads run items of the same path item and must raise. Needed before any free-threaded deployment (D11) | S [I] | — | Contract independent; kernel current stack |
| R10 | **Small experiments to close Recommended rows** (`M2-architecture.md`) | #4: manylinux kernel wheels run in another Linux distribution without a compiler. #6: WL-A with the fill against lazy valuation only, in one campaign; leg values dropped at 30k rows. #21: the lock removal on 4 free-threaded threads (lite collect and WL-A's parallel batch). #34: W7's `nocc` run with released modelx in place of the fork's wheel | S each | — | Current stack |

## 2. Packages proposed for Milestone III

| # | Package | Purpose | Size | Depends on | Platform |
|---|---|---|---|---|---|
| M1 | **W3 Rule and optimiser policies in the native model** | Decision inputs assembled natively; the Milestone I rule both ways (Python callable, compiled); the optimiser's 49 real decisions through the protocol (#9 to #11) | L | W0, W1; c8 (S) | Rule and problem specifications independent; compiled assembly current stack |
| M2 | **W4 Outputs, detail, checkpoints** | Aggregates by default, detail on request, checkpoint and restart of a month's state (#22); target at most 5 MB plus the held book | M | W0, W3; R2 (book value is part of the state) | Output specification independent; checkpoint format current stack |
| M3 | **Liabilities in force at forward dates** (D12) | WL-B and WL-C forward liabilities from the liability state at v, not base flows. liteA has 397 Cells and builds in 142.2 s at gcc −O0 [M, `s0a`] | M to L [I] | R1 (the market at v) | Liability formulas independent; build current stack |
| M4 | **W9 Reacting liabilities: spike, then build** (D5) | 14 policies kept alive with the crediting rate read from the asset month; time per month, memory per policy; then the chosen route (c3, cross-package `.pxd`, or PC2 component) | Spike S to M; build M to L | R1, M3 | Coupling design independent; routes current stack |
| M5 | **W10 Extensibility and a small outsider test** (D10) | A regular instrument type added both ways (kernel, NumPy fallback without a compiler); a second irregular asset; CSA threshold and minimum transfer (#25 to #27, #34) | M | W1, W11 | Kernel contract independent; kernels current stack |
| M6 | **W11 Assembly on the real blocks** (#24) | The linked model assembled with plain modelx from the real blocks; inheritance through export and compile | S to M | W0 | Current stack |
| M7 | **Strategy-exploration workload** | The owner's fourth workload (`../NEEDS.md`): the same batches for alternative strategies, at interactive speed. Not yet defined or measured | M to define and time [I] | M1, D13 | Workload definition independent |
| M8 | **Scaling beyond 4 cores and at full liability size** | 32-core runs of WL-C with liabilities projected, 1,050 or more policies, the batches the owner chooses to evaluate (D13 sets no target) | S to M (scripts exist) plus a machine | D11, R1 | Measurement on the current stack |
| M9 | **Native `attach` of a book** | 0.33 s of the 0.60 s per book is Python [M, `w15` summary]; matters when WL-C has many books | S to M [I] | — | Current stack |
| M10 | **Proxy for nested valuations** (only if the owner, evaluating M8's measured figures, asks for one; D13 sets no target) | Fit a proxy to a sample of nested results | L, not sized | M8 | Independent |
| M11 | **Platform-change adoption and upstream proposals** (D6) | Upstream the seven used changes; decide PC1 to PC3; the four S1 assembly proposals | M (reviews, not code) | D6 | Current stack |
| M12 | **User documentation for outsiders** (D10) | — | M | M5 | Mostly independent |

## 3. Design: book value and realised gains in the kernel-held book

Decided by the owner (D4): the owner's "Agreed with recommendation" answers the recommendation
"Build book value and realised gains, because your stated objective includes earnings and
because seasoned purchases are already in scope. Leave defaults and downgrades as a written
design for the next milestone" (`../PLAN-M2.md`, last section), confirmed again in "Further
owner decisions, 2026-12-09". Nothing is built natively yet, and **the native book holds no
purchase price**: the per-row field below must be added.

Built on what the native book already holds [R, `w1`]:
- cohort rows with units;
- each row's stable origin;
- encumbrance per row;
- merges that keep the nonzero rows of their parts;
- sales by row, pro rata or by priority over lots;
- maturity zeroing.

The Python prototype is the reference [M, `p1/x17` lines 249-265].

**State.** One more double per row, `cost_u`: the price paid per unit.
- It is the instrument's value per unit in the purchase month, the price the rule saw
  (`pk_cost` in the prototype).
- It is held as encumbrance is held: per row, and copied with the row on merge.
- For a lot outside the reporting currency, a second double `fx_cost` holds FX at purchase,
  if D14 (b) is FX at purchase.
- Memory: 8 to 16 bytes per row. Rows peak at about 30,500 [M, `w1`], so at most 0.5 MB per book
  [I].

**Events.**

| Event | Units | Book value | Realised gain |
|---|---|---|---|
| Purchase (new row) | + u | + u × cost_u | — |
| Sale of s units from a row (existing allocation) | − s | − s × cost_u | s × (price − cost_u) − costs, where price is the sale value per unit before haircut |
| Maturity or redemption of r units | − r | − r × cost_u | r × (redemption − cost_u) |
| Partial principal (amortising or ABS) | as redemption | as redemption | as redemption |
| Merge | unchanged | unchanged (rows kept) | — |
| Coupon or receipt | — | — | — (income, reported apart) |
| FX (if D14 (b) is FX at purchase) | — | in currency at `cost_u`, translated at `fx_cost` | the FX part, (fx_now − fx_cost) × local proceeds, reported apart |

**Outputs** (month Cells reading the kernel's emitted sums, by class and in total):
- book value;
- realised gains by cause (sale, maturity);
- unrealised gain = market value − book value.

**Checks.**
- Roll-forward identity each month:
  `BV(t) = BV(t−1) + purchases at cost − BV relieved by sales − BV relieved by maturities`.
- `realised = proceeds − BV relieved`.
- Both to the D8 tolerance (proposal 1e-10 relative).
- Against the prototype on its three runs, to tolerance.

**Forward start and checkpoints.** `cost_u` and `fx_cost` are part of the state that
`k_open_from` copies and that a checkpoint saves (M2).

**Cost** [I]. One multiply-add per row touched by a sale or maturity, in the book update
(11.3 ms of a 32.9 ms trial [M, `w15`]). Expected well under 5 % of a trial. To be measured.

**Size** [I]: M.
- Kernel (`kreal.pyx`): about 150 to 250 lines (row field, events, emitted sums).
- Cells: about 30 lines.
- Tests: about 150 lines (identities on the 14 tapes, prototype comparison).

**Dependencies.** D14 confirmed; D8's tolerance for the tests.

**Platform.** The event table and the identities are platform-independent. The kernel code is
current stack.

## 4. Design outline for the next milestone: defaults and downgrades

D4 asks for a written design only. What it should cover, from what exists:

| Topic | What exists | What the design must say |
|---|---|---|
| Rating per lot | Spread roles by rating, AA, A and BBB, in the scenario arrays (`M2-market-layer.md` §2) | Where the rating lives (per instrument in the universe, or per lot after a downgrade) |
| Migration | None | A transition matrix per scenario and month, or rating paths supplied as arrays like the market |
| Default | None | Recovery cash and timing; book value written off as a realised loss; units zeroed like a maturity |
| Downgrade actions | Sale logic by row with priority over lots [R, `w1`] | Forced sales or limits by rating; how they enter the decision Cells |
| Valuation | Spread by rating role | Which spread a downgraded lot reads from the month of downgrade |
| Amortised cost | Book value at cost (section 3) | Amortisation of premium and discount per lot; the effect on realised gains |
| Stresses | Spread stress on AA, A and BBB (W14) | A default or downgrade stress defined on the market layer, or as a separate credit shock |

Size: S (document). Dependencies: section 3, R1 and the stress list (D13). Platform-independent.

## 5. Proposed Milestone III scope

In the order D15 recommends: platform-independent work first while the owner keeps the platform
question open (`../NEEDS.md`, "What is open").

1. **Definitions the owner supplies or confirms** (independent):
   - the batches to report results on, including the regulator's stress list (D13 sets no
     target: "No target, evaluate results");
   - the per-quantity tolerance under the plain order (D8; proposal 1e-10 relative);
   - the accounting basis (D14);
   - the default parallel mode (D11).
2. **Correctness of the forward and outer workloads:**
   - liabilities in force at forward dates (M3);
   - the market layer in use on stochastic paths (R1, if not closed in Milestone II).
3. **Policies:** rule and optimiser in the native model (M1); concentration (D7) as a
   constraint there.
4. **Outputs:** detail and checkpoints (M2); the dashboard interface note (R6, #30) turned into a
   specification.
5. **Strategy exploration** (M7) and scaling (M8): measured on the reference batch, with
   1,050 or more policies.
6. **Reacting liabilities** (M4), after its spike.
7. **Extensibility, assembly and the outsider test** (M5, M6, M12).
8. **Platform-change adoption** (M11): after the platform question, since every item there is
   specific to the current stack.

Not proposed:
- a proxy for nesting (M10), unless the owner asks for one after evaluating M8's figures (there
  is no target, D13);
- the sized platform changes of `M2-platform-changes.md` §3, each of which has a working
  fallback.
