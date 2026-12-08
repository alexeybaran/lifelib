# Critique of PLAN-M2.md v5 (third critique)

Reviewed: `devnotes/alm/PLAN-M2.md` v5 (2026-12-08), against the owner's direction in its §0.
Checked against:
- the code: `core/model/cells_run.py`, `cells_liabilities.py`, `core/almcore/mandate/session.py`;
- the prior reports: `perf/REPORT.md`, `decisions/D-M0-wave1.md`, `experiments/p-scope/DESIGN.txt`,
  `experiments/x-levels/REPORT.txt`;
- the modelx-cython checkout (`/home/user/alm_build/review-plat1`);
- one short HiGHS script in `/root/.venv-alm`.

Only findings that would change the plan are listed. **[V]** = verified in code, a report or a
script; **[R]** = reasoned.

## Verdict

1. v5 reads the owner correctly: granular calculation and aggregated output. It works in most
   accepted findings, and it is the first version whose options match the direction.
2. Its new centre, "one stacked state Cell per month whose rows are reduced and dropped", cannot
   do what §3 and H3 promise in any modelx runtime today. Cells retain every month and there is no
   eviction. Where the month loop lives (in Cells or in one function) is the decisive choice, and
   the plan has hidden it in axis G as G2.
3. The 2x rule against A1+ is decided by what the timing counts, not by the architecture. B3's
   re-run needs much more state than "holdings at decision dates". Several components, including
   asset-dependent liabilities and integer quadratic problems, still cannot get a firm choice from
   the planned evidence.

## MAJOR findings

### M1. "Reduce and drop the rows; memory flat in months" is not achievable with one state Cell per month; the month-loop placement is the real axis-A choice

**Evidence**
- [V] `cells_run.py` carries state by recursion: `qty(t-1)`, `enc(t-1)`, `cash(t-1)`, `coll(t-1)`,
  `books(t-1)` and `last_decision(t-1)` (lines 226–517, 921, 938). A Cell `state(t)` that reads
  `state(t-1)` keeps every month cached.
- [V] D-M0 D5: "Recursion state: retain within the run … No window eviction". D4: "exports have no
  clear and no invalidation; clearing one value clears every dependent".
- [V] P-SCOPE lists "release inside a long recursion (5.1 R9)" as **specified, not built**, with
  the compiler changes it needs also unbuilt. modelx-cython's `dense_window` is a cache layout,
  not eviction (`config.py:112`).
- [V] Measured effects of retention:
  - X-LEVELS: one trial is 31.5 MiB, "dominated by the 600 qty vectors";
  - P-FIX: the remaining compiled monthly cost is "the new array retained each month" (21.7 vs
    8.7 µs per month).
- [R] So A2 as written retains the carried state of every month: holdings per lot, encumbrance,
  lot birth months, cash, collateral. That is roughly 0.2–0.3 MB per month at about 13,000 lots,
  or about 150 MB per run. It is linear in months, not flat. Dropping the granular *intermediate*
  rows works only if they never become a Cell value, i.e. if they are temporaries inside the
  formula.
- [R] Flat memory has two routes:
  - **(a)** the month loop runs inside one function or Cell per run or period, a scan of the form
    `step(carry, inputs) -> (carry, emitted)`. Months are then not Cells. That is the shape §6
    calls A5 ("engine outside modelx, only if A2 fails") and G2.
  - **(b)** a modelx and compiler feature (R9 or a bounded window), which is unbuilt in all three
    runtimes.

**Why it matters.** H3's "memory flat in months" will fail for A2 as specified. The only option
that passes is one the plan rejects on transparency in A5 and admits through G2. The choice
between "months are Cells" (inspectable, memory linear) and "months are a loop" (flat memory,
inspection through re-run) is never stated, so Gate 1 will decide it implicitly.

**Change.** Split A2 into two options and decide between them in X1/X3 with memory measured:
- **A2c**: a Cell per month; carry retained; slope measured.
- **A2s**: a step function; explicit carry; one Cell per run or period.

Price (b) as a third option: the R9 design exists, and the compiler work is the cost. Merge G2
into this choice (see M5).

### M2. The 2x rule against A1+ is decided by accounting scope, and A1+ is costly to build for no other use

**Evidence.** [V] W1 run 0 compiled, 13.93 s (`perf/REPORT.md` §1). [R] Keeping only what R1
(C1, aggregated output) needs:
- removed by **both** A1+ and A2:
  - read-back 3.39 s;
  - ladders 1.53 s;
  - unit tables 0.93 s;
  - rule 0.54 s;
  - shared decision steps 0.31 s;
  - held risk 0.39 s.
- **common floor**:
  - scenario and market 0.49 + 0.18 s;
  - load and bind 0.36 s;
  - monthly valuation arithmetic, about 2.5–3.6 M instrument-months × 289 ns = 0.73–1.05 s;
  - candidate strike 0–1.56 s, depending on what C1 buys when lines mature (the plan does not
    say);
  - liabilities 0.07–0.85 s.
- **what A2 removes**: per-call overhead and in-run slowdown on valuation (≈ 0.4 s), derivative
  margin (≈ 0.3 s), receipts (≈ 0.2 s), collateral (≈ 0.15 s), Cells (0.63 s → ≈ 0.03 s), and part
  of trade application.

**Estimate**
- A1+ ≈ 4.3 s and A2 ≈ 2.1 s, each plus candidates and liabilities. That is about 1.6–2.1x for a
  whole run, and about 3–5x on the monthly loop alone.
- The 2x verdict therefore turns on whether load, scenario, candidates and liabilities are in the
  timing.
- [V] A1+ does not exist. It is "Milestone I with its cheap fixes", and §10 forbids modifying
  Milestone I's code. Building it beside the original costs a worker for a comparator whose only
  use is this rule.

**Why it matters.** The rule can reject the stacked book at 1.8x for reasons unrelated to the
libraries. It also rates the architecture on one run's seconds, while the owner's criteria include
flexibility, transparency and scale.

**Change**
- Do not build A1+. Compare A2 against Milestone I's measured component model, which reproduces
  runs to within 7 % (`perf/REPORT.md` §2).
- State the threshold on the monthly-loop share, plus scaling in instruments (W1 at 5k and 50k)
  and in scenarios.
- Make the rule "A2 is not slower and keeps a stable state layout", with flexibility decided by
  G-4.

### M3. A re-run "from kept holdings" (B3, X6) cannot reproduce a run exactly with what §6 says is kept

**Evidence**
- [V] Carried state in `cells_run.py` that a re-run starting at month d needs:
  - holdings per lot with birth month (the haircut clock comes from `pk_origin`);
  - encumbrance (`enc` = min over history);
  - cash per currency;
  - collateral per netting set and currency, and the posting/call state (`coll`, `call_pre`,
    `vm_pre`);
  - the definitions of instruments struck during the run on that month's market;
  - `last_decision`.
- [V] Holdings change **monthly**, not only at decisions: monthly `reinvest`, the funding sale and
  maturities. This corrects my v3 critique M5 ("q changes only at decision dates under C1"), which
  v5 inherited.
- [V] `mandate/session.py`: the `warm` mode carries the previous HiGHS basis and is "equal to
  ~1e-9" of cold, not bit-equal. A re-run that re-decides from a cold solver can therefore differ
  by more than T-1's 1e-12, and can flip ties. The original run's decisions must be replayed from
  the trade record, or the basis must be kept.
- [R] Under J2 coupling, the liability state at d is also carry. So is any iteration state of a
  root finder (G).

**Why it matters.** T-5 and B3's "reconciles by construction" hold only if the carry is complete.
Today nothing defines the carry, and the warm-start basis is the kind of thing a re-run silently
gets wrong.

**Change**
- Make the carry an explicit library type: the `carry` of M1's step contract.
- A checkpoint is the carry at chosen months. B3 = run from a checkpoint with recorded decisions
  replayed, not re-solved.
- Run X6 on a period that contains a funding sale, a monthly reinvestment and an LP decision in
  warm mode.

### M4. Outputs as a library: v5 does not address the conflict with modelx's pull model or the non-additive outputs, and lists no comparable designs

**Evidence**
- [R] modelx computes on read. A reducer that lets the granular rows be dropped must run inside
  the state formula, so the output specification becomes a Reference read by the hot Cell.
- [V] An export "never clears values when a Reference is reassigned" (P-FIX defect 6, documented,
  not fixed), so changing the spec in an exported model returns stale outputs. In a compiled model
  the spec must be a bound, typed Reference.
- [V] B5 view Cells are the modelx-native form, and they need retained state.
- [R] Comparable designs that §6 omits:
  - actuarial platforms: run-level output-variable selection and accumulation level, with a
    re-run for detail (= B2 + B3);
  - JAX `lax.scan`: carry vs per-step emitted values;
  - simulation checkpoint/restart;
  - observer/sink callbacks.
- [R] T-1 holds by construction only for **sums**. Durations, yields, weights, maxima and
  percentiles across scenarios are not sums. They need a fixed reducer set (keyed sums, weighted
  sums, last, min/max) and ratios formed at the end.
- [R] Strategy inputs at decisions (ladders, risk, limits) are not outputs. The plan should say
  that the output spec never limits what a strategy can read in the step.

**Change**
- Define outputs as the `emitted` part of the step contract (M1), with a fixed reducer algebra and
  ratios composed after reduction.
- In X3, test that changing the spec in exported and compiled form gives fresh results.
- List the comparable designs in the outline with pros and cons.

### M5. G2 is A5 under another name, and X-LEVELS already answers much of G, S0 and H9

**Evidence**
- [V] G2 is "runs as plain function calls outside modelx Spaces". A5 is "engine outside modelx;
  only if A2 fails" on transparency. G2 meets T-2 formally (modelx holds inputs and results) but
  loses per-month inspection, which is the same trade-off as A5. Per M1 it may nonetheless be
  necessary, which is a reason to decide it in axis A, openly.
- [V] `experiments/x-levels/REPORT.txt` (not cited in v5) measured Spaces-based nested solves on
  3.14t:
  - silently serial when a child Space's formula binds References;
  - when parallel, 11.68 → 4.61 s minimum (6.31 s median) on 4 workers, i.e. 2.5x / 1.85x;
  - peak memory scaling with workers: 836 / 1,626 / 3,164 MB;
  - a relative Reference resolving differently live and exported;
  - compiled refusing 4 workers when a formula reads `_parent`.
- [V] §2's "2.7–3.3x on 4 threads" has no source in the plan. X-LEVELS's own figure is lower.
- [V] §5 marks compiled threads "supported" without these conditions.

**Change**
- Add X-LEVELS to §2 and to P0's prior-evidence table.
- Limit S0 to what it did not test: a compiled block inside a live or exported assembly.
- Drop the threads half of S0, and build X8/X9 on X-LEVELS's harness instead of re-measuring.
- Set G3's threshold from X-LEVELS.

### M6. J3 is not acceptable for liabilities that react to the asset side, and no experiment can show that loss

**Evidence**
- [V] `cells_liabilities.py:4`: "One-way coupled: the liabilities read `Market` …, never the"
  asset side.
- [V] `ARCHITECTURE.md:377`: crediting from portfolio yield "is not precluded: a trial may own a
  liability binding".
- [R] J3 (arrays from a separate run) handles scenario-driven dynamics such as rate-dependent
  lapses, because the arrays are per path. It cannot handle crediting from book yield, bonus
  declaration, lapses driven by the credited-versus-market rate, or management actions that read
  the portfolio. Those need a fixed-point iteration (cost × iterations) or a per-month exchange.
- [V] X14 runs on R1, whose liabilities do not react, so it measures J3's cost and none of its
  loss.

**Why it matters.** Participating savings business is a central lifelib use case. A "firm choice"
of J3 would be justified on a case that cannot show its failure.

**Change**
- Add J4: the liability block as a step component in the same carry contract (crediting rate in,
  cash flows and state out).
- Run X14 on a toy participating product with crediting = book yield. Compare J3 with a
  fixed-point iteration against J4, and against J2 if S0 allows it.

### M7. The optimiser gap is larger than "quadratic and integer": HiGHS cannot do both at once, and PuLP syntax has no quadratic terms

**Evidence**
- [V] HiGHS 1.16.0 in `/root/.venv-alm`:
  - a continuous QP solves (`[0.5, 0.5]`, objective 0.5);
  - the same problem with one integer column returns `"Cannot solve MIQP problems with HiGHS"`
    (`HighsStatus.kError`).
- [R] R5's quadratic tracking with any lot size or cardinality is an MIQP. D1-extended then has no
  back end for it. CVXPY needs SCIP or a commercial solver, and pyscipopt re-enables the GIL
  (X-OPT3).
- [R] PuLP's expressions are affine; there is no product of variables. "PuLP syntax extended to
  quadratic" is therefore a dialect of our own, and the owner's reason for PuLP (familiarity)
  covers only its linear part.
- [R] Multi-period problems are still absent from the six.

**Change**
- Put MIQP in or out of scope explicitly, and if in, name the back end.
- State the quadratic syntax as an extension and show it to the owner at Gate 1.
- Replace one of the six problems with a two-period problem.

### M8. By Gate 2, several components can still be chosen only by argument, and the order biases two choices

Assessment by component [V for what the plan contains; R for the judgement]:

| Component | Firm and justified by Gate 2? | Gap |
|---|---|---|
| Monthly calculation | **No** as planned | month-loop placement untested (M1); the 2x rule mis-posed (M2) |
| Outputs | **No** | chosen at Gate 1, but X6 (B3) runs in P2; B5 untested; B4 untested on 3.14t (`pyarrow`/`polars` absent from `.venv-alm-ft` [V]) |
| Optimisation | Partly | MIQP and multi-period (M7) |
| Assembly | Biased | X12 runs in P3, after the skeleton is built E2-style, so E1/E3 lack library support. One worker writing E1→E2→E3 learns as it goes; vary the order or use two workers |
| Solve, parallelism | Redundant | X-LEVELS already answers much of it (M5) |
| Kernels | Circular | X13 passes if it "scales as measured in S0" |
| Compiled / liabilities | **No** | reacting liabilities untested (M6) |
| Policies | Yes | X15; use the G-4 scenarios as its "what a change needs" |
| Irregular assets, rebalancing, instruments, market | Yes | by X5, X10 and prior evidence; F2 and C2 are argued (acceptable if stated) |
| Scenario | Argued | memory of many-scenario arrays for R5 is never measured |

**Untested and decisive:**
- where the month loop lives (M1);
- completeness of the carry (M3);
- reacting liabilities (M6);
- output-spec changes in exported and compiled models (M4).

**Redundant:**
- building A1+ (M2);
- the threads half of S0, and parts of X8/X9 (M5).

**Cost.** P2 builds five assemblies in three runtimes and runs six experiments with 1–2 workers.
Compiled builds take 238–273 s each, with full trace coverage per assembly. P2 is the largest phase
and is uncosted.

**Change**
- Move X3, X6 and the A2c/A2s split to P1, so outputs and calculation are decided together at
  Gate 1.
- Run X12 before the skeleton fixes a style, with the order varied.
- Cut A1+ and the duplicated thread work.
- Compile only R1 and R3 in P2.

## MINOR findings

- **m1. C1 does not say what is bought when lines mature** (new par instruments struck on the
  month's market, as in Milestone I, or only existing lines). It decides whether R1 pays the
  candidate strike (1.56 s in W1 run 0) and whether lots grow during the run. [V/R] Fix it in §6 C.
- **m2. H3's "within (P0) of the no-output floor"** is undefined when the strategy itself reads
  granular inputs. Define the floor as a run with the minimal emitted set. [R]
- **m3. §3's "memory does not grow with months"** conflicts with "always kept: trade record and
  holdings at decision dates", and more so once the full carry is kept (M3). State a slope bound
  instead. [R]
- **m4. A3's "about 400 MB at W1 size"** is my estimate from v3, not a measurement; label it. [V]
- **m5. T-1's "zero different decisions"** between detail and aggregated runs holds only if the
  strategy reads nothing whose summation order depends on the output level. Say that the
  strategy's inputs are computed independently of the spec. [R]
- **m6. Earlier critiques.**
  - Worked in correctly [V]:
    - budget instead of targets;
    - no look-ahead (measures read expected flows);
    - the non-linearity inventory (X2);
    - the diagnosis of call granularity (§2);
    - the gap test instead of a bake-off, and PuLP syntax;
    - the mixed tolerance;
    - S0 first, J3 listed;
    - evidence classes per component;
    - the 14–91 ns figure.
  - Distorted or dropped:
    - "holdings at decision dates" (my own v3 error; M3);
    - "thresholds from measurement" without a source (M5);
    - "threads: compiled supported" without X-LEVELS's conditions (M5);
    - v3 M7's request to measure kernels on 3.14t is now circular (X13).

## Biggest unnamed risk, and the single change

**Risk.** The plan assumes one stacked state Cell per month can be granular, flat in memory,
inspectable per month, thread-parallel and identical in three runtimes. On the project's own
evidence, modelx today gives at most three of those five:
- Cells retain every month;
- there is no eviction;
- live modelx cannot run threads;
- references resolve differently live and exported.

The milestone could choose A2 at Gate 1 and find in P2 that the outputs, B3 and parallelism
choices all depend on a loop placement nobody decided.

**Single change.** Make a **step contract** the central choice and test it first in P1: `step(carry,
inputs, policies, strategy) -> (carry, emitted)`, with two placements, months as Cells (A2c) or
the loop in one Cell per run or period (A2s). It decides four things at once:
- A: where granular work runs;
- B: outputs are the emitted values, and B3 is a re-run from a carry checkpoint;
- G: whether runs are functions;
- J: liabilities as a step component.

## Found sound

- §0's reading and the withdrawal of composite cohorts; one clean version. [V]
- Granular calculation with reduction in the same pass, as the route to T-1. [R]
- The D1-extended gap test and the decision not to repeat the bake-off. [V: X-OPT3/4/5, D-M0
  line 462]
- Evidence classes per component, X12, X13 and X15 added, S0 placed in P0. [V]
- A3 as an optional layer, decided only where runs share a path (R4). [R]

## Not checked

- The A2 timing and memory estimates (reasoned from `perf/REPORT.md` unit costs; not run).
- Whether pyarrow or another columnar writer works on 3.14t without re-enabling the GIL.
- PuLP's handling of quadratic expressions (PuLP is not installed; stated from the library's
  design).
- Whether the R9 in-recursion release could be built and compiled within the milestone.
