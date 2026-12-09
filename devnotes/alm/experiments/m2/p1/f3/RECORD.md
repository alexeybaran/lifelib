# F3 Shared instrument table across a trial sequence on one path (the Bermuda-trial case)

| | |
|---|---|
| Plan reference | X17 (v) follow-up (L19: 5 runs, valuation 2.25 vs 3.40 s); run-time budget "each further run on the same path" |
| Worker, dates | A3, 2026-12-08 |
| Branches and commits | lifelib `alm/m2-a3`; Milestone I build `/root/alm_build/core1` (core and `frameworks/bermuda/solve.py` read, not edited) |
| State | done: bit-equal; valuation of 8 trials halves (3.31 -> 1.70 s), whole trials 4 % (33.3 -> 32.2 s) |

## Question
The same path run N = 8 times with the opening sizes a Bermuda funding solve asks for: total
time per trial with and without the shared per-unit value table, split into valuation,
decision-time work and the rest; table memory; what else does not depend on the trial and could
be shared (measured seconds; only the table implemented).

## Pass condition (fixed before running)
- Every trial's monthly figures (cash, collateral, value, value before trades, floor, need,
  receipts, units of every cohort, sale count) equal (difference 0) with and without the table,
  and the trial summaries equal.
- Time: no threshold; reported.

## Setup
- **Trial inputs from the framework's own solve.** `trials.py seq` runs
  `frameworks/bermuda/solve.funding_solve` (Milestone I's Bermuda framework, loaded on its own)
  with a trial that is a step run: runberm's run spec (X2: W1 path 0, the framework's D&D
  haircuts, SBA strategy parameters, the core rule with sale mode 'priority', merging above 12),
  opening `Scaled(amount=b)` (the framework's control 'scale', `model.trial_spec`), strategy mode
  (the rule decides); summary as `model.summarise` (borrowing tolerance 1e-9 b; terminal
  'runoff' with the liability owed at month 599 = 0: the liabilities' value is 0 at close 587,
  the path's last close, so it is 0 at 599 [inferred]); b0 = the liability value at the opening
  (583,978), xtol = 1 currency unit, `probe_min` = 1e-9 b0, as `model.sba_solve`. The solve
  converged in 7 trials (x = 541,594.56, lo = 541,593.61); its option `verify=(1e-3,)` adds one
  trial at x (1 + 1e-3), making 8. Sequence (`results/trial_sequence.json`): 583,978 (feasible),
  518,334, 537,078, 541,563 (infeasible), 541,597 (feasible), 541,594 (infeasible), 541,595,
  542,136 (feasible). Not the framework's model (its nine shifted Bermuda paths and Trial Space
  are not used): W1's base path, as runberm.
- **Configurations** (`trials.py time CONFIG`): `indep` each trial values its own held rows
  (`valuers.Rows`, X17); `shared` one `universe.Universe(keep=True)` for the path, each trial a
  `universe.Shared` valuer with `Recording` (X17 (v)). Trials are sequential (each b depends
  on the previous results), so lockstep (one month's table) is not available: the table is
  kept for all months. In both: contexts and month inputs built once before the clock, pools
  attached once and kept, no decision quantity shared. The first trial is run again at the end
  (warm contexts, not counted in the 8).
- Timers per trial: valuation = `step.KERNEL.t_values`; decision-time = the strategy slot's
  `plan` + `after` (decision inputs, unit tables, rule, funding after the decision, new
  cohort); rest = total - both. Inclusive timers on items that do not depend on the trial
  (below) and, in the last pair of processes, on the funding rule and trade application.
- 7 processes per configuration under `quiet-run`, `taskset -c 3`; load at start 0.7-2.95
  (machine restarted during the series; `results/timing.jsonl`, summary
  `results/timing_summary.json` by `summarize.py`). Identity: `trials.py check`
  (`results/check.json`).

## Results

### Identity (`results/check.json`)
All 8 trials: every monthly figure and every unit equal (difference 0, 0 months differing),
summaries equal (feasible, residual, digest of monthly cash), and digests equal to the
sequence run's (which used independent valuation).

### Time for the 8 trials (`results/timing_summary.json`), seconds, min (median) over processes
| | indep | shared |
|---|---|---|
| Total | 33.32 (35.79) | 32.15 (38.62) |
| Valuation | **3.31 (3.53)** | **1.70 (2.15)** |
| Decision-time work | 11.95 (12.72) | 12.19 (14.59) |
| Rest of the loop | 18.06 (19.54) | 18.25 (21.88) |
| Per trial, total | 4.17 | 4.02 |
| Valuation, trials 2-8 (median per trial, summed) | 2.66 | 0.89 |
| Package-months valued / computed | 7.06 M (each trial its own) | 8.02 M served, 2.68 M computed (33 %) |

Shared medians are raised by two processes at load 1.3 and 2.95; the cleanest pair (load 0.82
/ 0.91): 35.6 vs 32.1 s total, valuation 3.55 vs 1.70.

Per trial (median over processes; s): valuation indep / shared 0.87 / 1.24 (first trial: the
table is filled, one fill-and-gather call per cohort-source), then 0.24 / 0.05, 0.25 / 0.05,
0.41 / 0.17, 0.44 / 0.16, 0.38 / 0.10, 0.45 / 0.13, 0.49 / 0.23. Decision-time work 1.2-2.3 s
and the rest 2.1-2.7 s per trial in both.

### Memory
Table 145 MB after the first trial, 162 MB after the 8th (178 MB after the repeat);
process peak RSS 1,060 MB shared vs 896 MB indep (+164 MB; contexts prebuilt are about 900 MB
of either).

### What else does not depend on the trial (indep, sum over the 8 trials, median; s)
| Item | Seconds, 8 trials | Depends on | Shareable how |
|---|---|---|---|
| Candidate unit table (`DecisionMonth.cands`: pool values with risk 0.49 incl., risk columns, eligibility, costs) | 1.63 | path, pool, strategy settings | per path, once per decision month (X17's `share_decisions` exists; not used here) |
| Pool values with risk (inside the above) | 0.49 | path, pool | per path |
| Held cohorts' values with risk (`rval`: `value_risk` per held book) | 1.94 | instruments held (trial-specific books, same instruments) | per instrument in a path table of risk columns, as the value table |
| Held unit table other than risk (`held`, 6.34 incl. risk 1.94) | 4.40 | instrument attributes, costs (path) and units held (trial) | the instrument part per path; units per trial |
| New cohort: rows taken from the pool, priced, attached, receipts table | 0.86 | pool rows bought (trial) | price from the value table, receipts rows from the pool's table |
| Pool attach | 0.28 | path | already once per path here |
| Contexts (600 months) | 0.07-0.10 | path | already once per path |
| Context memo fill (first trial's valuation 0.87 vs the same trial repeated 0.69) | 0.18 | path, month | shared already by every trial after the first |
| Expected-receipt ladders of held cohorts | not called (runberm: buffer method 'none') | | |

Trial-dependent and the largest single item: **the funding rule between decisions, 17.3 s of
the 8 trials' 47.2 s (37 %; rest 25.8 s), in one series** (the last pair of processes, the only
one with the funding timer, run while the machine was slower: totals 46-47 s; trade application
1.24 s, units after trades 0.33 s; `timing.jsonl` lines with `funding_rule`). Correction
(2026-12-09, plan v9 critique): an earlier version set 17.3 s against the 33 s series; the share
holds only within its own series. This is Milestone I's per-row Python funding sale (X1 §6), not
sharable.

## Result against the pass condition
- Identity: pass (bit-equal, 8 trials).
- Valuation of the 8 trials 0.51x with the table (3.31 -> 1.70 s); after the first trial a
  trial's valuation is 0.05-0.23 s against 0.24-0.49. Whole trials: 0.96x (33.3 -> 32.2 s).

## What this means
- The table does what L19 said, more strongly on a real solve's sequence (trials 3-8 within
  0.6 % of each other in b hold nearly the same rows: 33 % of served rows computed). But on this
  policy set valuation is 10 % of a trial: decisions are 36 % (33 s series) and the funding rule 37 % (the
  slower 47 s series; not timed in the 33 s series). A Bermuda trial costs about 4 s on the step harness, against 0.5 s of valuation.
- For "each further run on the same path" the next levers are, in order: the funding sale
  (per-row Python, about 2.2 s a trial in the slower series; library vectorisation, X1 §6), the held unit table
  (4.4 s per 8 trials beyond risk) and held risk (1.9 s), the candidate table (1.6 s). F6
  measures and moves the instrument-level parts of decisions.
- Sequential trials need the whole table (about 160 MB per path here); lockstep (2.8 MB, X17)
  is open only to trials whose sizes are known in advance (a grid scan), not to a solve.

## Not done, limits
- Only the value table implemented and timed; the shareable items above are measured, not
  shared.
- Load during the series varied (0.7-2.95, a machine restart); minima are used.
- W1's base path, not the framework's nine Bermuda paths; the framework model itself not run.
- The 8th trial is the solve's verification option, not a solve step.

## Failed or abandoned attempts
- Without `verify` the solve converged in 7 trials (first `seq` run, overwritten).

## Reproduce
    cd devnotes/alm/experiments/m2/p1/f3
    /root/.venv-alm/bin/python trials.py seq          # results/trial_sequence.json
    /root/.venv-alm/bin/python trials.py check        # results/check.json
    /home/user/alm_build/quiet-run taskset -c 3 /root/.venv-alm/bin/python trials.py time {indep|shared}
    python3 summarize.py
