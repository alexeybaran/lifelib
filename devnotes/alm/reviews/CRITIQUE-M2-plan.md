# Critique of PLAN-M2.md (Milestone II: selecting the target architecture)

Independent adversarial review, 2026-12-08, of `devnotes/alm/PLAN-M2.md` at `c57f3d3d`.
Evidence: the documents and code named in the brief, the M0 experiment reports and decision
record (`experiments/x-*`, `decisions/D-M0-wave1.md`), the ABS-2 loan library, and one probe
of live modelx (command below). Nothing was built; no full-size run was made.
Tags: **[V]** verified (I read the line or ran the command), **[R]** reasoned (inference).

## Verdict

1. The axes are the right ones to ask about, but the plan does not cite what M0 and M1 already
   measured. It re-asks settled questions (A5, trial spaces, LP basis reuse, incremental rule
   book, loan-kernel attribution) and leaves the real floor unexamined.
2. The performance targets do not survive the measured component table. Taken one by one,
   the components that no listed experiment touches already add up to the trial target, sit
   above the single-projection target, fill the whole Bermuda wall target with path set-up
   alone, and exceed the ABS budget. The Bermuda target is also set on the rule, not on the
   default inner strategy (the LP).
3. The method favours the lead candidate. The baseline is not optimised; flexibility is
   measured on the skeleton but only estimated on M1; the monthly chain is called "static" when
   it is the code that changed most; and H10 as designed would introduce look-ahead.
   Fix the order: desk budget, owner answers and an optimised status quo first, and only then
   decide whether a migration is needed at all.

---------------------------------------------------------------------------------------------

## MAJOR findings (ranked)

### M1. The targets are below the floor set by components no experiment addresses

**Trial, 1.35 s.** [V] (arithmetic on `perf/REPORT.md` §3, lines 333-351). Take the per-trial
seconds of the components that no hypothesis reduces: shared decision steps 0.412, plan checks
0.062, candidate pool valuations 0.143, valuation with risk of held cohorts 0.206, funding sale
0.032, cohort creation 0.014. Add the rule, 0.480, which the target's own row leaves to the
stretch ("rule's bookkeeping made cheap"). The sum is **1.349 s**, which is the target, or
1.16 s after the report's ×0.86 proxy-to-trial scaling. That leaves 0-0.2 s for everything
A2 is meant to shrink: monthly valuation, receipts, margin, collateral, haircut clock, trade
application, ladders, unit tables and Cells, 5.0 s today. Of those, monthly valuation is mostly
arithmetic (M8), and no experiment shows it falling below about 0.5 s per trial.
"Decide: shared steps" (posting, buffer, mandate objects: `decision.to_mandate_objects`,
`post_buffer`, `post_bracket`) is not covered by any of H0-H20 (H0 profiles the rule, not the
shared steps).

**Single projection, 3.5 s (stretch 2.0 s).** [V] (`perf/REPORT.md` lines 50-81, measured
column, W1 run 0). The rows A2 leaves alone: load and bind 0.36, scenario and market 0.49,
market contexts 0.18, liabilities 0.85 (0.63 + 0.15 + 0.07), rule 0.54, shared steps 0.31,
plan checks 0.06, held-cohort risk 0.39, opening receipts 0.04, funding sale 0.02, cohort
creation 0.01. Together **3.25 s**. With the candidate pool at H11's own target (0.4 s) the
total is 3.65 s before any monthly work, ladders, unit tables, Cells or read-back. The target is
therefore infeasible as stated, and the stretch (2.0 s) is below the floor.

**Bermuda, 15 s on 4 workers.** [V] + [R]
- Path set-up (market, liabilities and their key-rate sensitivities, candidate pool strike,
  opening-cohort valuations) is run 15 minus run 16: 15.05 − 10.10 ≈ **4.95 s per path**
  (`perf/REPORT.md` lines 195, 224).
- `bermuda/REPORT.md` reports the same thing: first trial 10.9 s compiled against about 5.8 s
  in steady state (line 201).
- Nine paths on four workers leave one worker with three paths (`bermuda/REPORT.md` lines
  196-197, 277: "the four-worker wall is the worker with three paths"). That worker needs about
  15 s of set-up before its first trial.
- No experiment targets path set-up. The 15 s target cannot be met without one, or without
  finer-grained parallelism than one path per task.
- E2, as written, makes this worse: "base path solved first and its ratio applied to the
  others" adds a serial step to the critical path.

**The Bermuda target uses the wrong inner strategy.** [V] The default inner strategy is the LP
(`frameworks/bermuda/assumptions.py:25,114`: "'exact' ... **the default**, owner 2026-12-03").
The plan's targets and §2 use the rule (69 trials, 110.5 s). The LP's HiGHS solve plus build is
1.28 + 0.36 s per W1 run (`perf/REPORT.md` lines 92, 102), and STRUCTURAL-DESIGN itself
estimates an LP trial at 2.5-3 s. The production configuration has no target.

**ABS, 10 s.** [V] (`perf/REPORT.md` lines 269-281). The ABS components other than the loan
kernel are supplier Cells 7.23, tranche leg books 2.93, spread risk 1.40, tranche valuation
0.10, contexts 0.04 and calibration 0.01: **11.71 s**. That is above the 6.5 s left once the
core meets its 3.5 s target. H16 and H17 address only the loan kernel, and F5 (a waterfall
kernel) has no hypothesis. The target needs F5, which §6 itself says costs transparency.

**Basis mismatch.** [R]
- "5.5 s" is the workers' summed path-solve time divided by the trials, so it includes the
  amortised path set-up of about 0.65 s per trial (`bermuda/REPORT.md` line 43).
- "1.35 s" comes from STRUCTURAL-DESIGN's estimate for a run-16 trial, which excludes that
  set-up.
- §2 row 2 uses the proxy's 6.35 s.
- Risk 5's "run-time breakdown page" is not in the repository (`grep -rl 1.35` finds only
  unrelated files), so the target arithmetic cannot be reproduced.

*Change.* Replace §3.1 with a **component budget** for each calculation, in the priority order
the owner sets:
- Bermuda with the LP, Bermuda with the rule, single projection, and ABS.
- One row per component of `perf/REPORT.md` §1 and §3, with path set-up and the
  critical-path worker as rows.
- For each row: today's seconds, the experiment that addresses it, and a plausible
  after-figure.
- Targets are the column sums. Components below 5 % of a prioritised calculation get no
  experiment.

This is a half-day desk task, and it belongs in P0.

### M2. The plan re-tests questions that M0 and M1 already answered, and claims as new what already exists

[V] for each row:

| Plan item | Already answered / already built | Evidence |
|---|---|---|
| A5 / H3 / X3 (scalar Cells compiled vs kernels, "unknown") | Rejected for standard assets: 3.4-8.4x slower than the batch kernel on one thread; the plain style retains 1.18 GB. H3's pass bar ("within 3x") is already failed | `decisions/D-M0-wave1.md` D1 (lines 27-31); `experiments/x-unit/REPORT.md` lines 5, 145 |
| H6 / X6 call overhead, records from compiled Cells | Boundary is 3-4 % of an inner trial at 5,000 instruments; record build 115 ns, attribute 39 ns; a typed cimport saves about 1.1 µs per month; D3 defers cimport | `experiments/x-cost/REPORT.md` §2; D-M0 D3 |
| §5 point 6, X6 "trial spaces created and released" | Works in compiled M1: `Trial[b, k]` with a real `b` (dictionary cache, nothing to declare), `del Trial[b, k]` inside the collect item; peak RSS flat after the 14th trial | `bermuda/model.py:143-151`; `bermuda/compile.py` header; `bermuda/REPORT.md` lines 303, 305 |
| §4.1 Tier 3 "`Book` with incremental `sell`, `buy`, `unsell` ... O(changed rows)" and D2/H8 | Exists: `mandate/rules.py:54-210` `_Book` with `sell`, `buy`, `unsell`, `unbuy`, `convert`, keeping key-rate, ladder, value by currency, margin, cash, limits and turnover incrementally. §2's "booking one trade at a time" misdescribes it | `rules.py:54-210` |
| D5 "persistent solver model, reuse the basis" | Exists: `mandate/session.py` (`cold`/`reuse`/`warm`) and the 'fast' inner strategy. Measured: fast is no faster than exact per path (69.7 vs 71.6 s, path a) | `session.py:1-35`; `bermuda/REPORT.md` lines 245-254 |
| §2 "Not known: the cost split inside the loan kernel"; F2 "not profiled yet"; H16 | ABS-2 profiled it by ablation (S-curve `exp` 11.9, `log1p`/`expm1` 17.2 + 15.1 of 49.7 ns per loan-month-view), took it to 12.3 ns, and added threads (GIL released; 4 threads give 2.8x). ABS-3 runs `threads=1` | `experiments/abs2/REPORT.md` lines 14-18, 85-100; `loanlib/api.py:71-79`; `abs3/absmodel/build.py:65` |
| F4 / H17 (reuse between views) | Prefix sharing between the views of one node exists (`same_prefix`); exact-key sharing of prepayment tables exists | `loanlib/api.py:112-120, 150-160` |
| Owner question "must required assets be reported per path" (decides E3) | M0 recorded: "Requirements kept per path (the capital calculation needs base and worst separately)" | D-M0 D18 (line 106-108) |
| H13 monotonicity | Scanned on small fixtures (12 of 12 monotone, ±5 % and ±1e-4); lot sizes break it (M0) | `bermuda/REPORT.md` "Monotonicity, scanned, not assumed"; D-M0 D13 |

*Change.* Add a "prior evidence" table to §2. Then:
- Drop X3 (cite D1).
- Drop the trial-space half of X6 and fold the rest into P2.
- Restate D2/H8 as "make the existing `_Book` cheaper". Its cost is numpy calls on small index
  arrays per trade (`rules.py:103-134`: about 15 numpy calls per `sell`) and needs X0 before
  any multiplier is claimed.
- Drop D5 unless X0 shows LP build time matters (the warm mode already exists and bought
  nothing).
- Replace X16 with "ABS-3 with `threads=4` plus the 769 µs × 5,898 = 4.5 s fixed cost per
  loan-kernel call (`perf/REPORT.md` line 269)". Explain the 12.3 ns (ABS-2 bench) against
  27 ns (in run) gap before tuning arithmetic.
- Scope X13 to W1, and only if E3 survives D18.

### M3. H10, as designed, introduces look-ahead and cannot pass its equality test

[V] STRUCTURAL-DESIGN line 66 and H10 take ladders "from the block receipts R (cumulative sums
over the window)". In the code:
- `R` is **realised** cash per unit on the path's fixing table: `assetlib/risk.py:192-207`
  `receipts(book, fix, m0, nm)`, documented as "on one path's fixing table".
- The ladder is **expected**: floating coupons fixed after the decision date are forward-
  projected on the context's projection curve (`portfoliolib/decision.py:326-398`), and the
  flow-book branch uses the supplier's expectation as of the node (lines 337-346).
- `cells_run.expected_receipts` says it explicitly ("floating coupons forward-projected,
  supplied rows' expectations as of the node", `cells_run.py:1105-1116`).
- W1 holds FRNs (10 % of the mix, `model/universe.py:236`), swaps, asset swaps and ABS rows.

A ladder built from `R` therefore uses future fixings: look-ahead. The project has already
fixed this class of bug once (`7697fffa` "supplied rows carry expectations as of each node (no
look-ahead)"). H10's "equal to 1e-12" will fail on every floating leg. The 2.5 s → 0.2 s
estimate assumes a design that is unsound.

[V] There is also a much cheaper win that is not listed:
- `expected_ladder` runs about **3.2 times per held cohort per decision**: 3,147 calls per
  trial against 970 held-cohort valuations (`perf/REPORT.md` lines 201, 209).
- In code: `unit_table` computes `ns.lad` (`decision.py:447`); `window_receipts` →
  `expected_receipts` calls it again, plus once more for the derivative view
  (`cells_run.py:1110-1115, 1144-1147`; `cells_decision.py:157-165`).
- The same future flows are forecast three times, with different bucket edges.

*Change.*
- Restate H10 as a **forecast-ladder kernel** over the stacked flows of the held book, one call
  per decision, with no look-ahead, equal to today's ladders to 1e-12.
- Add a look-ahead test: perturb fixings after the decision date and require an unchanged
  ladder.
- Add the de-duplication (one forecast per cohort per decision, bucketed twice) as an A1+
  quick win (M6).

### M4. §4 calls the monthly chain "static"; it is the most-changed code in the project

[V] Change history (two days of commits, so it reflects review rounds and owner decisions, which
is exactly what M2 and M3 will see):

| File | Commits |
|---|---|
| `model/cells_run.py` | 38 (most of any file) |
| `portfoliolib/decision.py` | 23 |
| `cells_decision.py` | 25 |
| `rules.py` | 21 |

The `cells_run.py` changes include nine owner decisions on monthly behaviour:
- buffer definition: `3a06c975`, `d05b3cc4`, `b81c9818`;
- operating cash on the total portfolio: `906728c3`;
- monthly reinvestment to the SAA target: `e2636d9a`;
- haircut rate by holding period: `2f5c3f7d`;
- funding on relief: `d905d690`;
- sweep after variation margin: `6af5ca9b`;
- margin call in a decision month: `3e30009c`.

None of these is an accounting identity. They are monthly **policies** that sit inside "monthly
accounting". §4 row 5 sends them to "typed kernel over one stacked book", which is k1-k5 and A3.
That freezes the most volatile logic in the slowest-to-change tier, against §3.2's flexibility
goal and T-6.

[R] A3 can be decided at the desk. W1 and the Bermuda trials have funding sales, margin calls,
haircut clocks and monthly reinvestment in non-decision months (`perf/REPORT.md` rows
"Funding sale", "Trade application 649 months"; `cells_run.py` `reinvest_sold`). A 12-month
block kernel would have to contain strategy-like logic, which the plan's own constraint
excludes ("the strategy interface stays a Python interface").

*Change.*
- Split row 5 into "identities: receipts by currency, MTM per netting set, value, trade cash
  (static, kernel)" and "monthly policies: funding rule, sweep, buffer, floor, reinvestment,
  haircut schedule, merge (iterative, Python called from the monthly state Cell)".
- Move "decision inputs" from semi-static to iterative (23 and 25 commits).
- Kill A3 at the desk and drop X2.

### M5. Missing axis: state retention and lifetimes

[V]
- ARCHITECTURE §5 and §7 (C4, C5) and M0 D4/D5 made scope lifetimes a first-class choice.
  PLAN-M2 has no axis for it.
- The evidence says it matters more than call overhead. P-FIX found the compiled inner trial's
  Cell layer dominated by first-touch page faults of a new retained array per month (about
  15 µs per month, 48 % of the trial). Its remedy is a bounded retention window, not code
  generation (`experiments/p-fix/NOTES.txt:218-248`).
- A kept trial costs +450 MB; released trials keep memory flat (`bermuda/REPORT.md` line 303).

A2 conflicts with this directly. T-1 and H4 want lazy views over *stored* monthly state:
- A per-month record holds q over about 15k rows, collateral and metrics.
- Block tables of pv/pvc/pvd per row per month reach about 15k × 600 × 3 × 8 B ≈ 216 MB per
  run if kept for views.

T-2 adds another constraint. An "append-only" stacked book whose arrays are shared between
months must never be mutated in place once a Cell has returned it: live modelx caches the object
and does not copy it. C3 (preallocated capacity filled month by month) breaks this unless every
month's state is a copy or a slice.

*Change.* Add **axis H, retention**:
- H1 keep everything (today);
- H2 keep decisions and block checkpoints, recompute monthly views on read from the nearest
  checkpoint (replay-style);
- H3 bounded window plus declared read-backs (P-FIX's ring);
- H4 per-scope release (P-SCOPE).

X4 must report peak RSS and run time with views both read and unread, and X7 must test the
immutability rule.

### M6. The comparison is biased toward the lead candidate, and the strongest alternative is missing

[V]/[R]

1. **No optimised status quo (A1+).**
   - A1 is the M1 code as measured. A2 is measured in a numpy harness with its estimated
     improvements.
   - Changes that need no new architecture are not on the list:
     - de-duplicate ladders (M3);
     - stack held cohorts per decision into one `unit_table`, one `value_risk` and one ladder
       call. `held()` loops per cohort today (`cells_decision.py:150-170`), and unit tables
       carry 272 µs of fixed cost per call;
     - the existing `MergePolicy` knob (`spec.py:60-69`; Bermuda uses `threshold=12`,
       `assumptions.py:163`) at a lower threshold, keeping the shared opening cohort out of
       the merge. This cuts the 12,000 cohort-months directly;
     - share purchased cohorts' unit values per path. Units bought from the per-path struck
       pool have path-determined per-unit values; ARCHITECTURE §3's `UnitEconomics` ("funding
       trials on one regulatory path reuse one UnitEconomics") is the original design, and
       `bermuda/REPORT.md` lines 198-200 says the same. This takes the purchased cohorts'
       monthly valuation arithmetic (about 0.58 s per trial, M8) out of the trials;
     - month-DF tables for valuation (X-COST §3: 8.6 → 1.3 ns per flow where flows fall on
       whole months);
     - `threads=4` in the ABS loan kernel.
   - Without A1+ the plan cannot show that a migration is needed.
2. **Flexibility is measured on one side only.** §3.2 carries the scenarios out on the skeleton
   and *estimates* them on M1. The skeleton changes only the monthly chain and the decision
   inputs (§1.2), so F-a (instrument family: `legkern`, `books`), F-b (rule step: `rules.py`),
   F-c (user strategy: interface unchanged) and F-d (framework stub) mostly touch code the
   skeleton leaves alone. X20 cannot tell the candidates apart, and the lead cannot lose it.
3. **Thresholds come from the lead's own estimates.** The 0.4 s, 0.2 s and 1.35 s figures are
   STRUCTURAL-DESIGN's. The tests ask whether the design estimate is right, not whether the
   design beats an alternative.
4. **The tie-break rule is undefined.** §8 says "within 30 % the more transparent one wins",
   but T-1 to T-6 are pass/fail, so "more transparent" has no ranking. "Compiled within a
   stated tolerance" (T-3 kill rule) lets each option set its own tolerance.

*Change.*
- Add A1+ as an option and measure it in P1 on the real model. These are small, local changes.
  Make "A2 beats A1+ by ≥ 2x on the prioritised calculation" the migration criterion.
- Choose the X20 scenarios from M1's own history so they touch the monthly chain and decision
  inputs: a new monthly policy, a haircut schedule change, a new buffer definition, non-cash
  collateral, F-e.
- Run each scenario on both M1 and the skeleton, by an agent that built neither, and record
  tokens and rebuilds.
- Fix one numeric tolerance for T-3 in advance (1e-12 relative on values, zero flipped
  decisions).

### M7. Compile and trace costs are missing from §5 and §9, and so is the "compile only where it pays" option

[V]
- The compiled runtime needs the **designed trace sample** to visit every core Cell, or the
  build fails: `check_coverage` and 15 trace runs, 900-914, covering haircuts, flow books,
  merges, margin calls, funding sales and forward views (`model/compile.py` SAMPLE docstring).
  `compile.py` changed 26 times and `bermuda/compile.py` splices it.
- Every rebuild is a full rebuild: 238-273 s, because `--incremental` is unsafe
  (`REVIEW-plat1-first.txt` M1; RESULTS-M1 open minors).
- `bind` silently skips References present in only one model (RESULTS-M1 open minors). A
  skeleton that adds References risks wrong results with no error.

Three consequences follow.
- (a) P2's "walking skeleton in three runtimes" needs either a stacked book that supports every
  branch of the trace runs or a new trace sample. Either way this is the costliest piece of
  M1's machinery, and §9 sizes it as one phase.
- (b) §4.1's "never [rebuild] for a Tier 3 change" contradicts §4: the iterative reports
  ("lazy view Cells"), framework Cells and ABS waterfalls (Cells) all live in Cells. Each
  change to them is a full recompile plus a trace-sample edit.
- (c) A strong alternative is missing: **G4, do not compile the asset and portfolio model**.
  Compile only the liabilities (and the ABS supplier) as collected sub-models, and run the core
  exported or live with compiled kernels. The evidence:
  - compiling the portfolio gains nothing (8.61 vs 8.56 s, `perf/REPORT.md` lines 27-31;
    X-SKEL H4: 1.02-1.03x);
  - compiled asset Cells cost 10.3 µs per evaluation against 7.8 µs exported
    (`perf/REPORT.md` lines 62, 130);
  - with A2, the plan's own §5 point 3 says the runtimes differ by milliseconds.

  G4 removes the 4-minute rebuild from every asset-side change and removes the trace-coverage
  burden for the core.

*Change.*
- Add G4.
- Make "does the asset side need the compiled runtime at all?" an explicit P1 question: time A2
  exported against compiled in X1/X6.
- Budget the trace-sample rework in P2.
- Adopt the checked `modelx_cython.bind` before any skeleton adds References.

### M8. X1 can pass by moving the expensive arithmetic out of the measurement

[V]
- The 2.3 s of monthly work in W1 run 0 is mostly **valuation arithmetic, not call overhead**:
  11,958 calls × 305 packages × 289 ns ≈ 1.05 s of the 1.18 s valuation row
  (`perf/REPORT.md` line 59).
- In the trial: 12,018 × 168 × 285 ns ≈ 0.58 s of 0.78 s (line 203).
- §2 row 3 ("the arithmetic is a small part") is wrong for the largest monthly component. It
  holds only for receipts and collateral.
- X1 replays "stacked k1-k3". k3 consumes `pv_t` from block tables made by **k4**
  (`STRUCTURAL-DESIGN.md` lines 41-42), and no experiment times k4.
- STRUCTURAL-DESIGN assumes k4 costs about 0.2 s, about 5x below today's per-flow cost.
  X-COST measured 8.6 ns per flow with per-flow interpolation (`x-cost/REPORT.md` §3), which
  matches today's 289 ns per package.

*Change.* X1 must include k4 (block valuation over the run's cohorts) in its time, or H1 must be
restated as "k1-k3 given values". The valuation lever (path-shared unit values, month-DF tables)
must be a hypothesis of its own.

### M9. The order puts the decisive inputs last

[R] Gate 1 asks the owner four questions *after* P1. Each one changes which P1 experiments are
worth running:
- the no-compiler user: X5, B1 vs B5, G;
- per-path reporting: X13, E3. M0's D18 already answers part of it;
- free-threaded Python: X15, E6;
- priorities: X11 (single projection only), X16-X17 (ABS only), X12 (Bermuda only).

The plan lists 21 experiments, a three-runtime skeleton and five change scenarios, under a
"token economy" rule.

*Change.* Sequence and cuts:
- **P0**:
  - owner questions;
  - component budget (M1);
  - prior-evidence table (M2);
  - X0, limited to the rule, the shared steps and the run-15/run-16 path set-up.
- **P1**:
  - A1+ on the real model (M6);
  - X1 with k4 (M8);
  - forecast-ladder kernel H10' (M3);
  - X12a/b;
  - ABS `threads=4` plus fixed-cost check.
- **Gate 1**: is a migration needed at all? Is the asset side compiled? (M7)
- **P2**: skeleton only if A1+ falls short of the budget.
- Cut: X2 (desk-killed), X3 (D1), X7 (desk), X14 (desk), X16/X17 as designed, X18 (an M1
  remedy that is already known, "a generic trial Space and a supplier hook": engineering for
  the migration milestone, not an architecture question), X9's readability panel.
- Merge X5 into X1, X6 into P2, and X19 into the budget (M1).

---------------------------------------------------------------------------------------------

## MINOR findings

m1. **§5 table, "about 10 µs when the Cell's work is a library call"** misreads the report. The
10.3 µs (compiled) and 7.8 µs (exported) are the Cells' *own* code, measured *outside* every
library call (`perf/REPORT.md` lines 444-446, 454-461) [V]. Python object work inside asset
Cells is expensive in both runtimes; this is part of what A2 must remove.

m2. **Live modelx cost "not measured"**: it takes a second. [V]
`HOME=/root /root/.venv-alm/bin/python -c` with a 20,000-call leaf Cell and a 5,000-deep chain
on modelx 0.33.0 gave **leaf evaluation 2.87 µs, hit 0.51 µs, chained evaluation 3.39 µs**.
That is about 6x the 0.55 µs per exported liability evaluation. §5 point 3's "live model runs
at full size at nearly compiled speed" therefore holds for an A2 asset side only. Live
liabilities at W1 size are about 65 M × 3.4 µs ≈ 220 s plus formula work [R].

m3. **ABS facts in §2.** [V]
- "1.19 billion loan-months" is loan-*view*-months; loan-months are 770.6 M (line 303).
- "80 M evaluations (54 ns each)": 54 ns is the small-model prediction. Measured is about
  91 ns (line 504-506).
- H16's "≤ 5 ns per loan-month" is therefore ambiguous (5.4x or 8.5x). Per ABS-2's ablation it
  is below the transcendental floor without approximations, which would break bit-equality.
- The loan kernel is ABS-2's `experiments/abs2/loanlib`, not `abs3/abslib` (§4 row "Loan
  projection"; `abs3/abs3_path.py:2,22`). A production dependency lives in an experiments
  folder, which axis G should cover.

m4. **Memory.** [V]
- §3.1 says "1.7-1.8 GB per worker". The final Bermuda table gives 2,211-2,435 MB
  (`bermuda/REPORT.md` line 40-41).
- E6/H15 "removes 1.7 GB per worker / RSS not multiplied by workers" is wrong in kind: per-path
  caches (1,427 → 2,408 MB over the first 14 trials, line 303) belong to the path, not the
  process. Four threads solving four paths hold four sets.
- Restate the H15 pass condition as RSS ≤ shared + 4 × path caches.

m5. **H15's 3.4x bar** is above anything measured on this host: collect 2.7-3.3x (D-M0 D11),
4 processes 3.2x (`bermuda/REPORT.md` line 197), while the host has slow spells
(`perf/REPORT.md` §6) [V]. Expect a false fail. Compare threads against processes on the same
work instead. 3.14t also needs separate builds of the compiled model, almcore kernels and
loanlib, plus a free-threaded `highspy` for the default LP strategy [R; `highspy` on 3.14t not
checked].

m6. **H19 misattributes the 17 s.** [V]/[R] It is not "what repeats per worker". The four-worker
wall is the worker with three paths (`bermuda/REPORT.md` line 277), plus loading. A
longest-processing-time assignment of the nine per-path seconds in that report (lines 245-254,
rule) gives a maximum of 214 s against a mean of 177 s: imbalance, not repeated work. Path set-up
(M1) sits *inside* the per-trial figure. Fold X19 into the budget.

m7. **H12 contradicts the plan's own evidence.** [V]
- §2 row 10: a guess within 0.01 % still takes 5 trials.
- The owner fixed xtol = 1e-7 of the liability value (`bermuda/REPORT.md` lines 142-147).
- Certification needs feasible and infeasible trials within xtol of each other, so at least 2
  trials even with a perfect guess.
- "≤ 4 trials from a 0.5 % guess" needs a stated solver change (for example a Newton step on
  the roll-forward slope, then a two-sided close). Otherwise lower the bar to "≤ 5".
- §2 row 10 is sourced to "this session": commit its script and data or drop the row.

m8. **No pass thresholds** for H5, H7, H18 ("measured") or H14 ("—"), despite §7's "states its
pass threshold in advance" [V].

m8a. **X0 is partly done.** `perf/results/attribution.json` `decide_units.run0_rule.parts_full_pool`
already splits a rule decision [V]:

| Part | ms per decision |
|---|---|
| `rule.decide` | 12.5 |
| `post_units` | 1.62 |
| `to_mandate_objects` | 0.34 |
| `post_buffer` | 0.26 |
| bracket | 0.02 |
| inclusive median | 15.8 |

Only the inside of `rule.decide` is still unknown. Start X0 from the captured decisions of
`perf/units_lib.py`, which already re-decides on captured inputs, rather than building a new
capture.

m9. **The graduation path's "bit-equal plans uncompiled, then compiled" is not achievable in
general.** [V] The pure-Python and compiled kernels already differ by about 1e-10
(`bermuda/solve.py` `TrialSummary` docstring). A numpy reference and a loop kernel sum in
different orders.
- Use a tolerance plus a count of flipped decisions, as risk 3 already proposes for X1.
- Stale-binary hazard in the "fast iteration loop": the `.so` shadows the `.py`
  (`build_ext.py`: `.py` renamed to `.py.src`), and builds are reused by folder, not by source
  hash (RESULTS-M1 open minors). An edited Tier 1 file can silently have no effect. Key builds
  by source hash, as ABS-3 already does (`abs3_path.py:9`).

m10. **"B1 with numpy fallback" plus "reference implementation in numpy"** means two kernels per
function with different numbers [R]. A user without a compiler would get different results,
possibly with flipped decisions. Make the numpy reference *be* the fallback (one second
implementation, not two), and state its tolerance.

m11. **§5 point 4, "picklable if workers are processes"**, is not a requirement today [V/R].
Process workers solve whole paths, and only `TrialSummary` tuples and results cross
(`bermuda/model.py:143-151`, `run.solve_processes`). The requirement appears only if E4
checkpoints move between workers.

m12. **H11** concerns the single projection only: in trials the pools are already path-level,
0.14 s per trial [V]. The pool row is dominated by its per-candidate cost, so "batched per
decision" (already one call per decision, 49 calls) does not explain 1.5 → 0.4 s. State the
mechanism [R].

m13. **H17/F4** fail at the desk [R]. Prepayment reacts to node-conditional rates
(`abslib/params.py:45-48`, `market.py:4-11`), and the realised loan state at v+1 is not the
view-from-v projection. Successive nodes' views do not share tails. The within-node prefix
sharing already exists (M2).

m14. **Cross-references and stray facts** [V]:
- §1.1 "each architectural axis in §5": the axes are in §6.
- §4.1 "H5, H8, H9 and H20 in §6": they are in §7.
- The rule has 60 `for`/`while` statements, or 98 `for` tokens including comprehensions, not
  "about 100 loops".
- §3.1 ABS baseline 59.5 s against RESULTS-M1 55.8 s: state which.

m15. **F-c and the T-6 readability rating (X9)** need an independent reader, which is another
agent round that the owner's "one review" rule does not budget [R]. Replace it with a check:
the rewritten step has no more than N lines over the original, with no new state.

m16. **The live-runtime transparency claim T-1** ("reach the holdings ... by reading Cells in
live modelx") assumes the live model can be run at W1 size. Under A2 that is true for the asset
side. The liabilities (m2) mean a live W1 run is minutes, so T-1 should name the runtime it is
checked in [R].

---------------------------------------------------------------------------------------------

## Missing alternatives and axes (summary)

**Missing axes:**
- **H, retention and lifetimes** (M5).
- **I, numerical acceptance**: one tolerance and a flipped-decision rule for every change of
  summation order, kernel graduation or fallback (m9, m10). Today each experiment states its
  own.
- **J, parallel granularity**: one path per worker task against a finer split, where path
  set-up and trials are scheduled separately, or several paths share one set of path caches.
  This is the Bermuda critical path (M1, m6), not a free-threading question.

**Missing options on existing axes:**

| Axis | Missing option | Why it matters |
|---|---|---|
| A | A1+, optimised status quo (M6) | the null hypothesis a migration must beat |
| A | A2 restricted to identities, with monthly policies as Python in the state Cell (M4) | keeps flexibility where M1 churned |
| B | Cython `.pyx` kernels *plus* a separate numpy reference that is also the fallback (m10) | removes the "uncompiled loop-style is slow" argument for B1's single source |
| C | path-level `UnitEconomics` keyed by instrument and month, shared by trials and cohorts (ARCHITECTURE §3) | takes the valuation arithmetic out of trials |
| C | month-DF tables (X-COST §3) | 6.6x on per-flow valuation where flows fall on whole months |
| D | stack held cohorts per decision; de-duplicate ladders (M3, M6) | the #1 trial component, with no new architecture |
| E | finer task granularity (axis J); xtol is fixed by the owner, so none there | Bermuda wall |
| F | ABS-3 with `threads=4`; cut the 769 µs per-call fixed cost | about 4.5 s plus 2.8x on 32.7 s, at no modelling cost |
| G | G4, compile only the liabilities and the ABS supplier (M7) | removes 4-minute rebuilds from asset-side changes |

## Three runtimes: what breaks, by alternative (beyond §5)

| | Live modelx | Exported | Compiled (dbca747) |
|---|---|---|---|
| A2 state record | A cached record later mutated in place (an append-only shared buffer, or the rule's `_Book` stored in a Cell) silently corrupts earlier months; T-2 must forbid mutation after return [R] | No `clear` or invalidation (D-M0 D4); an existing ItemSpace ignores a Reference reassigned afterwards (`bermuda/REPORT.md` line 390) [V] | Record typed `object`, dictionary cache keyed by a boxed tuple; per-month retention dominates (P-FIX) [V]; every new Cell must be visited by the trace sample or `check_coverage` fails [V]; `bind` skips References missing from the small model [V] |
| A3 block kernel | Monthly policies would sit inside the kernel (M4) | same | same |
| A4 engine | Strategy callbacks from the engine: no Cells to inspect inside a block; T-1 fails by construction [R] | same | Nothing left to compile on the asset side (which is in effect G4) |
| A5 scalar Cells | Unusable at size (m2: about 3.4 µs per evaluation) | 30-40x slower than compiled | 3.4-8.4x slower than kernels, 1.18 GB (D-M0 D1) [V]; a collect domain cannot depend on the cohort (D4) [V] |
| C2/C3 stacked book | Immutability (above) | | Capacity in C3 is not a "declared range": ranges bound Cell *arguments*, not array lengths [V `model/compile.py` spec] |
| E6 threads | | | Separate 3.14t builds of the model, almcore and loanlib (`abs3_path` tags per interpreter) [V]; LP default needs `highspy` on 3.14t [not checked] |
| G2 one package | | | ARCHITECTURE §6: if kernels are compiled *into* the package (`native_sources`), their types differ from those built by live code; keep the kernels as one external distribution [V] |

Dynamic trial spaces with a real `b`, and their release, already work compiled (M2), and
pickling of state is not needed (m11).

## §4.1 three tiers: how it would fail in practice

1. **Policies hidden in Tier 1.** The monthly policies are classified static (M4), so they go
   into kernels. Each owner decision then becomes a kernel change plus a rebuild, which is the
   opposite of the intent.
2. **Tier 2 is not cheap to change.** Iterative content homed in Cells (reports, framework,
   waterfalls) costs a full recompile (238-273 s, no safe incremental build) plus a trace-sample
   edit (M7).
3. **Graduation stalls on bit-equality.** Bit-equality between uncompiled and compiled code is
   not available (m9), so every graduation becomes a judgement call on tolerances. Define the
   numerical acceptance rule (axis I) once.
4. **The fast loop can run stale binaries** (m9). Key kernel builds by source hash.
5. **The golden-file harness has no owner or format.** Without it, graduation is unsafe, as
   §4.1 itself says. Reuse `perf/units_lib.py`'s capture of decisions and calls (m8a) and make
   the harness a P0 deliverable with a fixed on-disk format.

## Biggest risk the plan does not name

**Amdahl, plus cost of change.** The time that matters sits mostly outside the architectural
choice: path set-up, the LP solve (the production default), the rule and its shared steps,
held-cohort risk, liabilities and load (M1). A full A2 migration is therefore capped at about
2-3x on the calculations the owner cares about. To get there it has to rebuild the trace and
compile machinery (M7) and move the code that changed most into the hardest tier to change (M4).
An optimised status quo (M6) may close most of that gap for a fraction of the cost. As written,
the plan cannot detect this, because it never measures A1+ and it sets targets from the lead's
own estimates.

## The single change I would make

Put a **P0 desk budget and an A1+ measurement before any architecture experiment**:
- one component table for each prioritised calculation, with path set-up, the critical-path
  worker and the LP default as rows;
- the owner's four answers;
- the prior-evidence table;
- the A1+ quick wins measured on the real model.

Then decide at Gate 1 whether A2 is needed, and only for the gap that is left.

---------------------------------------------------------------------------------------------

## Found sound

- The axes A-G are the right questions. A2 (coarse monthly state Cell, kernels over a stacked
  book) is a reasonable lead *for the monthly identities*. The Bermuda surface it must preserve
  is small: `cash`, `shortfall`, `value`, `plan(t).sell_units`, `v0` and `last`
  (`bermuda/CORE_USES.md`) [V].
- T-5 survives A2 if views reproduce `val(d, t).lv`, `qty`, `merged` and `haircut_rates`:
  `replay.py` reads only those and recomputes receipts from flows and fixings (`replay.py:1-20,
  44-94`) [V].
- Kernel build model: almcore is not compiled into the model package, and one distribution
  holds the kernel types (`build_ext.py`; `model/compile.py` docstring; ARCHITECTURE §6). This
  is the right base for G2 and G4 [V].
- The `freethreading_compatible=True` directive is set (`build_ext.py`) [V].
- §2 rows 1, 2, 4 and 9 match the sources (55 / 24 / 12 % = 3.50 / 1.54 / 0.79 of 6.35 s; 40x
  = 35.52 / 0.90; 13.8 ns per liability evaluation; 238-273 s builds) [V].
- Risk 3 (count flipped decisions, not only value differences) is the right acceptance test;
  extend it to every graduation (m9).
- Committing raw results before findings, and one folder per experiment, are good practice.

## Not checked

- Did not build anything or run any full-size or compiled model. No timing was re-measured
  except the live-modelx probe (m2).
- The modelx-cython checkout was read only for the presence of `native_kernels` (absent at
  `dbca747`; `aa2867b` is not an object in that checkout) and for pickling support
  (`tests/compiled/test_value_storage.py`). Type inference for a record-returning state Cell
  was not traced.
- `highspy`, numpy and modelx on free-threaded 3.14t.
- Whether `MergePolicy` with a low threshold keeps plans bit-equal (merge-invariant decisions
  were a CORE-1 goal, `94a1f642`; not run).
- The candidate-pool row's printed a + b×N does not reproduce its 1.53 s (49 × (90 µs +
  1,006 × 1.72 µs) ≈ 0.09 s). `attribution.json` shows why: the row aggregates `reprice`
  (strike, 4.7 ms per call on the small model), `values`, `value_risk`, `take` and `attach`
  [V]. H11's baseline and mechanism must come from that per-function split, not from the row.
  I did not reconcile the W1 figures.
- Regulatory correctness of E3 under the Bermuda rules (only M0's D18 was read).
