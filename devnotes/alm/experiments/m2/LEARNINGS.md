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
| L11 | 2026-12-08 | A Cell per month can have flat memory with a retention window (platform change PC1): +0.8 % exported and +0.3 % compiled at 600 against 120 months; dropped months are recomputed bit-equal from the nearest kept value. Conditions: the carry is an object value; decisions sit in their own Cell | `pc1/RECORD.md`, `pc1/results/exported.jsonl`, `compiled.jsonl` | axis A (A2w), B |
| L12 | 2026-12-08 | A compiled block can be stepped from a plain Python loop, a live model or an exported model with values equal to the whole compiled model; the step call costs under 1 us | `pc2/RECORD.md`, `pc2/results/pc2_stepcost.json` | axis J (J2, J4), A2s |
| L13 | 2026-12-08 | Exported models kept stale values after a Reference change (reproduced); the fix costs +3 to +5 % per ItemSpace. A hook on every Space cost +165 % and was dropped. The fix first broke `bind` silently (17.99 instead of 11,269,847, no error) because code read `type(space).__slots__` | `pc2/RECORD.md`, `pc2/results/pc2_pc3_before_fix.json`, `pc2_pc3_final.json` | axis K (PC3); any scenario loop on an export |
| L14 | 2026-12-08 | A compiled rebuild is dominated by trace and translate (about 180 s of W1's 197 s incremental, 323 s full), not by the C compiler. Incremental compile alone does not give a short edit cycle; compiling blocks separately might | `pc5/RECORD.md`, `pc5/results/pc5_runs.log` | axis J, K (PC5), prototyping |
