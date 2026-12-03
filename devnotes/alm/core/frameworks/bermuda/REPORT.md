# FW-1 (Bermuda SBA funding solve) and PREM-1 (premium calibration) — REPORT

Code: `frameworks/bermuda/` (FW-1), `frameworks/pricing/` (PREM-1), tests in
`frameworks/tests/`; raw outputs in `frameworks/bermuda/results/`; `rerun.sh` re-creates the
headline numbers. Machine: 4 cores, 15 GB; CPython 3.13; compiled = modelx-cython at the
owner's branch. Builds outside the repository (`~/alm_build/fw1`).

## Verdicts

| Hypothesis | Verdict | Evidence |
|---|---|---|
| Nine paths at W1 size solve in < 2 min on four workers with the rule | **Fails**: TBD_RULE4 s (min of TBD_N), 2.0x over | `results/w1/timing_core_model_cy_0_4.jsonl` |
| The answer is independent of the trial order | **Holds**: reversed path order and other workers give bit-equal BEL and identical trial histories; another bracket gives the same BEL to the tolerance; a trial re-run cold in a fresh process is bit-identical | TBD_ORDER |
| (gate) the matched book's BEL is its market value | **Holds**: on all nine paths, both controls, \|x − MV\| ≤ 2.0e-7 (tolerance 1e-4 + 2e-9 MV) | `results/known.json`, `test_matched_book_bel_is_market_value` |

Why the rule misses two minutes: a W1 trial costs 9.0–9.4 s compiled (600 months, 49
decisions; 80% inside the core's package functions: receipts 2.2 s, decision unit tables
1.6 s, candidate repricing 0.8 s, funding sales 0.6 s, ladders 0.55 s;
`results/w1/split_compiled_rule_2000.json`), the solve needs 6–10 trials a path (75 in all),
and nine paths on four workers leave one worker three paths. The floor at this trial cost is
3 × 6 × 9.2 ≈ 166 s. Under two minutes needs the trial below ~4.5 s (candidate repricing and
unit tables depend only on the path and the decision date, not on b: shareable across trials
— a core change, not made; open question 1).

## Definition

* **b**: the net value of the opening assets at node 0. `'scale'` (default): the opening book
  in its own mix scaled to b (owner's decision 2026-12-01, "proportional scaling accepted for
  now"; one admissible ¶28(37)(d) assignment). `'cash'`: the book as it is plus cash b − V0.
  Both give the BEL as b*. (`'position'`: an explicit book scaled to b — the compile's trace.)
* **A trial fails** if at any month end, after the strategy and the funding rule have sold
  what they may, cash is below −1e-9 b (borrowing; the funding rule restores cash to exactly
  0, so the tolerance is round-off), or if the net value after the last month is below the
  liability value then owed (0 after run-off; W1 is run off at month 599). No deficit is
  rolled forward as a resource: the first failing month fails the trial (¶28(34)(d)–(e)).
* **Required assets on a path** = the least such b, `solverlib.least_feasible` on the
  predicate, xtol = 1e-7 × the liability value at the opening (W1: **0.0584 currency
  units**). **BEL** = the largest over the nine paths (`aggregate.reduce(..., 'max')`).
* **Solve** (`solve.py`): bracket from b0 = the liability value at the opening, moved by the
  trial's residual (the deflated terminal surplus); Brent on the residual inside the bracket;
  the predicate's bracket read back from every trial; `least_feasible` certifies to xtol. On
  W1 the residual's root is the predicate's switch, so Brent reaches xtol and the bisection
  has nothing left to do. The answer is always the predicate's (the mutation that takes the
  residual's root is caught).

## Nine paths at W1 size (compiled, rule, 4 workers; `results/w1/rule_4_r1.json`)

TBD_NINE

Every rising-rate path needs more than the base and every falling-rate path less: the W1 book
is longer than the MYGA liabilities, so the rule sells bonds to pay, at lower prices when
rates are higher; e (+1.5% at year 5, back by year 10) binds — rates are highest while most is
sold. The BEL is 108.1% of the liability value at the opening (583,978.18, on `USD.OIS`).

## Timing (protocol: fresh process each, pinned, wall from pool start incl. loading)

TBD_TIMING

## Solver behaviour

* **Monotonicity, scanned** (not assumed): small fixtures, 2 books × 2 paths × 3 inner
  strategies, 41 points each (±5% coarse, ±1e-4 fine): monotone in all 12, the grid's least
  feasible point is the solver's answer (`results/scan_small_*.json`). W1, rule, paths 2000
  and 2004: TBD_SCAN. No failure of monotonicity was found; none is assumed — every solve
  checks its own trials and reports `non_monotone`.
* **Statuses** exercised by tests (`test_bermuda_solve.py`, `test_status_reporting_in_model`):
  converged; `bracket_not_found` (never feasible below b_max; feasible down to b_min);
  `non_monotone` (a hole above the switch found by a verification trial; a consistent hole
  never visited is invisible to any solver — the scan is the check of record); `max_iter`
  (trial budget; bisection cap).
* **Trials per path**: W1 6–10 (75 for nine paths; bracket 2–3, narrowing 4–8); small
  fixtures 4–12. Each b is run once (cache; mutation caught).

## Gates

| Gate | Where | Result |
|---|---|---|
| Matched book: BEL = market value = closed form, every path | `test_matched_book_bel_is_market_value`, `bench/known.py` | MV 42,788.45555536624; closed form Σ N·P(0,T) from the context's discount factors 42,788.455555366236; max \|x − MV\| 2.0e-7 (scale), TBD (cash) |
| Known ordering | `test_known_ordering`, `results/known.json` | assets shorter: all four falling-rate paths above the base, all four rising below; d binds (lowest rates, −1.5% at year 5, over the reinvestment window of months 36–96). Longer: the reverse, e binds |
| Order independence, bit-identical trials | `test_trial_order_independence`, `bench/order.py` | TBD_ORDER2 |
| Memory flat in trials (peak RSS, W1, fresh process) | `bench/props.py memory` | TBD_MEM |
| live == exported == compiled (small fixture, T = 36, 9 paths × 3 strategies) | `bench/small.py` | TBD_PARITY |
| Declared ranges; designed trace | `compile.py`, `compile_stats.json` | W1: trace 185 s, trace + compile 747 s, peak 3.0 GB, no range inferred (the real `b` of `sba_trial` has a dictionary cache: no range to declare) |
| Input fingerprint | `bench/fingerprint.py` | TBD_FP |
| Tests can fail | `bench/mutations.py` → `results/mutations.json` | 14 of 14 mutations caught (the first batch caught 13: the release test counted after the collect; rewritten to count during the solve, `results/mutations_first_batch.json`) |

## PREM-1 (`frameworks/pricing/`; `results/prem.json`)

The business: a single premium p for a block of liability payments; shareholders add K0 = 5%
of the liability value at the opening; the run opens with p + K0 in the opening book's mix on
the base path; the shareholders' flows are −K0 at node 0 and the terminal surplus S_T. Targets:
NPV at 10% = 0; margin (X-PREM's "PV(profit) = 5% × PV(premium) at 8%"); IRR = 10%; and the
BEL-based price p = FW-1 BEL × (1 + m) (closed form after FW-1).

TBD_PREM

The affine shortcut applies when the surplus is affine in the premium: held to the end with no
trades (cash grows at the path's rates, receipts in proportion to the book). It matches Brent
to 3e-11 in 3 projections against 4. With trades (the rule investing surplus at decisions, the
LP) the third evaluation's check fails (residual 0.41 and 0.22 at the affine estimate, the
premium off by 0.8 and 0.4) and `root` is needed: the check is what makes the shortcut safe
(the mutation that turns it off is caught). X-PREM's case reproduced on the core: its three
target forms and the affine / non-affine distinction; its term product is not (the core's
liabilities are the annuity and the MYGA block).

## Core changes (separate commits, failing-before tests)

1. `f66e82b` **Haircut rate schedule by holding period and a 'run' clock** (`portfoliolib/
   haircuts.py`, `helpers.months_held`, `Run.haircut_rates`): the BMA's cumulative D&D grows
   with years held; a rule could only switch a constant off, and pre-run assets counted as
   held 10^6 months. Defaults unchanged.
2. `7764c24` **A decision on an empty book runs** (`Decision.held`, `decision.empty_held`,
   `mandate/index.py`, `mandate/expr.py`): every trial below its answer sells out; the
   decision then raised `NoneReturnedError` (or a 0-row reshape in the mandate). A defect of
   call 2, found by FW-1.
3. `43a0a92` INTERFACES §3, §8 updated.

## What the five calls lacked

* Call 2: the empty-book decision (fixed, above). No way to add outputs to the core's collect
  declaration: the framework redeclares `Path.set_collect` with its own outputs.
* Haircuts (a mechanism behind call 2): no time-increasing schedule (fixed, above).
* Build tooling (not a call): `model.compile` has no hook for a framework's Spaces, spec or
  sample; `frameworks/bermuda/compile.py` wraps the core's spec, trace runs and sample.
* Call 4 was sufficient (`least_feasible`, `root`, `root_affine`).

## Framework assumptions and sources

In `assumptions.py` (table there, each sourced or marked **[assumed]**): the nine paths
(¶28(7)–(8)); D&D from the BMA senior-unsecured table (S8, sha256 in the data file), on
receipts and sale proceeds, initial assets by projection year, purchases by year since
purchase, government zero (E10.3–10.20); full downgrade cost, no phase-in **[assumed]**;
sales only for shortfalls — no operating cash, buffer or ladder pre-sales (¶28(34)(a)); the
core's rebalancing kept (¶28(34)(b)); investment-grade purchases only, no new derivatives
(¶28(12)–(15), E8 **[assumed: none approved]**); the core's bid-offer (¶28(30)–(32)); graded
spreads (E12.3; levels **[assumed]**); discount role `USD.OIS` (E9.1–9.2); borrowing
tolerance 1e-9 b **[assumed]**. Not modelled: E9.5 spread calibration, limited-basis assets,
LTIC, lapse cost, phase-in by vintage, fungible blocks beyond one.

## Platform gaps (reproducers)

| Gap | Effect | Reproducer |
|---|---|---|
| An exported model's existing ItemSpace ignores a Reference reassigned later (live gives the new value) | the compile sample's `Path[0]` ran six W1 solves (346 s, +2.2 GB); three W1 compiles were killed for memory (11.8–12.9 GB) before the cause was found | `repro/repro_export_stale_reference.py` (X-PREM saw it on the baseline) |
| Tracing holds every traced value (known) | W1 trace twins on a small book | core `REPORT.md` |
| Compiled models on free-threaded workers (known, PLAN E) | 4 workers are processes (3.13) | — |

## Open questions for the owner

1. Share the trial-independent decision work (candidate repricing, candidate unit tables)
   across trials at the path level — the lever for the two-minute target (~20% of a trial)?
2. The control variable: proportional scaling (default) or the book as it is plus cash?
   They differ on W1 by TBD_CASH.
3. D&D downgrade phase-in (20% for valuation dates in 2024) — apply it?
4. The terminal condition (net value ≥ the liability value still owed) matters only for a
   horizon short of run-off: keep it, or require full run-off?
