# Milestone II: learnings

Only findings from results the orchestrator has reviewed. Each: what was found, the evidence, the
choice it bears on. Findings from before the milestone are in `p0/PRIOR-EVIDENCE.md` once
worker A delivers it.

| # | Date | Finding | Evidence | Bears on |
|---|---|---|---|---|
| L1 | 2026-12-04 | With the present funding solver a first guess within 0.01 % still needs 5 trials (7 from today's start) | replay on stored residual curves of two paths, optimiser only; this session | Bermuda example only; out of scope now |
| L2 | 2026-12-08 | modelx keeps every Cell value and has no eviction; a state Cell per month grows with months (estimated about 150 MB per run at W1 size, not measured) | `reviews/CRITIQUE-M2-plan-v5.md` M1 | axis A; platform change PC1 |
| L3 | 2026-12-08 | HiGHS 1.16 solves quadratic problems but not quadratic problems with integer variables | `reviews/CRITIQUE-M2-plan-v5.md` M7 (reviewer ran it) | axes D, S |
| L4 | 2026-12-08 | Live modelx costs about 2.9 µs per Cell evaluation, about 6x exported | `reviews/CRITIQUE-M2-plan.md` m2 (reviewer measured on modelx 0.33.0) | role of each runtime |
| L5 | 2026-12-08 | Milestone I's monthly loop costs 2.72 s (rule run) and 2.39 s (optimiser run). The same kernel calls in a bare loop cost 1.36 s and 0.95 s; valuation alone is 1.04 s (3.65 M instrument-months at about 285 ns). So about half the monthly loop is model overhead and half is arithmetic | `p0/results/monthly_floor_run0.json`, `monthly_floor_run2.json`, `monthly_loop_components.json`; I read the raw files | axis A speed rule; X17 |
| L6 | 2026-12-08 | Stacking cohorts into one valuation call gains nothing by itself (0.0227 s stacked vs 0.0213 s per cohort on a 12-month sample); 31 % of valued rows on the rule run and 83 % on the optimiser run hold zero units | same files | X17; book layout |
| L7 | 2026-12-08 | Milestone I's independent replay reproduces both captured runs: cash to 8.1e-13 and 2.9e-12 of balance in the worst month, units exactly, collateral to 3e-15 | `p0/capture/results/check.jsonl` | X1 comparator is sound |
| L8 | 2026-12-08 | The optimiser run carries solver state (the previous basis) outside Cells; it cannot be pickled | `p0/X1-SPEC.md`; `core/almcore/mandate/xmandate.py:720` | carry, checkpoints, B3 |
| L9 | 2026-12-08 | Default aggregated output is cheap: reducing W1-size rows over 600 months costs 0.006 s at portfolio level, 0.034 s by class, 0.12 s at all levels (synthetic arrays of the right size) | `p0/results/reduce_cost.json` | axis B |
| L10 | 2026-12-08 | Per-path tables already exist for the opening book and are shared by every run on a path (about 106 MB per path) | `p0/PRIOR-EVIDENCE.md` | A3 |
