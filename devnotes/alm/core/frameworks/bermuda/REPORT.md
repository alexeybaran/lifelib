# FW-1 (Bermuda SBA funding solve) and PREM-1 (premium calibration) — REPORT

Code: `frameworks/bermuda/` (FW-1), `frameworks/pricing/` (PREM-1), tests in
`frameworks/tests/` (38); raw outputs in `frameworks/bermuda/results/`; `rerun.sh` re-creates
the headline numbers: 1,583 s with the builds present (run 16:49, `results/rerun_check.log`:
BEL bit-equal, parity bit-equal, fingerprint 0 of 674 items differ), about 51 min from a clean
clone (+ the two compiles, 758 s and 696 s, and the kernels). Machine: 4 cores, 15 GB, CPython 3.13, modelx / modelx-cython at the
owner's branch; builds in `~/alm_build/fw1`. W1 = the core's large benchmark (5,000-unit
book, 600 months, 49 annual decisions over ~1,000 candidates, USD/EUR, 1,000 MYGA policies).

**Follow-up (orchestrator's requests, 2026-12-03): `REPORT-followup.md`** — where a trial's
time goes; two core changes sharing the candidate pool across trials (bit-identical; nine paths
rule 226.5 → 180.7 s, LP 209.0 → 171.9 s); the no-decisions level 86.4 s; compile from a small
model (T = 48, ranges for 600; 700 s, 1.6 GB) with W1 bound at load, bit-equal to the export.

## Milestone 1 (owner: "deliver milestone 1 and stop"): the merged core, one command

FW-1 on CORE-1's head 92a64b5 (merged into this branch at 3ac115d3; every file outside
`frameworks/` is the core's). `bash rerun.sh` is the one command: almcore's kernels and FW-1's
compiled model, each named by a hash of its sources and built once, W1's inputs exported and
bound at load, the nine SBA paths solved with the optimiser ('exact', the default) and then the
rule, each on 4 pinned worker processes, and this table (`results/m1/`; 245 s with the builds
present, + 651 s for the compile and ~20 s for the kernels from scratch). Tests on the merged
tree: framework 38, core 241.

| path | name | exact: required assets (trials) | rule: required assets (trials) |
|---|---|---|---|
| 2000 | a_base | 546,142.3128 (7) | 541,593.9432 (8) |
| 2001 | b_down | 540,635.2787 (8) | 476,653.2826 (9) |
| 2002 | c_up | 551,002.5066 (7) | 603,773.6959 (7) |
| 2003 | d_down_up | 533,528.7520 (9) | 443,589.0643 (9) |
| 2004 | e_up_down | **557,935.8023** (8) | **630,252.1143** (7) |
| 2005 | f_down_pos_twist | 545,420.2199 (7) | 505,629.4506 (10) |
| 2006 | g_down_neg_twist | 539,713.5957 (7) | 491,209.3553 (7) |
| 2007 | h_up_pos_twist | 552,419.4105 (7) | 588,680.9209 (6) |
| 2008 | i_up_neg_twist | 546,543.9029 (7) | 577,914.7699 (6) |

| inner | BEL | binding path | status | trials | wall, 4 workers (s) | s / trial | max worker RSS (MB) |
|---|---|---|---|---|---|---|---|
| exact | 557,935.8023 | 2004 | converged | 67 | 128.1 | 6.24 | 2,211 |
| rule | 630,252.1143 | 2004 | converged | 69 | 115.9 | 5.82 | 2,435 |

s / trial: the workers' summed path solve times over the trials (no loading, no idle time); wall: from the pool's start, loading and binding included.

* **The core head moves every number** (CORE-1's C1: on shifted paths each currency's cash
  rate follows its shifted curve). Base path a is unchanged to the tolerance (exact
  546,142.3128, rule 541,593.9432, as at ec52174 after F2). On the eight shifted paths the
  answers move by up to 4.8k (exact) and 1.7k (rule). Path e binds for both strategies: exact
  557,935.80 (was 562,704.56), rule 630,252.11 (was 631,476.99).
* **Seconds per trial** 6.2 (exact) and 5.8 (rule), against 9–11 s at 627ed12 (CORE-1's S1–S3:
  receipts as array operations, unit-table inputs per cohort, the candidate pool once per path).
  The nine paths take 128 s and 116 s on 4 workers. The ~4.5 s target for a trial is not met.
* **The compile**: T = 48 traced, ranges declared for 600 months: trace 137 s, trace + compile
  651 s, peak RSS 1.6 GB, nothing undeclared, the funding Cells traced (20 Trial Cells
  unvisited: buffer / reinvestment / stress branches the SBA settings never take).
* **Known limitation: a separate compiled model per framework.** FW-1 compiles its own model
  (the core's model + the `Trial` Space and the `sba_*` Path Cells), because the core's one
  compiled model has no trial Space and `bind` cannot add Spaces or Cells. Remedy, recorded as
  a follow-up (orchestrator, 2026-12-03): a generic trial Space in every core build, traced by
  the core's sample (`REBASE_PLAN.md` §2, item 1). The sba_* Cells then become plain Python
  and FW-1 runs on the core's compiled model.
* Since the core shares the candidate pool (`Path.pool_struck`), the 'predefined' candidate
  mode is enabled. It runs the same code as 'adhoc' and gives the same results.

## Provenance: which head and which build produced each number

A result file is committed with the head whose working tree produced it (the commit that first
added it; the measurement ran on that tree before the commit). Builds live in
`~/alm_build/fw1`; until ec52174 they were not yet named by a hash of their sources, so they
are given by name and the head whose sources built them. `solve.py` and `run.py` are imported
at run time, not built in: a solve uses the solver of the head it ran at.

| Numbers (section) | Files | Head (tree) | Build(s) |
|---|---|---|---|
| Nine paths at W1, timing table, W1 solver behaviour, scans, memory, order / cold trial, verdicts | `results/w1/{nine_paths.md, timing_*, w1_rule_4*, scan_rule_*, memory_*, props.log}` | ab983f81 (timing first in 6df05a93; `first_rule_4.json`: 6df05a93, before the bracket change) | `w1cmp`: the W1-size compile, built from the sources of 91fdd4c3 (15:06) — the solves, scans, memory, order and the cold trial (`bench/props.sh` at ab983f81 ran on it) |
| W1 trial b0 of path 2000, exported vs compiled | `results/w1/trial_b0_2000_*.json` | 627ed12b | `w1exp`, `w1cmp` |
| Matched book, orderings (gates); PREM-1 | `results/known.*`, `results/prem.*` | ab983f81 | live (no build) |
| Small parity (live == exported == compiled), first | `results/parity/` | ab983f81 | `small` (16:28; sources of ab983f81) |
| Compile statistics, W1-size and small | `results/compile_stats_w1.json`, `compile_stats_small.json` | ab983f81 | `w1cmp`, `small` |
| Fingerprint | `results/fingerprint_w1.jsonl` | ab983f81 | `w1cmp` (as `rerun.sh` at 627ed12b runs it) |
| rerun.sh check (1,583 s) | `results/rerun_check.log` | 627ed12b | `w1cmp`, `small` |
| REPORT-followup (trial split before, shared pool, levels, small compile + bind) | `results/w1/profile_trial*.json`, `split_compiled_*`, `split_exported_*`, `bind_check.json`, `results/w1_after/`, `compile_stats_smallcmp.json` | 949c753f, **with the core commits 4d9c8d8 and ec02c19 since reverted** (ac22238) | `smallcmp` (17:59) bound to `w1exp2` (17:47); splits: `w1cmp`, `w1exp` |
| Review m7: corrected split (72–76%) | `results/w1/split_outer_compiled_*_2000.json` | 84b14742 | `w1cmp` |
| Review corrections: framework tests 33, core 188 | — | 84b14742 | live |
| F2 small fixture; F2 on W1 paths 2000 / 2004; bind check; parity (second) | `results/f2_small/`, `results/f2_w1/`, `results/parity_f2/` | ec521742 (`*_v1` files and `f2_v1.md`: fb26d3f4's first closing rule, same builds) | `small_a7dfd171a1d2`, `smallcmp_a7dfd171a1d2` bound to `w1exp_a7dfd171a1d2` (built from ec52174's build inputs); "before F2" = the same builds with `close=0` |
| Mutations 27 / 27; framework tests 38 | `results/mutations.json` | ec521742 | live |
| **Milestone 1**: nine paths exact and rule, compile statistics; framework tests 38, core 241 | `results/m1/` | 3ac115d3 (the merge of CORE-1 92a64b5) | kernels `pkg_87082c5a6623`; `smallcmp_4b1eced58bd0` bound to `w1exp_4b1eced58bd0` |

After ec52174 the only build-input change is the wording of the 'predefined' refusal
(`model.extend`); the next `rerun.sh` rebuilds under the new hash.

## Review corrections (review of 627ed12; each with a test)

The W1 nine-path tables below were measured at 627ed12. They are re-measured only after the
rebase onto CORE-1's head (orchestrator, 2026-12-03: its cash-rate fix C1 moves every BEL). On
the two W1 paths solved since, AAA eligibility and full D&D coverage leave the answers bit-equal
(the W1 book and templates hold no AAA or sub-investment-grade package).

| Item | Correction | Test |
|---|---|---|
| M1 (CORE-1's) | **Stated, not fixed here**: the core's `scenariolib.derived.shifted` shifts the discount and projection zero curves only; cash accumulates at the base path's rate on all nine paths (and FX forwards come from unshifted curves). A cash-heavy book needs the same assets on every path. After CORE-1's fix: rebase, a cash-heavy known-answer book ordered by path, the nine-path tables re-run (every W1 BEL moves) | — (assumptions table) |
| m1 | PREM-1: a horizon not ending on a valuation close raised nothing and dropped the liabilities still owed; `build_model` now adds H − 1 to the closes and `prem_case` raises if the last month is not a close | `test_horizon_short_of_runoff_keeps_liabilities_owed` |
| m2 | `FundingResult.monotonicity_verified` (True only when `verify` probed below the answer and agreed); `bel_table` carries it. **'converged' certifies the points visited**, not the predicate between them; the W1 solves run without `verify`, so their BELs are converged, not monotonicity-verified — the scans (below) are the evidence of monotonicity. The hole test now expects the hole's answer reported as converged and unverified, and a verified case finds it | `test_non_monotone_hole_*` |
| m3 | Narrowing probes at least `probe_min` = the borrowing tolerance from the residual's root, stepping down ×4 while the lower probe is feasible; and the model's xtol is at least the borrowing tolerance (inside it the residual carries no information about the switch). Synthetic case of the review (switch 1e-6 b below the root): 27 → 9 trials at the model's xtol; with xtol forced to 1e-9 b, 21–23 (≈ log2(δ / xtol) bisections are inherent). W1 (xtol 0.0584 ≫ 5.8e-4): unchanged | `test_probe_below_borrowing_tolerance` |
| m4 | The 'cash' control tested: a bond maturing at month 35 under a 96-month annuity, the two controls' answers differ (> 10 on both paths); a cash-control trial holds the book's own units (to 1e-9: the core scales by its own V0) and cash b − V0 | `test_cash_control_differs_from_scale` |
| m5 | D&D for every rating of the BMA table (AAA … CC/C); AAA eligible (investment grade = GOV, AAA, AA, A, BBB); zero cost only for rating 'GOV' issued by `ZERO_COST_ISSUERS` (UST, BUND), any other package with a cash leg and no table rating refused (`check_dd_coverage`, at build). Statements below (assumptions) | `test_dd_coverage_and_eligibility` |
| m6 | `bel_table`: the BEL is the max over **converged** paths only; any other status makes the BEL status 'incomplete' and lists the paths (`not_converged`); NaN never enters the max; the binding path's ties go to the lowest path id (deterministic) | `test_bel_table_incomplete` |
| m7 | The package-time split double-counted nested calls (`decision.unit_table` calls `expected_ladder`, `assetlib.values` calls `make_context`): the core's `bench/runlib.instrument` now keeps per-key inclusive times and an outermost-only total (`package_seconds`). Corrected: **72–74% (rule), 75–76% (exact)** of a later W1 trial is inside the core's package functions, not 80% (`results/w1/split_outer_compiled_*_2000.json`) | the split re-measured |
| m8 | Reach-ins listed (below, "Known reach-ins into the core") | — |
| notes | `TrialSummary.sales` renamed `sale_months` (it counts months with a funding sale); "bit-identical" holds **within one almcore build**: the pure-Python and the compiled kernels differ by ~1e-10 | — |

## F2–F4 (orchestrator, 2026-12-03; small fixtures and two W1 paths)

Per the orchestrator's planning note, no nine-path W1 tables before the rebase onto CORE-1's
head: F2 is measured on the small fixture (9 paths × 3 strategies) and on W1 paths 2000 and
2004; the compile route is checked end to end on the new builds.

**F2 — fewer trials** (`solve.funding_solve(close=True)`, the default). Brent on the residual
now stops as soon as the *predicate's* bracket is within xtol (it went on to its own tolerance
on the residual), and when one trial 0.95 xtol across from a trial clears that trial's secant
estimate of the root by an error allowance (a quarter of the distance, at least 0.05 xtol; plus
the borrowing tolerance on the feasible side), that closing trial is made instead of Brent's
next step. Deterministic (a path reads only its own trials), so results stay independent of the
worker count and the queue order; `least_feasible` still certifies.

| case | inner | trials before → after | per path | answers |
|---|---|---|---|---|
| small fixture, compiled (`results/f2_small/`) | exact | 58 → **48** | 7→5, 9→7, 4→4, 6→6, 5→5, 7→5, 9→7, 7→5, 4→4 | BEL bit-equal; \|dx\| ≤ 0.041 < xtol 0.058 |
| | fast | 58 → **48** | as exact | as exact |
| | rule | 38 → 38 | 4–5 each, unchanged | bit-equal |
| W1 paths 2000, 2004 (bound compiled, `results/f2_w1/`) | exact | 16 → **15** | 2000: 8→7; 2004: 8→8 | \|dx\| ≤ 0.041 < xtol 0.0584 |
| | rule | 18 → **17** | 2000: 9→8; 2004: 9→9 | as exact |

W1 seconds per trial (two solves of two paths at a time on the 4 CPUs, path solve time over
trials): exact 10.6–10.7 s, rule 11.3–11.5 s; max worker RSS 1.7–1.8 GB. **Order and worker
count:** exact on 1 worker in the reversed queue order vs 2 workers — every answer and every
trial history equal. Tests: `test_close_fewer_trials` (a curved residual, five starts: never
more trials, fewer in total; no trial once the predicate's bracket is within xtol),
`test_close_on_w1_residual` (W1's own residual curves of paths 2000 and 2004: 7 trials, 8 and 9
without); 3 mutations caught.

**Why W1 gains one trial, not more.** The remaining trials are the secant chain from the start:
b0 (the liability value) is 4–9% above the answers; the bracket takes 2 trials and the
residual (curved: slope 1.2–1.6) 4–5 more to come within xtol = 1e-7 of the liability value;
F2 removes the trial that was wasted at the end. The two further levers were put to the owner
and **decided (owner, 2026-12-03): the tolerance stays at xtol = 1e-7 of the liability value**
(1e-6 would have saved about one trial a path), **and no warm start** from a previous
valuation's answers is to be implemented.

**F3 — candidate modes** (framework side). `TrialConfig.candidates`: 'adhoc' (default: the pool
struck at each decision of each trial on the path's market) or 'predefined' (each (path,
decision month) pool defined once and shared by the trials). In this core the ad hoc pool is a
function of (path, month, bid-offer settings) only, so the two agree bit for bit — measured
with the reverted `ec02c19`, which was the shared pool (`REPORT-followup.md` §5: every trial
history identical, nine paths 209.0 → 171.9 s for exact). The sharing is CORE-1's, so
'predefined' is refused at build with that reason until the core provides it, never run as
ad hoc under another name; the refusal named the core feature it waited for, the Path Cell
`pool_struck(dm, key)`. Since milestone 1 the core has it and 'predefined' is enabled
(`test_candidate_modes`).

**F4 — compile from a small model, W1 bound at load** (builds named by a hash of their
sources: `bench/src_hash.sh`; these: `a7dfd171a1d2`). The model compiled is T = 48, the core's
18-unit book, 2-issuer templates, the three configurations with their trace twins and, new,
their **funding twins** (the trace book opening with cash −1.5 b: the funding rule sells
between decisions in months 0–10 with assets left), ranges declared for T = 600: **trace
144 s, trace + compile 709 s, peak RSS 1.6 GB, nothing undeclared**; `Trial.books`, `vals`,
`sale_haircuts` and `merged` now traced (typed); 20 Trial Cells unvisited, all buffer /
reinvestment / stress branches the SBA settings never take. W1 bound at load: 234
References, 0.6 s; **five W1 trials (exact, rule, fast; feasible and infeasible) bit-equal to
the exported W1** field by field including every month's cash (`results/f2_w1/
bind_check.json`). The W1 run needs no W1-size trace. On the rebase, CORE-1's
`model.compile.compile_model(ranges_T=)` and `bind / load_bound` (64d3f36) replace the local
copy in `compile.py`.

**Also:** 'none' (no decisions) kept as a diagnostic only (`diagnostics.no_decisions`, not in
`INNER` or the default configurations; orchestrator, 2026-12-03). The core names the
frameworks read: `CORE_USES.md`.

**Not done (and why):** the nine-path matrix (mode × strategy) at W1 — after the rebase
(orchestrator); the predefined mode's run — CORE-1's sharing; warm start — not to be built and xtol
— kept at 1e-7 (owner's decisions above); the cash-heavy known-answer book ordered by path — after CORE-1's C1.

## Verdicts

| Hypothesis | Verdict | Evidence |
|---|---|---|
| Nine paths at W1 size solve in < 2 min on four workers, rule inner loop | **Fails**: 226.5 s (min of 3; median 245.0), 1.9x over | `results/w1/timing_table.md` |
| The result is independent of the trial order | **Holds**: per inner strategy, 3–4 solves with paths at different places in the worker queues give identical trial histories and a bit-equal BEL; another bracket gives the same BEL to the tolerance (0.0051 apart, xtol 0.0584); a trial re-run cold in a fresh process, and the same trial exported vs compiled, is bit-identical | `results/w1/props.log`, `results/w1/w1_rule_4_reversed.json`, `bench/order.py repeats` |
| Gate: the matched book's BEL is its market value | **Holds** on all nine paths, both controls | `results/known.md` |

**Why two minutes is missed.** A W1 trial costs 9.0–9.4 s compiled (rule; LP 8.2–10.7 s),
72–74% of it inside the core's package functions, each second counted once (rule: receipts
2.1–2.2 s, decision unit tables 1.6–1.7 s including their ladders, candidate repricing 0.8 s,
funding sales 0.7 s; the LP: its decisions 1.5–1.6 s, 75–76% in the package —
`results/w1/split_outer_compiled_*.json`; review m7: the first split summed nested calls
twice and said 80%). A path takes 6–10 trials; nine paths on four workers
leave one worker three paths. The 1-worker solve is 730.9 s; four workers give 3.2x. Under
two minutes needs a trial below ~4.5 s: candidate repricing and candidate unit tables depend
on the path and the decision date only, not on b — shareable across trials (a core change,
not made; open question 1). The compiled model is not faster than the export per trial
(10.3 s exported, 9.0–9.4 s compiled) because the time is in `almcore`, not in Cells; compiling pays on the path's shared work (first trial 46.5 s exported, 10.9 s compiled; `results/w1/split_*_rule_2000.json`).

## Items: where implemented and tested

| Item | Implemented | Tested / measured |
|---|---|---|
| Funding solve per path, `least_feasible`, statuses | `solve.py` (`funding_solve`, `scan`) | `test_bermuda_solve.py` (24), `test_status_reporting_in_model` |
| Trials as released child Spaces (`del Trial[b, k]`) | `model.py` (`Trial` derived from `Run`; `sba_trial`) | `test_trials_released`; memory bench |
| Three inner strategies selectable | `assumptions.inner_strategy`, `TrialConfig`, keys 0 / 1 / 2 | W1 timing per strategy; parity; scans |
| Control: scale (default) / cash | `model.trial_spec` | matched book, both controls |
| Predicate: borrowing, terminal condition | `model.summarise` | `test_predicate_*` |
| Assumptions through the core's mechanisms | `assumptions.py`, `data/dd_sr_unsecured.csv` | `test_dd_haircuts_applied` |
| BEL = max over the nine paths | `run.bel_table` (`aggregate.reduce`) | `test_known_ordering`; W1 table |
| 1 and 4 workers | `run.solve_processes` (process pool, pinned) | `results/w1/timing_*` |
| Compile (declared ranges, designed trace) | `compile.py` | `compile_stats.json` (W1, small) |
| PREM-1: targets, `root`, `root_affine`, BEL-based | `frameworks/pricing/` | `test_pricing.py` (5), `results/prem.md` |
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
| Tests can fail | `bench/mutations.py` → `results/mutations.json` | 27 of 27 mutations caught (14 before the review; 10 for its corrections m1–m6; 3 for F2), one of the review's — the PREM-1 silent drop — first survived, the test now also builds a model whose closes miss the horizon). The first batch caught 13: the release test counted Trial items after the collect, when the path item is gone anyway; it now counts after every trial during the solve (`results/mutations_first_batch.json`) |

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

## Known reach-ins into the core (review m8; to go once CORE-1 provides hooks)

* `Path.set_collect` redeclared by the framework to add its outputs to the core's declared
  outputs (PREM-1's `extend` then replaces FW-1's if both are built into one model).
* `frameworks/bermuda/compile.py` splices the core's `compile.SAMPLE` text (FW_SAMPLE) and uses
  the private `compile._ENTRY`, `_trace_seconds`, `check_declared` and `export.PKG`.
* `m._mx_collect_workers` set directly for the collect workers.
* New Cells and References added to the core's `Path` (`sba_*`, `prem_*`) and a derived
  `Trial` space, rather than a framework Space of their own.
* `model.summarise` reads `R.plan(t).sell_units` (months with a funding sale).

## What the five calls lacked

Call 2: the empty-book decision (fixed). Collect: no way to add outputs to the core's declared
outputs (the framework redeclares `Path.set_collect`). Haircuts: no time-increasing schedule
(fixed). Calls 1, 3, 4, 5 sufficed. Build tooling (not a call): `model.compile` has no hook for
a framework's Spaces, spec and sample; `frameworks/bermuda/compile.py` wraps the core's.

## Framework assumptions and sources

`assumptions.py` holds the table, each item sourced or marked **[assumed]**. The nine paths
(¶28(7)–(8)); **on every path cash accumulates at the base path's rate and FX forwards come
from unshifted curves** (the core's `shifted` moves the zero curves only; review M1, CORE-1).
D&D from the BMA senior-unsecured table (S8; sha256 in the data file), every rating AAA … CC/C,
the rates read as annualised (the workbook's "p.a." and its example: BBB year 2, 0.31% →
0.62%), cumulative 1 − (1 − c_k)^k; on receipts; **on a sale, the cumulative rate of the year
of sale applied to the whole sale value [unconfirmed against the BMA text]**; initial assets by
projection year, purchases by year since purchase; zero only for local-currency government
debt of UST / BUND (E10.20), any other uncovered package refused; **assets still held at a
horizon short of run-off are valued without D&D** (W1 runs off, so this does not arise there);
full downgrade cost, no phase-in (owner, 2026-12-03; a parameter, default off).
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

## Owner decisions (formerly open questions)

1. Sharing trial-independent decision work across trials at the path level: assigned to
   CORE-1 (owner, 2026-12-03); FW-1 re-measures when it lands.
2. ~~The rule or the optimiser~~ decided (owner, 2026-12-03): the optimiser ('exact') is the
   default; rule and fast stay selectable.
3. ~~Control variable~~ decided (owner, 2026-12-03): 'scale' the default, both kept.
4. ~~D&D downgrade phase-in~~ decided (owner, 2026-12-03): full downgrade cost; phase-in only
   as the parameter `dd_haircuts(downgrade=)`, default off.
5. ~~Solver tolerance~~ decided (owner, 2026-12-03): xtol stays at 1e-7 of the liability
   value at the opening.
6. ~~Warm start from a previous valuation's answers~~ decided (owner, 2026-12-03): not to be
   implemented.
