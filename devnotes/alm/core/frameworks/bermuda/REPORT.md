# FW-1 (Bermuda SBA funding solve) and PREM-1 (premium calibration) — REPORT

Code: `frameworks/bermuda/` (FW-1), `frameworks/pricing/` (PREM-1), tests in
`frameworks/tests/` (27); raw outputs in `frameworks/bermuda/results/`; `rerun.sh` re-creates
the headline numbers: 1,583 s with the builds present (run 16:49, `results/rerun_check.log`:
BEL bit-equal, parity bit-equal, fingerprint 0 of 674 items differ), about 51 min from a clean
clone (+ the two compiles, 758 s and 696 s, and the kernels). Machine: 4 cores, 15 GB, CPython 3.13, modelx / modelx-cython at the
owner's branch; builds in `~/alm_build/fw1`. W1 = the core's large benchmark (5,000-unit
book, 600 months, 49 annual decisions over ~1,000 candidates, USD/EUR, 1,000 MYGA policies).

**Follow-up (orchestrator's requests, 2026-12-03): `REPORT-followup.md`** — where a trial's
time goes; two core changes sharing the candidate pool across trials (bit-identical; nine paths
rule 226.5 → 180.7 s, LP 209.0 → 171.9 s); the no-decisions level 86.4 s; compile from a small
model (T = 48, ranges for 600; 700 s, 1.6 GB) with W1 bound at load, bit-equal to the export.

## Verdicts

| Hypothesis | Verdict | Evidence |
|---|---|---|
| Nine paths at W1 size solve in < 2 min on four workers, rule inner loop | **Fails**: 226.5 s (min of 3; median 245.0), 1.9x over | `results/w1/timing_table.md` |
| The result is independent of the trial order | **Holds**: per inner strategy, 3–4 solves with paths at different places in the worker queues give identical trial histories and a bit-equal BEL; another bracket gives the same BEL to the tolerance (0.0051 apart, xtol 0.0584); a trial re-run cold in a fresh process, and the same trial exported vs compiled, is bit-identical | `results/w1/props.log`, `results/w1/w1_rule_4_reversed.json`, `bench/order.py repeats` |
| Gate: the matched book's BEL is its market value | **Holds** on all nine paths, both controls | `results/known.md` |

**Why two minutes is missed.** A W1 trial costs 9.0–9.4 s compiled (rule; LP 8.2–10.7 s),
80% of it inside the core's package functions (receipts 2.2 s, decision unit tables 1.6 s,
candidate repricing 0.8 s, funding sales 0.6 s, ladders 0.55 s; the LP's decisions 1.8 s —
`results/w1/split_compiled_*.json`). A path takes 6–10 trials; nine paths on four workers
leave one worker three paths. The 1-worker solve is 730.9 s; four workers give 3.2x. Under
two minutes needs a trial below ~4.5 s: candidate repricing and candidate unit tables depend
on the path and the decision date only, not on b — shareable across trials (a core change,
not made; open question 1). The compiled model is not faster than the export per trial
(10.3 s exported, 9.0–9.4 s compiled) because the time is in `almcore`, not in Cells; compiling pays on the path's shared work (first trial 46.5 s exported, 10.9 s compiled; `results/w1/split_*_rule_2000.json`).

## Items: where implemented and tested

| Item | Implemented | Tested / measured |
|---|---|---|
| Funding solve per path, `least_feasible`, statuses | `solve.py` (`funding_solve`, `scan`) | `test_bermuda_solve.py` (16), `test_status_reporting_in_model` |
| Trials as released child Spaces (`del Trial[b, k]`) | `model.py` (`Trial` derived from `Run`; `sba_trial`) | `test_trials_released`; memory bench |
| Three inner strategies selectable | `assumptions.inner_strategy`, `TrialConfig`, keys 0 / 1 / 2 | W1 timing per strategy; parity; scans |
| Control: scale (default) / cash | `model.trial_spec` | matched book, both controls |
| Predicate: borrowing, terminal condition | `model.summarise` | `test_predicate_*` |
| Assumptions through the core's mechanisms | `assumptions.py`, `data/dd_sr_unsecured.csv` | `test_dd_haircuts_applied` |
| BEL = max over the nine paths | `run.bel_table` (`aggregate.reduce`) | `test_known_ordering`; W1 table |
| 1 and 4 workers | `run.solve_processes` (process pool, pinned) | `results/w1/timing_*` |
| Compile (declared ranges, designed trace) | `compile.py` | `compile_stats.json` (W1, small) |
| PREM-1: targets, `root`, `root_affine`, BEL-based | `frameworks/pricing/` | `test_pricing.py` (4), `results/prem.md` |
| Deferred: free-threaded (3.14t) collect workers | time; kernels built (`pkg314t`) | not measured |
| Deferred: the cash control and PREM-1 at W1 size | time (the W1 package carries the scale configurations) | small fixtures only |
| Deferred: more than 2 + 1 repeats for the LP timings | time | 2 (4 workers) + 1 (1 worker) |

## Definition

* **b** is the net value of the opening assets at node 0. `'scale'` (default): the opening
  book in its own mix scaled to b (owner, 2026-12-01: "proportional scaling accepted for
  now"; one ¶28(37)(d) assignment). `'cash'`: the book as it is plus cash b − V0. Both report
  the BEL as b*. (`'position'`: an explicit book scaled to b, for the compile's trace.)
* **A trial fails** if at any month end, after the strategy and the funding rule have sold
  what they may, cash is below −1e-9 b (borrowing; the funding rule restores cash to exactly
  0, so this is round-off), or if the net value after the last month is below the liability
  value then owed (0 after run-off; W1 runs off by month 599). The first failing month fails
  the trial; no deficit is carried as a resource (¶28(34)(d)–(e)).
* **Required assets on a path** = the least such b, by `solverlib.least_feasible` on that
  predicate, **xtol = 1e-7 × the liability value at the opening = 0.0584 currency units** on
  W1 (1e-4 on the small fixtures). **BEL** = the largest over the nine paths
  (`aggregate.reduce(..., 'max')`), with the binding path.
* **Solve** (`solve.py`): bracket from b0 = the liability value at the opening, moving to the
  estimate of the trial's residual (the deflated terminal surplus); Brent on the residual in
  the bracket; the predicate's bracket read back from all trials; `least_feasible` certifies
  to xtol. On W1 the residual's root is the predicate's switch, so Brent reaches xtol and the
  bisection has nothing left. The answer is the predicate's (the mutation that takes the
  residual's root instead is caught).

## Nine paths at W1 size (compiled, 4 workers; required assets (trials), seconds per path)

| path | name | rule | s | exact | s | fast | s |
|---|---|---|---|---|---|---|---|
| 2000 | a base | 541,593.9318 (9) | 84.7 | 546,142.2951 (8) | 71.6 | 546,142.2951 (8) | 69.7 |
| 2001 | b down | 475,750.1626 (7) | 71.5 | 537,579.8200 (6) | 68.5 | 537,579.8200 (6) | 67.1 |
| 2002 | c up | 604,083.0872 (10) | 86.1 | 554,257.7505 (8) | 75.4 | 554,257.7505 (8) | 73.5 |
| 2003 | d down-up | 441,933.8536 (9) | 86.0 | 528,760.9118 (9) | 86.2 | 528,760.9118 (9) | 84.5 |
| 2004 | **e up-down** | **631,476.9921** (9) | 88.8 | **562,704.5637** (8) | 72.6 | **562,704.5637** (8) | 73.7 |
| 2005 | f down, pos. twist | 504,813.4732 (7) | 66.9 | 542,295.6553 (7) | 77.9 | 542,295.6553 (7) | 77.5 |
| 2006 | g down, neg. twist | 490,932.6418 (6) | 58.3 | 538,675.5794 (7) | 69.7 | 538,675.5794 (7) | 70.4 |
| 2007 | h up, pos. twist | 588,821.5410 (9) | 84.9 | 553,504.8713 (8) | 72.9 | 553,504.8713 (8) | 70.5 |
| 2008 | i up, neg. twist | 578,346.4758 (9) | 81.4 | 549,826.7605 (8) | 73.3 | 549,826.7605 (8) | 73.5 |
| | **BEL** | **631,476.9921** | 75 trials | **562,704.5637** | 69 | **562,704.5637** | 69 |

Liability value at the opening (`USD.OIS`): 583,978.18. Under the rule every rising-rate path
needs more than the base and every falling-rate path less: the W1 book is longer than the MYGA
liabilities, the rule sells to pay, at lower prices when rates are higher; e binds (+1.5% at
year 5) — BEL = 108.1% of the liability value. The LP matches key rates at each decision: the
nine requirements span 528.8k–562.7k against the rule's 441.9k–631.5k, and the BEL is 10.9%
lower. Exact and fast differ by at most 2.9e-9 per path (warm starts move plans below 1e-8).
`results/w1/nine_paths.md`, `results/w1/timing_*.jsonl`.

## Timing (fresh process each; pinned; wall from the pool's start, loading included)

| inner | workers | runs | wall min (s) | median (s) | trials | s / trial × workers | max worker RSS (MB) |
|---|---|---|---|---|---|---|---|
| rule | 1 | 1 | 730.9 | 730.9 | 75 | 9.75 | 2,391 |
| rule | 4 | 3 | 226.5 | 245.0 | 75 | 12.08 | 2,292 |
| exact | 1 | 1 | 704.5 | 704.5 | 69 | 10.21 | 2,284 |
| exact | 4 | 2 | 209.0 | 212.1 | 69 | 12.12 | 2,323 |
| fast | 1 | 1 | 680.4 | 680.4 | 69 | 9.86 | 2,254 |
| fast | 4 | 2 | 215.1 | 215.5 | 69 | 12.47 | 2,051 |

Where the time goes: above (Verdicts). Per path ~58–89 s; the four-worker wall is the worker
with three paths. Before the bracket used the residual's estimate (3–5 bracket trials a path):
291.6 s and 89 trials (`results/w1/first_rule_4.json`). Repeats with 4 workers / 1 worker only
(the LP rows: 2 + 1) — the timing budget of this session.

## Solver behaviour

* **Monotonicity, scanned, not assumed.** Small fixtures: 2 books × 2 paths × 3 inner
  strategies × 41 points (±5% and ±1e-4 around the answer): monotone in all 12, and the grid's
  least feasible point is the solver's answer (`results/scan_small_*.json`). W1, rule, paths
  2000 and 2004 (41 points each): monotone, one switch, the grid's least feasible point is the answer (`results/w1/scan_rule_*.json`, 851 s each). No failure was found; each solve also checks its
  own trials (`non_monotone`).
* **Statuses**, each reached by a test: `converged`; `bracket_not_found` (never feasible below
  b_max; feasible down to b_min); `non_monotone` (a hole above the switch, found by a
  verification trial — a consistent hole that no trial visits is invisible to any solver; the
  scan is the check of record); `max_iter` (trial budget; bisection cap).
* **Trials per path**: W1 6–10 (bracket 2–3, narrowing 4–8); small fixtures 4–10. A b is run
  once (cache; mutation caught).

## Gates

| Gate | Where | Result |
|---|---|---|
| Matched book (zero-coupon governments at each payment, no D&D): BEL = market value = closed form | `test_matched_book_bel_is_market_value`, `results/known.md` | MV 42,788.45555536624; Σ N·P(0,T) from the context's discount factors 42,788.455555366236; \|x − MV\| ≤ 5.3e-6 (scale), 3.2e-5 (cash), every path; stated bound xtol + 2e-9 MV = 1.9e-4 |
| Known ordering | `test_known_ordering`, `results/known.md` | assets shorter (a bond at month 35, a 96-month annuity): all falling-rate paths above the base, all rising below; d binds — the paths rank exactly by the average shift over the reinvestment window (months 36–96: d −111 bp ... e +111 bp). Longer (a 30-year bond, a 60-month annuity): the reverse, e binds (selling window months 0–60) |
| Order independence; bit-identical trials | `test_trial_order_independence`, `bench/order.py`, `results/w1/props.log` | W1 rule: the nine paths in reverse order — BEL, every answer and every trial history bit-equal; 4 solves (3 × 4 workers, 1 × 1 worker; a path solved 1st to 9th in its worker) identical; exact and fast likewise (3 solves each); a trial of path 2003 re-run cold in a fresh process bit-identical (digest `6fea51de86ea7551`); another bracket (before / after the bracket change): BEL 0.0051 apart (xtol 0.0584). Small fixture: reversed, after another path, another bracket, a fresh model |
| Memory in the number of trials (W1, one path, fresh process, peak RSS) | `bench/props.py memory`, `results/w1/memory_*.json` | released: 1 trial 1,427 MB, 9 trials 2,276 MB, 27 trials 2,408 MB — flat from the 14th trial (the first ones fill the path's shared caches: market contexts, the opening book's values by month); the control with trials kept: 9 trials 4,989 MB (+450 MB a trial) |
| live == exported == compiled | `bench/small.py` → `results/parity/`; W1 digests | small fixture (T = 36, the core's 18-unit book, MYGA, D&D; 9 paths × 3 strategies): **bit-equal** — every answer, every trial, every residual (difference 0.0); solve 243.2 / 44.8 / 9.6 s; compiled: trace 138 s, total 696 s, 1.6 GB. W1: the b0 trial of path 2000 (600 months), exported vs compiled: every summary field bit-equal, cash digest `6f920ef05e800359` (`results/w1/trial_b0_2000_*.json`; 46.7 s vs 11.5 s cold). Tolerance stated: 0 |
| Declared ranges; designed trace | `compile.py`; `compile_stats.json` | W1: trace 185 s, trace + compile 747 s, peak 3.0 GB; no range inferred (`sba_trial`'s real `b` has a dictionary cache: nothing to declare; this build's `compile_stats.json` still lists it, written before `compile.py` learned to accept that case — the small build's lists nothing); Trial Cells not traced: 20, all buffer / reinvestment branches the SBA settings never take |
| Input fingerprint | `bench/fingerprint.py` → `results/fingerprint_w1.jsonl` | 674 items: the D&D file, the configurations, the W1 book and templates, per SBA path the liability payments and values, contexts, FX and accumulation (months 0–12, 120, 599) and two trials; `compare A B` lists the first difference |
| Tests can fail | `bench/mutations.py` → `results/mutations.json` | 14 of 14 mutations caught. The first batch caught 13: the release test counted Trial items after the collect, when the path item is gone anyway; it now counts after every trial during the solve (`results/mutations_first_batch.json`) |

## PREM-1 (`frameworks/pricing/`; `results/prem.md`)

A single premium p buys a block of liability payments; the shareholders add K0 = 5% of the
liability value at the opening; the run opens with p + K0 in the opening book's mix on the base
path; the shareholders' flows are −K0 at node 0 and the terminal surplus S_T. Targets: NPV at
10% = 0; margin, NPV at 8% = 5% × p (X-PREM's form); IRR = 10%; and the BEL-based price
p = FW-1 BEL × (1 + m), a closed form once FW-1 has solved. Fixture 'short' (liability value
87,349.70):

| configuration | premium | status | evaluations |
|---|---|---|---|
| hold, NPV, root | 91,340.958980 | converged | 4 |
| hold, NPV, **affine** | 91,340.958980 | converged | 3 |
| rule, NPV, root | 91,238.366593 | converged | 7 |
| rule, NPV, affine | (91,237.580164) | **affine_check_failed** (residual −0.41) | 3 |
| LP, NPV, root | 91,105.365481 | converged | 6 |
| LP, NPV, affine | (91,105.780255) | **affine_check_failed** (residual 0.22) | 3 |
| rule, margin, root | 97,896.800065 | converged | 6 |
| rule, IRR, root | 91,238.366593 (= NPV's) | converged | 11 |
| BEL-based, m = 5% | 91,702.1048 = 87,335.3380 × 1.05 | closed form | — |

The affine shortcut applies when the surplus is affine in the premium: held with no trades
(cash and receipts scale with the book), where it matches Brent to 3e-11. With trades it does
not, and its third-evaluation check says so (the mutation that turns the check off is caught).
X-PREM's case on the core: its three target forms and the affine / non-affine split; not its
term product (the core's liabilities are the annuity and the MYGA block).

## Core changes (separate commits, each with a test that fails before)

1. `f66e82b` **Haircut rate schedule by holding period, 'run' clock** (`portfoliolib/
   haircuts.py`, `helpers.months_held`, `Run.haircut_rates`): the BMA's cumulative D&D grows
   with the years held; a rule could only switch a constant off, and assets held before the
   run counted as held 10^6 months. Defaults unchanged.
2. `7764c24` **A decision on an empty book runs** (`Decision.held` → `decision.empty_held`;
   `mandate/index.py`, `mandate/expr.py`): a funding trial below its answer sells out; the next
   decision raised `NoneReturnedError` (or a 0-row reshape in the mandate). A defect of call
   2, found here. Core suite after it: 188 passed.
3. `43a0a92` INTERFACES §3, §8 (call 4 used; the haircut mechanism).

## What the five calls lacked

Call 2: the empty-book decision (fixed). Collect: no way to add outputs to the core's declared
outputs (the framework redeclares `Path.set_collect`). Haircuts: no time-increasing schedule
(fixed). Calls 1, 3, 4, 5 sufficed. Build tooling (not a call): `model.compile` has no hook for
a framework's Spaces, spec and sample; `frameworks/bermuda/compile.py` wraps the core's.

## Framework assumptions and sources

`assumptions.py` holds the table, each item sourced or marked **[assumed]**. The nine paths
(¶28(7)–(8)). D&D from the BMA senior-unsecured table (S8; sha256 in the data file), on
receipts and sale proceeds; initial assets by projection year, purchases by year since
purchase; government zero (E10.3–10.20); full downgrade cost, no phase-in **[assumed]**.
Sales only for shortfalls: no operating cash, buffer or ladder pre-sales (¶28(34)(a)); the
core's rebalancing kept (¶28(34)(b)). Investment-grade purchases only, no new derivatives
(¶28(12)–(15); E8 **[assumed: none approved]**). The core's bid-offer (¶28(30)–(32)). Graded
spreads (E12.3; levels **[assumed]**). Discount role `USD.OIS` (E9.1–9.2). Borrowing
tolerance 1e-9 b **[assumed]**. Not modelled: E9.5 spread calibration, limited-basis assets,
LTIC, lapse cost, phase-in by vintage, more than one fungible block.

## Platform gaps (reproducers)

| Gap | Effect here | Reproducer |
|---|---|---|
| An exported model's existing ItemSpace ignores a Reference reassigned on the model afterwards (live gives the new value) | the compile sample's `Path[0]` ran six W1 solves (346 s, +2.2 GB); three W1 compiles were killed for memory (11.8, 12.8, 12.9 GB) before the cause was found | `repro/repro_export_stale_reference.py` (X-PREM saw it on the baseline) |
| Tracing holds every traced value (known) | trace twins on a small book | core `REPORT.md` |
| No compiled free-threaded workers (known, PLAN E) | four workers = processes on 3.13; the 3.14t threads route not measured | — |

## Open questions for the owner

1. Share trial-independent decision work (candidate repricing and unit tables, ~20% of a
   trial) across trials at the path level? It is the lever for the two-minute target.
2. The rule or the optimiser as the SBA inner strategy? On W1 they differ by 10.9% of BEL.
3. Control variable: proportional scaling (default) or the book as it is plus cash (both
   built; identical on the matched book)?
4. D&D downgrade phase-in (20% for valuation dates in 2024): apply it?
