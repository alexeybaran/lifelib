# Critique of PLAN-M2.md v6 (final, before execution)

Reviewed: `devnotes/alm/PLAN-M2.md` v6, including the new §1a.
Checked against:
- `core/almcore/portfoliolib/csa.py`, `saa.py`, `strategy.py`;
- `core/almcore/assetlib/books.py`;
- `core/model/cells_run.py`, `cells_liabilities.py`, `replay.py`.

Only what must change before or during execution is listed. [V] = verified in code; [R] = reasoned.

## Verdict

1. v6 is executable and has absorbed the v5 critique almost entirely. The step contract is the
   right centre.
2. §1a claims as existing a collateral feature that Milestone I only reserves. It silently drops
   two Milestone I mechanisms that the step must hold: limits and SAA buckets, and cohort merging.
3. The interaction table lacks five flows that would force blocks to read each other outside it.
   X1 needs its comparator, captured inputs and carry pinned down in P0 before any code is written.
   The task list at the end does that.

## MAJOR

### M1. §1a "exists" is wrong for collateral; the non-cash change scenario is underestimated

**Evidence**
- [V] `csa.py:7-9`: threshold, MTA, eligible classes, haircuts, settlement lag and reuse are
  "reserved fields … v1 reads `ccy` and `rate_ccy` only".
- [V] `replay.py` states the model is "fully collateralised, cash in each CSA's currency".

So "cash variation margin per netting set with threshold and minimum transfer amount … (exists)"
is false. [R] Threshold and MTA make VM a per-netting-set piecewise function. A settlement lag
adds pending calls to the carry. Both are new code that no experiment covers. [V] Non-cash
collateral needs `CollateralUnits` (reserved) plus encumbrance linked to posting. As a G-4 change
scenario it would have to be built on Milestone I's code too.

**Change**
- In §1a, mark cash VM as existing **fully collateralised**.
- Move threshold, MTA and lag to "built, new", as an X2 item with its own reproduction test
  (no Milestone I comparator: test against a hand-computed fixture).
- Replace the non-cash change scenario with a design check: the carry and CSA fields that would
  hold it, written into the decision record.

### M2. §1a silently drops Milestone I mechanisms that the step and carry must hold

**Evidence**
- [V] Limits and SAA buckets: `saa.py` (`bucket_keys`, `limit_caps`, `reinvest_plan`),
  `strategy.py` (`limits_by_name`), issuer room in `reinvest_pool`. Neither "designed for" nor
  "built" mentions limits. C1 without issuer limits is not what Milestone I's reinvestment does.
- [V] Cohort merging (`merge_ids`, `merged`: "at decisions, or when more than `threshold`
  cohorts are live"). Monthly reinvestment creates a new cohort every month (`new_cohorts`:
  `{t + 1: reinvest(t)['units']}`).
- [R] "Lot identity kept" without compaction makes rows grow with every month's purchases.
  X1 scales instruments (1,000–20,000), not lots over 600 months.

**Change**
- Add limits (issuer/rating/sector caps as run data, read by C1 and as optimiser measures) and
  lot compaction (merge once a lot's haircut schedule is exhausted) to §1a "built".
- Add rows-over-time with monthly reinvestment to X1's measurements.

### M3. The interaction table lacks flows that would force reads outside it; J4 does not fit A2s as stated

**Evidence and missing rows**
- **market → liabilities** (contexts and shocks). [V] `cells_liabilities.py:4`: liabilities
  "read `Market`"; `value(c, shock)` and `sensitivities(c)` need shocked contexts.
- **market → portfolio step** (FX rates for conversion, cash and CSA accrual rates). The table
  routes the market only to instruments.
- **liabilities → strategy** (expected flows, value and key-rate sensitivities at decisions).
  [V] `expected_flows(c)`, `sensitivities(c)`. Listed only as → step.
- **instruments / irregular assets → strategy measures**: expected flows *as of the node* and
  shocked values at decisions. The "policies → strategy" row makes policies the source of
  measures, which is the wrong owner.
- **Candidate universe**: nothing produces the candidate list. [V] In Milestone I, candidates are
  struck on the month's market from a template (`reinvest_pool`, decision pools) or come from
  `Supplier.candidates(dm)`. Struck contracts then enter the carry.
- **Calendar and run data**: the owner of decision dates, closes and frequency (needed by the
  "quarterly decisions" change scenario), and of the CSA table, haircut schedules, limits and
  policy parameters (Bermuda needs "haircut schedules as run data"). Neither has a row.
- **Policy and strategy state in the carry.** [V] `reinvest_pool` reads "the latest decision's
  candidate template" and SAA proportions, and the LP `Session` holds a warm basis outside Cells.
  Both must be named carry fields.
- **J4 and A2s.** [R] A lifelib liability model is a pull-recursive set of Cells. Under A2s the
  asset loop runs inside one function, so liability Cells cannot pull `credited(t)` from it. J4
  therefore means either liabilities rewritten as a step function (no longer "lifelib models"),
  or a callback that works only with A2c.

**Change**
- Add the five rows: market → liabilities and step; liabilities → strategy; instruments →
  strategy measures; a **universe** block (market + template → candidates → strategy and carry);
  a **run spec** (calendar, run data) read by all blocks.
- List the carry fields explicitly in §6 A (see the P0 task list below).
- State J4's two forms, and make S0 test whether a compiled liability block can be advanced one
  month at a time from a Python loop.

### M4. X1 cannot yet be built without ambiguity

**Evidence**
- [V] Milestone I has no fixed-proportions strategy (`strategy.py`: `MandateStrategy`,
  `RuleStrategy`, `NoTrades`). "Results equal to Milestone I" therefore requires replaying its
  recorded plans, with its monthly policies (reinvestment, funding sale) reproduced, which is X2.
- [V] `replay.py` already lists what to take from the model and what to recompute: market per
  month, liability payments, leg values per unit at each close, plans, merges, haircut rates,
  opening position. It also lists what to check: closing cash, units and collateral.
- [V] No captured trade logs are stored (`results-m1/` holds only rerun text).
- [R] The 3x rule needs a fixed list of Milestone I components that count as "monthly loop". My
  v5 estimate was 3–5x, so the threshold sits near the measured range. Host slow spells
  (`perf/REPORT.md` §6) can decide it unless repeats are specified.

**Change.** Before X1, P0 fixes:
- the comparator: W1 run 0 (rule) and run 2 (LP), compiled package `/root/alm_build/core1`;
- the captured inputs: `replay.trade_log` plus leg values and liability payments, saved as files;
- the carry fields;
- the monthly-loop component list;
- the timing protocol: minimum of 3 repeats.

X1 equality is checked by replaying captured plans. Fixed proportions is timed separately.

### M5. Gaps against "clear choices with complete justification"

**Evidence**
- [R] §1a's "designed for" items (options and equity through the contract; non-cash collateral;
  borrowing and repo; index-linked and amortising flows) are never built. [V] Amortising has no
  code in `assetlib`. "Holds it without redesign" is therefore justified only if the decision
  record shows, per item, the contract or carry fields that carry it.
- [V] H10, H12 and H13 pass if "measured". With no decision rule, the choice is not justified on
  the evidence.

**Change**
- Add a P2 desk item: a field-level walk-through per "designed for" item.
- Write decision rules now:
  - H10: choose G2 if it scales ≥ 1.3x better or uses < 0.7x memory at equal results;
  - H12: J3 is acceptable unless the participating toy differs by more than T-1, or needs more
    than N fixed-point iterations;
  - H13: functions win unless Cells are no slower and need no extra rebuild.

## MINOR (v5 findings not worked in, per §12)

- §2 still says "Earlier thread runs reached 2.7–3.3x" without a source, beside the X-LEVELS
  figures (2.5x / 1.85x) now cited in §6 G. Delete it or cite it. [V]
- §5 still lists compiled threads as "supported" without X-LEVELS's conditions. [V]
- H6 and §11.6 say "six problems"; the gap test now has seven. [V]
- H3's "no-output floor" is still undefined (v5 m2). [V]

## P0/P1 task list (two workers; Milestone I untouched; commit after each item)

**P0**
- **W-A1, prior evidence and scope fix.**
  - Deliver: the prior-evidence table; §1a corrected per M1–M2, with each "exists" row citing a
    file and function.
  - Pass: no uncited "exists".
- **W-A2, X1 specification** (`experiments/m2/X1-spec.md`).
  - Carry fields, each mapped to a Milestone I Cell: per-package units by cohort with origin id,
    encumbrance, free cash [C], collateral [NS, C], cohort books including merged and
    run-struck, last decision, reinvestment template and SAA weights, solver basis.
  - Captured inputs (per M4); comparator runs; monthly-loop component list and its predicted
    seconds from the component model; T-1 tolerance; timing protocol.
  - Pass: every recursive Cell in `cells_run.py` (`qty`, `enc`, `cash`, `coll`, `books`,
    `last_decision`) maps to a carry field.
- **W-A3, capture.**
  - Run W1 runs 0 and 2 once on `/root/alm_build/core1`. Save the trade log, leg values,
    liability payments and the monthly closing state to `experiments/m2/capture/`.
  - Pass: `replay.py` passes on the captured log.
- **W-B1, S0 spike.**
  - Deliver: (a) a compiled toy block inside a live and an exported assembly; (b) the same block
    advanced one month at a time from a Python loop (for J4 under A2s).
  - Pass: each works, or the needed change is named and sized in days.

**P1, worker A (one harness)**
1. **Step v0, identities only.** Receipts, cash roll, interest, maturities, fully collateralised
   VM, trade application, with the captured plans replayed. Pass: closing cash, units and
   collateral equal to T-1 for all 600 months of both runs.
2. **X2, item by item.** Order: reinvestment struck on the month's market, pro-rata sale,
   priority sale, holding-period haircuts, encumbrance, gross buffer, the receipts-haircut quirk,
   merging; then threshold/MTA against a fixture. Pass: each reproduces Milestone I (the fixture
   for threshold/MTA). Record which items need lot identity.
3. **X1 placements.** A2c and A2s, live and exported (compiled after S0). Time and peak memory at
   120, 300 and 600 months; rows over time with monthly reinvestment; `universe.scaled_book` at
   1,000–20,000. Pass: ≥ 3x on the fixed component list; memory as hypothesised.
4. **X3, X6, X15** on the same harness. X6 replays the LP decision recorded in warm mode.

**P1, worker B**
1. X10: C1 defined (including purchases at maturity and limits) and timed on the captured inputs.
   Pass: < 1 ms per decision; plan checks pass.
2. X4: the gap test on seven problems. Pass: as in H6, with "seven".
3. Then X12: three style workers in sequence, at most two alive at once.

Gate 1 follows.

## Platform changes now allowed (owner, during this review): effect on the plan

The owner now allows changes to modelx and modelx-cython. Several of v6's "cannot be assumed"
rows become design choices. The sizes below are rough, from reading the code, and marked [R]
unless stated.

### (a) Changes that would most change the architecture choices

| # | Change | Where (seen) | Rough size, risk | What it changes in the plan |
|---|---|---|---|---|
| PC1 | **Declared retention for a recursive Cell**: keep a window of k (here k = 1) plus a kept set (e.g. every 12th month). An evicted value is dropped without invalidating dependents (P-SCOPE's "hollow node"); a later read recomputes from the nearest kept month | Exported: the Cell cache is a plain dict, `self._v_{name}[args] = val` [V `exporter.py:813-817`], so the window is a delete on insert. Compiled: the cache generator (`numeric_cache.py`, `admission.py`; `dense_window` is a layout today, not eviction [V]). Live: `CellsImpl.data` plus TraceGraph hollow nodes [V P-SCOPE §1.3, (v) specified, not built] | Exported ≈ 50 lines, low risk. Compiled ≈ 200–400 lines, medium risk. Live ≈ 300+ lines, medium-high risk (graph invariants, inspection, `precedents`) | **Axis A changes most.** Months as Cells with a window (call it **A2w**) gets flat memory *and* keeps months as Cells. A re-read of an old month is B3 done natively by modelx, and B5 view Cells become viable. A2s loses its main advantage. One condition: decisions must sit in an always-kept Cell (`plan(t)`), or a recomputed month re-solves and differs by about 1e-9 |
| PC2 | **A compiled package as a component**: a compiled block loaded and held as a Reference by a live or exported model, with its References bound from a dict | `compile.py` `bind`/`load_bound` bind by name between packages of the same model [V]. Generalising to "bind these names from this mapping" is small | ≈ 100–300 lines, low-medium risk. Invalidation across the boundary is not tracked, so it is safe only if the block's inputs are fixed per instance (new instance per input set) | **Axis J**: J2 becomes buildable. S0 becomes "build the minimal component API" rather than "does it work". Settles part of J4: the block is advanced by calls to `payment(t)` with the credited rate as an argument or a bound per-month input |
| PC3 | **Clear on Reference change in exports**: a model-wide clear when a Reference is set | P-FIX defect 6, "a model-wide clear is proposed" [V D-M0] | ≈ 50 lines, low risk | Removes the stale-value hazard behind §6 B's "spec fixed at run creation" and behind the bermuda line-390 bug. Makes PC2 safe when inputs change |
| PC4 | **Finer locking in shared Spaces** (per-Cell insert-once caches instead of one model-wide RLock) | export `_mx_sys.py`, compiler `locked_entries.py` [V files exist] | Medium size; medium risk (deadlock, double computation) | **Axis G**: thread scaling of shared per-path data (X-LEVELS: 1.85x median). Only matters if X9 shows the lock is the bottleneck |
| PC5 | **Incremental compile** | already on PLAT-1: `4b79c6b` "Reuse unchanged compiled modules with mx2cy --incremental" [V `incremental.py`]. Translation and trace still run each time | Exists; needs measuring | **Axis J**: the "4-minute rebuild per Cell change" argument against J1, stated in §2, may be outdated. Measure before using it as evidence |
| PC6 | **Thread-safe live modelx** | global call stack and TraceGraph mutation on every evaluation (`system.py`, `node.py`, `cells.py`) | Large, high risk | Only the "live: threads not supported" row. Under A2s or A2w, runs parallelise in exported or compiled form, so it is not needed for any choice |
| PC7 | Direct typed kernel calls (PLAT-1 `aa2867b`, `native_kernels`, unreviewed [V STRUCTURAL-DESIGN.md:107]); typed carry record | compiler | Medium | Negligible once the step makes one kernel call per month (about 600 calls per run) |

### (b) Prototype now or recommend for later

- **Prototype in this milestone:**
  - PC1 in **exported and compiled** form (cheap, and it decides axis A);
  - PC2 together with PC3 (this is what S0 becomes);
  - a measurement of PC5 (rebuild time after a one-Cell change).
- **Recommend, specify, do not build:**
  - PC1 in live (graph surgery; live memory of about 150 MB per run is tolerable for prototyping);
  - PC4 (only if X9 shows lock contention);
  - PC6 and PC7.

Every platform change goes on a fork branch, one change per commit, with its regression test,
and the fork's test suite must pass. Nothing goes upstream. Milestone I code is still not
modified.

### (c) Changes to the axes and the task list

**Axis A** gets three placements:
- A2c: months as Cells, no window;
- **A2w: months as Cells with declared retention (PC1)**;
- A2s: the loop in one function.

The decision rule is unchanged: T-1, 3x on the monthly loop, memory at 120/300/600 months.
Add: re-reading an evicted month equals the original to T-1, with zero re-solved decisions.

**Axis B**: B5 (view Cells) and B3 (re-run) merge under A2w, so test them as one mechanism.

**Axis J**: J2 is now "build PC2"; J4 is tested through PC2.

**Axis G** gets a conditional PC4 item.

§2's "a compiled package binds only to its own model" and "any Cell change is a full rebuild" must
be marked "today; changeable (PC2, PC5)".

**Task list changes**
- **W-B1 (P0) is replaced by W-B1'**, built on fork branches:
  1. PC1 in the exporter and compiler on a toy `state(t)` recursion with window 1 and every
     12th month kept. Pass: peak memory flat from 120 to 600 months; a read of an evicted month
     recomputes from the nearest kept month and equals the original bit for bit (exported) or to
     T-3 (compiled); fork suites pass.
  2. PC2 + PC3: a compiled toy liability block as a component of a live and an exported model,
     advanced month by month with a per-month input. Pass: equal to the same block compiled
     whole; a changed input gives fresh values.
  3. PC5: rebuild time after a one-Cell change on the W1 model. Pass: a number recorded.
- **P1, worker A, step 3 (X1)** adds A2w in exported and compiled form, using W-B1' if it passed.
  If W-B1' failed, A2w drops out and the plan reverts to A2c against A2s, recorded as such.
- Gate 1 adds: the platform changes adopted, rejected or deferred, each with its evidence. These
  become components of the decision record ("platform: retention", "platform: components").

## Solver architecture and interface (owner direction during this review)

**Reading.** "Solver architecture and interface", next to the optimiser direction, most likely
means (a): how the problem layer talks to optimisation back ends. (b), the generic numerical solve
library, is already axis G's "solve library" and costs little to cover. I cover both, with (a)
first.

### (a) Optimisation solver side

**What exists** [V]
- `mandate/lp.py` (395 lines) compiles a model to CSC and imports `highspy` directly at the top.
  HiGHS is hard-wired; there is no back-end interface.
- `mandate/solve.py` (690 lines) returns a `Solution` with:
  - values by block, objective by named term, binding rows with duals by name, soft rows in use,
    goal tiers;
  - `status='relaxed'` with the smallest weighted relaxation by named row when the problem is
    infeasible, and runaway columns when it is unbounded;
  - lexicographic tie-break, and `method='round'` (round-and-repair, a stand-in for integer
    solving).
- `mandate/session.py` (300 lines) has cold, reuse and warm modes. Warm carries the basis by
  label and equals cold only to about 1e-9.
- X-OPT measured warm against cold (3.4 vs 22 ms) and concluded "stateless per decision; warm
  only for repeated solves of one decision". X-OPT3 found that OR-Tools and pyscipopt re-enable
  the GIL.
- My check on HiGHS 1.16: QP works, MIQP is refused.

**Real alternatives for the interface**
- **S-a1** Status quo: own compile, HiGHS called directly; QP added via `passHessian`. Smallest;
  no MIQP; no second solver.
- **S-a2** A neutral **standard-form back-end protocol**, with one adapter per solver: `c, A
  (CSC), row/col bounds, integrality, Q` in; `x`, duals, basis and status out. Candidates are
  HiGHS (LP/QP/MIP), SCIP via pyscipopt (MIQP; GIL cost; Apache-2.0 licence) and a conic or QP
  solver (OSQP/Clarabel; Clarabel has no free-threaded wheel). This is the PyOptInterface/linopy
  pattern under our own layer, and the duals-by-name reporting stays ours.
- **S-a3** Delegate to CVXPY's back ends (that is D2/D3); duals map back through CVXPY's
  constraint objects.
- **S-a4** File interface (MPS/LP, which `text.to_lp` already writes) to solver executables in
  subprocesses. This isolates the GIL, licences and crashes, but costs a process per solve.

**Cross-cutting rules to decide**
- Persistence: stateless per decision versus a persistent model per run.
- Warm-start policy: given T-1/T-5, warm is allowed only where decisions are recorded and
  replayed.
- Thread policy: one solver instance per thread, HiGHS `threads=1` when runs are parallel.
- Determinism: same input gives bit-equal plans on any thread.
- Status vocabulary shared with the solve library.

**Experiments**
- Extend X4 into **X4+**: the seven problems through S-a2 with HiGHS plus one MIQP-capable
  adapter (SCIP, in process and in a subprocess). Record build and solve time per decision, dual
  and binding-row parity across adapters, and the infeasibility report.
- Add **X16** (small):
  - the same decision solved 100 times cold on 4 threads under 3.14t, then warm. Pass: cold
    plans bit-equal across threads; warm differences recorded;
  - scaling with 4 concurrent HiGHS instances at `threads=1`;
  - GIL state after importing each adapter.

### (b) Generic numerical solve library

**What exists** [V]
- `solverlib/core.py` (201 lines): `root` (Brent with jump detection), `least_feasible`
  (bisection with a certified bracket) and `root_affine`. All return a `Result` with a status
  and never raise.
- `frameworks/bermuda/solve.py` (333 lines): `funding_solve` (bracket by secant on a residual,
  Brent narrowing, `least_feasible` certification, monotonicity check, a cache of trials by b,
  and `scan`). It is pure Python over a `trial(b)` callable.

Missing: maps over paths or trial values, parallel execution (done by `collect` or workers
outside the library), fixed points (needed by J3 for liabilities that react, X14), and vector
roots.

**Real alternatives**
- **S-b1** Scalar sequential solvers over a run callable (status quo), plus `map` and
  `fixed_point`.
- **S-b2** **Batch-parallel search**: k-section or parallel bisection that evaluates several
  trial values at once. Brent is sequential, so on 4 threads a 5-section needs about 2.3x fewer
  rounds than bisection. This fits A2s/A2w runs-as-functions and X-LEVELS's poor per-path
  scaling.
- **S-b3** `scipy.optimize` (`brentq`, `root_scalar`, `fixed_point`, `root`) behind the same
  `Result` (scipy imports with the GIL off on 3.14t [V]).
- **S-b4** Solves as modelx Cells inside Spaces (X-LEVELS L2). This is G1, measured.

**Experiments**
- In P2's X8: R4 with S-b1 against S-b2 on 4 threads (wall time, trials, same certified
  answer).
- In X14: the fixed-point form of J3 for the participating toy (iterations, convergence).

### Fit into P0/P1

- **P0, W-A1**: add the inventory of both sides to the prior-evidence table (X-OPT 1–5, session
  modes, solverlib statuses).
- **P0, W-A2**: write the back-end protocol, about one page (fields, statuses, thread and
  warm-start rules), so worker B builds against it.
- **P1, worker B**: X16 first (half a day; it decides whether a second adapter can share the
  process on 3.14t), then X4+ instead of X4. X10 and X12 as before.
- **(b)** needs no P1 work: its experiments ride on X8 and X14 in P2.
- **Gate 1** adds the components "optimisation solver interface" and "numerical solve library"
  to the decision record. Gate 1 decides the first; Gate 2 decides the second.

## Not checked

- Whether `/root/alm_build/core1` still loads with the current venvs (the capture assumes it
  does).
- The cost of threshold/MTA code (estimated as an X2 item only).
- Platform sizes PC1–PC7 are estimates from file structure. I did not read the compiler's
  cache generator in depth or check the P-SCOPE prototype branch. Whether the incremental
  build's time is dominated by the trace is not checked.
